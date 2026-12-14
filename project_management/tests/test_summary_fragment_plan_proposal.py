"""Owner-selected FRAG-01/02 draft examples; freeze must precede implementation."""
from datetime import UTC, datetime
import hashlib
import json
from pathlib import Path
import uuid

import pytest

from project_management.app.domain.capture_values import canonical_bytes
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.task_runs import TaskPrincipal


PARENT = '00000000-0000-4000-8000-000000000010'
DEADLINE = datetime(2027, 1, 1, tzinfo=UTC)
PRINCIPAL = TaskPrincipal(subject='synthetic-owner', runtime_subject='synthetic-owner',
                          display_name='Synthetic owner', anonymous=False)


def logical_input(body):
    facts = {'summary': 'Synthetic validation item', 'status': 'Open'}
    comment = {'id': '201', 'body': body}
    return canonical_bytes({
        'recipe': 'summary_fragments_v1',
        'binding': {
            'project_id': '00000000-0000-4000-8000-000000000001',
            'stage_id': '00000000-0000-4000-8000-000000000002',
            'provider': 'jira', 'site': 'https://tracker.example.test',
            'stable_id': '991', 'rule_hash': 'a' * 64, 'principal_id': 'source-owner',
        },
        'target_capture_id': '00000000-0000-4000-8000-000000000003',
        'baseline': {'summary_id': None, 'accepted_revision': 0, 'capture_id': None, 'text': None},
        'required_parts': ['facts', 'comments', 'history'],
        'coverage': {'facts': 'complete', 'comments': 'complete', 'history': 'complete'},
        'delta': {'from_capture_id': None, 'to_capture_id': '00000000-0000-4000-8000-000000000003',
                  'added_ids': ['201'], 'updated_ids': [], 'deleted_ids': []},
        'evidence': [
            {'ref_id': 'fields', 'kind': 'field', 'source_id': 'fields', 'json_pointer': '/fields',
             'value': facts, 'source_hash': hashlib.sha256(canonical_bytes(facts)).hexdigest(),
             'capture_id': '00000000-0000-4000-8000-000000000003'},
            {'ref_id': 'comment:201', 'kind': 'comment', 'source_id': '201',
             'json_pointer': '/comments/201', 'value': comment,
             'source_hash': hashlib.sha256(canonical_bytes(comment)).hexdigest(),
             'capture_id': '00000000-0000-4000-8000-000000000003'},
        ],
        'supplemental': [],
    }).decode('utf-8')


def logical_records(raw):
    """Independent framing oracle: JSON pointers address full canonical values."""
    result = {}
    for key, value in sorted(json.loads(raw).items()):
        pointer = '/' + key.replace('~', '~0').replace('/', '~1')
        if key in {'evidence', 'supplemental'}:
            for index, row in enumerate(value):
                result[f'{pointer}/{index}'] = canonical_bytes(row)
        else:
            result[pointer] = canonical_bytes(value)
    return result


def prepare_plan(raw, *, parent_key=PARENT):
    # Imports remain inside execution while the approved interface is not implemented.
    from project_management.app.api.ai_profiles import load_fragment_recipe
    from project_management.app.domain.summary_fragment_plan import build_fragment_plan

    return build_fragment_plan(raw, recipe=load_fragment_recipe(), parent_key=parent_key,
                               principal=PRINCIPAL, deadline_at=DEADLINE)


