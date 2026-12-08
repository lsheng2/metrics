"""Semantic barriers must not be bypassed by selecting an older checkpoint."""

from copy import deepcopy
import json

import pytest

from project_management.app.api import ProjectError
from project_management.app.api.history_import import HistorySourceBinding, HistoryImportSelection
from project_management.history_import.native import NativeHistoryReader
from project_management.history_import.native_jira import JiraDocuments
from project_management.tests.history_import_source_support import (
    NativeSource, canonical, digest, snapshot, segmented,
)


def reader_for(source, selected=None):
    return NativeHistoryReader(
        HistorySourceBinding('owned', source.root, 'synthetic'),
        HistoryImportSelection('owned', selected or source.commit_id(), ('run-3',)),
    )


@pytest.mark.parametrize('barrier', ['removed-comment', 'visibility', 'reentry', 'attachment-access-loss'])
def test_later_semantic_barrier_cannot_be_bypassed_by_old_selection(tmp_path, barrier):
    source = NativeSource(tmp_path / 'source')
    selected = source.head
    later = snapshot(4, source.contract['rule_hash'])
    if barrier == 'removed-comment':
        later['comments'] = later['comments'][1:]
        later['coverage']['comments'].update(expected_count=3, observed_count=3)
    elif barrier == 'visibility':
        later['comments'][0]['visibility'] = {'type': 'group', 'value': 'restricted'}
        later['comments'][0]['raw']['visibility'] = later['comments'][0]['visibility']
    elif barrier == 'attachment-access-loss':
        later['coverage']['attachments']['state'] = 'access_lost'
    else:
        source.add_capture(later, absent=True)
    later['source_hash'] = digest(canonical({k: later[k] for k in (
        'issue_id', 'issue_key', 'detail_updated', 'raw_fields', 'comments', 'field_history', 'attachments',
    )}))
    source.add_capture(later)
    with pytest.raises(ProjectError, match='IMPORT_SOURCE_INVALID'):
        reader_for(source, selected).inspect()


@pytest.mark.parametrize('variant', [
    'header', 'delta', 'comparison', 'supersession', 'denial', 'partial',
    'linked-report', 'cross-result-summary', 'model-input-segments', 'model-input-tickets',
])
def test_unqualified_transitive_references_are_refused(tmp_path, variant):
    class Source(NativeSource):
        def commit(self, values):
            values = deepcopy(values)
            for path, raw in list(values.items()):
                if path == 'runs/run-3/capture.json':
                    value = json.loads(raw)
                    if variant in ('header', 'comparison'):
                        extra = ('source-headers/101/3-capture-3.json' if variant == 'header'
                                 else 'runs/run-3/jira-evidence/comparison-101.json')
                        values[extra] = canonical({'format': 'source-read-header-v1' if variant == 'header'
                                                   else 'jira-comparison-v1', 'identity_sha256': 'e' * 64})
                        value['file_hashes'][extra] = digest(values[extra])
                    elif variant == 'delta':
                        value['deltas'] = {'101': {'source_ref': 'runs/run-3/deltas/101.json'}}
                    elif variant == 'supersession':
                        value['sources']['101']['archive_commit'] = self.captures[0]
                    elif variant == 'partial':
                        value['partial_sources'] = {'101': value['sources']['101']}
                    elif variant == 'denial':
                        value['pending'] = [{'issue_id': '101', 'stage': 'capture',
                                             'reason': 'authorization_denied'}]
                    values[path] = canonical(value)
                elif path == 'runs/run-1/result.json':
                    value = json.loads(raw)
                    if variant == 'linked-report':
                        value['report_source'] = {
                            'format': 'linked-report-source-v1', 'source_run_id': 'run-1',
                            'source_result_commit': self.commit_id(), 'source_capture_commit': self.captures[0],
                            'purpose': 'historical_export',
                        }
                    elif variant == 'cross-result-summary':
                        value['report_sources']['101']['summary_commit'] = self.captures[0]
                    elif variant in ('model-input-segments', 'model-input-tickets'):
                        old = next(p for p in values if p.startswith('objects/model-inputs/'))
                        payload = json.loads(values.pop(old))
                        if variant == 'model-input-segments':
                            payload = {'storage_format': 'model-input-segments-v1',
                                       'segments': ['objects/model-inputs/missing.json']}
                        else:
                            payload['tickets'] = [{'source_ref': 'missing', 'issue_id': '101'}]
                        data = canonical(payload)
                        new = f'objects/model-inputs/{digest(data)}.json'
                        values[new] = data
                        summary_path = 'runs/run-1/analysis/101.json'
                        body = json.loads(values[summary_path])
                        body['input_hash'] = digest(data)
                        values[summary_path] = canonical(body)
                        value['acceptance_decisions'][0]['input_hash'] = digest(data)
                        del value['file_hashes'][old]
                        value['file_hashes'][new] = digest(data)
                        value['file_hashes'][summary_path] = digest(values[summary_path])
                    values[path] = canonical(value)
            return super().commit(values)
    with pytest.raises(ProjectError, match='IMPORT_SOURCE_INVALID'):
        reader_for(Source(tmp_path / 'source')).inspect()


