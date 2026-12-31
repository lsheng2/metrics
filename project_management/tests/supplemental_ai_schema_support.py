"""Offline proposal projection; never a product grant or accepted-summary fixture."""

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path

from project_management.app.api.ai_profiles import load_task_profile
from project_management.app.domain.ai_profiles import TaskProfileDefinition
from project_management.app.domain.capture_values import canonical_bytes, content_hash
from project_management.app.domain.captures import SourceChainKey
from project_management.app.domain.summary_contracts import PreparedAnalysis
from project_management.services.task_contracts import SummaryTaskContract


FIXTURES = Path(__file__).resolve().parents[2] / (
    'openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/review-fixtures/supplemental-ai'
)
V3_DIGEST = '328c72f3e47dbf647e792d680c0d088c353d6e5fdf050f0d275e1aa0e5814fd6'


def baseline_contract():
    return SummaryTaskContract(load_task_profile(
        'metrics.project_summary', version='3', definition_sha256=V3_DIGEST,
    ))


def proposal_profile():
    patch = json.loads((FIXTURES / 'summary-profile-v4.patch.json').read_text())
    base = baseline_contract().profile
    assert base.definition_sha256 == patch['base_definition_sha256']
    document = json.loads((Path(__file__).resolve().parents[1] / 'ai_profiles/project_summary.json').read_text())
    for operation in patch['operations']:
        tokens = operation['path'].strip('/').split('/')
        target = document
        for token in tokens[:-1]:
            target = target[int(token)] if isinstance(target, list) else target[token]
        if tokens[-1] == '-':
            target.append(operation['value'])
        else:
            target[tokens[-1]] = operation['value']
    return TaskProfileDefinition(canonical_bytes(document).decode())


def projected_example(document=None):
    """v4 wire example derived from p01; synthetic consent is NOT current authority."""
    original = document or json.loads((FIXTURES / 'upstream-produced-example.json').read_text())
    value = deepcopy(original['primary'])
    grant = original['grant']
    dependency = original['dependency']
    snapshot = dependency['snapshot']
    capture_id = value['target_capture_id']
    value['profile_revision'] = 'metrics.project_summary@4'
    value['supplemental'] = [{
        'grant_id': grant['grant_id'], 'grant_revision': grant['revision'],
        'grant_revision_hash': grant['revision_hash'],
        'use_id': '11111111-1111-4111-8111-111111111111', 'use_revision': 1,
        'use_revision_hash': 'b' * 64, 'capture_id': capture_id,
        'parent_stable_id': grant['parent_stable_id'], 'source_key': dependency['source_key'],
        'snapshot_sha256': content_hash(snapshot),
        'model_provider': 'typed-test-port', 'model_name': 'scripted',
    }]
    values = [('field', 'fields', '/fields', snapshot['facts'])]
    for kind, collection in (('comment', 'comments'), ('history', 'history')):
        for key, row in sorted(snapshot[collection + '_by_id'].items()):
            values.append((kind, key, '/' + collection + '/' + key.replace('~', '~0').replace('/', '~1'), row))
    for kind, source_id, pointer, row in values:
        suffix = 'fields' if kind == 'field' else f'{kind}:{source_id}'
        value['evidence'].append({
            'capture_id': capture_id, 'kind': kind, 'source_id': source_id, 'json_pointer': pointer,
            'ref_id': f"supplemental:{grant['grant_id']}:{capture_id}:{suffix}",
            'source_hash': content_hash(row), 'value': row,
        })
    output = deepcopy(original['response'])
    output['profile_revision'] = value['profile_revision']
    output['evidence'].append(value['evidence'][-1]['ref_id'])
    binding = value['binding']
    key = SourceChainKey('jira', dependency['source_key']['endpoint_id'], binding['stable_id'],
                         binding['principal_id'], binding['rule_hash'])
    prepared = PreparedAnalysis(key, capture_id, grant['parent_source_hash'], 0, None,
                                canonical_bytes(value).decode(), content_hash(value))
    return prepared, output


def altered(prepared, change):
    value = json.loads(prepared.input_content)
    change(value)
    return replace(prepared, input_content=canonical_bytes(value).decode(), input_hash=content_hash(value))


def proposal_contract():
    return SummaryTaskContract(proposal_profile())
