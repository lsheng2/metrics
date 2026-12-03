"""Read-only ABI boundaries; no operating-system query or process is performed."""

import ctypes
import struct

import pytest

from service_lifecycle_engine import _windows_job_snapshot as subject


def wire(monkeypatch, expected_class, payload, *, succeeded=True, error=0, written=None):
    handle = object()

    def query(actual_handle, information_class, buffer):
        assert actual_handle is handle
        assert information_class == expected_class
        assert len(payload) <= ctypes.sizeof(buffer)
        ctypes.memmove(buffer, payload, len(payload))
        return succeeded, error, len(payload) if written is None else written

    monkeypatch.setattr(subject, "_query_information", query)
    return handle


def test_member_query_decodes_only_the_initialized_native_output(monkeypatch):
    pointer_format = "Q" if ctypes.sizeof(ctypes.c_void_p) == 8 else "I"
    handle = wire(monkeypatch, 3, struct.pack("<II" + pointer_format * 2, 2, 2, 401, 402))
    assert subject._query_page(handle, 8) == (2, 2, (401, 402))


def test_accounting_uses_active_not_total_or_terminated_processes(monkeypatch):
    handle = wire(monkeypatch, 1, struct.pack("<qqqqIIII", 0, 0, 0, 0, 0, 37, 1, 36))
    assert subject._query_active_count(handle) == 1


@pytest.mark.parametrize("reader,information_class", [
    (lambda handle: subject._query_page(handle, 8), 3),
    (lambda handle: subject._query_active_count(handle), 1),
])
def test_failed_query_cannot_promote_zero_allocation_to_empty(
    monkeypatch, reader, information_class,
):
    handle = wire(monkeypatch, information_class, b"", succeeded=False, error=5, written=0)
    with pytest.raises(OSError):
        reader(handle)


def test_success_without_initialized_header_is_not_empty(monkeypatch):
    handle = wire(monkeypatch, 3, b"", written=0)
    with pytest.raises(ValueError):
        subject._query_page(handle, 8)


@pytest.mark.parametrize("handle", [None, 0, -1, True])
def test_query_never_substitutes_an_ambient_job_for_missing_authority(monkeypatch, handle):
    def forbidden():
        pytest.fail("Invalid Job authority reached the native query")

    monkeypatch.setattr(subject, "_query_function", forbidden)
    with pytest.raises(ValueError):
        subject._query_information(handle, 3, ctypes.create_string_buffer(16))
