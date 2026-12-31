"""Remaining operation authority and cancellation-onset siblings."""
from dataclasses import replace

import pytest

from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.run_contracts import RunError
from project_management.app.domain.task_runs import TaskResultSummary
from project_management.services.project_run_worker import ProjectRunWorker
from project_management.tests.summary_fragment_support import response_pair
from project_management.tests.test_project_fragment_entry_cancellation import (
    args_for, assert_journal_unchanged, journal_bytes, linked_attempt, transition,
)
from project_management.tests.test_project_fragment_entry_worker import environment_for


@pytest.mark.parametrize('consumer', ['service', 'worker', 'recovery'])
def test_single_attempt_principal_is_checked_before_operation_owned_cancel(tmp_path, consumer):
    env, port = environment_for(tmp_path / 'archive', large=False)
    operation, attempt = linked_attempt(env, port, operation_kind='single', attempt_kind='single', fault='principal')
    args = args_for(env)
    if consumer == 'recovery':
        env.archive.claim_analysis_dispatch(*args, attempt.attempt_id)
        operation = transition(env, operation, 'partial', cancel_requested=True)
    elif consumer == 'worker':
        operation = transition(env, operation, 'cancel_requested', cancel_requested=True)
    before = journal_bytes(env.archive.config.root, attempt.attempt_id)
    error = None
    try:
        if consumer == 'service':
            env.run_service.cancel(*args, operation.operation_id, expected_revision=operation.revision)
        elif consumer == 'worker':
            result = env.worker.execute(*args, operation.operation_id)
            assert result.state == 'partial' and result.item_results[0].state == 'pending'
            error = result.item_results[0].error_code
        else:
            env.run_service.recover_attempt(*args, operation.operation_id, attempt.attempt_id,
                                            expected_revision=operation.revision)
    except (AnalysisError, RunError) as rejected:
        error = rejected.code
    assert_journal_unchanged(env.archive.config.root, attempt.attempt_id, before)
    assert port.calls == []
    assert error == ('RUN_STORAGE_INVALID' if consumer == 'service' else 'ANALYSIS_CONTRACT_INVALID')
    retained = env.archive.read_analysis_attempt(*args, attempt.attempt_id)
    assert retained.principal == attempt.principal
    assert retained.request == attempt.request
    assert not retained.cancel_requested


@pytest.mark.parametrize('metadata_seconds', [4, 11])
def test_lazy_cancel_phase_charges_the_first_operation_request_read(tmp_path, monkeypatch, metadata_seconds):
    env, port = environment_for(tmp_path / 'archive', large=False)
    operation, attempt = linked_attempt(env, port)
    args = args_for(env)
    request, claimed = env.archive.claim_fragment_dispatch(*args, attempt.attempt_id, attempt.principal)
    assert claimed
    snapshot, result = response_pair(request, {})
    port.results[request.client_run_key] = (
        replace(snapshot, status='running', result=TaskResultSummary(
            output_sha256=None, output_schema_sha256=None, usage=None)), result,
    )
    operation = transition(env, operation, 'cancel_requested', cancel_requested=True)
    original = {p: p.read_bytes() for p in env.archive.config.root.rglob('*.json')
                if p.name in {'request.json', 'intent.json'}}
    now = [100.0]
    worker = ProjectRunWorker(env.run_service, monotonic=lambda: now[0])
    phase = worker._cancel_phase(start=False)
    read_request = env.run_service.operation_request
    charged = []

    def slow_request(*arguments):
        value = read_request(*arguments)
        if not charged:
            charged.append(True)
            now[0] += metadata_seconds
        return value

    monkeypatch.setattr(env.run_service, 'operation_request', slow_request)
    timeouts = []
    lookup, cancel = port.lookup, port.cancel

    def timed_lookup(*arguments, timeout=None):
        value = lookup(*arguments, timeout=timeout)
        timeouts.append(('lookup', timeout))
        now[0] += 2
        return value

    def timed_cancel(*arguments, timeout=None):
        value = cancel(*arguments, timeout=timeout)
        timeouts.append(('cancel', timeout))
        now[0] += 5
        return value

    monkeypatch.setattr(port, 'lookup', timed_lookup)
    monkeypatch.setattr(port, 'cancel', timed_cancel)
    pending = worker._cancel_attempt(*args, operation, operation.item_results[0].source_key_hash,
                                     attempt.attempt_id, phase)
    assert charged and phase['deadline'] == 110.0
    if metadata_seconds == 4:
        assert [kind for kind, _ in timeouts] == ['lookup', 'cancel']
        assert 0 < timeouts[0][1] <= 6 and 0 < timeouts[1][1] <= 4
    else:
        assert timeouts == [] and port.calls == []
    assert pending.cancel_requested and pending.item_results[0].state == 'pending'
    assert all(p.read_bytes() == data for p, data in original.items())
