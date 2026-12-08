"""Donor-shaped baseline regression; no donor imports or private archive reads."""

from copy import deepcopy
import json

import pytest

from project_management.tests.history_import_source_support import (
    NativeSource, TIME, canonical, digest, snapshot,
)


class ResultMaterial(NativeSource):
    """Exercise the real fixture's result serialization without Git/capture setup."""

    def __init__(self, root, language='en'):
        self.root = root
        self.sources = [snapshot(1, 'a' * 64)]
        self.captures = ['b' * 40]
        self.add_result(language)

    def commit(self, values):
        self.values = values


def input_document(material):
    path = next(p for p in material.values if p.startswith('objects/model-inputs/'))
    raw = material.values[path]
    assert path == f'objects/model-inputs/{digest(raw)}.json'
    return json.loads(raw)


def assert_baseline(packet, source):
    """Independent expected singleton ObservationIndex outcome, not helper calls."""
    assert set(packet) == set(
        'workspace_id rule_hash principal_id issue_id base_summary_id base_capture_id '
        'target_capture_id changes current_facts context_refs coverage source_versions '
        'mode warnings projection_anchor_capture_id'.split())
    for name in ('workspace_id', 'rule_hash', 'principal_id', 'issue_id'):
        assert packet[name] == source[name]
    assert packet['target_capture_id'] == source['capture_id']
    assert packet['base_summary_id'] is packet['base_capture_id'] is packet['projection_anchor_capture_id'] is None
    assert packet['context_refs'] == packet['warnings'] == []
    assert packet['mode'] == 'baseline'
    assert packet['current_facts'] == {k: source[k] for k in ('issue_key', 'detail_updated', 'raw_fields')}
    assert packet['coverage'] == source['coverage']
    assert packet['source_versions'] == [{
        k: source[k] for k in ('capture_id', 'capture_sequence', 'source_hash', 'consistent_read', 'coverage')
    }]
    fields = ['assignee', 'created', 'description', 'fixVersions', 'issuelinks', 'labels',
              'priority', 'reporter', 'resolution', 'status', 'summary', 'updated', 'versions']
    expected = [(f'/raw_fields/{name}', 'field', name, source['raw_fields'][name],
                 'dependency_changed' if name == 'issuelinks' else 'field_changed') for name in fields]
    expected += [(f'/{name}', 'field', name, source[name], 'field_changed')
                 for name in ('issue_key', 'detail_updated')]
    expected.append(('/comments/0', 'comment', '101', source['comments'][0], 'comment_added'))
    assert len(packet['changes']) == len(expected) == 16
    for change, (pointer, kind, identifier, value, change_kind) in zip(packet['changes'], expected, strict=True):
        ref = {k: source[k] for k in ('workspace_id', 'rule_hash', 'principal_id', 'issue_id',
                                     'capture_id', 'source_hash')}
        ref.update(kind=kind, source_id=identifier, json_pointer=pointer)
        change_id = digest(canonical(dict(capture_id=source['capture_id'], kind=change_kind,
                                          source_id=identifier, before=None, after=ref)))
        assert change == dict(change_id=change_id, capture_sequence=1, kind=change_kind,
                              source_id=identifier, before_ref=None, after_ref=ref, before=None,
                              after=value, observed_at=source['fetched_at'], source_complete=True)


@pytest.mark.parametrize('language', ['en', 'zh-CN'])
def test_result_serializes_complete_baseline_input_and_preserves_originals(tmp_path, language):
    material = ResultMaterial(tmp_path, language)
    value = input_document(material)
    assert set(value) == {'schema_version', 'batch_id', 'workspace_id', 'analysis_policy_hash',
                          'output_language', 'tickets'}
    assert value['schema_version'] == 1 and value['batch_id'] == 'run-1-101'
    assert value['workspace_id'] == 'synthetic' and value['output_language'] == language
    assert len(value['tickets']) == 1
    ticket = value['tickets'][0]
    assert set(ticket) == {'delta', 'previous_summary', 'evidence'}
    assert ticket['previous_summary'] is None
    assert_baseline(ticket['delta'], material.sources[0])
    assert ticket['evidence'] == [
        {'reference': row['after_ref'], 'value': row['after']} for row in ticket['delta']['changes']
    ]
    assert len({canonical(row['reference']) for row in ticket['evidence']}) == 16
    summary = json.loads(material.summary_raw)
    assert summary['input_hash'] == digest(canonical(value))
    assert summary['what'] == '启动失败' and summary['generated_at'] == TIME
    assert summary['content_language'] == language
    assert material.report == b'original retained report\r\n'
    assert (tmp_path / 'artifacts' / digest(material.report) / 'payload').read_bytes() == material.report
    manifest = json.loads(material.values['runs/run-1/result.json'])
    assert manifest['acceptance_decisions'][0]['input_hash'] == summary['input_hash']
    assert value['analysis_policy_hash'] == summary['analysis_policy_hash']
    for path, expected_hash in manifest['file_hashes'].items():
        assert digest(material.values[path]) == expected_hash


