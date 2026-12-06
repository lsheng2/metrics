import json
from pathlib import Path
import shutil
import sys

import pytest


ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(sys.platform != 'win32', reason='JQL process admission is Windows-only')


@pytest.fixture
def vendor_root(tmp_path):
    destination = tmp_path / 'provider_sync' / 'out' / '_jql'
    shutil.copytree(ROOT / 'provider_sync' / 'out' / '_jql', destination, copy_function=shutil.copyfile)
    manifest_path = destination / 'manifest.json'
    manifest = json.loads(manifest_path.read_bytes())
    manifest['node_tested'] = '22.18.0'
    manifest_path.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    return tmp_path, destination


def test_qualification_preserves_artifacts_and_only_updates_tested_node(vendor_root):
    from scripts.validation.qualify_jql_runtime import qualify_runtime

    root, vendor = vendor_root
    before = {path.name: path.read_bytes() for path in vendor.iterdir() if path.is_file()}
    old_manifest = json.loads(before['manifest.json'])

    receipt = qualify_runtime(root, version='26.13.1', write=True)

    assert receipt['node_version'] == '26.13.1'
    assert receipt['passed'] is True
    assert receipt['manifest_written'] is True
    assert receipt['positive_cases'] >= 4
    assert receipt['negative_cases'] >= 4
    assert json.loads((vendor / 'manifest.json').read_bytes()) == {
        **old_manifest, 'node_tested': '26.13.1',
    }
    for name, content in before.items():
        if name != 'manifest.json':
            assert (vendor / name).read_bytes() == content


def test_qualification_check_does_not_write_the_manifest(vendor_root):
    from scripts.validation.qualify_jql_runtime import qualify_runtime

    root, vendor = vendor_root
    before = (vendor / 'manifest.json').read_bytes()
    receipt = qualify_runtime(root, version='26.13.1')
    assert receipt['passed'] is True
    assert receipt['manifest_written'] is False
    assert (vendor / 'manifest.json').read_bytes() == before


def test_wrong_node_version_cannot_change_the_manifest(vendor_root):
    from scripts.validation.qualify_jql_runtime import qualify_runtime

    root, vendor = vendor_root
    before = (vendor / 'manifest.json').read_bytes()
    with pytest.raises(ValueError):
        qualify_runtime(root, version='0.0.0', write=True)
    assert (vendor / 'manifest.json').read_bytes() == before


@pytest.mark.parametrize('name', ['parser.cjs', 'THIRD-PARTY-LICENSES.txt'])
def test_changed_artifact_cannot_be_qualified(vendor_root, name):
    from scripts.validation.qualify_jql_runtime import qualify_runtime

    root, vendor = vendor_root
    before = (vendor / 'manifest.json').read_bytes()
    artifact = vendor / name
    artifact.write_bytes(artifact.read_bytes() + b'\n// changed artifact\n')
    with pytest.raises(ValueError):
        qualify_runtime(root, version='26.13.1', write=True)
    assert (vendor / 'manifest.json').read_bytes() == before


def test_existing_receipt_is_refused_before_changing_the_manifest(vendor_root, tmp_path):
    from scripts.validation.qualify_jql_runtime import main

    root, vendor = vendor_root
    before = (vendor / 'manifest.json').read_bytes()
    receipt = tmp_path / 'existing.json'
    receipt.write_text('{"retained": true}\n', encoding='utf-8')
    with pytest.raises(SystemExit) as caught:
        main(['--root', str(root), '--version', '26.13.1', '--write', '--output', str(receipt)])
    assert caught.value.code == 2
    assert receipt.read_text(encoding='utf-8') == '{"retained": true}\n'
    assert (vendor / 'manifest.json').read_bytes() == before
