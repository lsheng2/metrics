"""Real old/new profile timelines without rewriting stored request bytes."""
import pytest

from project_management.app.api.ai_profiles import load_task_contract
from project_management.app.domain.run_contracts import RunError
from project_management.app.domain.capture_values import content_hash
from project_management.app.domain.run_contracts import ItemRunResult
from project_management.app.domain import ai_profiles
from project_management.tests.test_project_fragment_entry_cancellation import (
    args_for, assert_journal_unchanged, journal_bytes, transition,
)
from project_management.tests.test_project_fragment_entry_worker import environment_for


@pytest.mark.parametrize('different_profile', [False, True])
def test_single_operation_uses_its_admitted_historical_profile_not_todays(tmp_path, monkeypatch, different_profile):
    env, port = environment_for(tmp_path / 'archive', large=False)
    args = args_for(env)
    current = env.contract
    versions = ai_profiles.CURRENT_PROFILE_VERSIONS
    monkeypatch.setattr(ai_profiles, 'CURRENT_PROFILE_VERSIONS', {**versions, current.profile.id: '3'})
    legacy = load_task_contract(current.profile.id)
    env.contract = legacy
    env.run_service.task_profile = legacy.profile
    env.install_summary_service(port)
    operation = env.run_service.submit(*args, env.request())
    port.operation_id = operation.operation_id
    env.capture_service.capture(env.run_service.capture_context(operation))
    manifest = env.archive.read_capture(*args, operation.capture_id)
    source = env.archive._source_key(manifest.intent, manifest.membership.items[0])
    binding = env.run_service.operation_request(*args, operation.operation_id)[2]
    assert binding.profile_version == '3'

    def prepare():
        result = env.analysis_service.prepare(*args, source, principal=binding.principal,
                                               deadline_at=env.run_service.operation_deadline(operation))
        assert result.kind == 'ready'
        env.archive.claim_analysis_dispatch(*args, result.attempt.attempt_id)
        return result.attempt

    if not different_profile:
        attempt = prepare()
    monkeypatch.setattr(ai_profiles, 'CURRENT_PROFILE_VERSIONS', versions)
    env.contract = current
    env.run_service.task_profile = current.profile
    env.install_summary_service(port)
    if different_profile:
        attempt = prepare()
        assert attempt.request.profile_version == '4'
    else:
        assert attempt.request.profile_version == '3'
    assert env.archive.read_analysis_attempt(*args, attempt.attempt_id).request == attempt.request
    operation = transition(env, operation, 'capturing')
    operation = transition(env, operation, 'analyzing', item_results=(
        ItemRunResult(content_hash(source), 'running', attempt.attempt_id),
    ))
    immutable = {p: p.read_bytes() for p in env.archive.config.root.rglob('*.json')
                 if p.name in {'request.json', 'intent.json'}}
    if different_profile:
        before = journal_bytes(env.archive.config.root, attempt.attempt_id)
        rejected = None
        try:
            env.run_service.cancel(*args, operation.operation_id, expected_revision=operation.revision)
        except RunError as error:
            rejected = error.code
        assert_journal_unchanged(env.archive.config.root, attempt.attempt_id, before)
        assert rejected == 'RUN_STORAGE_INVALID' and port.calls == []
    else:
        terminal = transition(env, operation, 'partial')
        result = env.run_service.recover_attempt(*args, operation.operation_id, attempt.attempt_id,
                                                expected_revision=terminal.revision)
        assert result.state == 'unknown' and result.accepted is None
        assert [call[0] for call in port.calls] == ['lookup']
        assert port.calls[0][1] == attempt.request
        assert env.run_service.get(*args, operation.operation_id) == terminal
    assert all(p.read_bytes() == data for p, data in immutable.items())
