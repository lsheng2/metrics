"""Owned Windows control capabilities; no provider/runtime or user data."""
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest


def test_control_creation_is_explicit_protected_and_pinned(tmp_path):
    from project_management.storage.protection_control import ControlStore
    from project_management.app.api.protection import ProtectionError
    from ai_host.tests.protection_cli_proposal_support import assert_control_owner

    root = tmp_path / 'control'
    store = ControlStore(root, 'local_operator')
    with pytest.raises(ProtectionError) as missing:
        with store.acquire(create=False):
            pytest.fail('Missing control must not be reconstructed')
    assert missing.value.code == 'PROTECTION_OWNER_UNAVAILABLE'
    assert not root.exists()
    with store.acquire(create=True) as held:
        assert_control_owner(root)
        held.write('targets/test.json', {'value': 'owned'})
        assert held.read('targets/test.json') == {'value': 'owned'}
        with pytest.raises(OSError):
            root.rename(tmp_path / 'moved')
        with pytest.raises(ProtectionError):
            held.write('targets/test.json', {'value': 'overwrite'})
    with store.acquire(create=False) as held:
        assert held.read('targets/test.json') == {'value': 'owned'}


@pytest.mark.parametrize('field,value', [('schema_version', True), ('kind', 'foreign-owner-record')])
def test_control_record_rejects_noncanonical_owner_metadata(tmp_path, field, value):
    import json
    from project_management.storage.protection_control import ControlStore
    from project_management.app.api.protection import ProtectionError

    root = tmp_path / 'control'
    store = ControlStore(root, 'local_operator')
    with store.acquire(create=True):
        pass
    path = root / 'owner.json'
    record = json.loads(path.read_bytes())
    path.write_text(json.dumps({**record, field: value}), encoding='utf-8')
    with pytest.raises(ProtectionError) as denied:
        with store.acquire():
            pytest.fail('Malformed protected owner record was accepted')
    assert denied.value.code == 'PROTECTION_OWNER_UNAVAILABLE'


@pytest.mark.parametrize('field,value', [
    ('max_bytes', True), ('max_bytes', 0), ('max_bytes', 512 * 1024**2 + 1),
    ('max_files', 10001), ('timeout_seconds', 301),
])
def test_limits_reject_unsafe_bounds(field, value):
    from project_management.app.api.protection import ProtectionLimits, ProtectionError

    values = dict(max_bytes=512 * 1024**2, max_files=10000, timeout_seconds=300)
    with pytest.raises(ProtectionError):
        ProtectionLimits(**{**values, field: value})


@pytest.mark.parametrize('field,value', [
    ('source_commit', 'old'), ('runtime_version', ''), ('profiles_sha256', 'F' * 64),
])
def test_source_identity_rejects_unbounded_or_noncanonical_metadata(field, value):
    from project_management.app.api.protection import ProtectionIdentity, ProtectionError

    values = dict(source_commit='a' * 40, runtime_version='0.1.1.dev12', profiles_sha256='b' * 64)
    with pytest.raises(ProtectionError):
        ProtectionIdentity(**{**values, field: value})


def test_native_read_rejects_hardlink_and_pins_original_leaf(tmp_path):
    from project_management.storage.protection_native import NativeTree
    from project_management.app.api.protection import ProtectionError
    import os

    leaf = tmp_path / 'data'
    leaf.write_bytes(b'original')
    with NativeTree(tmp_path) as tree:
        with tree.open_read('data') as opened:
            assert opened.read() == b'original'
            with pytest.raises(OSError):
                leaf.rename(tmp_path / 'moved')
    os.link(leaf, tmp_path / 'alias')
    with NativeTree(tmp_path) as tree:
        with pytest.raises(ProtectionError):
            with tree.open_read('data'):
                pytest.fail('Hardlink source admitted')


def test_created_directory_is_pinned_before_returning_to_path_caller(tmp_path, monkeypatch):
    from project_management.storage.protection_native import NativeTree

    root = tmp_path / 'new-control'
    original = NativeTree._mkdir

    def race(tree, path):
        original(tree, path)
        if path == root:
            with pytest.raises(OSError):
                root.rename(tmp_path / 'displaced-created-directory')

    monkeypatch.setattr(NativeTree, '_mkdir', race)
    with NativeTree(root, create=True, protected=True) as tree:
        assert tree.empty()


@pytest.mark.django_db(transaction=True)
def test_snapshot_busy_restores_timeout_without_archive_acquisition(tmp_path, monkeypatch):
    from django.db import connections
    from project_management.app.api import ApiForProjectManagement, ProjectActor
    from project_management.tests.protection_proposal_support import SyntheticCatalog
    from project_management.storage.protection_snapshot import hold_snapshot
    from project_management.app.api.protection import ProtectionError
    from types import SimpleNamespace

    api, actor = ApiForProjectManagement(SyntheticCatalog()), ProjectActor('local_operator')
    project = api.create_project(actor, key='snapshot', name='Snapshot')
    connection = connections['default']
    with connection.cursor() as cursor:
        cursor.execute('PRAGMA busy_timeout=73')
    archive = SimpleNamespace(config=SimpleNamespace(root=tmp_path / 'absent'))
    # No archive exists: owner failure must precede even trying to lock it.
    with pytest.raises(ProtectionError) as denied:
        with hold_snapshot(api, archive, ProjectActor('foreign'), project.id,
                           deadline_at=datetime.now(UTC) + timedelta(seconds=10)):
            pytest.fail('Foreign project admitted')
    assert denied.value.code == 'PROTECTION_NOT_AUTHORIZED'
    with connection.cursor() as cursor:
        assert cursor.execute('PRAGMA busy_timeout').fetchone()[0] == 73
    assert not archive.config.root.exists()
