"""L0 wire checks; schema conformance is intentionally not business acceptance."""

from copy import deepcopy
import json

import pytest
from jsonschema import Draft202012Validator

from project_management.app.domain.capture_values import canonical_bytes
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.tests.supplemental_ai_schema_support import (
    FIXTURES, baseline_contract, proposal_contract, proposal_profile, projected_example,
)


def test_upstream_sample_has_current_schema_and_v4_projection_has_one_supplement():
    original = json.loads((FIXTURES / 'upstream-produced-example.json').read_text())
    current = baseline_contract()
    current.validate_input(original['primary'])
    current._validate(current._output, original['response'])
    profile = proposal_profile()
    for schema in (profile.input_schema, profile.output_schema):
        Draft202012Validator.check_schema(schema)
    prepared, output = projected_example()
    contract = proposal_contract()
    value = json.loads(prepared.input_content)
    contract.validate_input(value)
    contract._validate(contract._output, output)
    assert len(value['supplemental']) == 1
    assert value['evidence'][-1]['value']['description'] == 'EXACT DEPENDENCY BODY'
    assert value['binding']['stable_id'] == '101'
    assert value['supplemental'][0]['source_key']['stable_id'] == '201'
    assert 'tickets' not in value
    with pytest.raises(AnalysisError):
        current.validate_input(value)


def test_dev12_generic_profile_delivery_needs_no_runtime_activation():
    from ai_base_runtime.apps import TaskProfile

    value = proposal_profile()
    delivered = TaskProfile(
        id=value.id, version=value.version, instructions=value.instructions,
        input_schema=value.input_schema, output_schema=value.output_schema,
        definition_digest=value.definition_sha256, limits=value.limits,
    )
    assert delivered.version == '4'
    assert delivered.definition_digest == value.definition_sha256
    assert canonical_bytes(delivered.input_schema) == canonical_bytes(value.input_schema)
    assert canonical_bytes(delivered.output_schema) == canonical_bytes(value.output_schema)


@pytest.mark.parametrize('fault', [
    'missing-use', 'missing-grant', 'boolean-revision', 'foreign-provider',
    'binary', 'second-target', 'old-profile', 'partial-primary',
])
def test_wire_schema_rejects_malformed_supplemental_authority(fault):
    prepared, _ = projected_example()
    value = json.loads(prepared.input_content)
    row = value['supplemental'][0]
    if fault == 'missing-use':
        row.pop('use_id')
    elif fault == 'missing-grant':
        row.pop('grant_id')
    elif fault == 'boolean-revision':
        row['grant_revision'] = True
    elif fault == 'foreign-provider':
        row['source_key']['provider_id'] = 'hsdes'
    elif fault == 'binary':
        row['attachment_bytes'] = 'AQID'
    elif fault == 'second-target':
        value['supplemental'].append(deepcopy(row))
    elif fault == 'old-profile':
        value['profile_revision'] = 'metrics.project_summary@3'
    else:
        value['coverage']['comments'] = 'partial'
    with pytest.raises(AnalysisError) as denied:
        proposal_contract().validate_input(value)
    assert denied.value.code == 'ANALYSIS_CONTRACT_INVALID'


@pytest.mark.parametrize('field', ['evidence', 'blockers', 'limitations', 'action'])
def test_output_reference_arrays_reject_prose(field):
    _, output = projected_example()
    if field == 'action':
        output['next_actions'] = [{
            'action': 'Investigate.', 'owner_id': None, 'owner_basis': 'unknown',
            'owner_quote': None, 'owner_confirmed': False, 'state': 'open',
            'evidence': ['See linked item'],
        }]
    else:
        output[field] = ['See linked item']
    contract = proposal_contract()
    with pytest.raises(AnalysisError):
        contract._validate(contract._output, output)
