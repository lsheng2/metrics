"""Retained reconstruction uses genuine E captures, never accepted-record injection."""

from dataclasses import replace
import json

import pytest

from project_management.app.api import ProjectError
from project_management.app.api.supplemental_inputs import SummaryUseSelection
from project_management.app.domain.capture_values import canonical_bytes, content_hash
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.tests.supplemental_ai_proposal_support import (
    capture_example, consent, execution_contract, revoke_use, source,  # noqa: F401
)


pytestmark = pytest.mark.django_db(transaction=True)
MODEL = {'provider': 'typed-test-port', 'model': 'scripted'}


def test_retained_builder_resolves_current_capture_and_refuses_rehashed_owner_mismatches(source):
    from project_management.services.summary_supplemental import (
        build_retained_supplemental_input, verify_retained_supplemental_input,
    )

    example = capture_example(source)
    contract = execution_contract()
    use = consent(example, contract)
    s = example.scenario
    args = (s.pipeline_value.archive, example.authority, s.actor, s.project.id, s.stage.id)
    selected = (SummaryUseSelection(use.use_id, use.revision, example.receipt.capture_id),)
    inventory = s.inventory()
    provider_calls = tuple(s.transport.requests)
    prepared = build_retained_supplemental_input(
        *args, example.primary, selected, contract=contract, model_identity=MODEL,
    )
    value = json.loads(prepared.input_content)
    contract.validate_input(value)
    assert len(value['supplemental']) == 1
    row = value['supplemental'][0]
    assert row['parent_stable_id'] == '101'
    assert row['source_key']['stable_id'] == '201'
    assert row['snapshot_sha256'] == content_hash(example.dependency.snapshot)
    evidence = [item for item in value['evidence'] if item['ref_id'].startswith('supplemental:')]
    assert any('EXACT DEPENDENCY BODY' in canonical_bytes(item['value']).decode() for item in evidence)
    assert all(item['source_hash'] == content_hash(item['value']) for item in evidence)
    assert verify_retained_supplemental_input(*args, prepared, model_identity=MODEL) is None
    for field, replacement in (
        ('source_key', {**row['source_key'], 'stable_id': '999'}),
        ('snapshot_sha256', 'f' * 64),
        ('model_name', 'another-model'),
        ('grant_revision_hash', 'f' * 64),
        ('use_revision_hash', 'f' * 64),
    ):
        forged_value = json.loads(prepared.input_content)
        forged_value['supplemental'][0][field] = replacement
        forged = replace(prepared, input_content=canonical_bytes(forged_value).decode(),
                         input_hash=content_hash(forged_value))
        contract.validate_input(forged_value)
        with pytest.raises((ProjectError, AnalysisError)):
            verify_retained_supplemental_input(*args, forged, model_identity=MODEL)
    for mutation in ('value', 'ref'):
        forged_value = json.loads(prepared.input_content)
        item = next(item for item in forged_value['evidence'] if item['ref_id'].startswith('supplemental:'))
        if mutation == 'value':
            item['value']['description'] = 'Rehashed caller text is not retained evidence.'
            item['source_hash'] = content_hash(item['value'])
        else:
            item['ref_id'] = item['ref_id'].replace(example.grant.grant_id,
                                                  '11111111-1111-4111-8111-111111111111')
        forged = replace(prepared, input_content=canonical_bytes(forged_value).decode(),
                         input_hash=content_hash(forged_value))
        contract.validate_input(forged_value)
        with pytest.raises(AnalysisError) as denied:
            verify_retained_supplemental_input(*args, forged, model_identity=MODEL)
        assert denied.value.code == 'ANALYSIS_EVIDENCE_INVALID'
    with pytest.raises(ProjectError) as missing:
        build_retained_supplemental_input(
            *args, example.primary, selected, contract=contract, model_identity=None,
        )
    assert missing.value.code == 'INPUT_MODEL_USE_SCOPE_MISMATCH'
    assert s.inventory() == inventory
    assert tuple(s.transport.requests) == provider_calls
    revoke_use(example, use)
    with pytest.raises(ProjectError) as revoked:
        verify_retained_supplemental_input(*args, prepared, model_identity=MODEL)
    assert revoked.value.code == 'INPUT_MODEL_USE_REVOKED'
