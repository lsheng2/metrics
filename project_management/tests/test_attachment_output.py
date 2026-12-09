"""Physical output admission: real owned files, no archive or provider fixture."""

import os
from pathlib import Path
import threading
import pytest

from project_management.app.api import ProjectError


def writer():
    from project_management.management import _attachment_file
    return _attachment_file._publish_bytes


def test_output_is_exclusive_and_keeps_foreign_existing_file(tmp_path):
    publish = writer()
    path = tmp_path / 'chosen.bin'
    publish(str(path), b'\x00original\xff', lambda: None)
    assert path.read_bytes() == b'\x00original\xff'
    with pytest.raises(ProjectError) as denied:
        publish(str(path), b'replacement', lambda: None)
    assert denied.value.code == 'INPUT_ATTACHMENT_OUTPUT_EXISTS'
    assert path.read_bytes() == b'\x00original\xff'


@pytest.mark.parametrize('kind', ['traversal', 'hardlink', 'symlink', 'parent-symlink', 'unc'])
def test_output_refuses_nonphysical_or_ambiguous_destination(tmp_path, kind):
    publish = writer()
    original = tmp_path / 'original.bin'
    original.write_bytes(b'foreign')
    path = tmp_path / 'chosen.bin'
    if kind == 'traversal':
        path = tmp_path / '..' / 'escape.bin'
    elif kind == 'unc':
        path = Path(r'\\foreign.example.test\share\output.bin')
    elif kind == 'hardlink':
        os.link(original, path)
    else:
        # Symlink creation is an owned filesystem operation, never a shared link.
        try:
            if kind == 'symlink':
                path.symlink_to(original)
            else:
                path.symlink_to(tmp_path, target_is_directory=True)
                path = path / 'nested.bin'
        except OSError:
            pytest.skip('Owned symlink creation is unavailable on this installation')
    with pytest.raises(ProjectError) as denied:
        publish(str(path), b'not permitted', lambda: None)
    assert denied.value.code == 'INPUT_ATTACHMENT_OUTPUT_UNSAFE'
    assert original.read_bytes() == b'foreign'


@pytest.mark.parametrize('phase', ['before', 'after'])
def test_publication_denial_removes_only_owned_output(tmp_path, phase):
    publish = writer()
    from project_management.app.api.supplemental_inputs import InputGrantError
    target = tmp_path / 'output.bin'
    foreign = tmp_path / 'unrelated.bin'
    foreign.write_bytes(b'keep')
    calls = []

    def recheck():
        calls.append(True)
        if len(calls) == (1 if phase == 'before' else 2):
            raise InputGrantError('INPUT_GRANT_REVOKED')

    with pytest.raises(ProjectError) as denied:
        publish(str(target), b'body', recheck)
    assert denied.value.code == 'INPUT_GRANT_REVOKED'
    assert not target.exists() and foreign.read_bytes() == b'keep'
    assert sorted(p.name for p in tmp_path.iterdir()) == ['unrelated.bin']


def test_interrupted_output_cleans_owned_partial_only(tmp_path, monkeypatch):
    from project_management.management import _attachment_file as module
    original = module.NativeLeaf.write
    calls = []

    def interrupted(leaf, data):
        if calls:
            raise OSError('Synthetic output interruption')
        calls.append(True)
        return original(leaf, data[:2])

    monkeypatch.setattr(module.NativeLeaf, 'write', interrupted)
    with pytest.raises(ProjectError) as denied:
        module._publish_bytes(str(tmp_path / 'output.bin'), b'payload', lambda: None)
    assert denied.value.code == 'INPUT_ATTACHMENT_OUTPUT_UNSAFE'
    assert list(tmp_path.iterdir()) == []


