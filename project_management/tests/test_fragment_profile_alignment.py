"""Versioned citable-evidence profile contract; frozen proposal tests stay untouched."""
from copy import deepcopy
from datetime import datetime
import json
from pathlib import Path

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError
import pytest

from project_management.app.domain.ai_profiles import load_fragment_recipe, load_task_profile
from project_management.app.domain.capture_values import canonical_bytes, sha256_bytes
from project_management.app.domain.captures import SourceChainKey
from project_management.app.domain.summary_contracts import AnalysisError, PreparedAnalysis
from project_management.app.domain.summary_fragment_contracts import FragmentAnalysisAttempt, FragmentBudget
from project_management.app.domain.summary_fragment_plan import read_fragment_plan, restore_fragment_input
from project_management.app.domain.task_run_codec import principal_from_record, request_from_record
from project_management.services.summary_fragment_records import child_request
from project_management.tests.test_fragment_native_budget_history import retained, rehash_declared_mirrors
from project_management.tests.test_summary_fragment_plan_proposal import logical_input, prepare_plan


V1_HASH = 'b9f54e7c1212473159b9f9d8e70da474ad6a339e1f95338d4770bba44feb0c7e'


def output_for(kind, pointer):
    values = {
        'what': 'Synthetic work',
        'next_action': {'action': 'Check synthetic evidence', 'owner_id': None,
                        'owner_basis': 'unknown', 'owner_quote': None,
                        'owner_confirmed': False, 'state': 'open'},
        'blocker': None,
    }
    return {'plan_digest': 'a' * 64, 'fragment_key': 'synthetic-fragment', 'claims': [
        {'kind': kind, 'value': values[kind], 'citations': [
            {'record_id': pointer, 'start_byte': 0, 'end_byte': 1, 'quote': 'A'},
        ]},
    ]}


@pytest.mark.parametrize('kind', ['what', 'next_action', 'blocker'])
@pytest.mark.parametrize('pointer', ['/binding', '/baseline', '/supplemental/0',
                                     '/evidence/00', '/evidence/0/value', '/evidence/0\n'])
def test_current_profile_refuses_context_and_noncanonical_citation_pointers(kind, pointer):
    # A missing constraint in any of the three independent claim-schema branches fails.
    profile = load_fragment_recipe().fragment
    with pytest.raises(ValidationError):
        Draft202012Validator(profile.output_schema).validate(output_for(kind, pointer))


@pytest.mark.parametrize('kind', ['what', 'next_action', 'blocker'])
@pytest.mark.parametrize('pointer', ['/evidence/0', '/evidence/12'])
def test_current_profile_accepts_canonical_evidence_pointer_shape(kind, pointer):
    Draft202012Validator(load_fragment_recipe().fragment.output_schema).validate(output_for(kind, pointer))


def test_current_profile_preserves_empty_claims_and_unmodified_limits_and_input():
    current = load_fragment_recipe().fragment
    original = load_task_profile('metrics.project_summary_fragment', version='1', definition_sha256=V1_HASH)
    Draft202012Validator(current.output_schema).validate(
        {'plan_digest': 'b' * 64, 'fragment_key': 'synthetic-fragment', 'claims': []})
    assert current.input_schema == original.input_schema
    assert current.limits == original.limits == {'max_input_bytes': 65536, 'max_output_bytes': 65536}


def test_new_plan_selects_new_profile_without_rewriting_v1():
    plan = prepare_plan(logical_input('Synthetic evidence'))
    core = json.loads(plan.canonical_json)['core']
    current = load_fragment_recipe().fragment
    assert core['fragment_profile']['version'] == current.version == '2'
    assert core['fragment_profile']['definition_sha256'] == current.definition_sha256 != V1_HASH
    assert core['fragment_profile']['output_schema_sha256'] == current.output_schema_sha256
    assert restore_fragment_input(plan.canonical_json) == core['logical_input']
    fixtures = Path(__file__).parent / 'fixtures/summary_fragments/project_summary_fragment.json'
    original = load_task_profile('metrics.project_summary_fragment', version='1', definition_sha256=V1_HASH)
    assert canonical_bytes(original.definition) == canonical_bytes(json.loads(fixtures.read_bytes()))


@pytest.mark.parametrize('name', ['legacy_ascii', 'legacy_unicode', 'legacy_native_expansion'])
def test_v1_plan_and_child_request_keep_exact_identity_after_default_selection_changes(name):
    assert load_fragment_recipe().fragment.version == '2'
    metadata, value = retained(name)
    raw = value['plan']
    plan = read_fragment_plan(raw)
    core = json.loads(raw)['core']
    assert core['fragment_profile']['version'] == '1'
    assert plan.canonical_json == raw and sha256_bytes(raw.encode()) == metadata['plan_sha256']
    assert restore_fragment_input(raw) == core['logical_input']
    logical = core['logical_input']
    source = json.loads(logical)
    binding = source['binding']
    key = SourceChainKey(**value['source_key'])
    prepared = PreparedAnalysis(key, source['target_capture_id'], value['source_hash'],
                                0, None, logical, sha256_bytes(logical.encode()))
    attempt = FragmentAnalysisAttempt(core['parent_key'], binding['project_id'], binding['stage_id'],
                                      key, principal_from_record(core['principal']), prepared,
                                      plan, plan.deadline_at, FragmentBudget())
    request = child_request(attempt, 0, ())
    assert request == request_from_record(json.loads(value['request']))
    assert canonical_bytes(request).decode() == value['request']
    assert request.deadline_at == datetime.fromisoformat(core['deadline_at'])
    assert request.profile_version == '1' and request.profile_definition_sha256 == V1_HASH


@pytest.mark.parametrize('version', ['old', 'new'])
@pytest.mark.parametrize('fault', ['unknown-version', 'foreign-profile', 'wrong-definition', 'wrong-schema'])
def test_rehashed_profile_identity_substitution_is_refused(version, fault):
    assert load_fragment_recipe().fragment.version == '2'
    raw = retained('legacy_unicode')[1]['plan'] if version == 'old' else prepare_plan(logical_input('Evidence')).canonical_json
    value = deepcopy(json.loads(raw))
    identity = value['core']['fragment_profile']
    if fault == 'unknown-version':
        identity['version'] = '999'
    elif fault == 'foreign-profile':
        identity['id'] = 'metrics.report_authoring'
    elif fault == 'wrong-definition':
        identity['definition_sha256'] = 'f' * 64
    else:
        identity['output_schema_sha256'] = 'f' * 64
    with pytest.raises(AnalysisError):
        read_fragment_plan(rehash_declared_mirrors(value))


@pytest.mark.parametrize('version', ['old', 'new'])
def test_rehashed_merge_and_projection_identity_substitutions_are_refused(version):
    raw = retained('legacy_unicode')[1]['plan'] if version == 'old' else prepare_plan(logical_input('Evidence')).canonical_json
    for field, replacement in (
        ('version', '2'), ('id', 'metrics.report_authoring'),
        ('definition_sha256', 'f' * 64), ('output_schema_sha256', 'f' * 64),
    ):
        value = deepcopy(json.loads(raw))
        value['core']['merge_profile'][field] = replacement
        with pytest.raises(AnalysisError):
            read_fragment_plan(rehash_declared_mirrors(value))
    value = deepcopy(json.loads(raw))
    value['core']['projection_schema_sha256'] = 'f' * 64
    with pytest.raises(AnalysisError):
        read_fragment_plan(rehash_declared_mirrors(value))
