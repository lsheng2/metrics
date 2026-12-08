"""P1 owner regressions: valid outer hashes must not hide invalid native inputs."""

from copy import deepcopy
import json

import pytest

from project_management.app.api import ProjectError
from project_management.history_import.native_result import baseline_ticket
from project_management.tests.history_import_baseline_support import baseline_input
from project_management.tests.history_import_source_support import NativeSource, canonical, digest
from project_management.tests.test_history_import_baseline_input import (
    ResultMaterial, input_document, native_reader,
)


FAULTS = {
    'previous-summary': (('tickets', 0, 'previous_summary'), {'summary_id': 'foreign'}),
    'current-facts': (('tickets', 0, 'delta', 'current_facts', 'issue_key'), 'OTHER-1'),
    'coverage': (('tickets', 0, 'delta', 'coverage', 'comments', 'observed_count'), 0),
    'target': (('tickets', 0, 'delta', 'target_capture_id'), 'capture-3'),
    'source-version': (('tickets', 0, 'delta', 'source_versions', 0, 'capture_id'), 'capture-3'),
    'source-version-type': (('tickets', 0, 'delta', 'source_versions', 0, 'capture_sequence'), True),
    'context': (('tickets', 0, 'delta', 'context_refs'), [{}]),
    'mode': (('tickets', 0, 'delta', 'mode'), 'incremental'),
    'change-id': (('tickets', 0, 'delta', 'changes', 0, 'change_id'), 'f' * 64),
    'change-before': (('tickets', 0, 'delta', 'changes', 0, 'before'), 'invented'),
    'change-value': (('tickets', 0, 'delta', 'changes', 0, 'after'), 'invented'),
    'change-time': (('tickets', 0, 'delta', 'changes', 0, 'observed_at'), '2026-10-24T00:00:00+00:00'),
    'evidence-value': (('tickets', 0, 'evidence', 0, 'value'), 'invented'),
    'evidence-source': (('tickets', 0, 'evidence', 0, 'reference', 'capture_id'), 'capture-3'),
    'evidence-pointer': (('tickets', 0, 'evidence', 0, 'reference', 'json_pointer'), '/raw_fields/status'),
    'evidence-missing': (('tickets', 0, 'evidence'), []),
    'batch-id': (('batch_id',), True),
}


def tampered(values, fault):
    values = deepcopy(values)
    old_path = next(path for path in values if path.startswith('objects/model-inputs/'))
    payload = json.loads(values.pop(old_path))
    summary_path, manifest_path = 'runs/run-1/analysis/101.json', 'runs/run-1/result.json'
    summary, manifest = json.loads(values[summary_path]), json.loads(values[manifest_path])
    if fault == 'duplicate-ticket':
        payload['tickets'].append(deepcopy(payload['tickets'][0]))
    elif fault == 'change-order':
        payload['tickets'][0]['delta']['changes'].reverse()
    elif fault == 'summary-evidence':
        summary['evidence'][0]['source_hash'] = 'f' * 64
    else:
        path, value = FAULTS[fault]
        target = payload
        for part in path[:-1]:
            target = target[part]
        target[path[-1]] = value
    raw = canonical(payload)
    new_path = f'objects/model-inputs/{digest(raw)}.json'
    values[new_path] = raw
    summary['input_hash'] = manifest['acceptance_decisions'][0]['input_hash'] = digest(raw)
    values[summary_path] = canonical(summary)
    del manifest['file_hashes'][old_path]
    manifest['file_hashes'][new_path] = digest(raw)
    manifest['file_hashes'][summary_path] = digest(values[summary_path])
    values[manifest_path] = canonical(manifest)
    assert all(digest(values[path]) == expected for path, expected in manifest['file_hashes'].items())
    assert summary['input_hash'] == digest(values[new_path]) == new_path.rsplit('/', 1)[1][:-5]
    return values


@pytest.mark.parametrize('fault', [*FAULTS, 'duplicate-ticket', 'change-order'])
def test_baseline_semantics_reject_rehashed_tampering(tmp_path, fault):
    material = ResultMaterial(tmp_path)
    original = input_document(material)
    assert len(baseline_ticket(original, material.sources[0])) == 16
    material.values = tampered(material.values, fault)
    with pytest.raises(ProjectError, match='IMPORT_SOURCE_INVALID'):
        baseline_ticket(input_document(material), material.sources[0])


def test_baseline_references_escape_field_names_and_bind_dynamic_values(tmp_path):
    material = ResultMaterial(tmp_path)
    source = deepcopy(material.sources[0])
    source['raw_fields']['custom/~field'] = {'observed': False}
    source['source_hash'] = digest(canonical({key: source[key] for key in (
        'issue_id', 'issue_key', 'detail_updated', 'raw_fields', 'comments', 'field_history', 'attachments',
    )}))
    payload = baseline_input(source, input_document(material)['analysis_policy_hash'], 'en')
    refs = baseline_ticket(payload, source)
    resolved = next(row for row in payload['tickets'][0]['evidence']
                    if row['reference']['source_id'] == 'custom/~field')
    assert resolved['reference']['json_pointer'] == '/raw_fields/custom~1~0field'
    assert resolved['reference']['source_hash'] == source['source_hash']
    assert resolved['value'] == {'observed': False} and canonical(resolved['reference']) in refs
    assert len(refs) == 17


@pytest.mark.parametrize('fault', [
    'duplicate-ticket', 'previous-summary', 'evidence-source', 'summary-evidence',
])
def test_reader_refuses_invalid_baseline_material_after_rehash(tmp_path, fault):
    class InvalidSource(NativeSource):
        def commit(self, values):
            if 'runs/run-1/result.json' in values:
                values = tampered(values, fault)
            return super().commit(values)

    source = InvalidSource(tmp_path / 'source', language='en')
    with pytest.raises(ProjectError, match='IMPORT_SOURCE_INVALID'):
        native_reader(source).inspect()


@pytest.mark.parametrize('language', ['en', 'zh-CN'])
def test_reader_preserves_baseline_input_summary_and_policy_originals(tmp_path, language):
    class CommentSummarySource(NativeSource):
        def commit(self, values):
            if 'runs/run-1/result.json' in values:
                values = deepcopy(values)
                payload = json.loads(next(raw for path, raw in values.items()
                                          if path.startswith('objects/model-inputs/')))
                path = 'runs/run-1/analysis/101.json'
                summary = json.loads(values[path])
                summary['evidence'] = [payload['tickets'][0]['evidence'][-1]['reference']]
                assert summary['evidence'][0]['kind'] == 'comment'
                values[path] = canonical(summary)
                manifest = json.loads(values['runs/run-1/result.json'])
                manifest['file_hashes'][path] = digest(values[path])
                values['runs/run-1/result.json'] = canonical(manifest)
            return super().commit(values)

    source = CommentSummarySource(tmp_path / 'source', language=language)
    reader = native_reader(source)
    inventory = reader.inspect()
    originals = [row for row in inventory['files'] if row.source_path.startswith((
        'objects/model-inputs/', 'policies/', 'runs/run-1/analysis/',
    ))]
    assert len(originals) == 3
    for row in originals:
        expected = source.expected_files[row.source_commit, row.source_path]
        assert reader.read_file(row) == expected
        assert row.sha256 == digest(expected) and row.size_bytes == len(expected)
    assert inventory['summaries'][0]['content_language'] == language
    assert inventory['english_baseline_required_issue_ids'] == (() if language == 'en' else ('101',))
