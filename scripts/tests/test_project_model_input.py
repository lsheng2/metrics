import json

import pytest

from scripts.validation.project_model_fixture import extract_task_input


@pytest.mark.parametrize('task_input', (
    {'binding': {'stable_id': '101'}, 'target_capture_id': 'capture-1'},
    {'draft': {'draft_id': 'draft-1'}, 'targets': [{'target_id': 'note-1'}]},
))
def test_model_fixture_reads_task_envelope_not_prompt_schema_or_context(task_input):
    schema = {'type': 'object', 'properties': {
        'binding': {'type': 'object'}, 'draft': {'type': 'object'},
    }}
    request = {'messages': [
        {'role': 'system', 'content': 'Return this output schema:\n' + json.dumps(schema)},
        {'role': 'user', 'content': json.dumps({
            'context': {'binding': {'stable_id': 'not-the-task'}},
            'history': [], 'input': task_input,
        })},
    ]}
    assert extract_task_input(request) == task_input


@pytest.mark.parametrize('messages', (
    [{'role': 'system', 'content': '{"binding":{"stable_id":"101"}}'}],
    [{'role': 'user', 'content': '{"context":{"binding":{"stable_id":"101"}}}'}],
    [{'role': 'user', 'content': '{"input":"not-an-object"}'}],
))
def test_model_fixture_rejects_missing_task_envelope_instead_of_searching_instructions(messages):
    with pytest.raises(ValueError, match='No task input JSON'):
        extract_task_input({'messages': messages})
