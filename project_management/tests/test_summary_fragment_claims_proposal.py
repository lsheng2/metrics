"""FRAG-04: a claim's evidence is limited to the fragment actually supplied."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from project_management.app.domain.capture_values import canonical_bytes
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.tests.test_summary_fragment_plan_proposal import logical_input, prepare_plan


@pytest.mark.xfail(reason='W5.FRAG-04: approved fragment claim authority not implemented')
def test_valid_inherited_claims_preserve_lineage_and_unseen_or_forged_claims_are_refused():
    from project_management.app.domain.summary_fragment_claims import (
        select_merge_claims, validate_fragment_claims,
    )

    plan = prepare_plan(logical_input('x' * 70000))
    quote = 'Synthetic validation item'
    available = []
    for fragment in plan.fragments:
        for piece in json.loads(fragment.input_json)['records']:
            offset = piece['text'].encode('utf-8').find(quote.encode('utf-8'))
            if offset >= 0:
                available.append((fragment, piece, offset))
    assert len(available) == 1
    fragment, piece, offset = available[0]
    claim = {
        'kind': 'what', 'value': 'Synthetic validation item.',
        'citations': [{
            'record_id': piece['record_id'], 'start_byte': piece['start_byte'] + offset,
            'end_byte': piece['start_byte'] + offset + len(quote.encode('utf-8')), 'quote': quote,
        }],
    }
    claims = [{**deepcopy(claim), 'kind': kind}
              for kind in ('what', 'current_position', 'verification')]
    output = {'plan_digest': plan.plan_digest, 'fragment_key': fragment.client_run_key,
              'claims': claims}
    accepted_claims = validate_fragment_claims(plan, fragment.client_run_key, output)
    expected_ids = ['claim:' + hashlib.sha256(canonical_bytes({
        'plan_digest': plan.plan_digest, 'fragment_key': fragment.client_run_key,
        'ordinal': ordinal, 'claim': item,
    })).hexdigest() for ordinal, item in enumerate(claims)]
    expected_id = expected_ids[0]
    assert [item.claim_id for item in accepted_claims] == expected_ids
    merge_output = {'plan_digest': plan.plan_digest, 'selected_claim_ids': expected_ids}
    selected = select_merge_claims(plan, accepted_claims, merge_output)
    assert [item.claim_id for item in selected] == expected_ids
    reordered = select_merge_claims(plan, accepted_claims,
                                   {**merge_output, 'selected_claim_ids': list(reversed(expected_ids))})
    assert [item.claim_id for item in reordered] == list(reversed(expected_ids))
    assert selected[0].fragment_key == fragment.client_run_key
    assert selected[0].value == 'Synthetic validation item.'
    assert selected[0].citations == accepted_claims[0].citations

    unseen_fragment = next(item for item in plan.fragments if item.client_run_key != fragment.client_run_key)
    with pytest.raises(AnalysisError):
        validate_fragment_claims(plan, unseen_fragment.client_run_key,
                                 {**output, 'fragment_key': unseen_fragment.client_run_key})
    for fault in ('foreign-plan', 'unknown-record', 'outside-range', 'quote-mismatch'):
        invalid = deepcopy(output)
        citation = invalid['claims'][0]['citations'][0]
        if fault == 'foreign-plan':
            invalid['plan_digest'] = 'f' * 64
        elif fault == 'unknown-record':
            citation['record_id'] = '/evidence/999999'
        elif fault == 'outside-range':
            citation['start_byte'] = piece['end_byte']
            citation['end_byte'] = piece['end_byte'] + len(quote.encode('utf-8'))
        else:
            citation['quote'] = 'A different statement'
        with pytest.raises(AnalysisError):
            validate_fragment_claims(plan, fragment.client_run_key, invalid)
    extra_output = {**output, 'claims': [*claims, deepcopy(claim)]}
    extra_claims = validate_fragment_claims(plan, fragment.client_run_key, extra_output)
    with pytest.raises(AnalysisError) as ambiguous:
        select_merge_claims(plan, extra_claims,
                            {**merge_output, 'selected_claim_ids': [item.claim_id for item in extra_claims]})
    assert ambiguous.value.code == 'ANALYSIS_RESULT_INVALID'
    context_fragment, context_piece = next(
        (part, row) for part in plan.fragments for row in json.loads(part.input_json)['records']
        if row['record_id'] == '/binding' and 'source-owner' in row['text']
    )
    context_start = context_piece['start_byte'] + context_piece['text'].encode().index(b'source-owner')
    invalid_context = {**output, 'fragment_key': context_fragment.client_run_key,
                       'claims': [{**claim, 'citations': [{
                           'record_id': '/binding', 'start_byte': context_start,
                           'end_byte': context_start + len(b'source-owner'), 'quote': 'source-owner',
                       }]}]}
    with pytest.raises(AnalysisError):
        validate_fragment_claims(plan, context_fragment.client_run_key, invalid_context)
    for invalid in (
        {**merge_output, 'selected_claim_ids': []},
        {**merge_output, 'selected_claim_ids': expected_ids[:2]},
        {**merge_output, 'selected_claim_ids': ['claim:' + '0' * 64]},
        {**merge_output, 'selected_claim_ids': [expected_id, expected_id]},
        {**merge_output, 'plan_digest': 'e' * 64},
        {**merge_output, 'new_text': 'The model invented an extra factual claim.'},
    ):
        with pytest.raises(AnalysisError):
            select_merge_claims(plan, accepted_claims, invalid)


PROJECTION_SCHEMA_SHA256 = '7c0f67d1d588c5f54fdae0bb3872de26dbb91c546efc807d6fed019eb1159757'
PROJECTION_BODY = 'Rerun validation. Inspect logs. No verification result. Blocked on logs.'


def projection_claims(plan, labelled_claims):
    """Script only wire claims; the real claim owner validates each actual fragment."""
    from project_management.app.domain.summary_fragment_claims import validate_fragment_claims

    assigned, validated = {}, []
    for part in plan.fragments:
        pieces = json.loads(part.input_json)['records']
        supplied = []
        for label, claim in labelled_claims:
            if not all(any(piece['record_id'] == citation['record_id']
                           and piece['start_byte'] <= citation['start_byte']
                           and citation['end_byte'] <= piece['end_byte']
                           for piece in pieces) for citation in claim['citations']):
                continue
            assert label not in assigned
            claim_id = 'claim:' + hashlib.sha256(canonical_bytes({
                'plan_digest': plan.plan_digest, 'fragment_key': part.client_run_key,
                'ordinal': len(supplied), 'claim': claim,
            })).hexdigest()
            assigned[label] = (claim_id, part.client_run_key)
            supplied.append(claim)
        validated.extend(validate_fragment_claims(plan, part.client_run_key, {
            'plan_digest': plan.plan_digest, 'fragment_key': part.client_run_key, 'claims': supplied,
        }))
    assert set(assigned) == {label for label, _ in labelled_claims}
    return tuple(validated), assigned


def unknown_action(text):
    return {'action': text, 'owner_id': None, 'owner_basis': 'unknown',
            'owner_quote': None, 'owner_confirmed': False, 'state': 'open'}


@pytest.mark.xfail(reason='W5.FRAG-06: exact app-owned projection and inherited lineage are not implemented')
def test_projection_matches_literal_golden_and_retains_every_selected_span_in_order():
    from jsonschema import Draft202012Validator
    from project_management.app.domain.summary_fragment_claims import assemble_summary_projection

    raw = logical_input(PROJECTION_BODY)
    assert hashlib.sha256(raw.encode()).hexdigest() == '9d72c60d2dec74080d9ea70b48bf5c76ab5cd4ad15cacef5f8bc15d4b0dc00b3'
    plan = prepare_plan(raw)
    # Literal original-record offsets, independently derived before any SUT call.
    citations = {
        'title': {'record_id': '/evidence/0', 'start_byte': 249, 'end_byte': 274,
                  'quote': 'Synthetic validation item'},
        'status': {'record_id': '/evidence/0', 'start_byte': 232, 'end_byte': 236, 'quote': 'Open'},
        'verification': {'record_id': '/evidence/1', 'start_byte': 272, 'end_byte': 295,
                         'quote': 'No verification result.'},
        'rerun': {'record_id': '/evidence/1', 'start_byte': 240, 'end_byte': 257, 'quote': 'Rerun validation.'},
        'inspect': {'record_id': '/evidence/1', 'start_byte': 258, 'end_byte': 271, 'quote': 'Inspect logs.'},
        'blocked': {'record_id': '/evidence/1', 'start_byte': 296, 'end_byte': 312, 'quote': 'Blocked on logs.'},
    }
    claims = [
        ('what', {'kind': 'what', 'value': 'Synthetic validation item.', 'citations': [citations['title']]}),
        ('position', {'kind': 'current_position', 'value': 'The captured status is Open.',
                      'citations': [citations['status']]}),
        ('verification', {'kind': 'verification', 'value': 'No verification result.',
                          'citations': [citations['verification']]}),
        ('rerun', {'kind': 'next_action', 'value': unknown_action('Rerun validation.'),
                   'citations': [citations['rerun']]}),
        ('inspect', {'kind': 'next_action', 'value': unknown_action('Inspect logs.'),
                     'citations': [citations['inspect'], citations['rerun']]}),
        ('blocked', {'kind': 'blocker', 'value': None, 'citations': [citations['blocked']]}),
        ('limited', {'kind': 'limitation', 'value': None, 'citations': [citations['title']]}),
    ]
    validated, identities = projection_claims(plan, claims)
    order = ['inspect', 'limited', 'verification', 'what', 'rerun', 'blocked', 'position']
    merge = {'plan_digest': plan.plan_digest, 'selected_claim_ids': [identities[key][0] for key in order]}
    result = assemble_summary_projection(plan, validated, merge)
    expected = {
        'kind': 'summary', 'recipe': 'summary_fragments_v1',
        'binding': {
            'project_id': '00000000-0000-4000-8000-000000000001',
            'stage_id': '00000000-0000-4000-8000-000000000002',
            'provider': 'jira', 'site': 'https://tracker.example.test', 'stable_id': '991',
            'rule_hash': 'a' * 64, 'principal_id': 'source-owner',
        },
        'target_capture_id': '00000000-0000-4000-8000-000000000003', 'base_summary_id': None,
        'input_hash': '9d72c60d2dec74080d9ea70b48bf5c76ab5cd4ad15cacef5f8bc15d4b0dc00b3',
        'output_language': 'en', 'what': 'Synthetic validation item.',
        'current_position': 'The captured status is Open.', 'verification': 'No verification result.',
        'next_actions': [
            {'action': 'Inspect logs.', 'owner_id': None, 'owner_basis': 'unknown', 'owner_quote': None,
             'owner_confirmed': False, 'state': 'open', 'evidence': ['comment:201']},
            {'action': 'Rerun validation.', 'owner_id': None, 'owner_basis': 'unknown', 'owner_quote': None,
             'owner_confirmed': False, 'state': 'open', 'evidence': ['comment:201']},
        ],
        'blockers': ['comment:201'], 'limitations': ['fields'], 'evidence': ['comment:201', 'fields'],
    }
    assert result.candidate == expected
    assert result.projection_sha256 == hashlib.sha256(canonical_bytes(expected)).hexdigest()
    assets = Path(__file__).with_name('fixtures') / 'summary_fragments'
    schema = json.loads((assets / 'summary_projection.schema.json').read_bytes())
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(expected)
    assert hashlib.sha256(canonical_bytes(schema)).hexdigest() == PROJECTION_SCHEMA_SHA256
    assert result.projection_schema_sha256 == PROJECTION_SCHEMA_SHA256
    for name in ('project_summary_fragment', 'project_summary_merge'):
        model_schema = json.loads((assets / f'{name}.json').read_bytes())['output_schema']
        assert result.projection_schema_sha256 != hashlib.sha256(canonical_bytes(model_schema)).hexdigest()
    source_rows = {
        '/evidence/0': ('fields', '/fields', '9ed53ed17699c7e3b020bd0010ce9ecb493120cad1a8571660ea218a4458a733'),
        '/evidence/1': ('comment:201', '/comments/201', '2c8af2d02fcd30fbbcb4c7a9ff497a74238a5789cae01f1c20dbfda8e528bd19'),
    }
    record_hashes = {
        '/evidence/0': '10add4aabc4ca5f63147dffbfcda4885ea8b473d8692bbcc34292f3f546c5665',
        '/evidence/1': '45d286b05abe67de7eba6991407fc8aeb877c8d953cc143af7a7cd3fa2b5abc5',
    }
    expected_lineage = []
    for label in order:
        claim = dict(claims)[label]
        spans = []
        for citation in claim['citations']:
            ref_id, pointer, source_hash = source_rows[citation['record_id']]
            spans.append({**citation, 'ref_id': ref_id, 'json_pointer': pointer, 'source_hash': source_hash,
                          'record_sha256': record_hashes[citation['record_id']],
                          'capture_id': '00000000-0000-4000-8000-000000000003'})
        expected_lineage.append({'claim_id': identities[label][0], 'fragment_key': identities[label][1],
                                 'kind': claim['kind'], 'citations': spans})
    assert canonical_bytes(result.inherited_lineage) == canonical_bytes(expected_lineage)
    assert sum(len(row['citations']) for row in expected_lineage) == 8
    assert len(result.candidate['evidence']) == 2
    assert not hasattr(result, 'run_result')


@pytest.mark.xfail(reason='W5.FRAG-06: canonical projection byte overflow must refuse without truncation')
def test_projection_byte_overflow_refuses_even_when_individual_claims_fit():
    from project_management.app.domain.summary_fragment_claims import assemble_summary_projection

    plan = prepare_plan(logical_input('Rerun validation. ' * 18000))
    available = []
    for part in plan.fragments:
        for piece in json.loads(part.input_json)['records']:
            for quote in ('Synthetic validation item', 'Open', 'Rerun validation.'):
                start = piece['text'].encode().find(quote.encode())
                if start >= 0:
                    available.append((part.client_run_key, quote, {
                        'record_id': piece['record_id'], 'start_byte': piece['start_byte'] + start,
                        'end_byte': piece['start_byte'] + start + len(quote.encode()), 'quote': quote,
                    }))
    title = next(cite for _, quote, cite in available if quote == 'Synthetic validation item')
    status = next(cite for _, quote, cite in available if quote == 'Open')
    actions = [(key, cite) for key, quote, cite in available if quote == 'Rerun validation.']
    assert len({key for key, _ in actions}) >= 5
    claims = [
        ('what', {'kind': 'what', 'value': 'Synthetic validation item.', 'citations': [title]}),
        ('position', {'kind': 'current_position', 'value': 'The captured status is Open.', 'citations': [status]}),
        ('verification', {'kind': 'verification', 'value': 'The supplied record requests validation.',
                          'citations': [actions[0][1]]}),
    ]
    long_action = 'Rerun validation. ' * 900
    assert len(long_action) <= 16000
    for index, (_, citation) in enumerate(actions[:5]):
        claims.append((f'action-{index}', {'kind': 'next_action', 'value': unknown_action(long_action),
                                          'citations': [citation]}))
    # Values alone exceed the candidate byte cap; no oversized individual claim is needed.
    assert len(canonical_bytes([claim['value'] for _, claim in claims])) > 65536
    validated, identities = projection_claims(plan, claims)
    merge = {'plan_digest': plan.plan_digest,
             'selected_claim_ids': [identities[label][0] for label, _ in claims]}
    with pytest.raises(AnalysisError) as denied:
        assemble_summary_projection(plan, validated, merge)
    assert denied.value.code == 'ANALYSIS_RESULT_INVALID'