def corrupt_input(values, fault):
    """Rehash all enclosing records so negative fixtures isolate ticket semantics."""
    values = deepcopy(values)
    old_path = next(p for p in values if p.startswith('objects/model-inputs/'))
    value = json.loads(values.pop(old_path))
    ticket = value['tickets'][0]
    if fault == 'missing-ticket':
        value['tickets'] = []
    elif fault == 'wrong-issue':
        ticket['delta']['issue_id'] = '999'
    elif fault == 'wrong-delta':
        ticket['delta']['changes'] = []
    elif fault == 'wrong-source-hash':
        ticket['delta']['source_versions'][0]['source_hash'] = 'f' * 64
    else:
        raise AssertionError(fault)
    raw = canonical(value)
    new_path = f'objects/model-inputs/{digest(raw)}.json'
    values[new_path] = raw
    manifest_path, summary_path = 'runs/run-1/result.json', 'runs/run-1/analysis/101.json'
    manifest, summary = json.loads(values[manifest_path]), json.loads(values[summary_path])
    summary['input_hash'] = manifest['acceptance_decisions'][0]['input_hash'] = digest(raw)
    values[summary_path] = canonical(summary)
    del manifest['file_hashes'][old_path]
    manifest['file_hashes'][new_path] = digest(raw)
    manifest['file_hashes'][summary_path] = digest(values[summary_path])
    values[manifest_path] = canonical(manifest)
    return values


@pytest.mark.parametrize('fault', ['missing-ticket', 'wrong-issue', 'wrong-delta', 'wrong-source-hash'])
def test_negative_ticket_fixture_is_hash_consistent_but_semantically_wrong(tmp_path, fault):
    material = ResultMaterial(tmp_path)
    original = input_document(material)
    material.values = corrupt_input(material.values, fault)
    value = input_document(material)
    manifest = json.loads(material.values['runs/run-1/result.json'])
    for path, expected in manifest['file_hashes'].items():
        assert digest(material.values[path]) == expected
    assert value['tickets'] != original['tickets']
    if fault == 'missing-ticket':
        assert value['tickets'] == []
    else:
        with pytest.raises(AssertionError):
            assert_baseline(value['tickets'][0]['delta'], material.sources[0])


def native_reader(source):
    from project_management.app.api.history_import import HistoryImportSelection, HistorySourceBinding
    from project_management.history_import.native import NativeHistoryReader

    return NativeHistoryReader(
        HistorySourceBinding('owned', source.root, 'synthetic'),
        HistoryImportSelection('owned', source.head, ('run-3',)),
    )


def test_native_reader_accepts_real_baseline_ticket(tmp_path):
    """Intended RED until the paused implementation accepts genuine donor input."""
    source = NativeSource(tmp_path / 'native-source', language='en')
    inventory = native_reader(source).inspect()
    assert len(inventory['readable_sources']) == 3
    assert len(inventory['summaries']) == 1
    assert inventory['summaries'][0]['summary_id'] == 'old-summary'


@pytest.mark.parametrize('fault', ['missing-ticket', 'wrong-issue', 'wrong-delta', 'wrong-source-hash'])
def test_native_reader_rejects_invalid_ticket_with_valid_outer_hashes(tmp_path, fault):
    from project_management.app.api import ProjectError

    class InvalidTicketSource(NativeSource):
        def commit(self, values):
            if 'runs/run-1/result.json' in values:
                values = corrupt_input(values, fault)
            return super().commit(values)

    source = InvalidTicketSource(tmp_path / 'native-source', language='en')
    with pytest.raises(ProjectError, match='IMPORT_SOURCE_INVALID'):
        native_reader(source).inspect()
