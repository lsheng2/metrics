"""Explicit pre-append authoring checks; never part of normal pytest discovery."""

import base64
import ast
from hashlib import sha1
import json
from pathlib import Path
import subprocess

from jsonschema import Draft202012Validator
import pytest

from project_management.tests.history_import_source_support import NativeSource, canonical, digest


SOURCE_COMMIT = '3d06b7a4a25434ee2fa133c9b4bef5f9c7c1366d'
SOURCE_GIT = 'D:/AIGC/input-f-source-20261208.git'


def schema(name):
    # Read JSON source blobs, never Python modules or real runtime/history files.
    raw = subprocess.check_output(
        ['git', '--git-dir=' + SOURCE_GIT, 'show',
         f'{SOURCE_COMMIT}:src/standup/schemas/{name}.schema.json'], timeout=15,
    )
    return json.loads(raw)


def validate(value, name, variant=None):
    document = schema(name)
    if variant:
        document['$ref'] = f'#/$defs/{variant}'
    Draft202012Validator(document).validate(value)


@pytest.mark.parametrize('segments', [False, True])
def test_native_fixture_matches_frozen_source_schemas_and_hashes(tmp_path, segments):
    source = NativeSource(tmp_path / 'source', segments=segments)
    validate(source.contract, 'workspace', 'contract')
    for snapshot in source.sources:
        validate(snapshot, 'issue-snapshot')
    material = source.material
    for (commit, path), raw in material.items():
        value = json.loads(raw)
        if path.endswith('/capture.json'):
            validate(value, 'capture-manifest')
        elif path.endswith('/result.json'):
            validate(value, 'result-manifest')
        else:
            continue
        for name, expected in value['file_hashes'].items():
            assert digest(material[(commit, name)]) == expected
    for (commit, path), raw in material.items():
        value = json.loads(raw)
        if value.get('storage_format') != 'jira-json-segments-v1':
            continue
        joined = b''.join(base64.b64decode(json.loads(material[(commit, p)])['data'], validate=True)
                          for p in value['segments'])
        assert len(joined) == value['byte_length'] and digest(joined) == value['sha256']
        envelope = json.loads(joined)
        validate(envelope, 'jira-evidence')
        assert digest(canonical(envelope['response']['payload'])) == envelope['response']['sha256']
    # Historical validator extends the candidate shape, not current English acceptance.
    historical = schema('summary-output')
    shape = historical['$defs']['candidate']
    definitions = schema('history-import')['$defs']
    shape['properties']['content_language'] = definitions['summary']['properties']['content_language']
    shape['properties'].update(summary_id=definitions['identifier'], analysis_policy_hash=definitions['hash'],
        input_hash=definitions['hash'], generated_at={'type': 'string', 'maxLength': 64},
        projection_anchor_capture_id={'anyOf': [definitions['identifier'], {'type': 'null'}]})
    shape['required'] += ['summary_id', 'analysis_policy_hash', 'input_hash', 'generated_at']
    Draft202012Validator({'$ref': '#/$defs/candidate', '$defs': historical['$defs']}).validate(
        json.loads(source.summary_raw))


def test_source_blob_inventory_and_manifest_append_are_exact():
    root = Path(__file__).resolve().parents[2]
    change = root / 'openspec/changes/add-provider-neutral-project-reporting'
    inventory = json.loads((change / 'evidence/history-import-source-closure.json').read_bytes())
    assert inventory['commit'] == SOURCE_COMMIT
    files = inventory['files']
    assert len(files) == len({row[0] for row in files}) == 89
    for path, expected, _ in files:
        raw = subprocess.check_output(
            ['git', '--git-dir=' + SOURCE_GIT, 'show', f'{SOURCE_COMMIT}:{path}'], timeout=15)
        assert sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == expected, path
    raw = (change / 'feature_list.json').read_bytes()
    assert digest(raw) == '327b4a199535d32f8d0170a5962406267f331934b60aa9139c7da4afc0b5ccb5'
    manifest = json.loads(raw)
    original = json.loads(raw)
    assert len(manifest['features']) == 23
    patch = json.loads((change / 'history-import-feature-append.json').read_bytes())
    assert patch[:2] == [
        {'op': 'test', 'path': '/change', 'value': manifest['change']},
        {'op': 'test', 'path': '/features/22/id', 'value': manifest['features'][22]['id']},
    ]
    for operation in patch[2:]:
        assert operation['op'] == 'add' and operation['path'] == '/features/-'
        manifest['features'].append(operation['value'])
    assert manifest['features'][:23] == original['features'] and len(manifest['features']) == 26
    expected_nodes = {node for feature in manifest['features'][23:] for node in feature['acceptance_tests']}
    actual_nodes = set()
    for filename in ('test_history_import_proposal.py', 'test_history_import_resilience_proposal.py'):
        path = 'project_management/tests/' + filename
        for node in ast.parse((root / path).read_bytes()).body:
            if not isinstance(node, ast.FunctionDef) or not node.name.startswith('test_'):
                continue
            variants = None
            for decorator in node.decorator_list:
                if isinstance(decorator, ast.Call) and getattr(decorator.func, 'attr', None) == 'parametrize':
                    variants = ast.literal_eval(decorator.args[1])
            base = path + '::' + node.name
            actual_nodes.update([base] if variants is None else [f'{base}[{v}]' for v in variants])
    assert actual_nodes == expected_nodes and len(actual_nodes) == 33
