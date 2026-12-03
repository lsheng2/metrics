"""Real adapter with only raw kernel calls replaced; native execution forbidden."""
import ctypes
from importlib import import_module
from pathlib import Path

import pytest


def wired(monkeypatch):
    api = import_module("service_lifecycle_engine")
    native = import_module("service_lifecycle_engine._owned_win32")
    adapter = import_module("service_lifecycle_engine._windows_job")
    from service_lifecycle_engine.tests.owned_kernel_fake import Kernel
    kernel = Kernel(native)
    monkeypatch.setattr(native, "_kernel", lambda: kernel)
    monkeypatch.setattr(adapter, "_monotonic", lambda: 10.)
    spec = api.LaunchSpec(("worker", "space arg"), Path("C:/owned"),
                          (("Z", "last"), ("A", "first")), api.StdioSpec())
    return api, adapter, kernel, spec


@pytest.mark.xfail(reason="OWN-NONINTERACTIVE pending")
def test_atomic_job_attributes_complete_environment_and_exact_stdio(monkeypatch):
    _, adapter, kernel, spec = wired(monkeypatch)
    job = adapter.open_workload("windows-job-v1")
    root = adapter.launch(job, spec)
    assert kernel.attributes[0x2000D] == (100,)
    stdio = kernel.attributes[0x20002]
    assert len(stdio) == 3 and len(set(stdio)) == 3
    assert not {100, 200, 201} & set(stdio)
    assert kernel.environment == "A=first\0Z=last\0\0"
    assert kernel.flags == 0x08080400  # Headless + extended startup + Unicode environment.
    assert kernel.startup.StartupInfo.dwFlags == 0x100
    assert set(kernel.closed) == set(stdio) | {201}
    assert ("noninherit", 100) in kernel.events
    adapter.close_root(root)
    adapter.close_scope(job)
    assert kernel.closed[-2:] == [200, 100]


@pytest.mark.parametrize("failure,phase", [
    ("file", "stdio"), ("duplicate", "stdio"), ("initialize", "attributes"),
    ("attributes", "attributes"), ("create", "create"),
])
def test_precreation_failures_preserve_native_error_and_close_copies(monkeypatch, failure, phase):
    api, adapter, kernel, spec = wired(monkeypatch)
    job = adapter.open_workload("windows-job-v1")
    kernel.failure = failure
    with pytest.raises(api.AdmissionError) as caught:
        adapter.launch(job, spec)
    assert caught.value.native_error == 5 and caught.value.phase == phase
    assert 200 not in kernel.closed
    assert set(kernel.closed) == set(range(301, kernel.next_handle + 1))
    kernel.failure = None
    root = adapter.launch(job, spec)
    adapter.close_root(root)
    adapter.close_scope(job)


def test_invalid_job_reaches_native_attribute_call(monkeypatch):
    api, adapter, kernel, spec = wired(monkeypatch)
    original = kernel.UpdateProcThreadAttribute

    def invalid(*args):
        result = original(*args)
        if args[2] == 0x2000D:
            ctypes.set_last_error(6)
            return False
        return result

    monkeypatch.setattr(kernel, "UpdateProcThreadAttribute", invalid)
    with pytest.raises(OSError) as caught:
        adapter._create_process(spec, job_handle=-1)
    assert caught.value.winerror == 6
    assert kernel.attributes[0x2000D] == (ctypes.c_void_p(-1).value,)
    assert "create" not in kernel.events


def test_post_create_cleanup_failure_retains_authority_until_close(monkeypatch):
    api, adapter, kernel, spec = wired(monkeypatch)
    job = adapter.open_workload("windows-job-v1")
    kernel.failure = "close"
    with pytest.raises(api.AdmissionError) as caught:
        adapter.launch(job, spec)
    assert caught.value.phase == "cleanup"
    assert caught.value.code == "post_creation_cleanup_failed"
    assert "create" in kernel.events and 200 not in kernel.closed
    kernel.failure = None
    adapter.close_scope(job)
    assert 200 in kernel.closed and kernel.closed[-1] == 100


@pytest.mark.parametrize("failure", ["job", "limits", "noninherit"])
def test_job_open_failures_never_create_process(monkeypatch, failure):
    api, adapter, kernel, _ = wired(monkeypatch)
    kernel.failure = failure
    with pytest.raises(api.ScopeOpenError):
        adapter.open_workload("windows-job-v1")
    assert "create" not in kernel.events
    assert kernel.closed == ([] if failure == "job" else [100])


def test_wait_uses_original_handle_unsigned_status_and_deadline(monkeypatch):
    _, adapter, kernel, spec = wired(monkeypatch)
    job = adapter.open_workload("windows-job-v1")
    root = adapter.launch(job, spec)
    kernel.exit_code = 0xC000013A
    assert adapter.poll(root).exit.code == 0xC000013A
    # STILL_ACTIVE (259) may itself be an exit code; wait state, not code, decides.
    kernel.exit_code = 259
    assert adapter.poll(root).state == "exited"
    kernel.wait_status = 258
    assert adapter.wait(root, 10.25).state == "timeout"
    assert kernel.events[-1] == ("wait", 250)
    kernel.failure = "wait"
    assert adapter.poll(root).state == "unknown"
    adapter.close_scope(job)


def test_stopfile_payload_once_binding_and_existing_endpoint_refusal(monkeypatch, tmp_path):
    api, adapter, kernel, spec = wired(monkeypatch)
    job = adapter.open_workload("windows-job-v1")
    path = tmp_path / "stop"
    protocol = api.StopFile(path)
    spec = api.LaunchSpec(spec.argv, spec.cwd, spec.environment, spec.stdio, protocol)
    root = adapter.launch(job, spec)
    kernel.wait_status = 258
    result = adapter.request_stop(root, protocol, "normal", 11)
    assert result.state == "requested" and path.read_text(encoding="utf-8") == "10.0"
    assert adapter.request_stop(root, protocol, "again", 11).state == "requested"
    with pytest.raises(api.AdmissionError):
        adapter.launch(job, spec)
    adapter.close_scope(job)


def test_abort_separates_request_native_failure_and_cleanup_proof(monkeypatch):
    _, adapter, kernel, _ = wired(monkeypatch)
    query = import_module("service_lifecycle_engine._windows_job_snapshot")
    monkeypatch.setattr(query, "_query_page", lambda handle, size: (0, 0, ()))
    monkeypatch.setattr(query, "_query_active_count", lambda handle: 0)
    monkeypatch.setattr(query, "_monotonic", lambda: 10.)
    job = adapter.open_workload("windows-job-v1")
    result = adapter.abort(job, "cleanup", 11)
    assert result.requested and result.cleanup_complete and not result.errors
    kernel.failure = "terminate"
    result = adapter.abort(job, "denied", 11)
    assert not result.requested and result.cleanup_complete and result.errors
    adapter.close_scope(job)