@pytest.mark.parametrize('fault', [
    None, 'payload-hash', 'principal', 'capture-id', 'instance', 'origin', 'comment-index',
    'snapshot-hash', 'response-payload', 'search', 'history', 'attachment', 'unused-segment', 'nonobject',
])
def test_logical_response_bindings_and_unsupported_forms(fault):
    source = snapshot(1, 'f' * 64)
    files = segmented(source, 'run-1')
    path = 'raw/issues/101/snapshot.json'
    descriptor = json.loads(files[path])
    # Plain envelopes and segmented envelopes share the same semantic verifier.
    for number in (1, 2):
        logical = f'runs/run-1/jira-evidence/{number}.json'
        envelope = JiraDocuments(files, 'run-1', {}).document(logical)
        if number == 1:
            if fault == 'payload-hash':
                envelope['response']['payload']['fields']['summary'] = 'tampered'
            elif fault == 'principal':
                envelope['principal_id'] = 'foreign'
            elif fault == 'capture-id':
                envelope['response']['binding']['capture_id'] = 'foreign'
            elif fault == 'instance':
                envelope['jira_instance_id'] = 'foreign'
            elif fault == 'origin':
                envelope['origin'] = envelope['response']['origin'] = 'https://user:secret@example.test'
            elif fault == 'response-payload':
                envelope = {'storage_format': 'jira-response-payload-v1', 'metadata': envelope,
                            'payload': {'segments': ['missing']}}
            elif fault == 'nonobject':
                envelope = []
        files[logical] = canonical(envelope)
    files = {p: raw for p, raw in files.items() if '/segments/' not in p}
    if fault == 'comment-index':
        descriptor['comments'][0][1] = 100
    elif fault == 'snapshot-hash':
        descriptor['source']['source_hash'] = 'a' * 64
    elif fault == 'search':
        descriptor['search_updated'] = [1, -1]
    elif fault in ('history', 'attachment'):
        descriptor[f'{fault}_count'] = 1
    elif fault == 'unused-segment':
        files['runs/run-1/jira-evidence/segments/1/0.json'] = b'{}'
    documents = JiraDocuments(files, 'run-1', {'jira_instance_id': 'old-instance'})
    if fault is None:
        assert documents.snapshot(canonical(descriptor)) == source
        documents.complete()
    elif fault == 'snapshot-hash':
        # Reconstruction preserves metadata; the capture checks logical hashes.
        assert documents.snapshot(canonical(descriptor))['source_hash'] == 'a' * 64
    else:
        with pytest.raises(ProjectError, match='IMPORT_SOURCE_INVALID'):
            documents.snapshot(canonical(descriptor))
            documents.complete()