def test_racing_existing_target_is_never_overwritten_or_cleaned(tmp_path, monkeypatch):
    from project_management.management import _attachment_file as module
    original = module.NativeLeaf.publish
    path = tmp_path / 'chosen.bin'

    def collision(leaf, target):
        target.write_bytes(b'foreign winner')
        original(leaf, target)

    monkeypatch.setattr(module.NativeLeaf, 'publish', collision)
    with pytest.raises(ProjectError) as denied:
        module._publish_bytes(str(path), b'our body', lambda: None)
    assert denied.value.code == 'INPUT_ATTACHMENT_OUTPUT_EXISTS'
    assert path.read_bytes() == b'foreign winner'
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize('attack', ['leaf', 'parent'])
def test_native_lease_blocks_replacement_at_failure_cleanup(tmp_path, monkeypatch, attack):
    """Rendezvous at cleanup entry, not at the retired Path.unlink scheduling hook."""
    from project_management.management import _attachment_file as module
    from project_management.app.api.supplemental_inputs import InputGrantError

    directory = tmp_path / 'destination'
    directory.mkdir()
    target = directory / 'chosen.bin'
    independent = tmp_path / 'independent.bin'
    independent.write_bytes(b'independent data must survive')
    foreign_directory = tmp_path / 'foreign'
    foreign_directory.mkdir()
    (foreign_directory / 'chosen.bin').write_bytes(b'foreign directory data')
    displaced = tmp_path / ('displaced.bin' if attack == 'leaf' else 'displaced-directory')
    start, done = threading.Event(), threading.Event()
    outcomes, errors, cleanup_calls = [], [], []
    original_cleanup = module._cleanup

    def compete():
        try:
            assert start.wait(5), 'cleanup entry was not reached'
            try:
                os.rename(target if attack == 'leaf' else directory, displaced)
                os.rename(independent if attack == 'leaf' else foreign_directory,
                          target if attack == 'leaf' else directory)
                outcomes.append('replaced')
            except PermissionError as error:
                assert error.winerror in (5, 32), error
                outcomes.append('blocked')
        except BaseException as error:
            errors.append(error)
        finally:
            done.set()

    def cleanup(*args, **kwargs):
        if not cleanup_calls:
            cleanup_calls.append(True)
            start.set()
            assert done.wait(5), 'owned competitor did not finish'
        return original_cleanup(*args, **kwargs)

    calls = []

    def authority():
        calls.append(True)
        if len(calls) == 2:
            raise InputGrantError('INPUT_GRANT_REVOKED')

    monkeypatch.setattr(module, '_cleanup', cleanup)
    worker = threading.Thread(target=compete, name='owned-output-cleanup-competitor')
    worker.start()
    try:
        with pytest.raises(ProjectError) as denied:
            module._publish_bytes(str(target), b'owned attachment body', authority)
        assert denied.value.code == 'INPUT_GRANT_REVOKED'
    finally:
        start.set()
        worker.join(6)
    assert not worker.is_alive() and not errors
    assert outcomes == ['blocked'], 'replacement must be denied while original leaf and parents are held'
    assert not displaced.exists() and not target.exists()
    assert independent.read_bytes() == b'independent data must survive'
    assert (foreign_directory / 'chosen.bin').read_bytes() == b'foreign directory data'
    assert list(directory.iterdir()) == []


