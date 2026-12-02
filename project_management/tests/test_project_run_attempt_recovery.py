from dataclasses import replace
import uuid

import pytest

from project_management.app.api import ProjectActor
from project_management.app.api.project_runs import ItemRunResult, ProjectRunWorker, RunError, RunPolicy
from project_management.app.api.summary_analysis import AnalysisError
from project_management.app.domain.captures import ArchiveError
from project_management.app.domain.capture_values import content_hash
from project_management.tests.project_run_fixtures import ManualRunEnvironment
from project_management.tests.test_summary_recovery_proposal import (
    DelayedResultPort, worker_with_controlled_wait,
)


def expired_operation(tmp_path, *, lost_submit=False):
    environment = ManualRunEnvironment(tmp_path / 'archive', policy=RunPolicy(timeout_seconds=600))
    port = DelayedResultPort(environment.contract, environment.clock, succeeds_after=None)
    port.force_unknown = True
    if lost_submit:
        port.force_error = 'runtime_call_timeout'
    environment.install_summary_service(port)
    args = environment.actor, environment.project.id, environment.stage.id
    operation = environment.run_service.submit(*args, environment.request())
    worker, _ = worker_with_controlled_wait(environment, operation)
    operation = worker.execute(*args, operation.operation_id)
    assert operation.state == 'partial'
    assert len(operation.item_results) == 1
    attempt_id = operation.item_results[0].attempt_id
    attempt = environment.archive.read_analysis_attempt(*args, attempt_id)
    environment.clock.advance(601)
    port.calls.clear()
    return environment, port, args, operation, attempt


def test_terminal_operation_recovers_original_attempt_without_reopening_or_accepting_late_result(tmp_path):
    environment, port, args, operation, attempt = expired_operation(tmp_path)
    port.snapshots[attempt.request.client_run_key] = port.snapshot(attempt.request, status='succeeded')
    environment.clock.advance(1)
    environment.analysis_service.contract = object()

    with pytest.raises(AnalysisError, match='original analysis deadline'):
        environment.run_service.recover_attempt(
            *args, operation.operation_id, attempt.attempt_id, expected_revision=operation.revision,
        )

    assert environment.run_service.get(*args, operation.operation_id) == operation
    assert environment.archive.read_analysis_attempt(*args, attempt.attempt_id) == attempt
    observations = environment.archive.read_analysis_observations(*args, attempt.attempt_id)
    assert observations[-1]['snapshot']['status'] == 'succeeded'
    assert [call[0] for call in port.calls] == ['get']
    assert port.calls[0][2] == attempt.request
    repository = environment.archive._read_repository(*args)
    assert not repository.list_files('accepted_summaries')


def test_terminal_recovery_checks_owner_revision_and_attempt_membership_before_runtime_calls(tmp_path):
    environment, port, args, operation, attempt = expired_operation(tmp_path)
    before = environment.archive.read_analysis_observations(*args, attempt.attempt_id)
    for selected_args, attempt_id, revision, code in (
        ((ProjectActor('another-owner'), *args[1:]), attempt.attempt_id, operation.revision, 'RUN_NOT_FOUND'),
        (args, attempt.attempt_id, operation.revision + 1, 'RUN_REVISION_CONFLICT'),
        (args, str(uuid.uuid4()), operation.revision, 'RUN_NOT_FOUND'),
        (args, attempt.attempt_id, True, 'RUN_INVALID'),
    ):
        with pytest.raises(RunError) as rejected:
            environment.run_service.recover_attempt(
                *selected_args, operation.operation_id, attempt_id, expected_revision=revision,
            )
        assert rejected.value.code == code
    assert not port.calls
    assert environment.archive.read_analysis_observations(*args, attempt.attempt_id) == before


def test_terminal_recovery_keeps_absent_lookup_unknown_and_preserves_original_budget(tmp_path):
    environment, port, args, operation, attempt = expired_operation(tmp_path, lost_submit=True)
    environment.clock.advance(2)

    step = environment.run_service.recover_attempt(
        *args, operation.operation_id, attempt.attempt_id, expected_revision=operation.revision,
    )

    assert step.state == 'unknown'
    assert step.accepted is None
    assert [call[0] for call in port.calls] == ['lookup']
    assert environment.archive.read_analysis_attempt(*args, attempt.attempt_id).request == attempt.request
    assert environment.run_service.get(*args, operation.operation_id) == operation


