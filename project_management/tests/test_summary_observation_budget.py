from dataclasses import replace

import pytest

from project_management.app.domain.run_values import parse_instant
from project_management.app.domain.task_runs import TaskRunError
from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.summary_fixtures import SummaryScenario
from project_management.tests.test_summary_analysis import MemoryJournal
from project_management.tests.test_summary_recovery_proposal import (
    DelayedResultPort, ManualRunEnvironment, RunPolicy, worker_with_controlled_wait,
)


def test_worker_limits_slow_get_to_original_remaining_deadline(tmp_path):
    environment = ManualRunEnvironment(tmp_path / 'archive', policy=RunPolicy(timeout_seconds=5))

    class SlowReadPort(DelayedResultPort):
        def get(self, principal, request, run_id, *, timeout=None):
            environment.clock.advance(30 if timeout is None else min(30, timeout))
            return super().get(principal, request, run_id, timeout=timeout)

    port = SlowReadPort(environment.contract, environment.clock, succeeds_after=None)
    environment.install_summary_service(port)
    operation = environment.run_service.submit(
        environment.actor, environment.project.id, environment.stage.id, environment.request(),
    )
    worker, _ = worker_with_controlled_wait(environment, operation)
    result = worker.execute(environment.actor, environment.project.id, environment.stage.id, operation.operation_id)
    assert result.state == 'partial'
    assert environment.clock() <= parse_instant(operation.deadline_at)
    assert [call[0] for call in port.calls].count('start') == 1
    assert not any(call[0] == 'result' for call in port.calls)


class BudgetPort:
    def __init__(self, snapshot, result, *, slow=None, exhaust_on_get=False,
                 exhaust_on_result=False, cancel_on_get=None):
        self.snapshot = snapshot
        self.result_value = result
        self.slow = slow
        self.exhaust_on_get = exhaust_on_get
        self.exhaust_on_result = exhaust_on_result
        self.cancel_on_get = cancel_on_get
        self.elapsed = 0
        self.calls = []

    def _call(self, name, request, timeout):
        self.calls.append((name, request, timeout))
        if name == self.slow:
            self.elapsed += 30 if timeout is None else min(30, timeout)
            raise TaskRunError('RUN_UNAVAILABLE', runtime_code='runtime_call_timeout', retry='observe')
        if name == 'get' and self.exhaust_on_get:
            self.elapsed += 5
        if name == 'result' and self.exhaust_on_result:
            self.elapsed += 5
        if name == 'get' and self.cancel_on_get is not None:
            self.cancel_on_get()
        return self.result_value if name == 'result' else self.snapshot

    def start(self, principal, request, *, timeout=None):
        return self._call('start', request, timeout)

    def lookup(self, principal, request, *, timeout=None):
        return self._call('lookup', request, timeout)

    def get(self, principal, request, run_id, *, timeout=None):
        return self._call('get', request, timeout)

    def result(self, principal, request, run_id, *, timeout=None):
        return self._call('result', request, timeout)


def scenario(method, **port_options):
    fixture = SummaryScenario()
    fixture.setUp()
    attempt = fixture.attempt()
    journal = MemoryJournal(replace(attempt, dispatched=method != 'start'), fixture.project, fixture.stage)
    snapshot, result = fixture.responses(attempt)
    if method not in {'start', 'lookup'}:
        journal.record_analysis_observation({'snapshot': snapshot})
    port = BudgetPort(snapshot, result, **port_options)
    service = SummaryAnalysisService(journal, fixture.contract, port)
    arguments = (fixture.actor, fixture.project.id, fixture.stage.id, attempt.attempt_id)
    return attempt, journal, port, service, arguments


@pytest.mark.parametrize('method', ['start', 'lookup', 'get', 'result'])
def test_slow_runtime_io_consumes_observation_budget_without_changing_request(method):
    attempt, journal, port, service, arguments = scenario(method, slow=method)
    step = service.advance(
        *arguments, principal=attempt.principal, observation_budget=lambda: 5 - port.elapsed,
    )
    assert step.state == 'unknown'
    assert step.error_code == 'runtime_call_timeout'
    assert port.elapsed == 5
    assert journal.accepted is None
    assert journal.attempt.request == attempt.request
    assert journal.observations[-1]['state'] == 'unknown'
    assert journal.observations[-1]['code'] == 'runtime_call_timeout'
    assert all(request == attempt.request and 0 < timeout <= 5 for _, request, timeout in port.calls)
    assert [name for name, _, _ in port.calls].count('start') == (method == 'start')


def test_budget_exhaustion_after_snapshot_does_not_read_result_or_accept():
    attempt, journal, port, service, arguments = scenario('get', exhaust_on_get=True)
    step = service.advance(
        *arguments, principal=attempt.principal, observation_budget=lambda: 5 - port.elapsed,
    )
    assert step.state == 'unknown'
    assert step.error_code == 'runtime_call_timeout'
    assert [name for name, _, _ in port.calls] == ['get']
    assert journal.accepted is None


def test_exhausted_budget_does_not_claim_or_dispatch():
    attempt, journal, port, service, arguments = scenario('start')
    step = service.advance(*arguments, principal=attempt.principal, observation_budget=lambda: 0)
    assert step.state == 'unknown'
    assert step.error_code == 'runtime_call_timeout'
    assert not journal.attempt.dispatched
    assert not port.calls
    assert not journal.observations


def test_result_returned_at_budget_expiry_is_not_accepted():
    attempt, journal, port, service, arguments = scenario('result', exhaust_on_result=True)
    step = service.advance(
        *arguments, principal=attempt.principal, observation_budget=lambda: 5 - port.elapsed,
    )
    assert step.state == 'unknown'
    assert step.error_code == 'runtime_call_timeout'
    assert [name for name, _, _ in port.calls] == ['get', 'result']
    assert journal.accepted is None


def test_cancel_after_snapshot_prevents_result_and_acceptance():
    canceled = []
    attempt, journal, port, service, arguments = scenario('get', cancel_on_get=lambda: canceled.append(True))
    step = service.advance(
        *arguments, principal=attempt.principal, observation_budget=lambda: 5 - port.elapsed,
        cancel_requested=lambda: bool(canceled),
    )
    assert step.state == 'canceled'
    assert [name for name, _, _ in port.calls] == ['get']
    assert journal.accepted is None
