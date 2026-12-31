"""Explicit fragment selection must survive the existing Run identity boundary."""
from copy import deepcopy
import hashlib

import pytest

from project_management.app.domain.capture_values import canonical_bytes
from project_management.app.domain.report_presentation import TemplateSelection
from project_management.app.domain.run_contracts import RunError
from project_management.app.domain.run_request_values import request_from_mapping, request_payload
from project_management.app.domain.run_values import normalized_request, request_hash, validate_request


COMMAND = '00000000-0000-4000-8000-000000000001'


def single_payload():
    return {
        'command_id': COMMAND,
        'expected_stage_hash': 'a' * 64,
        'template': {'template_id': 'daily-standup', 'version': '1', 'options': {}},
        'timezone': 'UTC',
    }


def fragment_payload():
    return {
        **single_payload(),
        'schema_version': 3,
        'recipe': 'summary_fragments_v1',
        'budget': {'max_starts': 17, 'max_total_tokens': None},
    }


def parse_selected(payload):
    try:
        return request_from_mapping(payload)
    except RunError as error:
        pytest.fail(f'Explicit fragment Run selection was refused: {error.code}')


def test_explicit_fragment_selection_survives_parse_validation_and_normalization():
    # Dropping recipe/budget while normalizing the template must not select the old mode.
    payload = fragment_payload()
    selected = parse_selected(payload)
    assert validate_request(selected) is selected
    assert request_payload(selected) == payload
    template = TemplateSelection('daily-standup', '1', {'show_notes': True})
    normalized = normalized_request(selected, template)
    expected = deepcopy(payload)
    expected['template']['options'] = {'show_notes': True}
    assert request_payload(normalized) == expected
    assert request_payload(selected) == payload


def test_fragment_recipe_and_effective_budget_participate_in_command_identity():
    # One command cannot silently replay single-task work or a different paid-start budget.
    ordinary = request_from_mapping(single_payload())
    selected = parse_selected(fragment_payload())
    lowered_payload = fragment_payload()
    lowered_payload['budget'] = {'max_starts': 3, 'max_total_tokens': 1000}
    lowered = parse_selected(lowered_payload)
    assert len({request_hash(ordinary), request_hash(selected), request_hash(lowered)}) == 3
    assert request_hash(parse_selected(fragment_payload())) == request_hash(selected)


def test_default_run_keeps_its_original_payload_bytes_and_hash():
    # Adding the new mode must not serialize null/default extension fields into old requests.
    expected = (
        b'{"command_id":"00000000-0000-4000-8000-000000000001",'
        b'"expected_stage_hash":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",'
        b'"template":{"options":{},"template_id":"daily-standup","version":"1"},"timezone":"UTC"}'
    )
    ordinary = request_from_mapping(single_payload())
    assert canonical_bytes(request_payload(ordinary)) == expected
    assert request_hash(ordinary) == hashlib.sha256(expected).hexdigest()
    assert canonical_bytes(request_payload(normalized_request(
        ordinary, TemplateSelection('daily-standup', '1', {}),
    ))) == expected


@pytest.mark.parametrize('case', [
    'unknown-recipe', 'missing-budget', 'unknown-budget-key', 'missing-budget-key',
    'starts-zero', 'starts-over-limit', 'starts-bool', 'tokens-zero', 'tokens-bool',
    'unknown-request-key', 'wrong-version', 'float-version', 'daily-cross-shape',
])
def test_invalid_fragment_request_never_downgrades_to_single_task(case):
    payload = fragment_payload()
    if case == 'unknown-recipe':
        payload['recipe'] = 'unsupported_recipe'
    elif case == 'missing-budget':
        del payload['budget']
    elif case == 'unknown-budget-key':
        payload['budget']['extra'] = 1
    elif case == 'missing-budget-key':
        del payload['budget']['max_total_tokens']
    elif case == 'starts-zero':
        payload['budget']['max_starts'] = 0
    elif case == 'starts-over-limit':
        payload['budget']['max_starts'] = 18
    elif case == 'starts-bool':
        payload['budget']['max_starts'] = True
    elif case == 'tokens-zero':
        payload['budget']['max_total_tokens'] = 0
    elif case == 'tokens-bool':
        payload['budget']['max_total_tokens'] = True
    elif case == 'unknown-request-key':
        payload['profile_id'] = 'metrics.project_summary'
    elif case == 'wrong-version':
        payload['schema_version'] = 4
    elif case == 'float-version':
        payload['schema_version'] = 3.0
    elif case == 'daily-cross-shape':
        payload['schema_version'] = 2
        payload['target'] = {'analysis_mode': 'manual_only'}
    with pytest.raises(RunError) as refused:
        request_from_mapping(payload)
    assert refused.value.code == 'RUN_STORAGE_INVALID'