def test_one_native_handle_owns_write_rename_delete_and_close(tmp_path, monkeypatch):
    import ctypes
    from ctypes import wintypes
    from project_management.management import _attachment_file as module
    from project_management.app.api.supplemental_inputs import InputGrantError

    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    query = kernel.GetHandleInformation
    query.argtypes, query.restype = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)], wintypes.BOOL
    events, closed = [], []
    for name in ('_validate', 'write', 'flush', '_set_information', 'close'):
        original = getattr(module.NativeLeaf, name)

        def observe(leaf, *args, _name=name, _original=original):
            handle = leaf._handle
            events.append((_name, handle, args[0] if _name == '_set_information' else None))
            result = _original(leaf, *args)
            if _name == 'close' and handle is not None:
                flags = wintypes.DWORD()
                assert not query(handle, ctypes.byref(flags)) and ctypes.get_last_error() == 6
                closed.append(handle)
            return result

        monkeypatch.setattr(module.NativeLeaf, name, observe)

    def no_path_delete(*args, **kwargs):
        pytest.fail('A pathname must not confer cleanup authority')

    monkeypatch.setattr(Path, 'unlink', no_path_delete)
    calls = []

    def authority():
        calls.append(True)
        if len(calls) == 2:
            raise InputGrantError('INPUT_GRANT_REVOKED')

    with pytest.raises(ProjectError):
        module._publish_bytes(str(tmp_path / 'chosen.bin'), b'\x00original\xff', authority)
    assert len({handle for _, handle, _ in events}) == 1
    assert [kind for name, _, kind in events if name == '_set_information'] == [3, 4]
    assert len(closed) == 1 and list(tmp_path.iterdir()) == []


@pytest.mark.parametrize('fault', ['acquisition-query', 'flush', 'close'])
def test_native_failure_cleans_only_creation_handle_and_surfaces_error(tmp_path, monkeypatch, fault):
    import ctypes
    from project_management.management import _attachment_file as module
    foreign = tmp_path / 'independent.bin'
    foreign.write_bytes(b'keep')
    method = {'acquisition-query': '_validate', 'flush': 'flush', 'close': 'close'}[fault]
    original = getattr(module.NativeLeaf, method)
    calls = []

    def failure(leaf):
        if not calls:
            calls.append(leaf._handle)
            if fault == 'close':
                # External Win32 failure returns zero without releasing this owned handle.
                close = leaf._api.CloseHandle

                def failed_close(handle):
                    assert handle == leaf._handle
                    ctypes.set_last_error(5)
                    return 0

                leaf._api.CloseHandle = failed_close
                try:
                    return original(leaf)
                finally:
                    leaf._api.CloseHandle = close
            raise OSError('Synthetic native acquisition/flush failure')
        return original(leaf)

    monkeypatch.setattr(module.NativeLeaf, method, failure)
    with pytest.raises(ProjectError) as denied:
        module._publish_bytes(str(tmp_path / 'chosen.bin'), b'owned bytes', lambda: None)
    assert denied.value.code == 'INPUT_ATTACHMENT_OUTPUT_UNSAFE'
    assert calls and list(tmp_path.iterdir()) == [foreign] and foreign.read_bytes() == b'keep'


def test_failed_exclusive_acquisition_never_cleans_an_existing_temporary_name(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from project_management.management import _attachment_file as module
    foreign = tmp_path / '.chosen.bin.collision.tmp'
    foreign.write_bytes(b'independent')
    monkeypatch.setattr(module, 'uuid4', lambda: SimpleNamespace(hex='collision'))
    with pytest.raises(ProjectError) as denied:
        module._publish_bytes(str(tmp_path / 'chosen.bin'), b'body', lambda: None)
    assert denied.value.code == 'INPUT_ATTACHMENT_OUTPUT_UNSAFE'
    assert foreign.read_bytes() == b'independent' and list(tmp_path.iterdir()) == [foreign]


def test_normal_native_output_does_not_leak_process_handles(tmp_path):
    import ctypes
    from ctypes import wintypes
    publish = writer()
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    current = kernel.GetCurrentProcess
    current.argtypes, current.restype = [], wintypes.HANDLE
    count = kernel.GetProcessHandleCount
    count.argtypes, count.restype = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)], wintypes.BOOL

    def handles():
        value = wintypes.DWORD()
        assert count(current(), ctypes.byref(value))
        return value.value

    publish(str(tmp_path / 'warm.bin'), b'warm', lambda: None)
    before = handles()
    for number in range(8):
        path = tmp_path / f'output-{number}.bin'
        publish(str(path), b'\x00exact\xff\r\n', lambda: None)
        assert path.read_bytes() == b'\x00exact\xff\r\n'
    assert handles() == before
