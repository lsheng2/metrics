from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from project_management.app.api.project_runs import ProjectRunWorker, RunPolicy
from project_management.app.domain.run_values import parse_instant
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.task_runs import TaskRunCancellation
from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.project_run_fixtures import ManualRunEnvironment, ProjectRunPort
from project_management.tests.summary_fixtures import SummaryScenario


class DelayedResultPort(ProjectRunPort):
    def __init__(self, contract, clock, *, succeeds_after=25):
        super().__init__(contract)
        self.clock = clock
        self.force_running = True
        self.started_at = clock()
        self.succeeds_after = succeeds_after
        self.last_read_at = None

    def get(self, principal, request, run_id, *, timeout=None):
        now = self.clock()
        assert self.last_read_at is None or now > self.last_read_at, 'observation busy loop'
        self.last_read_at = now
        if self.succeeds_after is not None and (now - self.started_at).total_seconds() >= self.succeeds_after:
            self.snapshots[request.client_run_key] = self.snapshot(request, status='succeeded')
        return super().get(principal, request, run_id, timeout=timeout)


def worker_with_controlled_wait(environment, operation):
    waits = []
    started = environment.clock()
    deadline = parse_instant(operation.deadline_at)

    def wait(seconds):
        assert 0 < seconds <= min(1, (deadline - environment.clock()).total_seconds())
        waits.append(seconds)
        environment.clock.advance(seconds)

    worker = ProjectRunWorker(
        environment.run_service, wait=wait,
        monotonic=lambda: (environment.clock() - started).total_seconds(),
    )
    return worker, waits


@pytest.mark.xfail(reason='SUMMARY-1: pending acceptance-owner freeze')
def test_waits_for_twenty_five_second_result_without_redispatch(tmp_path):
    environment = ManualRunEnvironment(tmp_path / 'archive', policy=RunPolicy(timeout_seconds=60))
    port = DelayedResultPort(environment.contract, environment.clock)
    environment.install_summary_service(port)
    operation = environment.run_service.submit(
        environment.actor, environment.project.id, environment.stage.id, environment.request(),
    )

    worker, waits = worker_with_controlled_wait(environment, operation)
    completed = worker.execute(
        environment.actor, environment.project.id, environment.stage.id, operation.operation_id,
    )

    assert completed.state == 'draft_ready'
    assert completed.deadline_at == operation.deadline_at
    assert waits and sum(waits) >= 25
    methods = [call[0] for call in port.calls]
    assert methods.count('start') == 1
    assert methods.count('result') == 1
    assert methods.count('get') > 16
    original = next(call[2] for call in port.calls if call[0] == 'start')
    assert all(call[2] == original for call in port.calls if call[2] is not None)
    assert len(completed.item_results) == 1
    assert completed.item_results[0].accepted_summary_id is not None


@pytest.mark.xfail(reason='SUMMARY-1: pending acceptance-owner freeze')
def test_never_terminal_observation_stops_at_original_deadline(tmp_path):
    environment = ManualRunEnvironment(tmp_path / 'archive', policy=RunPolicy(timeout_seconds=60))
    port = DelayedResultPort(environment.contract, environment.clock, succeeds_after=None)
    environment.install_summary_service(port)
    operation = environment.run_service.submit(
        environment.actor, environment.project.id, environment.stage.id, environment.request(),
    )
    worker, waits = worker_with_controlled_wait(environment, operation)

    completed = worker.execute(
        environment.actor, environment.project.id, environment.stage.id, operation.operation_id,
    )

    assert len(waits) > 32
    assert environment.clock() == parse_instant(operation.deadline_at)
    assert completed.state == 'partial'
    assert completed.deadline_at == operation.deadline_at
    assert all(item.accepted_summary_id is None for item in completed.item_results)
    assert [call[0] for call in port.calls].count('start') == 1
    assert not any(call[0] == 'result' for call in port.calls)


@pytest.fixture
def scenario():
    value = SummaryScenario()
    value.setUp()
    return value


def prepare_attempt(scenario, archive):
    key = scenario.capture_source(archive)
    attempt = archive.prepare_analysis(
        scenario.actor, scenario.project.id, scenario.stage.id, key,
        scenario.contract, scenario.principal(), datetime.now(UTC) + timedelta(minutes=9),
    ).attempt
    arguments = (scenario.actor, scenario.project.id, scenario.stage.id, attempt.attempt_id)
    assert archive.claim_analysis_dispatch(*arguments)
    return key, attempt, arguments


def seed_legacy_observations(archive, arguments, observation):
    # Bypass polling/admission policy, retaining the existing append-only event encoding.
    with archive._analysis_repository(*arguments[:3], observation=True) as repository:
        for sequence in range(1, 17):
            archive._append_analysis(
                repository, arguments[-1], 'observation', observation,
                f'analysis_attempts/{arguments[-1]}/observations/{sequence:08d}.json',
                event_name=f'observation:{sequence:08d}',
            )
    assert len(archive.read_analysis_observations(*arguments)) == 16


def journal_blobs(scenario, root):
    lines = scenario.git_text(
        scenario.archive_path(root), 'ls-tree', '-r', 'main', '--', 'analysis_attempts',
    ).splitlines()
    return {parts[3]: parts[2] for line in lines if (parts := line.split(None, 3))}


