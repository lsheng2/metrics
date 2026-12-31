"""Pure file-read seam tests: no Django/protection authority is fabricated."""
from dataclasses import replace
from pathlib import Path

import pytest

from project_management.app.domain.captures import ArchiveError
from project_management.storage.objects import ObjectStore


def test_reference_size_cannot_read_a_larger_object_before_integrity_refusal(tmp_path, monkeypatch):
    store = ObjectStore(tmp_path, 4096)
    reference = store.put(b'x' * 1024, 'application/octet-stream', 'synthetic', 'page')
    original = Path.open
    reads = []

    def observe(path, mode='r', *args, **kwargs):
        if mode == 'rb':
            reads.append(str(path))
        return original(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', observe)
    with pytest.raises(ArchiveError) as denied:
        store.read(replace(reference, size_bytes=1))
    assert denied.value.code == 'ARCHIVE_RAW_PAGE_INTEGRITY_FAILED'
    assert reads == [], 'Forged small reference must not trigger a whole-object read'


def test_valid_retained_object_over_current_limit_is_quota_before_io(tmp_path, monkeypatch):
    payload = b'x' * 20000
    reference = ObjectStore(tmp_path, 32768).put(payload, 'application/octet-stream', 'synthetic', 'page')
    reads = []
    original = Path.open

    def observe(path, mode='r', *args, **kwargs):
        if mode == 'rb':
            reads.append(str(path))
        return original(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', observe)
    with pytest.raises(ArchiveError) as denied:
        ObjectStore(tmp_path, 8192).read(reference)
    assert denied.value.code == 'ARCHIVE_QUOTA_EXCEEDED'
    assert reads == [], 'A lower current quota must refuse before reading retained bytes'


@pytest.mark.parametrize('size', [True, -1, 1.0, '20'])
def test_malformed_object_size_remains_integrity_failure_before_io(tmp_path, monkeypatch, size):
    store = ObjectStore(tmp_path, 4096)
    reference = store.put(b'valid object', 'application/octet-stream', 'synthetic', 'page')

    def unexpected_read(*args, **kwargs):
        pytest.fail('Malformed reference must not reach the file-read boundary')

    monkeypatch.setattr('project_management.storage.objects.read_bytes', unexpected_read)
    with pytest.raises(ArchiveError) as denied:
        store.read(replace(reference, size_bytes=size))
    assert denied.value.code == 'ARCHIVE_RAW_PAGE_INTEGRITY_FAILED'


def test_exact_current_object_quota_keeps_verified_read_available(tmp_path):
    payload = b'x' * 8192
    reference = ObjectStore(tmp_path, 32768).put(payload, 'application/octet-stream', 'synthetic', 'page')
    assert ObjectStore(tmp_path, 8192).read(reference) == payload


def test_read_port_is_optional_shared_and_reset_after_exception(tmp_path):
    from project_management.storage.read_port import using_read_port

    store = ObjectStore(tmp_path, 4096)
    reference = store.put(b'unchanged ordinary bytes', 'application/octet-stream', 'synthetic', 'page')
    calls = []

    class RefusingPort:
        def read(self, path, *, limit, expected_size):
            calls.append((path, limit, expected_size))
            raise RuntimeError('owned read port')

    with pytest.raises(RuntimeError, match='owned read port'):
        with using_read_port(RefusingPort()):
            ObjectStore(tmp_path, 4096).read(reference)
    assert len(calls) == 1 and calls[0][2] == reference.size_bytes
    assert store.read(reference) == b'unchanged ordinary bytes'


def test_repository_read_map_cannot_drop_the_callers_read_port(tmp_path):
    from project_management.storage.read_port import using_read_port
    from project_management.storage.read_workers import ordered_read_map

    store = ObjectStore(tmp_path, 4096)
    reference = store.put(b'bounded mapped payload', 'application/octet-stream', 'synthetic', 'page')

    class RefusingPort:
        def read(self, path, *, limit, expected_size):
            raise RuntimeError('held caller read budget')

    with using_read_port(RefusingPort()):
        with pytest.raises(RuntimeError, match='held caller read budget'):
            with ordered_read_map(store.read, (reference, reference), lambda: None) as values:
                tuple(values)
    with ordered_read_map(store.read, (reference, reference), lambda: None) as values:
        assert tuple(values) == (b'bounded mapped payload', b'bounded mapped payload')
