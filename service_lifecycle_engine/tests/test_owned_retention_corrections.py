"""B3 review regressions: only raw Win32 fakes, never native workloads."""
import ctypes
from importlib import import_module

import pytest

from service_lifecycle_engine.tests.test_owned_windows_adapter import wired


def public_scope(monkeypatch):
    api, adapter, kernel, spec = wired(monkeypatch)
    ownership = import_module("service_lifecycle_engine._ownership")
    query = import_module("service_lifecycle_engine._windows_job_snapshot")
    monkeypatch.setattr(ownership, "_io", adapter)
    monkeypatch.setattr(ownership, "_monotonic", lambda: 10.)
    monkeypatch.setattr(query, "_monotonic", lambda: 10.)
    monkeypatch.setattr(query, "_query_page", lambda *args: (0, 0, ()))
    monkeypatch.setattr(query, "_query_active_count", lambda *args: 0)
    return api, api.WorkloadScope.open(), adapter, kernel, spec


def test_public_close_retries_failed_job_release_but_never_reenables_ops(monkeypatch):
    api, scope, _, kernel, spec = public_scope(monkeypatch)
    root = scope.launch(spec)
    close = kernel.CloseHandle
    job_attempts = []

    def fail_first_job(handle):
        if handle == 100:
            job_attempts.append(handle)
            if len(job_attempts) == 1:
                ctypes.set_last_error(5)
                return False
        return close(handle)

    monkeypatch.setattr(kernel, "CloseHandle", fail_first_job)
    with pytest.raises(ExceptionGroup) as failure:
        scope.close()
    assert "release failed" in str(failure.value.exceptions[-1])
    for operation in (root.poll, scope.seal, lambda: scope.launch(spec)):
        with pytest.raises(api.ScopeStateError, match="closed"):
            operation()
    scope.close()
    assert job_attempts == [100, 100] and 100 in kernel.closed
    scope.close()
    assert job_attempts == [100, 100]
    assert kernel.closed.count(200) == 1


@pytest.mark.parametrize("phase", ["attribute-release", "create-return"])
@pytest.mark.parametrize("interrupt_type", [KeyboardInterrupt, SystemExit])
def test_interruption_retains_creation_handles_cleans_transients_and_sticks(
        monkeypatch, phase, interrupt_type):
    api, scope, _, kernel, spec = public_scope(monkeypatch)
    earlier = scope.launch(spec)
    interruption = interrupt_type("owned creation interrupted")
    original_delete = kernel.DeleteProcThreadAttributeList
    original_create = kernel.CreateProcessW
    transient_start = kernel.next_handle

    def interrupted_delete(buffer):
        raise interruption

    def interrupted_create(*args):
        original_create(*args)
        raise interruption

    monkeypatch.setattr(kernel, "DeleteProcThreadAttributeList", interrupted_delete)
    if phase == "create-return":
        monkeypatch.setattr(kernel, "CreateProcessW", interrupted_create)
    with pytest.raises(interrupt_type) as caught:
        scope.launch(spec)
    assert caught.value is interruption
    assert len(scope._native.roots) == 2
    assert scope._native.roots[-1].handle == 200
    assert set(range(transient_start + 1, kernel.next_handle + 1)) <= set(kernel.closed)
    assert kernel.closed.count(201) == 2
    with pytest.raises(api.ScopeStateError, match="sealed"):
        scope.launch(spec)
    monkeypatch.setattr(kernel, "DeleteProcThreadAttributeList", original_delete)
    monkeypatch.setattr(kernel, "CreateProcessW", original_create)
    assert scope.abort("test-cleanup", deadline=11).cleanup_complete
    result = scope.normal_result(earlier, deadline=11)
    assert not result.normal and "admission_interrupted" in result.errors
    scope.close()
    assert kernel.closed.count(200) == 2 and kernel.closed[-1] == 100


def test_stdio_registration_failure_cannot_orphan_acquired_handle(monkeypatch):
    _, adapter, kernel, spec = wired(monkeypatch)
    native = import_module("service_lifecycle_engine._owned_win32")
    job = adapter.open_workload("windows-job-v1")
    original = native.Resources.add

    def fail_registration(resources, handle):
        if handle == 301:
            raise MemoryError("stdio registration")
        return original(resources, handle)

    monkeypatch.setattr(native.Resources, "add", fail_registration)
    try:
        adapter.launch(job, spec)
    except (MemoryError, RuntimeError):
        pass
    adapter.close_scope(job)
    assert kernel.next_handle < 301 or 301 in kernel.closed