def test_terminal_recovery_never_dispatches_a_prepared_but_unclaimed_attempt(tmp_path):
    environment = ManualRunEnvironment(tmp_path / 'archive')
    service = environment.run_service
    args = environment.actor, environment.project.id, environment.stage.id
    operation = service.submit(*args, environment.request())
    environment.capture_service.capture(service.capture_context(operation))
    manifest = environment.archive.read_capture(*args, operation.capture_id)
    source_key = environment.archive._source_key(manifest.intent, manifest.membership.items[0])
    binding = service.operation_request(*args, operation.operation_id)[2]
    attempt = environment.analysis_service.prepare(
        *args, source_key, principal=binding.principal,
        deadline_at=service.operation_deadline(operation),
    ).attempt
    for state in ('capturing', 'analyzing', 'partial'):
        operation = service.transition(*args, operation.operation_id, lambda current: replace(
            current, state=state, revision=current.revision + 1,
            item_results=(ItemRunResult(content_hash(source_key), 'pending', attempt.attempt_id),),
        ))

    with pytest.raises(AnalysisError) as rejected:
        service.recover_attempt(*args, operation.operation_id, attempt.attempt_id,
                                expected_revision=operation.revision)

    assert rejected.value.code == 'ANALYSIS_ATTEMPT_PENDING'
    assert not environment.http.calls
    assert not environment.archive.read_analysis_attempt(*args, attempt.attempt_id).dispatched
    assert environment.archive.read_analysis_observations(*args, attempt.attempt_id) == ()


@pytest.mark.parametrize('repair_write_fails', [False, True])
def test_terminal_recovery_preserves_operation_cancel_when_attempt_cancel_write_failed(
    tmp_path, monkeypatch, repair_write_fails,
):
    environment = ManualRunEnvironment(tmp_path / 'archive', policy=RunPolicy(timeout_seconds=600))
    port = DelayedResultPort(environment.contract, environment.clock, succeeds_after=None)
    environment.install_summary_service(port)
    service = environment.run_service
    args = environment.actor, environment.project.id, environment.stage.id
    operation = service.submit(*args, environment.request())

    class WorkerInterrupted(Exception):
        pass

    def interrupt(_seconds):
        raise WorkerInterrupted()

    with pytest.raises(WorkerInterrupted):
        ProjectRunWorker(service, wait=interrupt).execute(*args, operation.operation_id)
    assert operation.operation_id in service.reconcile_interrupted()
    interrupted = service.get(*args, operation.operation_id)
    queued = service.resume(*args, operation.operation_id, expected_revision=interrupted.revision)

    def fail_cancel_write(*_args):
        raise ArchiveError('ARCHIVE_BUSY')

    with monkeypatch.context() as failed_write:
        failed_write.setattr(environment.archive, 'request_analysis_cancel', fail_cancel_write)
        with pytest.raises(RunError):
            service.cancel(*args, operation.operation_id, expected_revision=queued.revision)
    canceled = service.get(*args, operation.operation_id)
    assert canceled.state == 'canceled' and canceled.cancel_requested
    attempt_id = canceled.item_results[0].attempt_id
    attempt = environment.archive.read_analysis_attempt(*args, attempt_id)
    assert attempt.dispatched and not attempt.cancel_requested
    port.snapshots[attempt.request.client_run_key] = port.snapshot(attempt.request, status='succeeded')
    environment.clock.advance(1)
    port.calls.clear()
    if repair_write_fails:
        monkeypatch.setattr(environment.archive, 'request_analysis_cancel', fail_cancel_write)
        with pytest.raises(RunError):
            service.recover_attempt(*args, operation.operation_id, attempt_id,
                                    expected_revision=canceled.revision)
        assert not port.calls
    else:
        step = service.recover_attempt(*args, operation.operation_id, attempt_id,
                                       expected_revision=canceled.revision)
        assert step.accepted is None
        assert environment.archive.read_analysis_attempt(*args, attempt_id).cancel_requested
    assert service.get(*args, operation.operation_id) == canceled
    assert environment.archive.read_analysis_attempt(*args, attempt_id).request == attempt.request
    assert not any(call[0] in {'start', 'result'} for call in port.calls)
    assert not environment.archive._read_repository(*args).list_files('accepted_summaries')
