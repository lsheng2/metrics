"""INPUT-G-3: pure business membership, not permission inferred from schema/hash."""

from copy import deepcopy
import json

import pytest

from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_validation import validate_candidate
from project_management.tests.supplemental_ai_schema_support import (
    altered, projected_example, proposal_contract,
)


@pytest.mark.xfail(reason='INPUT-G-3 supplemental namespace is not implemented', strict=False)
def test_supplemental_identity_and_all_citation_consumers_are_closed():
    prepared, output = projected_example()
    contract = proposal_contract()
    contract.validate_input(json.loads(prepared.input_content))
    assert validate_candidate(prepared, output)['input_hash'] == prepared.input_hash
    for fault in ('no-binding', 'wrong-parent', 'wrong-capture', 'wrong-target', 'duplicate', 'bad-hash'):
        def mutate(value):
            supplemental = value['supplemental'][0]
            if fault == 'no-binding':
                value['supplemental'] = []
            elif fault == 'wrong-parent':
                supplemental['parent_stable_id'] = '999'
            elif fault == 'wrong-capture':
                supplemental['capture_id'] = '22222222-2222-4222-8222-222222222222'
            elif fault == 'wrong-target':
                supplemental['source_key']['stable_id'] = '101'
            elif fault == 'duplicate':
                value['evidence'].append(deepcopy(value['evidence'][-1]))
            else:
                value['evidence'][-1]['source_hash'] = 'a' * 64
        bad = altered(prepared, mutate)
        contract.validate_input(json.loads(bad.input_content))
        with pytest.raises(AnalysisError) as denied:
            validate_candidate(bad, output)
        assert denied.value.code == 'ANALYSIS_EVIDENCE_INVALID'
    for field in ('evidence', 'blockers', 'limitations', 'action'):
        bad = deepcopy(output)
        unresolved = output['evidence'][-1].removesuffix('fields') + 'comment:absent'
        if field == 'action':
            bad['next_actions'] = [{
                'action': 'Investigate.', 'owner_id': None, 'owner_basis': 'unknown',
                'owner_quote': None, 'owner_confirmed': False, 'state': 'open', 'evidence': [unresolved],
            }]
        else:
            bad[field] = [unresolved]
        contract._validate(contract._output, bad)
        with pytest.raises(AnalysisError) as denied:
            validate_candidate(prepared, bad)
        assert denied.value.code == 'ANALYSIS_EVIDENCE_INVALID'
