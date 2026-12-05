import json
import shutil
import stat
import sys

import pytest


pytestmark = pytest.mark.skipif(sys.platform != 'win32', reason='JQL process admission is Windows-only')


@pytest.mark.parametrize('query,filters,functions', [
    ('project = ALPHA', (), ()),
    ('filter IN (12, 34, 12)', ('12', '34'), ()),
    ('assignee = currentUser()', (), ('currentuser',)),
    ('summary ~ "filter = 99 and currentUser()" AND project = ALPHA', (), ()),
])
def test_qualified_node_parses_real_jql(query, filters, functions):
    from provider_sync.out.jql import JqlParser

    result = JqlParser().parse(query)
    assert result.filter_ids == filters
    assert result.functions == functions


@pytest.mark.parametrize('query', ['', 'project ='])
def test_invalid_jql_fails_closed(query):
    from provider_sync.app.api.access_contracts import AccessError
    from provider_sync.out.jql import JqlParser

    with pytest.raises(AccessError) as caught:
        JqlParser().parse(query)
    assert caught.value.code == 'SCOPE_UNVERIFIABLE'


@pytest.mark.parametrize('changed', ['node_tested', 'parser.cjs', 'THIRD-PARTY-LICENSES.txt'])
def test_runtime_still_rejects_unqualified_node_or_artifacts(tmp_path, changed):
    from provider_sync.app.api.access_contracts import AccessError
    from provider_sync.out.jql import JqlParser

    parser = JqlParser()
    copied = tmp_path / 'vendor'
    shutil.copytree(parser.root, copied, copy_function=shutil.copyfile)
    parser.root = copied
    if changed == 'node_tested':
        manifest_path = copied / 'manifest.json'
        manifest = json.loads(manifest_path.read_bytes())
        manifest['node_tested'] = '0.0.0'
        manifest_path.write_text(json.dumps(manifest), encoding='utf-8')
    else:
        path = copied / changed
        path.write_bytes(path.read_bytes() + b'\n// changed artifact\n')

    with pytest.raises(AccessError) as caught:
        parser.parse('project = ALPHA')
    assert caught.value.code == 'SCOPE_UNVERIFIABLE'


@pytest.mark.parametrize('changed', ['node_tested', 'parser.cjs', 'THIRD-PARTY-LICENSES.txt'])
def test_tamper_fixture_accepts_readonly_source_without_modifying_it(tmp_path, monkeypatch, changed):
    from provider_sync.app.api.access_contracts import AccessError
    from provider_sync.out import jql

    source = tmp_path / 'immutable-source'
    source.mkdir()
    original = {
        'manifest.json': b'{"node_tested":"26.13.1"}',
        'parser.cjs': b'synthetic parser; never executed',
        'THIRD-PARTY-LICENSES.txt': b'synthetic notice',
    }
    for name, content in original.items():
        (source / name).write_bytes(content)
        (source / name).chmod(stat.S_IREAD)
    seen = []

    class Parser:
        root = source

        def parse(self, query):
            assert self.root != source
            if changed == 'node_tested':
                assert json.loads((self.root / 'manifest.json').read_bytes())['node_tested'] == '0.0.0'
            else:
                assert (self.root / changed).read_bytes() != original[changed]
            seen.append(query)
            raise AccessError('SCOPE_UNVERIFIABLE')

    monkeypatch.setattr(jql, 'JqlParser', Parser)
    try:
        test_runtime_still_rejects_unqualified_node_or_artifacts(tmp_path / 'case', changed)
        assert seen == ['project = ALPHA']
        assert {name: (source / name).read_bytes() for name in original} == original
    finally:
        for name in original:
            (source / name).chmod(stat.S_IREAD | stat.S_IWRITE)
