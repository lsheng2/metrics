import ctypes
import errno
import os
from types import SimpleNamespace

import pytest


def test_native_publish_moves_complete_file_without_an_alias(tmp_path):
    from project_management.storage.atomic_publish import publish_immutable

    source, target = tmp_path / 'staging.tmp', tmp_path / 'record.json'
    source.write_bytes(b'complete record')
    publish_immutable(source, target)
    assert target.read_bytes() == b'complete record'
    assert target.stat().st_nlink == 1
    assert not source.exists()


def test_native_publish_refuses_existing_target_without_changing_either_file(tmp_path):
    from project_management.storage.atomic_publish import publish_immutable

    source, target = tmp_path / 'staging.tmp', tmp_path / 'record.json'
    source.write_bytes(b'new bytes')
    target.write_bytes(b'original bytes')
    with pytest.raises(FileExistsError):
        publish_immutable(source, target)
    assert source.read_bytes() == b'new bytes'
    assert target.read_bytes() == b'original bytes'


@pytest.mark.parametrize('error_code', [errno.EEXIST, errno.EACCES, errno.ENOSYS])
def test_linux_abi_uses_noreplace_and_preserves_native_error(tmp_path, monkeypatch, error_code):
    from project_management.storage import atomic_publish

    source, target = tmp_path / 'staging.tmp', tmp_path / 'record.json'
    source.write_bytes(b'new bytes')
    target.write_bytes(b'original bytes')
    calls = []

    def renameat2(*arguments):
        calls.append(arguments)
        return -1

    monkeypatch.setattr(atomic_publish, 'os', SimpleNamespace(
        name='posix', fsencode=os.fsencode, fspath=os.fspath, strerror=os.strerror,
    ))
    monkeypatch.setattr(atomic_publish, 'sys', SimpleNamespace(platform='linux'))
    monkeypatch.setattr(atomic_publish, 'ctypes', SimpleNamespace(
        CDLL=lambda *args, **kwargs: SimpleNamespace(renameat2=renameat2),
        c_int=ctypes.c_int, c_uint=ctypes.c_uint, c_char_p=ctypes.c_char_p,
        get_errno=lambda: error_code,
    ))
    with pytest.raises(OSError) as error:
        atomic_publish.publish_immutable(source, target)
    assert error.value.errno == error_code
    assert calls == [(-100, os.fsencode(source), -100, os.fsencode(target), 1)]
    assert source.read_bytes() == b'new bytes'
    assert target.read_bytes() == b'original bytes'


def test_linux_missing_noreplace_capability_does_not_fall_back_to_overwrite(tmp_path, monkeypatch):
    from project_management.storage import atomic_publish

    source, target = tmp_path / 'staging.tmp', tmp_path / 'record.json'
    source.write_bytes(b'new bytes')
    target.write_bytes(b'original bytes')
    monkeypatch.setattr(atomic_publish, 'os', SimpleNamespace(name='posix'))
    monkeypatch.setattr(atomic_publish, 'sys', SimpleNamespace(platform='linux'))
    monkeypatch.setattr(atomic_publish, 'ctypes', SimpleNamespace(
        CDLL=lambda *args, **kwargs: SimpleNamespace(),
    ))
    with pytest.raises(OSError) as error:
        atomic_publish.publish_immutable(source, target)
    assert error.value.errno == errno.ENOTSUP
    assert source.read_bytes() == b'new bytes'
    assert target.read_bytes() == b'original bytes'