@pytest.mark.parametrize('fault', [
    'coverage-count', 'policy-reference', 'native-rule-hash', 'author-key',
    'workspace-reference', 'workspace-type', 'unowned-input', 'schema-tagged-hash',
])
def test_native_semantics_are_not_replaced_by_enclosing_hashes(tmp_path, fault):
    class Source(NativeSource):
        def commit(self, values):
            values = deepcopy(values)
            if 'workspace.lock.json' in values and fault in ('native-rule-hash', 'schema-tagged-hash'):
                contract = json.loads(values['workspace.lock.json'])
                excluded = {'rule_hash', 'approved_actor_id', 'approved_at'}
                if fault == 'native-rule-hash':
                    excluded.add('schema_version')
                contract['rule_hash'] = digest(canonical({
                    k: v for k, v in contract.items() if k not in excluded
                }))
                self.contract = contract
                values['workspace.lock.json'] = canonical(contract)
            if 'workspace.lock.json' in values and fault in ('workspace-reference', 'workspace-type'):
                contract = json.loads(values['workspace.lock.json'])
                if fault == 'workspace-reference':
                    contract['source']['source_ref'] = 'unverified-scope.json'
                else:
                    contract['frozen_issue_ids'] = 'not-an-array'
                contract['rule_hash'] = digest(canonical({
                    k: v for k, v in contract.items()
                    if k not in ('schema_version', 'rule_hash', 'approved_actor_id', 'approved_at')
                }))
                self.contract = contract
                values['workspace.lock.json'] = canonical(contract)
            if 'runs/run-1/result.json' in values and fault == 'unowned-input':
                manifest = json.loads(values['runs/run-1/result.json'])
                raw = canonical({'schema_version': 1, 'source_ref': 'missing-input.json'})
                path = f'objects/model-inputs/{digest(raw)}.json'
                values[path] = raw
                manifest['file_hashes'][path] = digest(raw)
                values['runs/run-1/result.json'] = canonical(manifest)
            if 'runs/run-1/result.json' in values and fault == 'policy-reference':
                manifest = json.loads(values['runs/run-1/result.json'])
                old_policy = next(p for p in values if p.startswith('policies/'))
                policy = json.loads(values.pop(old_policy))
                policy['source_ref'] = 'unverified-policy.json'
                policy_raw = canonical(policy)
                new_policy = f'policies/{digest(policy_raw)}.json'
                values[new_policy] = policy_raw
                old_input = next(p for p in values if p.startswith('objects/model-inputs/'))
                model_input = json.loads(values.pop(old_input))
                model_input['analysis_policy_hash'] = digest(policy_raw)
                input_raw = canonical(model_input)
                new_input = f'objects/model-inputs/{digest(input_raw)}.json'
                values[new_input] = input_raw
                path = 'runs/run-1/analysis/101.json'
                body = json.loads(values[path])
                for target in (body, manifest['acceptance_decisions'][0]):
                    target.update(analysis_policy_hash=digest(policy_raw), input_hash=digest(input_raw))
                values[path] = canonical(body)
                for old in (old_policy, old_input):
                    del manifest['file_hashes'][old]
                for new in (new_policy, new_input, path):
                    manifest['file_hashes'][new] = digest(values[new])
                values['runs/run-1/result.json'] = canonical(manifest)
            return super().commit(values)

        def add_capture(self, source, **kwargs):
            if fault == 'coverage-count':
                source['coverage']['comments']['expected_count'] = 999
            elif fault == 'author-key':
                for comment in source['comments']:
                    comment['raw']['author'] = {'key': 'server-key', 'accountId': 'cloud-id'}
                    comment['author_id'] = 'server-key'
                source['source_hash'] = digest(canonical({k: source[k] for k in (
                    'issue_id', 'issue_key', 'detail_updated', 'raw_fields', 'comments', 'field_history', 'attachments',
                )}))
            return super().add_capture(source, **kwargs)

    source = Source(tmp_path / 'source')
    if fault in ('native-rule-hash', 'author-key'):
        assert len(reader_for(source).inspect()['readable_sources']) == 3
    else:
        with pytest.raises(ProjectError, match='IMPORT_SOURCE_INVALID'):
            reader_for(source).inspect()