@pytest.mark.xfail(reason='SUMMARY-2: pending acceptance-owner freeze')
@pytest.mark.parametrize('history', ['running', 'unknown', 'indeterminate', 'cancel'])
def test_full_historical_journal_can_record_authoritative_settlement(scenario, history):
    with scenario.archive_service() as (root, archive):
        _, attempt, arguments = prepare_attempt(scenario, archive)
        port = ProjectRunPort(scenario.contract)
        running = port.snapshot(attempt.request, status='running')
        observation = {'snapshot': running}
        if history == 'unknown':
            observation = {'state': 'unknown', 'operation': 'lookup'}
        elif history == 'indeterminate':
            observation = {'snapshot': port.snapshot(
                attempt.request, status='indeterminate', uncertainty='unknown',
            )}
        seed_legacy_observations(archive, arguments, observation)
        if history == 'cancel':
            archive.request_analysis_cancel(*arguments)
            archive.record_analysis_observation(
                *arguments,
                {'snapshot': running, 'run_id': running.run_id,
                 'cancel': TaskRunCancellation(run_id=running.run_id, canceled=True)},
                cancellation=True,
            )
        before = archive.read_analysis_observations(*arguments)
        assert len(before) == (17 if history == 'cancel' else 16)
        original_blobs = journal_blobs(scenario, root)
        original_request = archive.read_analysis_attempt(*arguments).request
        terminal = 'canceled' if history == 'cancel' else 'succeeded'
        port.snapshots[attempt.request.client_run_key] = port.snapshot(attempt.request, status=terminal)
        reopened = type(archive)(archive.project_api, archive.repository_factory, archive.config)
        service = SummaryAnalysisService(reopened, scenario.contract, port)

        step = service.advance(*arguments, principal=scenario.principal())

        assert step.state == ('canceled' if history == 'cancel' else 'accepted')
        assert not any(call[0] in {'start', 'cancel'} for call in port.calls)
        assert reopened.read_analysis_attempt(*arguments).request == original_request
        reopened = type(archive)(archive.project_api, archive.repository_factory, archive.config)
        after = reopened.read_analysis_observations(*arguments)
        assert after[:len(before)] == before
        assert len(after) == len(before) + 1
        assert after[-1]['snapshot']['status'] == terminal
        current_blobs = journal_blobs(scenario, root)
        assert all(current_blobs[path] == blob for path, blob in original_blobs.items())
        head = scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main')
        repeated = SummaryAnalysisService(reopened, scenario.contract, port).advance(
            *arguments, principal=scenario.principal(),
        )
        assert repeated.state == step.state
        assert scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main') == head
        if history != 'cancel':
            assert step.accepted is not None


@pytest.mark.xfail(reason='SUMMARY-3: pending acceptance-owner freeze')
def test_full_unknown_journal_keeps_absent_lookup_unknown_without_redispatch(scenario):
    with scenario.archive_service() as (_, archive):
        _, attempt, arguments = prepare_attempt(scenario, archive)
        seed_legacy_observations(archive, arguments, {'state': 'unknown', 'operation': 'lookup'})
        before = archive.read_analysis_observations(*arguments)
        port = ProjectRunPort(scenario.contract)
        service = SummaryAnalysisService(archive, scenario.contract, port)

        step = service.advance(*arguments, principal=scenario.principal())

        assert step.state == 'unknown'
        assert step.accepted is None
        assert [call[0] for call in port.calls] == ['lookup']
        assert port.calls[0][2] == attempt.request
        assert archive.read_analysis_observations(*arguments) == before


@pytest.mark.xfail(reason='SUMMARY-2: pending acceptance-owner freeze')
@pytest.mark.parametrize('fence', ['deadline', 'capture'])
def test_full_journal_settlement_cannot_accept_stale_content(scenario, fence):
    with scenario.archive_service() as (root, archive):
        _, attempt, arguments = prepare_attempt(scenario, archive)
        port = ProjectRunPort(scenario.contract)
        seed_legacy_observations(archive, arguments, {
            'snapshot': port.snapshot(attempt.request, status='running'),
        })
        if fence == 'capture':
            _, source = scenario.summary_source()
            scenario.capture_source(archive, replace(source, facts=dict(source.facts, status='Reopened')))
        clock = (lambda: attempt.request.deadline_at) if fence == 'deadline' else None
        port.snapshots[attempt.request.client_run_key] = port.snapshot(attempt.request, status='succeeded')

        with pytest.raises(AnalysisError) as rejected:
            SummaryAnalysisService(archive, scenario.contract, port, clock=clock).advance(
                *arguments, principal=scenario.principal(),
            )

        assert rejected.value.code == (
            'ANALYSIS_DEADLINE_EXPIRED' if fence == 'deadline' else 'ANALYSIS_ACCEPTANCE_CONFLICT'
        )
        reopened = type(archive)(archive.project_api, archive.repository_factory, archive.config)
        assert reopened.read_analysis_observations(*arguments)[-1]['snapshot']['status'] == 'succeeded'
        assert not any(call[0] == 'start' for call in port.calls)
        paths = scenario.git_text(scenario.archive_path(root), 'ls-tree', '-r', '--name-only', 'main').splitlines()
        assert not any(path.startswith('accepted_summaries/') for path in paths)
