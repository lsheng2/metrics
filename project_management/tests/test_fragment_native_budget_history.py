"""Fixed pre-fix identities remain readable; strict rehash defenses remain effective."""
import base64
from datetime import datetime
import hashlib
import json
from pathlib import Path
import uuid
import zlib

import pytest

from project_management.app.domain.capture_values import canonical_bytes, content_hash, sha256_bytes
from project_management.app.domain.captures import SourceChainKey
from project_management.app.domain.summary_contracts import AnalysisError, PreparedAnalysis
from project_management.app.domain.summary_fragment_contracts import FragmentAnalysisAttempt, FragmentBudget
from project_management.app.domain.summary_fragment_plan import read_fragment_plan, restore_fragment_input
from project_management.app.domain.task_run_codec import principal_from_record, request_from_record
from project_management.services.summary_fragment_records import child_request
from project_management.tests.test_summary_fragment_plan_proposal import logical_input, prepare_plan


FIXTURES = Path(__file__).parent / 'fixtures' / 'fragment_native_budget'


def retained(name):
    metadata = json.loads((FIXTURES / f'{name}.json').read_text(encoding='utf-8'))
    assert metadata['kind'] == 'synthetic-pre-fix-fragment-plan-and-request'
    assert metadata['producer_commit'] == '34a4a52caa600b0c82df35772717e923a625812d'
    decoder = zlib.decompressobj(wbits=31)
    raw = decoder.decompress(base64.b64decode(metadata['payload'], validate=True), 4 * 1024**2 + 1)
    assert len(raw) <= 4 * 1024**2 and decoder.eof
    assert not decoder.unconsumed_tail and not decoder.unused_data
    assert len(raw) == metadata['decoded_bytes'] and sha256_bytes(raw) == metadata['decoded_sha256']
    return metadata, json.loads(raw)


@pytest.mark.parametrize('name', ['legacy_ascii', 'legacy_unicode', 'legacy_native_expansion'])
def test_pre_fix_plan_and_request_identities_are_read_without_repacking(name):
    metadata, value = retained(name)
    raw = value['plan']
    plan = read_fragment_plan(raw)
    core = json.loads(raw)['core']
    assert plan.canonical_json == raw
    assert sha256_bytes(raw.encode()) == metadata['plan_sha256']
    assert len(plan.fragments) == metadata['fragment_count']
    assert plan.deadline_at == datetime.fromisoformat(core['deadline_at'])
    assert restore_fragment_input(raw) == core['logical_input']
    original_request = request_from_record(json.loads(value['request']))
    assert sha256_bytes(value['request'].encode()) == metadata['request_sha256']
    assert original_request.input_json == plan.fragments[0].input_json
    assert original_request.client_run_key == plan.fragments[0].client_run_key
    assert original_request.deadline_at == plan.deadline_at

    logical = core['logical_input']
    binding = json.loads(logical)['binding']
    key = SourceChainKey(**value['source_key'])
    prepared = PreparedAnalysis(key, json.loads(logical)['target_capture_id'], value['source_hash'],
                                0, None, logical, sha256_bytes(logical.encode()))
    attempt = FragmentAnalysisAttempt(core['parent_key'], binding['project_id'], binding['stage_id'],
                                      key, principal_from_record(core['principal']), prepared,
                                      plan, plan.deadline_at, FragmentBudget())
    rebuilt_request = child_request(attempt, 0, ())
    assert rebuilt_request == original_request
    assert canonical_bytes(rebuilt_request).decode() == value['request']


def rehash_declared_mirrors(value):
    """An attacker updates every digest/key mirror, but cannot restore omitted source spans."""
    core = value['core']
    digest = content_hash(core)
    parent = uuid.UUID(core['parent_key'])
    value['plan_digest'] = digest
    value['merge_key'] = str(uuid.uuid5(parent, f'merge:{digest}'))
    logical = json.loads(core['logical_input'])
    value['fragments'] = []
    for index, pieces in enumerate(core['fragment_specs']):
        key = str(uuid.uuid5(parent, f'fragment:{digest}:{index}'))
        payload = canonical_bytes({
            'schema_version': 1, 'plan_digest': digest, 'fragment_key': key,
            'logical_input_sha256': core['logical_input_sha256'], 'binding': logical['binding'],
            'target_capture_id': logical['target_capture_id'], 'records': pieces,
        })
        value['fragments'].append({'client_run_key': key, 'input_json': payload.decode(),
                                   'input_sha256': sha256_bytes(payload)})
    return canonical_bytes(value).decode()


@pytest.mark.parametrize('source', ['legacy', 'current'])
@pytest.mark.parametrize('mutation', ['missing-record', 'missing-tail', 'reordered'])
def test_both_reader_strategies_reject_self_consistently_rehashed_omissions(source, mutation):
    raw = retained('legacy_unicode')[1]['plan'] if source == 'legacy' else prepare_plan(logical_input('é🙂' + 'A' * 70000)).canonical_json
    value = json.loads(raw)
    specs = value['core']['fragment_specs']
    if mutation == 'missing-record':
        missing = specs[-1][-1]['record_id']
        specs[:] = [[piece for piece in group if piece['record_id'] != missing] for group in specs]
        value['core']['record_manifest'] = [row for row in value['core']['record_manifest'] if row['record_id'] != missing]
    elif mutation == 'missing-tail':
        piece = specs[-1][-1]
        piece['text'] = piece['text'][:-1]
        piece['end_byte'] = piece['start_byte'] + len(piece['text'].encode())
        piece['piece_sha256'] = hashlib.sha256(piece['text'].encode()).hexdigest()
    else:
        specs.reverse()
    with pytest.raises(AnalysisError):
        read_fragment_plan(rehash_declared_mirrors(value))