@pytest.mark.parametrize("owner", ["adapter", "facade"])
def test_root_registration_is_reserved_before_native_create(monkeypatch, owner):
    _, scope, _, kernel, spec = public_scope(monkeypatch)

    class NoLateAppend(list):
        def append(self, value):
            if "create" in kernel.events:
                raise MemoryError("late root registration")
            return super().append(value)

    if owner == "adapter":
        scope._native.roots = NoLateAppend()
    else:
        scope._roots = NoLateAppend()
    failure = None
    try:
        root = scope.launch(spec)
    except MemoryError as error:
        failure = error
    scope.close()
    assert 200 in kernel.closed, "creation handle lost across allocating transfer"
    assert failure is None, "registration must be reserved before target execution"
    assert root._native.handle == 200


def test_native_output_storage_is_owned_when_create_is_entered(monkeypatch):
    _, scope, _, kernel, spec = public_scope(monkeypatch)
    original = kernel.CreateProcessW
    native = import_module("service_lifecycle_engine._owned_win32")

    def inspect_owner(*args):
        assert len(scope._native.roots) == 1, "owner must retain record before native IO"
        record = scope._native.roots[0]
        actual = ctypes.cast(args[-1], ctypes.POINTER(native.PROCESS_INFORMATION)).contents
        assert ctypes.addressof(record.information) == ctypes.addressof(actual)
        return original(*args)

    monkeypatch.setattr(kernel, "CreateProcessW", inspect_owner)
    scope.launch(spec)
    scope.close()


@pytest.mark.parametrize("owner", ["adapter", "facade"])
def test_failed_registry_reservation_prevents_all_child_acquisition(monkeypatch, owner):
    api, scope, _, kernel, spec = public_scope(monkeypatch)

    class NoGrowth(list):
        def append(self, value):
            raise MemoryError("registry reservation refused")

    if owner == "adapter":
        scope._native.roots = NoGrowth()
    else:
        scope._roots = NoGrowth()
    with pytest.raises((api.AdmissionError, MemoryError)):
        scope.launch(spec)
    assert "create" not in kernel.events and kernel.next_handle == 300
    scope.close()
    assert kernel.closed == [100]


@pytest.mark.parametrize("failing_slot", [1, 2, 3])
def test_stdio_slot_reservation_failure_releases_prior_acquisitions(monkeypatch, failing_slot):
    api, scope, _, kernel, spec = public_scope(monkeypatch)
    native = import_module("service_lifecycle_engine._owned_win32")
    original = native.Resources.add
    reservations = []

    def reserve(resources, handle):
        reservations.append(handle)
        if len(reservations) == failing_slot:
            raise MemoryError("stdio slot reservation refused")
        return original(resources, handle)

    monkeypatch.setattr(native.Resources, "add", reserve)
    with pytest.raises(api.AdmissionError):
        scope.launch(spec)
    assert kernel.next_handle == 300 + failing_slot - 1
    assert set(kernel.closed) == set(range(301, 300 + failing_slot))
    assert "create" not in kernel.events
    scope.close()
    assert kernel.closed[-1] == 100


def test_close_interruption_attempts_job_release_then_allows_retry(monkeypatch):
    _, scope, _, kernel, spec = public_scope(monkeypatch)
    scope.launch(spec)
    close = kernel.CloseHandle
    interruption = KeyboardInterrupt("root release interrupted")

    def interrupt_root(handle):
        if handle == 200:
            raise interruption
        return close(handle)

    monkeypatch.setattr(kernel, "CloseHandle", interrupt_root)
    with pytest.raises(KeyboardInterrupt) as caught:
        scope.close()
    assert caught.value is interruption and 100 in kernel.closed
    monkeypatch.setattr(kernel, "CloseHandle", close)
    scope.close()
    assert 200 in kernel.closed and kernel.closed.count(100) == 1
    before = list(kernel.closed)
    scope.close()
    assert kernel.closed == before
