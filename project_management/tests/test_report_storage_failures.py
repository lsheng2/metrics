import errno
import os
from pathlib import Path

import pytest

from project_management.app.domain.captures import ArchiveError
from project_management.app.domain.report_contracts import ReportError
from project_management.services.report_meeting_occupancy import _directories
from project_management.storage.paths import controlled_path, inspect_components, read_bytes, write_bytes
from project_management.tests.test_report_preparation_store import fake_store, preparation_intent, reprepare_intent


def test_preparation_read_preserves_unavailable_storage(tmp_path, monkeypatch):
    store = fake_store(tmp_path)
    intent = preparation_intent()
    store.write_intent(intent)
    target = store.runtime / 'report-preparations' / intent['preparation_id'] / 'intent.json'
    original_bytes = target.read_bytes()
    original_open = Path.open

    def unavailable(path, *args, **kwargs):
        if path == target:
            raise PermissionError(errno.EACCES, 'synthetic intent read unavailable')
        return original_open(path, *args, **kwargs)

    with monkeypatch.context() as failure:
        failure.setattr(Path, 'open', unavailable)
        with pytest.raises((ArchiveError, ReportError)) as error:
            store.find_intent(intent['preparation_id'])
    assert error.value.code == 'ARCHIVE_STORAGE_UNAVAILABLE'
    assert store.find_intent(intent['preparation_id'])['request_hash'] == intent['request_hash']
    assert target.read_bytes() == original_bytes


@pytest.mark.parametrize('operation', ['intent', 'slot'])
def test_preparation_write_preserves_unavailable_storage_and_original_bytes(tmp_path, monkeypatch, operation):
    store = fake_store(tmp_path)
    parent = preparation_intent()
    if operation == 'intent':
        target = store.runtime / 'report-preparations' / parent['preparation_id'] / 'intent.json'
        retained = None
        write = lambda: store.write_intent(parent)
    else:
        store.reserve(parent['command_id'], parent['request_hash'], parent['slot_id'], parent)
        replacement = reprepare_intent(parent)
        store.write_intent(replacement)
        target = store.runtime / 'report-preparation-slots' / f"{parent['slot_id']}.json"
        retained = target.read_bytes()
        write = lambda: store.replace_slot(parent, replacement)
    original_open = Path.open

    def unavailable(path, *args, **kwargs):
        if path.parent == target.parent and path.name.startswith(f'.{target.name}.'):
            raise PermissionError(errno.EACCES, 'synthetic preparation write unavailable')
        return original_open(path, *args, **kwargs)

    with monkeypatch.context() as failure:
        failure.setattr(Path, 'open', unavailable)
        with pytest.raises((ArchiveError, ReportError)) as error:
            write()
    assert error.value.code == 'ARCHIVE_STORAGE_UNAVAILABLE'
    if retained is None:
        assert not target.exists()
    else:
        assert target.read_bytes() == retained
    write()
    assert target.is_file()


@pytest.mark.parametrize('operation', ['scan', 'stat'])
def test_meeting_directory_io_failure_is_not_corruption(tmp_path, monkeypatch, operation):
    root = tmp_path / 'report-preparations'
    root.mkdir()
    child = root / 'existing-preparation'
    child.mkdir()
    original = os.scandir if operation == 'scan' else Path.stat

    def unavailable(path, *args, **kwargs):
        if Path(path) == root:
            raise PermissionError(errno.EACCES, 'synthetic directory unavailable')
        return original(path, *args, **kwargs)

    with monkeypatch.context() as failure:
        failure.setattr(os if operation == 'scan' else Path,
                        'scandir' if operation == 'scan' else 'stat', unavailable)
        with pytest.raises((ArchiveError, ReportError)) as error:
            _directories(root)
    assert error.value.code == 'ARCHIVE_STORAGE_UNAVAILABLE'
    assert _directories(root) == (child,)


@pytest.mark.parametrize('operation', ['controlled_path', 'inspect_components'])
def test_path_metadata_failure_preserves_storage_error(tmp_path, monkeypatch, operation):
    target = tmp_path / 'record.json'
    target.write_bytes(b'{}')
    original = Path.lstat

    def unavailable(path, *args, **kwargs):
        if path == target:
            raise PermissionError(errno.EACCES, 'synthetic metadata unavailable')
        return original(path, *args, **kwargs)

    with monkeypatch.context() as failure:
        failure.setattr(Path, 'lstat', unavailable)
        with pytest.raises(ArchiveError) as error:
            if operation == 'controlled_path':
                controlled_path(tmp_path, 'record.json')
            else:
                inspect_components(target)
    assert error.value.code == 'ARCHIVE_STORAGE_UNAVAILABLE'
    assert target.read_bytes() == b'{}'


