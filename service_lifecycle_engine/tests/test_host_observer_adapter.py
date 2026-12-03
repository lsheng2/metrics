"""Raw kernel doubles only: never attach the pytest process to a real Job."""
import ctypes
from importlib import import_module
from time import monotonic

import pytest


class Kernel:
    def __init__(self):
        self.events = []
        self.fault = None
        self.close_failures = set()

    def CreateJobObjectW(self, security, name):
        assert security is None and name is None
        self.events.append(("create",))
        return 100

    def SetHandleInformation(self, handle, mask, flags):
        self.events.append(("inherit", handle, mask, flags))
        return 1

    def GetCurrentProcess(self):
        return -1

    def GetCurrentProcessId(self):
        return 42

    def AssignProcessToJobObject(self, job, process):
        self.events.append(("assign", job, process))
        if self.fault:
            raise self.fault
        return 1

    def DuplicateHandle(self, source, handle, target, out, access, inherit, flags):
        assert (source, handle, target, access, inherit, flags) == (-1, 100, -1, 4, False, 0)
        out._obj.value = 101
        self.events.append(("query-only",))
        if self.fault:
            raise self.fault
        return 1

    def CloseHandle(self, handle):
        self.events.append(("close", handle))
        if handle in self.close_failures:
            self.close_failures.remove(handle)
            raise OSError("synthetic close denied")
        return 1


def adapter(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Real Windows IO is forbidden")

    monkeypatch.setattr(ctypes, "WinDLL", forbidden)
    native = import_module("service_lifecycle_engine._host_job")
    kernel = Kernel()
    monkeypatch.setattr(native.win, "_kernel", lambda: kernel)
    return native, kernel


def test_self_job_retains_only_query_handle_and_never_kill_on_close(monkeypatch):
    native, kernel = adapter(monkeypatch)
    observer = native.enter()
    assert ("assign", 100, -1) in kernel.events
    assert ("close", 100) in kernel.events
    assert observer._native.query.value == 101
    assert observer._self_pid == 42
    assert all(not hasattr(observer, name) for name in ("launch", "seal", "abort", "from_pid"))
    observer.close()
    observer.close()
    assert kernel.events.count(("close", 101)) == 1


def test_snapshot_preserves_self_interval_and_uses_existing_decoder(monkeypatch):
    native, kernel = adapter(monkeypatch)
    observer = native.enter()
    query = import_module("service_lifecycle_engine._windows_job_snapshot")
    monkeypatch.setattr(query, "_query_page", lambda handle, capacity: (1, 1, (42,)))
    monkeypatch.setattr(query, "_query_active_count", lambda handle: 1)
    first = observer.snapshot(deadline=monotonic() + 10, phase="observe")
    last = observer.snapshot(deadline=monotonic() + 10, phase="final")
    assert first.complete and first.state == "complete-empty"
    assert first.member_pids == (42,) and first.role == "host"
    assert first.coverage_start == last.coverage_start <= first.observed_from
    assert first.scope_id == last.scope_id and last.phase == "final"
    monkeypatch.setattr(query, "_query_page", lambda handle, capacity: (0, 0, ()))
    assert observer.snapshot(deadline=monotonic() + 10, phase="final").state == "unknown"
    observer.close()


@pytest.mark.parametrize("fault", [KeyboardInterrupt(), MemoryError("allocation")])
def test_admission_interrupt_closes_owned_job_then_reraises(monkeypatch, fault):
    native, kernel = adapter(monkeypatch)
    kernel.fault = fault
    with pytest.raises(type(fault)) as caught:
        native.enter()
    assert caught.value is fault
    assert ("close", 100) in kernel.events


def test_duplicate_output_retained_before_native_failure(monkeypatch):
    native, kernel = adapter(monkeypatch)
    original = kernel.DuplicateHandle

    def interrupted(*args):
        kernel.fault = KeyboardInterrupt()
        return original(*args)

    monkeypatch.setattr(kernel, "DuplicateHandle", interrupted)
    with pytest.raises(KeyboardInterrupt):
        native.enter()
    assert ("close", 100) in kernel.events
    assert ("close", 101) in kernel.events


def test_close_failure_retries_but_cannot_restore_operations(monkeypatch):
    native, kernel = adapter(monkeypatch)
    observer = native.enter()
    kernel.close_failures.add(101)
    with pytest.raises(BaseExceptionGroup):
        observer.close()
    api = import_module("service_lifecycle_engine")
    with pytest.raises(api.ScopeStateError):
        observer.snapshot(deadline=monotonic() + 10, phase="final")
    observer.close()
    assert kernel.events.count(("close", 101)) == 2


def test_query_exception_returns_unknown_not_empty(monkeypatch):
    native, kernel = adapter(monkeypatch)
    observer = native.enter()
    subject = import_module("service_lifecycle_engine._host_observer")

    def denied(*args, **kwargs):
        raise PermissionError("query unavailable")

    monkeypatch.setattr(subject.query, "read_job_snapshot", denied)
    result = observer.snapshot(deadline=monotonic() + 10, phase="final")
    assert result.state == "unknown" and not result.complete and result.errors
    observer.close()


def test_allocation_failure_before_native_has_no_acquisitions(monkeypatch):
    native, kernel = adapter(monkeypatch)
    original = native.win.Resources.add
    count = 0

    def fail(resources, handle=None):
        nonlocal count
        count += 1
        if count == 2:
            raise MemoryError("output slot allocation")
        return original(resources, handle)

    monkeypatch.setattr(native.win.Resources, "add", fail)
    with pytest.raises(MemoryError):
        native.enter()
    assert kernel.events == []


def test_admission_error_retains_failed_releases_for_owned_retry(monkeypatch):
    native, kernel = adapter(monkeypatch)
    fault = PermissionError("admission denied")
    kernel.fault = fault
    kernel.close_failures.add(100)
    with pytest.raises(PermissionError) as caught:
        native.enter()
    assert caught.value is fault
    assert caught.value._host_resources.close() == []
    assert kernel.events.count(("close", 100)) == 2
