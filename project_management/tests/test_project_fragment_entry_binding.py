"""Project admission must not turn an explicit recipe into a single-profile run."""
from copy import deepcopy
import uuid

import pytest

from project_management.app.domain.run_admission_values import (
    admission_hash, stored_request_payload, validate_stored_request,
)
from project_management.app.domain.run_contracts import RunError
from project_management.app.domain.run_request_values import request_from_mapping, request_payload
from project_management.app.domain.run_values import request_hash
from project_management.app.domain.task_runs import TaskRunBinding
from project_management.tests.project_run_fixtures import ManualRunEnvironment


def selected_request(environment, command_id=None, *, max_starts=17):
    return request_from_mapping({
        **request_payload(environment.request(command_id or str(uuid.uuid4()))),
        'schema_version': 3,
        'recipe': 'summary_fragments_v1',
        'budget': {'max_starts': max_starts, 'max_total_tokens': None},
    })


def submit_and_record(environment, request):
    args = environment.actor, environment.project.id, environment.stage.id
    operation = environment.run_service.submit(*args, request)
    stored, policy, binding, digest, limits = environment.run_service.operation_request(
        *args, operation.operation_id,
    )
    payload = stored_request_payload(operation, stored, policy, binding, digest, limits)
    return operation, binding, payload


def test_fragment_admission_pins_two_real_profiles_in_a_distinct_record(tmp_path):
    # A single summary@4 binding cannot authorize the two selected child profiles.
    environment = ManualRunEnvironment(tmp_path / 'archive')
    request = selected_request(environment)
    operation, binding, record = submit_and_record(environment, request)
    assert record['schema_version'] == 4
    assert 'task_binding' not in record
    assert not isinstance(binding, TaskRunBinding)
    assert binding.recipe == 'summary_fragments_v1'
    assert binding.fragment.profile_id == 'metrics.project_summary_fragment'
    assert binding.merge.profile_id == 'metrics.project_summary_merge'
    assert binding.fragment.principal == binding.merge.principal == binding.principal
    assert binding.fragment.model_identity == binding.merge.model_identity
    assert binding.fragment.runtime_version == binding.merge.runtime_version
    decoded = validate_stored_request(record)
    assert decoded[2] == binding
    assert request_payload(decoded[0]) == {
        'schema_version': 3,
        'command_id': request.command_id,
        'expected_stage_hash': environment.stage.definition_hash,
        'timezone': 'Asia/Shanghai',
        'recipe': 'summary_fragments_v1',
        'budget': {'max_starts': 17, 'max_total_tokens': None},
        'template': {
            'template_id': 'daily-standup', 'version': '1',
            'options': {
                'group_by': 'none', 'optional_columns': ['summary_time'],
                'section_order': ['key_messages', 'changes', 'register', 'coverage'],
                'sort_by': 'key',
            },
        },
    }
    assert operation.state == 'queued'
    assert environment.provider.open_count == 0
    assert environment.http.calls == []


def test_schema3_cannot_authorize_fragment_selection_even_after_rehash(tmp_path):
    # Rehashing a valid old single-profile record must not upgrade its authority.
    environment = ManualRunEnvironment(tmp_path / 'archive')
    ordinary = environment.request(str(uuid.uuid4()))
    _, _, record = submit_and_record(environment, ordinary)
    selected = selected_request(environment, ordinary.command_id)
    record['request'] = request_payload(selected)
    record['request_hash'] = request_hash(selected)
    record['admission_hash'] = admission_hash(record)
    with pytest.raises(RunError) as refused:
        validate_stored_request(record)
    assert refused.value.code == 'RUN_STORAGE_INVALID'


def test_recipe_budget_conflict_does_not_resolve_another_principal(tmp_path):
    environment = ManualRunEnvironment(tmp_path / 'archive')
    request = selected_request(environment)
    operation, _, record = submit_and_record(environment, request)
    before = deepcopy(record)
    conflict = selected_request(environment, request.command_id, max_starts=3)
    args = environment.actor, environment.project.id, environment.stage.id
    with pytest.raises(RunError) as refused:
        environment.run_service.submit(*args, conflict)
    assert refused.value.code == 'RUN_COMMAND_CONFLICT'
    assert environment.principal_calls == 1
    assert environment.provider.open_count == 0
    assert environment.http.calls == []
    replay = environment.run_service.submit(*args, request)
    assert replay == operation
    assert submit_and_record(environment, request)[2] == before


@pytest.mark.parametrize('case', [
    'fragment-role', 'fragment-definition', 'merge-schema', 'projection', 'swapped-roles',
    'reused-profile', 'principal-mismatch', 'model-mismatch', 'runtime-mismatch',
    'actor-mismatch', 'unknown-recipe', 'extra-binding-key',
])
def test_rehashed_fragment_binding_cannot_change_its_pinned_execution_contract(tmp_path, case):
    environment = ManualRunEnvironment(tmp_path / 'archive')
    _, _, record = submit_and_record(environment, selected_request(environment))
    binding = record['analysis_binding']
    if case == 'fragment-role':
        binding['fragment']['profile_id'] = 'metrics.project_summary'
    elif case == 'fragment-definition':
        binding['fragment']['profile_definition_sha256'] = 'b' * 64
    elif case == 'merge-schema':
        binding['merge']['output_schema_sha256'] = 'c' * 64
    elif case == 'projection':
        binding['projection_schema_sha256'] = 'd' * 64
    elif case == 'swapped-roles':
        binding['fragment'], binding['merge'] = binding['merge'], binding['fragment']
    elif case == 'reused-profile':
        binding['merge'] = deepcopy(binding['fragment'])
    elif case == 'principal-mismatch':
        binding['merge']['principal']['subject'] = 'another-owner'
    elif case == 'model-mismatch':
        binding['merge']['model_identity']['model'] = 'another-model'
    elif case == 'runtime-mismatch':
        binding['merge']['runtime_version'] = 'unselected-runtime'
    elif case == 'actor-mismatch':
        record['actor_subject'] = 'another-owner'
    elif case == 'unknown-recipe':
        binding['recipe'] = 'unselected-recipe'
    elif case == 'extra-binding-key':
        binding['extra'] = 'not-part-of-the-contract'
    record['admission_hash'] = admission_hash(record)
    with pytest.raises(RunError) as refused:
        validate_stored_request(record)
    assert refused.value.code == 'RUN_STORAGE_INVALID'
    assert environment.provider.open_count == 0
    assert environment.http.calls == []


def test_schema4_refuses_a_single_profile_binding(tmp_path):
    environment = ManualRunEnvironment(tmp_path / 'archive')
    _, _, record = submit_and_record(environment, environment.request(str(uuid.uuid4())))
    record['schema_version'] = 4
    record['analysis_binding'] = record.pop('task_binding')
    record['admission_hash'] = admission_hash(record)
    with pytest.raises(RunError) as refused:
        validate_stored_request(record)
    assert refused.value.code == 'RUN_STORAGE_INVALID'