def test_immutable_publication_is_readable_before_staging_cleanup(tmp_path, monkeypatch):
    original_exists = Path.exists
    observations = []

    def observe_cleanup(path):
        if path.parent == tmp_path and path.name.startswith('.record.json.') and path.suffix == '.tmp':
            try:
                observations.append(read_bytes(tmp_path, 'record.json'))
            except ArchiveError as error:
                observations.append(error.code)
        return original_exists(path)

    monkeypatch.setattr(Path, 'exists', observe_cleanup)
    write_bytes(tmp_path, 'record.json', b'complete record', immutable=True)

    assert observations == [b'complete record']
    assert read_bytes(tmp_path, 'record.json') == b'complete record'


def test_immutable_publication_stays_readable_when_staging_cleanup_is_unavailable(tmp_path, monkeypatch):
    original_unlink = Path.unlink

    def unavailable(path, *args, **kwargs):
        if path.parent == tmp_path and path.name.startswith('.record.json.'):
            raise PermissionError(errno.EACCES, 'synthetic staging cleanup unavailable')
        return original_unlink(path, *args, **kwargs)

    with monkeypatch.context() as failure:
        failure.setattr(Path, 'unlink', unavailable)
        write_bytes(tmp_path, 'record.json', b'complete record', immutable=True)

    assert read_bytes(tmp_path, 'record.json') == b'complete record'


def test_immutable_publication_never_overwrites_a_concurrent_winner(tmp_path, monkeypatch):
    from project_management.storage import paths

    original = paths.controlled_path
    injected = False

    def concurrent_writer(root, relative):
        nonlocal injected
        result = original(root, relative)
        if not injected and relative.startswith('.record.json.') and relative.endswith('.tmp'):
            injected = True
            write_bytes(tmp_path, 'record.json', b'concurrent winner', immutable=True)
        return result

    monkeypatch.setattr(paths, 'controlled_path', concurrent_writer)
    with pytest.raises(ArchiveError) as error:
        write_bytes(tmp_path, 'record.json', b'losing record', immutable=True)
    assert error.value.code == 'ARCHIVE_CAPTURE_CONFLICT'
    assert read_bytes(tmp_path, 'record.json') == b'concurrent winner'


@pytest.mark.parametrize('operation', ['write_probe', 'root_scan', 'root_resolve', 'directory_probe', 'usage_probe'])
def test_archive_io_entrypoints_preserve_late_filesystem_errors(tmp_path, monkeypatch, operation):
    from project_management.storage import paths

    target = tmp_path / 'record.json'
    if operation == 'write_probe':
        target.write_bytes(b'original bytes')
        owner, attribute, failed_path = Path, 'exists', target
        invoke = lambda: paths.write_bytes(tmp_path, 'record.json', b'new bytes', immutable=True)
    elif operation == 'root_scan':
        owner, attribute, failed_path = os, 'scandir', tmp_path
        invoke = lambda: paths.ensure_empty_or_identity_root(tmp_path)
    elif operation == 'root_resolve':
        owner, attribute, failed_path = Path, 'resolve', tmp_path
        invoke = lambda: paths.ensure_configured_archive_root(tmp_path)
    elif operation == 'directory_probe':
        owner, attribute, failed_path = Path, 'is_dir', tmp_path
        invoke = lambda: paths.validate_directory(tmp_path)
    else:
        owner, attribute, failed_path = Path, 'exists', tmp_path
        invoke = lambda: paths.tree_usage(tmp_path)
    original = getattr(owner, attribute)

    def unavailable(path, *args, **kwargs):
        if Path(path) == failed_path:
            raise PermissionError(errno.EACCES, 'synthetic late filesystem outage')
        return original(path, *args, **kwargs)

    with monkeypatch.context() as failure:
        failure.setattr(owner, attribute, unavailable)
        with pytest.raises(ArchiveError) as error:
            invoke()
    assert error.value.code == 'ARCHIVE_STORAGE_UNAVAILABLE'
    if operation == 'write_probe':
        assert target.read_bytes() == b'original bytes'
