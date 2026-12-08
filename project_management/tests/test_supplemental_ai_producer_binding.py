"""One new producer witness, not an E/D/F acceptance rerun."""

import json

import pytest

from project_management.app.domain.capture_values import canonical_bytes
from project_management.app.domain.summary_validation import validate_candidate
from project_management.tests.supplemental_ai_proposal_support import (
    capture_example, current_response, example_document, source,  # noqa: F401
)
from project_management.tests.supplemental_ai_schema_support import baseline_contract


@pytest.mark.django_db(transaction=True)
def test_real_e_capture_binds_nonempty_current_input_and_response(source, tmp_path):
    example = capture_example(source)
    s = example.scenario
    contract = baseline_contract()
    value = json.loads(example.primary.input_content)
    contract.validate_input(value)
    output = current_response(example.primary)
    contract._validate(contract._output, output)
    assert validate_candidate(example.primary, output)['input_hash'] == example.primary.input_hash
    assert value['binding']['stable_id'] == '101' and value['evidence']
    assert example.dependency.snapshot.facts['description'] == 'EXACT DEPENDENCY BODY'
    assert 'EXACT DEPENDENCY BODY' not in example.primary.input_content
    assert [item.identity.stable_id for item in example.receipt.snapshots] == ['101']
    assert s.pipeline_value.archive.source_chain(
        s.actor, s.project.id, s.stage.id, s.key(s.stage, '201'),
    ).items == ()
    (tmp_path / 'upstream-produced-example.json').write_bytes(canonical_bytes(example_document(example)))
