import json
from types import SimpleNamespace

import pytest

from project_management.app.api.ai_profiles import load_task_contract
from scripts.validation.project_full_stack_fixture import build_vector
from scripts.validation.project_model_fixture import ValidationModel, extract_task_input
from scripts.validation.project_week_fixture import build_week_vector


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


@pytest.mark.parametrize('builder', (build_vector, build_week_vector))
def test_summary_vectors_serve_current_contract_and_reject_retired_profile(builder, tmp_path):
    stage = SimpleNamespace(
        id='stage-1', definition_hash='rule-1',
        descriptor=SimpleNamespace(endpoint='https://tracker.example.test/jira'),
    )
    vector = builder('project-1', stage)
    model = ValidationModel(vector, tmp_path / 'observations.jsonl', tmp_path / 'requests.jsonl')
    profile_ref = load_task_contract('metrics.project_summary').profile_ref
    for case in vector.get('cases', [vector]):
        value = json.loads(json.dumps(case['input_template']))
        value['profile_revision'] = profile_ref
        value['target_capture_id'] = 'capture-actual'
        value['delta']['to_capture_id'] = 'capture-actual'
        for row in value['evidence']:
            row['capture_id'] = 'capture-actual'
        request = {'messages': [{'role': 'user', 'content': json.dumps({
            'input': value, 'context': {}, 'history': [],
        })}]}
        result = model.respond(request)
        output = json.loads(result['choices'][0]['message']['content'])
        assert output['profile_revision'] == profile_ref
        assert output['target_capture_id'] == 'capture-actual'
        value['profile_revision'] = 'metrics.project_summary@1'
        request['messages'][0]['content'] = json.dumps({'input': value})
        with pytest.raises(ValueError, match='does not match the registered validation vector'):
            model.respond(request)
