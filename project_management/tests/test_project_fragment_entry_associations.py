"""Common operation association must protect both analysis attempt kinds."""
from dataclasses import replace
import uuid

import pytest

from project_management.app.domain.run_contracts import RunError
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.tests.test_project_fragment_entry_cancellation import (
    args_for, assert_journal_unchanged, journal_bytes, linked_attempt, transition,
)
from project_management.tests.test_project_fragment_entry_worker import environment_for


@pytest.mark.parametrize('consumer', ['service', 'worker', 'advance', 'recovery'])
@pytest.mark.parametrize('fault', ['source', 'capture', 'deadline'])
def test_single_association_is_required_before_any_operation_effect(tmp_path, consumer, fault):
    env, port = environment_for(tmp_path / 'archive', large=False)
    operation, attempt = linked_attempt(env, port, operation_kind='single', attempt_kind='single', fault=fault)
    args = args_for(env)
    if consumer != 'service':
        # An original-key claim is a real journal fact, not a fabricated runtime result.
        env.archive.claim_analysis_dispatch(*args, attempt.attempt_id)
    if consumer == 'recovery':
        operation = transition(env, operation, 'partial', cancel_requested=True)
    elif consumer == 'worker':
        operation = transition(env, operation, 'cancel_requested', cancel_requested=True)
    before = journal_bytes(env.archive.config.root, attempt.attempt_id)
    code = None
    try:
        if consumer == 'service':
            env.run_service.cancel(*args, operation.operation_id, expected_revision=operation.revision)
        elif consumer == 'recovery':
            env.run_service.recover_attempt(*args, operation.operation_id, attempt.attempt_id,
                                            expected_revision=operation.revision)
        else:
            if consumer == 'worker':
                result = env.worker.execute(*args, operation.operation_id)
            else:
                result = env.worker._advance_attempt(
                    *args, operation, operation.item_results[0], operation.item_results[0].source_key_hash,
                    env.worker._cancel_phase(start=False),
                )
            code = result.item_results[0].error_code
            assert result.item_results[0].state == 'pending'
    except (AnalysisError, RunError) as error:
        code = error.code
    assert_journal_unchanged(env.archive.config.root, attempt.attempt_id, before)
    assert port.calls == []
    expected = ('RUN_STORAGE_INVALID' if consumer == 'service' or (consumer == 'recovery' and fault == 'source')
                else 'ANALYSIS_CONTRACT_INVALID')
    assert code == expected
    retained = env.archive.read_analysis_attempt(*args, attempt.attempt_id)
    assert retained.request == attempt.request and retained.prepared == attempt.prepared
    assert not retained.cancel_requested


def test_single_prepare_fences_the_operation_capture_before_creating_an_attempt(tmp_path, monkeypatch):
    from project_management.app.domain.capture_values import content_hash
    from project_management.tests.project_run_fixtures import ManualRunEnvironment
    from project_management.tests.test_project_fragment_entry_worker import LocalArchiveRepositoryFactory

    env = ManualRunEnvironment(tmp_path / 'archive')
    env.archive.repository_factory = LocalArchiveRepositoryFactory()
    args = args_for(env)
    operation = env.run_service.submit(*args, env.request())
    context = env.run_service.capture_context(operation)
    env.capture_service.capture(context)
    manifest = env.archive.read_capture(*args, operation.capture_id)
    source = env.archive._source_key(manifest.intent, manifest.membership.items[0])
    env.capture_service.capture(replace(context, capture_id=str(uuid.uuid4())))
    operation = transition(env, operation, 'capturing')
    operation = transition(env, operation, 'analyzing')
    calls = []
    port = env.analysis_service.task_run_port
    start = port.start

    def observed_start(*arguments, **keywords):
        calls.append(arguments)
        return start(*arguments, **keywords)

    monkeypatch.setattr(port, 'start', observed_start)
    result = env.worker._prepare_and_advance(*args, operation, source, content_hash(source),
                                             env.worker._cancel_phase(start=False))
    assert result.item_results[0].error_code == 'ANALYSIS_SOURCE_CHANGED'
    assert result.item_results[0].attempt_id is None
    assert calls == []
    assert not [p for p in env.archive.config.root.rglob('*.json') if 'analysis_attempts' in p.parts]
