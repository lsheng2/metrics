"""Negative witnesses at the operation consumer, retaining real archive side effects."""
from dataclasses import replace

import pytest

from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.task_runs import TaskResultSummary
from project_management.services.project_run_worker import ProjectRunWorker
from project_management.tests.summary_fragment_support import response_pair
from project_management.tests.test_project_fragment_entry_cancellation import (
    args_for, assert_journal_unchanged, journal_bytes, linked_attempt, transition,
)
from project_management.tests.test_project_fragment_entry_worker import environment_for


@pytest.mark.parametrize('fault', ['model', 'runtime', 'capture', 'budget', 'deadline', 'principal', 'source'])
def test_advance_and_terminal_cancel_recovery_refuse_different_execution_identity(tmp_path, monkeypatch, fault):
    env, port = environment_for(tmp_path / 'archive', large=False)
    operation, attempt = linked_attempt(env, port, fault=fault)
    args = args_for(env)
    if fault in {'model', 'runtime'}:
        read_metadata = port.admission_metadata

        def changed_metadata():
            original = read_metadata()
            return replace(original, **({'model_identity': {'provider': 'openai-compatible', 'model': 'other'}}
                                        if fault == 'model' else {'runtime_version': 'another-runtime'}))

        monkeypatch.setattr(port, 'admission_metadata', changed_metadata)
    before = journal_bytes(env.archive.config.root, attempt.attempt_id)
    requests = {p: p.read_bytes() for p in env.archive.config.root.rglob('request.json')}
    # This real consuming boundary persists its honest pending result, not a helper-only assertion.
    pending = env.worker._advance_attempt(*args, operation, operation.item_results[0],
                                          operation.item_results[0].source_key_hash,
                                          env.worker._cancel_phase(start=False))
    assert pending.item_results[0].state == 'pending'
    assert pending.item_results[0].error_code == 'ANALYSIS_CONTRACT_INVALID'
    assert_journal_unchanged(env.archive.config.root, attempt.attempt_id, before)
    assert port.calls == []

    # Persist an original-key claim through the archive owner; no synthetic success is invented.
    child, claimed = env.archive.claim_fragment_dispatch(*args, attempt.attempt_id, attempt.principal)
    assert claimed and child.client_run_key == attempt.plan.fragments[0].client_run_key
    terminal = transition(env, pending, 'partial', cancel_requested=True)
    before = journal_bytes(env.archive.config.root, attempt.attempt_id)
    with pytest.raises(AnalysisError) as rejected:
        env.run_service.recover_attempt(*args, operation.operation_id, attempt.attempt_id,
                                        expected_revision=terminal.revision)
    assert rejected.value.code == 'ANALYSIS_CONTRACT_INVALID'
    assert_journal_unchanged(env.archive.config.root, attempt.attempt_id, before)
    assert env.run_service.get(*args, operation.operation_id) == terminal
    assert port.calls == []
    retained = env.archive.read_analysis_attempt(*args, attempt.attempt_id)
    assert retained.dispatched and not retained.cancel_requested
    assert retained.plan == attempt.plan and retained.budget == attempt.budget
    assert retained.deadline_at == attempt.deadline_at
    assert all(p.read_bytes() == data for p, data in requests.items())


@pytest.mark.parametrize('operation_kind,attempt_kind', [('single', 'fragment'), ('fragment', 'single')])
def test_terminal_cancel_recovery_refuses_mixed_attempt_kind(tmp_path, operation_kind, attempt_kind):
    env, port = environment_for(tmp_path / 'archive', large=False)
    operation, attempt = linked_attempt(env, port, operation_kind=operation_kind, attempt_kind=attempt_kind)
    args = args_for(env)
    if attempt_kind == 'fragment':
        env.archive.claim_fragment_dispatch(*args, attempt.attempt_id, attempt.principal)
    else:
        env.archive.claim_analysis_dispatch(*args, attempt.attempt_id)
    terminal = transition(env, operation, 'partial', cancel_requested=True)
    before = journal_bytes(env.archive.config.root, attempt.attempt_id)
    with pytest.raises(AnalysisError) as rejected:
        env.run_service.recover_attempt(*args, operation.operation_id, attempt.attempt_id,
                                        expected_revision=terminal.revision)
    assert rejected.value.code == 'ANALYSIS_CONTRACT_INVALID'
    assert_journal_unchanged(env.archive.config.root, attempt.attempt_id, before)
    assert env.run_service.get(*args, operation.operation_id) == terminal
    assert port.calls == []


@pytest.mark.parametrize('metadata_seconds', [4, 11])
def test_metadata_read_and_cancel_share_original_ten_second_allowance(tmp_path, monkeypatch, metadata_seconds):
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
    immutable = {p: p.read_bytes() for p in env.archive.config.root.rglob('*.json')
                 if p.name in {'request.json', 'intent.json'}}
    now = [100.0]
    read_attempt = env.archive.read_analysis_attempt
    charged = []

    def metadata_read(*arguments):
        value = read_attempt(*arguments)
        if not charged:
            charged.append(True)
            now[0] += metadata_seconds
        return value

    monkeypatch.setattr(env.archive, 'read_analysis_attempt', metadata_read)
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
    completed = ProjectRunWorker(env.run_service, monotonic=lambda: now[0]).execute(*args, operation.operation_id)
    assert charged
    if metadata_seconds == 4:
        assert [kind for kind, _ in timeouts] == ['lookup', 'cancel']
        assert 0 < timeouts[0][1] <= 6 and 0 < timeouts[1][1] <= 4
        assert [call[0] for call in port.calls] == ['lookup', 'cancel']
        assert port.calls[0][1] == request
    else:
        assert timeouts == [] and port.calls == []
    assert completed.state == 'partial' and completed.cancel_requested
    assert completed.item_results[0].state == 'pending'
    assert completed.item_results[0].error_code == 'runtime_call_timeout'
    retained = read_attempt(*args, attempt.attempt_id)
    assert retained.cancel_requested and retained.dispatched
    assert retained.plan == attempt.plan and retained.budget == attempt.budget
    assert retained.deadline_at == attempt.deadline_at
    assert all(p.read_bytes() == data for p, data in immutable.items())
