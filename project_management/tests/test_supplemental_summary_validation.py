"""Pure v4 validation uses the frozen genuine E-produced specimen."""

import json

import pytest

from project_management.app.api.ai_profiles import load_task_profile
from project_management.app.domain.capture_values import content_hash
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_validation import validate_candidate
from project_management.tests.supplemental_ai_schema_support import altered, projected_example

DIGEST = '8e5c9ab8b85e0a6c1e68d1239e936befe66ebf3848cb8acabf2bdc83552563e4'


def test_explicit_v4_is_immutable_and_matches_selected_default():
    profile = load_task_profile('metrics.project_summary', version='4', definition_sha256=DIGEST)
    assert profile.output_schema_sha256 == 'df523f6cb02a2a5e96f810853097271a3435cc4a1cc6683ce2f74b425f0c0cf4'
    assert load_task_profile('metrics.project_summary').version == '4'
    prepared, output = projected_example()
    assert validate_candidate(prepared, output)['input_hash'] == prepared.input_hash


@pytest.mark.parametrize('field', ['endpoint_id', 'principal_id', 'rule_hash', 'provider_id'])
def test_full_supplemental_source_binding_is_not_just_a_ref_prefix(field):
    prepared, output = projected_example()
    bad = altered(prepared, lambda value: value['supplemental'][0]['source_key'].update({field: 'other'}))
    with pytest.raises(AnalysisError) as denied:
        validate_candidate(bad, output)
    assert denied.value.code == 'ANALYSIS_EVIDENCE_INVALID'


def test_pure_validator_preserves_shared_limits_without_truncation():
    prepared, output = projected_example()
    def oversized(value):
        row = value['evidence'][-1]
        row['value']['description'] = 'a' * 65536
        row['source_hash'] = content_hash(row['value'])

    bad = altered(prepared, oversized)
    with pytest.raises(AnalysisError) as denied:
        validate_candidate(bad, output)
    assert denied.value.code == 'ANALYSIS_EVIDENCE_INVALID'
    assert len(json.loads(prepared.input_content)['evidence']) < 64