@pytest.mark.xfail(reason='W5.FRAG-01: approved lossless planner not implemented')
def test_unicode_single_record_reconstructs_exactly_with_bounded_task_payloads():
    from project_management.app.domain.summary_fragment_plan import restore_fragment_input

    original_body = 'BEGIN原文_' + '界🙂' * 14000 + '_END'
    original = logical_input(original_body)
    assert len(original.encode('utf-8')) > 65536
    plan = prepare_plan(original)

    assert 2 <= len(plan.fragments) <= 16
    assert plan.logical_input_sha256 == hashlib.sha256(original.encode('utf-8')).hexdigest()
    assert restore_fragment_input(plan.canonical_json) == original
    restored = json.loads(restore_fragment_input(plan.canonical_json))
    assert restored['evidence'][1]['value']['body'] == original_body
    assert [row['ref_id'] for row in restored['evidence']] == ['fields', 'comment:201']
    keys = [fragment.client_run_key for fragment in plan.fragments]
    assert len(keys) == len(set(keys)) and plan.merge_key not in keys
    assert json.loads(plan.canonical_json)['array_lengths'] == {'evidence': 2, 'supplemental': 0}
    records = logical_records(original)
    delivered = {pointer: bytearray() for pointer in records}
    record_order = []
    for fragment in plan.fragments:
        payload = fragment.input_json.encode('utf-8')
        assert len(payload) <= 65536
        assert hashlib.sha256(payload).hexdigest() == fragment.input_sha256
        value = json.loads(payload)
        assert 1 <= len(value['records']) <= 64
        assert value['plan_digest'] == plan.plan_digest
        for piece in value['records']:
            pointer = piece['record_id']
            assert pointer in records and piece['json_pointer'] == pointer
            expected = records[pointer]
            assert piece['total_bytes'] == len(expected)
            assert piece['record_sha256'] == hashlib.sha256(expected).hexdigest()
            assert piece['start_byte'] == len(delivered[pointer])
            assert piece['end_byte'] > piece['start_byte']
            assert piece['end_byte'] <= len(expected)
            actual = piece['text'].encode('utf-8')
            assert actual == expected[piece['start_byte']:piece['end_byte']]
            assert piece['end_byte'] - piece['start_byte'] == len(actual)
            assert hashlib.sha256(actual).hexdigest() == piece['piece_sha256']
            delivered[pointer].extend(actual)
            if not record_order or pointer != record_order[-1]:
                record_order.append(pointer)
    assert record_order == list(records), 'Canonical source order cannot be dropped or revisited.'
    assert {pointer: bytes(raw) for pointer, raw in delivered.items()} == records


@pytest.mark.xfail(reason='W5.FRAG-02: approved plan identity and budget guards not implemented')
def test_plan_identity_reopens_without_budget_expansion_and_refuses_unrepresentable_input():
    from project_management.app.domain.summary_fragment_plan import read_fragment_plan

    original = logical_input('x' * 70000)
    first = prepare_plan(original)
    repeated = prepare_plan(original)
    reopened = read_fragment_plan(first.canonical_json)
    assert first.canonical_json == repeated.canonical_json == reopened.canonical_json
    assert first.merge_key == reopened.merge_key
    assert first.deadline_at == reopened.deadline_at == DEADLINE
    assert [part.client_run_key for part in first.fragments] == [part.client_run_key for part in reopened.fragments]
    changed = prepare_plan(logical_input('y' * 70000))
    assert first.plan_digest != changed.plan_digest
    other_parent = prepare_plan(original, parent_key='00000000-0000-4000-8000-000000000011')
    assert set(part.client_run_key for part in first.fragments).isdisjoint(
        part.client_run_key for part in other_parent.fragments)
    assert first.merge_key != other_parent.merge_key
    for body in ('x' * 1048576, '\\' * 520000):
        # The latter fits the raw ceiling but its escaped task envelopes need >16 fragments.
        if body.startswith('\\'):
            assert len(logical_input(body).encode('utf-8')) < 1048576
        with pytest.raises(AnalysisError) as caught:
            prepare_plan(logical_input(body))
        assert caught.value.code == 'ANALYSIS_INPUT_LIMIT'
    forged = json.loads(first.canonical_json)
    forged['merge_key'] = str(uuid.UUID(int=4))
    with pytest.raises(AnalysisError):
        read_fragment_plan(canonical_bytes(forged).decode('utf-8'))


@pytest.mark.xfail(reason='W5.FRAG-02: exact fragment and merge contracts are not registered')
def test_explicit_recipe_profiles_match_frozen_contract_assets():
    from project_management.app.api.ai_profiles import load_task_profile

    fixtures = Path(__file__).with_name('fixtures') / 'summary_fragments'
    for name, expected_hash in (
        ('project_summary_fragment', 'b9f54e7c1212473159b9f9d8e70da474ad6a339e1f95338d4770bba44feb0c7e'),
        ('project_summary_merge', '2777544431deb485e72fd795f2d07b1b1b3b7f9af7ef358d8d811cb1edb659d2'),
    ):
        expected = json.loads((fixtures / f'{name}.json').read_bytes())
        assert hashlib.sha256(canonical_bytes(expected)).hexdigest() == expected_hash
        actual = load_task_profile(expected['id'], version='1', definition_sha256=expected_hash)
        assert actual.definition_sha256 == expected_hash
        assert actual.input_schema == expected['input_schema']
        assert actual.output_schema == expected['output_schema']
        assert dict(actual.limits) == {'max_input_bytes': 65536, 'max_output_bytes': 65536}
