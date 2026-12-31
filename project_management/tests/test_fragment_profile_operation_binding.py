"""Stored ordinary-operation bindings keep their admitted immutable profile pair."""
from copy import deepcopy

import pytest

from project_management.app.domain.ai_profiles import CURRENT_PROFILE_VERSIONS
from project_management.app.domain.capture_values import canonical_bytes
from project_management.app.domain.run_admission_values import validate_stored_request
from project_management.app.domain.run_fragment_values import create_fragment_binding, fragment_recipe_for_binding
from project_management.tests.project_run_fixtures import ManualRunEnvironment
from project_management.tests.summary_fragment_support import FRAGMENT_PROFILE
from project_management.tests.test_project_fragment_entry_binding import selected_request, submit_and_record


@pytest.mark.parametrize('retained_version', ['1', '2'])
def test_retained_operation_binding_decodes_its_exact_pair_after_current_selection_changes(
        tmp_path, monkeypatch, retained_version):
    monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, FRAGMENT_PROFILE, retained_version)
    environment = ManualRunEnvironment(tmp_path / 'archive')
    operation, binding, record = submit_and_record(environment, selected_request(environment))
    before, raw = deepcopy(record), canonical_bytes(record)
    monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, FRAGMENT_PROFILE, '2')
    decoded = validate_stored_request(record)
    assert decoded[2] == binding
    restored = environment.run_service.operation_request(
        environment.actor, environment.project.id, environment.stage.id, operation.operation_id,
    )
    assert restored[2] == binding
    assert record == before and canonical_bytes(record) == raw
    recipe = fragment_recipe_for_binding(binding)
    assert recipe.fragment.version == retained_version
    assert recipe.fragment.definition_sha256 == binding.fragment.profile_definition_sha256
    current = create_fragment_binding(
        binding.principal, model_identity=binding.fragment.model_identity,
        runtime_version=binding.fragment.runtime_version,
    )
    assert current.fragment.profile_version == '2'
    assert environment.provider.open_count == 0 and environment.http.calls == []


@pytest.mark.parametrize(('binding_version', 'attempt_version'), [('2', '1'), ('1', '2'), ('1', '1'), ('2', '2')])
def test_operation_attempt_association_requires_the_same_exact_profile_pair(
        tmp_path, monkeypatch, binding_version, attempt_version):
    import json
    from uuid import uuid4

    from project_management.app.domain.ai_profiles import load_fragment_recipe
    from project_management.app.domain.capture_values import content_hash, sha256_bytes
    from project_management.app.domain.captures import SourceChainKey
    from project_management.app.domain.run_values import parse_instant
    from project_management.app.domain.summary_contracts import AnalysisError, PreparedAnalysis
    from project_management.app.domain.summary_fragment_contracts import FragmentAnalysisAttempt
    from project_management.app.domain.summary_fragment_plan import build_fragment_plan
    from project_management.services.project_run_analysis_bindings import operation_attempt_deadline
    from project_management.tests.test_summary_fragment_plan_proposal import logical_input

    monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, FRAGMENT_PROFILE, binding_version)
    environment = ManualRunEnvironment(tmp_path / 'archive')
    request = selected_request(environment)
    operation, binding, _ = submit_and_record(environment, request)
    value = json.loads(logical_input('Synthetic operation evidence'))
    value['binding'].update(project_id=operation.project_id, stage_id=operation.stage_id)
    value['target_capture_id'] = value['delta']['to_capture_id'] = operation.capture_id
    for row in value['evidence']:
        row['capture_id'] = operation.capture_id
    raw = canonical_bytes(value).decode()
    source = value['binding']
    key = SourceChainKey(source['provider'], 'synthetic-endpoint', source['stable_id'],
                         source['principal_id'], source['rule_hash'])
    prepared = PreparedAnalysis(key, operation.capture_id, 'a' * 64, 0, None, raw, sha256_bytes(raw.encode()))
    deadline = parse_instant(operation.deadline_at)
    attempt_id = str(uuid4())
    monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, FRAGMENT_PROFILE, attempt_version)
    plan = build_fragment_plan(raw, recipe=load_fragment_recipe(), parent_key=attempt_id,
                               principal=binding.principal, deadline_at=deadline)
    attempt = FragmentAnalysisAttempt(attempt_id, operation.project_id, operation.stage_id, key,
                                      binding.principal, prepared, plan, deadline, request.budget)
    monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, FRAGMENT_PROFILE, '2')
    if binding_version == attempt_version:
        assert operation_attempt_deadline(operation, request, binding, attempt, content_hash(key)) == deadline
    else:
        with pytest.raises(AnalysisError) as refused:
            operation_attempt_deadline(operation, request, binding, attempt, content_hash(key))
        assert refused.value.code == 'ANALYSIS_CONTRACT_INVALID'
    assert environment.provider.open_count == 0 and environment.http.calls == []
