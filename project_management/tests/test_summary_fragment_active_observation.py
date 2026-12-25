"""An active native run remains observable without certifying its dispatch."""
from dataclasses import replace

import pytest

from project_management.app.api.ai_profiles import load_fragment_recipe
from project_management.app.domain.summary_fragment_contracts import FragmentBudget
from project_management.app.domain.task_runs import TaskResultSummary
from project_management.tests.summary_fragment_support import (
    FRAGMENT_PROFILE, MERGE_PROFILE, FragmentPort, advance, arguments, drive,
    persisted_request, prepare, scenario,
)


class ActiveObservationPort(FragmentPort):
    """Script only the external task boundary, not journal or acceptance rules."""

    def __init__(self, root, family, status):
        super().__init__(root)
        self.profile = FRAGMENT_PROFILE if family == 'fragment' else MERGE_PROFILE
        self.status = status
        self.original = None
        self.confirmed = False

    def snapshot(self, request, status, uncertainty):
        terminal = self.results[request.client_run_key][0]
        dispatch = replace(terminal.dispatch, uncertainty=uncertainty)
        if status in {'queued', 'running'}:
            dispatch = replace(dispatch, dispatched=False, usage=None)
        return replace(
            terminal, status=status, dispatch=dispatch,
            result=terminal.result if status == 'succeeded' else TaskResultSummary(
                output_sha256=None, output_schema_sha256=None, usage=None),
        )

    def start(self, principal, request, *, timeout=None):
        terminal = super().start(principal, request, timeout=timeout)
        if request.profile_id != self.profile or self.original is not None:
            return terminal
        self.original = request
        return self.snapshot(request, 'queued', 'not_dispatched')

    def get(self, principal, request, run_id, *, timeout=None):
        if request != self.original or self.confirmed:
            return super().get(principal, request, run_id, timeout=timeout)
        assert principal == self.attempt.principal
        assert run_id == self.results[request.client_run_key][0].run_id
        self.calls.append(('get', request))
        return self.snapshot(request, self.status, 'unknown')


def reach_active(case, service, attempt, port):
    for _ in range(len(attempt.plan.fragments) + 1):
        step = advance(case, service, attempt)
        if port.original is not None:
            assert step.state == 'queued'
            return
        assert step.state == 'running'
    raise AssertionError('The selected fragment or merge request was not submitted.')


@pytest.mark.parametrize('family', ['fragment', 'merge'])
@pytest.mark.parametrize('status', ['queued', 'running'])
def test_active_uncertainty_observes_same_request_until_confirmed(family, status):
    """Catch mapping an active snapshot to UNKNOWN and exiting worker polling."""
    case = scenario()
    with case.archive_service() as (root, archive):
        key = case.capture_source(archive)
        port = ActiveObservationPort(root, family, status)
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(), FragmentBudget())
        port.attempt = attempt
        reach_active(case, service, attempt, port)
        request = port.original
        request_path = persisted_request(root, attempt.attempt_id, request)
        original_bytes = request_path.read_bytes()
        starts = tuple(port.starts)

        for _ in range(2):
            step = advance(case, service, attempt)
            assert step.state == status
            assert step.accepted is None
            _, _, active, accepted = archive._fragment_progress(
                *arguments(case), attempt.attempt_id, case.principal())
            assert active[0] == request and active[1].status == status
            assert active[1].dispatch.uncertainty == 'unknown'
            assert accepted is None and tuple(port.starts) == starts
            assert ('result', request) not in port.calls
            assert request_path.read_bytes() == original_bytes

        port.confirmed = True
        completed = drive(case, service, attempt)
        assert completed is not None
        assert [method for method, value in port.calls if value == request] == [
            'start', 'get', 'get', 'get', 'result',
        ]
        assert all(value.deadline_at == attempt.deadline_at for value in port.starts)
        assert len(port.starts) == len(attempt.plan.fragments) + 1
        assert request_path.read_bytes() == original_bytes


@pytest.mark.parametrize('status', ['succeeded', 'failed', 'timed_out', 'canceled'])
def test_uncertain_terminal_stays_unaccepted_and_blocks_successor(status):
    """The active-state correction must not certify an uncertain terminal."""
    case = scenario()
    with case.archive_service() as (root, archive):
        key = case.capture_source(archive)
        port = ActiveObservationPort(root, 'fragment', status)
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(), FragmentBudget())
        port.attempt = attempt
        reach_active(case, service, attempt, port)
        request = port.original
        for _ in range(2):
            step = advance(case, service, attempt)
            assert step.state == 'unknown' and step.accepted is None
        assert len(port.starts) == 1
        assert ('result', request) not in port.calls
        _, receipts, active, accepted = archive._fragment_progress(
            *arguments(case), attempt.attempt_id, case.principal())
        assert not receipts and active[0] == request and accepted is None
        assert active[1].dispatch.uncertainty == 'unknown'


def test_ordinary_worker_observes_active_unknown_without_ending_operation(tmp_path):
    """Exercise the real worker loop rather than manually continuing a partial run."""
    from project_management.tests.test_project_fragment_entry_worker import (
        OperationFragmentPort, environment_for, submit_selected,
    )

    class ObservingPort(OperationFragmentPort):
        def __init__(self, environment):
            super().__init__(environment)
            self.original = None
            self.get_count = 0

        def pending(self, snapshot, status, uncertainty):
            return replace(
                snapshot, status=status,
                dispatch=replace(snapshot.dispatch, dispatched=False, uncertainty=uncertainty, usage=None),
                result=TaskResultSummary(output_sha256=None, output_schema_sha256=None, usage=None),
            )

        def start(self, principal, request, *, timeout=None):
            if self.original is not None:
                assert self.get_count == 2 and ('result', self.original) in self.calls
                return super().start(principal, request, timeout=timeout)
            snapshot = super().start(principal, request, timeout=timeout)
            self.original = request
            self.original_path = persisted_request(self.root, self.attempt.attempt_id, request)
            self.original_bytes = self.original_path.read_bytes()
            return self.pending(snapshot, 'queued', 'not_dispatched')

        def get(self, principal, request, run_id, *, timeout=None):
            assert request == self.original and len(self.starts) == 1
            assert ('result', request) not in self.calls
            snapshot = super().get(principal, request, run_id, timeout=timeout)
            self.get_count += 1
            if self.get_count == 1:
                return self.pending(snapshot, 'running', 'unknown')
            return snapshot

    env, _ = environment_for(tmp_path / 'archive')
    port = ObservingPort(env)
    env.install_summary_service(port)
    operation = submit_selected(env, port)
    completed = env.worker.execute(env.actor, env.project.id, env.stage.id, operation.operation_id)
    assert completed.state == 'draft_ready'
    assert completed.item_results[0].state == 'accepted'
    assert len(port.attempt.plan.fragments) >= 2
    assert len(port.starts) == len(port.attempt.plan.fragments) + 1
    assert env.provider.open_count == 1
    for request in port.starts:
        expected = ['start', 'get', 'get', 'result'] if request == port.original else ['start', 'result']
        assert [method for method, value in port.calls if value == request] == expected
        assert request.deadline_at == port.attempt.deadline_at
    assert port.original_path.read_bytes() == port.original_bytes
