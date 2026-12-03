"""Adversarial adapter/facade checks without any native workload."""
from importlib import import_module
from pathlib import Path

import pytest

from service_lifecycle_engine.tests.test_owned_windows_adapter import wired
from service_lifecycle_engine.tests.test_owned_scope_behavior import setup_scope


def test_allocate_root_wrapper_before_target_can_execute(monkeypatch):
    api, adapter, kernel, spec = wired(monkeypatch)
    creation = import_module("service_lifecycle_engine._owned_creation")
    job = adapter.open_workload("windows-job-v1")

    def refuse_wrapper(*args, **kwargs):
        raise RuntimeError("allocation failed")

    monkeypatch.setattr(creation, "Process", refuse_wrapper)
    with pytest.raises(api.AdmissionError):
        adapter.launch(job, spec)
    assert "create" not in kernel.events
    adapter.close_scope(job)


def test_wait_cannot_report_exit_observed_after_deadline(monkeypatch):
    _, adapter, kernel, spec = wired(monkeypatch)
    job = adapter.open_workload("windows-job-v1")
    root = adapter.launch(job, spec)
    clock = [10.]
    monkeypatch.setattr(adapter, "_monotonic", lambda: clock[0])
    original = kernel.GetExitCodeProcess

    def late_exit(*args):
        clock[0] = 12.
        return original(*args)

    monkeypatch.setattr(kernel, "GetExitCodeProcess", late_exit)
    result = adapter.wait(root, 11.)
    assert result.state == "timeout" and result.exit is None
    adapter.close_scope(job)


def test_facade_io_exception_becomes_sticky_unknown(monkeypatch):
    _, scope, spec, io, _ = setup_scope(monkeypatch)
    root = scope.launch(spec)
    scope.seal()
    original = io.snapshot

    def denial(*args, **kwargs):
        raise OSError(5, "query denied")

    monkeypatch.setattr(io, "snapshot", denial)
    assert scope.snapshot(deadline=11, phase="observe").state == "unknown"
    monkeypatch.setattr(io, "snapshot", original)
    assert not scope.normal_result(root, deadline=11).normal
    scope.close()


def test_post_create_failure_seals_facade_and_closes_original_handles(monkeypatch):
    api, adapter, kernel, spec = wired(monkeypatch)
    ownership = import_module("service_lifecycle_engine._ownership")
    monkeypatch.setattr(ownership, "_io", adapter)
    scope = api.WorkloadScope.open()
    kernel.failure = "close"
    with pytest.raises(api.AdmissionError, match="post_creation_cleanup_failed"):
        scope.launch(spec)
    kernel.failure = None
    with pytest.raises(api.ScopeStateError, match="sealed"):
        scope.launch(spec)
    scope.close()
    assert 200 in kernel.closed and 201 in kernel.closed and kernel.closed[-1] == 100


def test_all_transient_close_errors_surface_without_losing_job(monkeypatch):
    _, adapter, kernel, spec = wired(monkeypatch)
    job = adapter.open_workload("windows-job-v1")
    root = adapter.launch(job, spec)
    kernel.failure = "close"
    with pytest.raises(ExceptionGroup):
        adapter.close_scope(job)
    assert kernel.closed[-2:] == [200, 100]
    kernel.failure = None
    adapter.close_scope(job)
    assert kernel.closed[-2:] == [200, 100]
    adapter.close_root(root)


def test_redirect_and_stderr_stdout_share_only_allowed_handle(monkeypatch):
    api, adapter, kernel, spec = wired(monkeypatch)
    spec = api.LaunchSpec(spec.argv, spec.cwd, (), api.StdioSpec(
        stdin="inherit", stdout=Path("C:/owned/output"), stderr="stdout"))
    job = adapter.open_workload("windows-job-v1")
    adapter.launch(job, spec)
    assert len(kernel.attributes[0x20002]) == 2
    assert kernel.environment == "\0\0"
    assert ("file", "C:\\owned\\output", 0x40000000, 2) in kernel.events
    assert kernel.startup.StartupInfo.hStdOutput == kernel.startup.StartupInfo.hStdError
    adapter.close_scope(job)


def test_failed_stop_write_is_not_retried_and_no_helper_is_launched(monkeypatch, tmp_path):
    api, adapter, kernel, spec = wired(monkeypatch)
    job = adapter.open_workload("windows-job-v1")
    stop = api.StopFile(tmp_path / "missing" / "stop")
    root = adapter.launch(job, api.LaunchSpec(
        spec.argv, spec.cwd, (), spec.stdio, stop))
    kernel.wait_status = 258
    result = adapter.request_stop(root, stop, "normal", 11)
    assert result.state == "unknown"
    stop.path.parent.mkdir()
    assert adapter.request_stop(root, stop, "again", 11) == result
    assert not stop.path.exists() and kernel.events.count("create") == 1
    adapter.close_scope(job)


def test_unknown_abort_never_proves_cleanup(monkeypatch):
    _, adapter, kernel, _ = wired(monkeypatch)
    query = import_module("service_lifecycle_engine._windows_job_snapshot")

    def denied(*args):
        raise OSError(5, "denied")

    monkeypatch.setattr(query, "_query_page", denied)
    monkeypatch.setattr(query, "_monotonic", lambda: 10.)
    job = adapter.open_workload("windows-job-v1")
    result = adapter.abort(job, "cleanup", 11)
    assert result.requested and not result.cleanup_complete and result.errors
    assert result.observed_effect == "unknown"
    adapter.close_scope(job)


def test_nonzero_native_exit_is_not_normal(monkeypatch):
    api, scope, spec, io, _ = setup_scope(monkeypatch)
    root = scope.launch(spec)
    scope.seal()
    io.observation = api.RootObservation(
        "exited", api.NativeExit("windows-status", 0xC000013A, None, None), ())
    result = scope.normal_result(root, deadline=11)
    assert not result.normal and "root_nonzero_exit" in result.errors
    scope.close()


def test_coverage_never_backdates_job_creation(monkeypatch):
    api, original, _, io, clock = setup_scope(monkeypatch)

    def slow_open(profile):
        clock[0] = 12.
        return object()

    monkeypatch.setattr(io, "open_workload", slow_open)
    scope = api.WorkloadScope.open()
    snapshot = scope.snapshot(deadline=13, phase="observe")
    assert snapshot.coverage_start == 12.
    scope.close()
    original.close()


def test_no_resource_registration_allocation_after_native_success(monkeypatch):
    _, adapter, kernel, spec = wired(monkeypatch)
    native = import_module("service_lifecycle_engine._owned_win32")
    original = native.Resources.add

    def no_late_registration(resources, handle):
        if "create" in kernel.events:
            raise MemoryError("post-create resource allocation")
        return original(resources, handle)

    monkeypatch.setattr(native.Resources, "add", no_late_registration)
    job = adapter.open_workload("windows-job-v1")
    adapter.launch(job, spec)
    adapter.close_scope(job)
    assert 201 in kernel.closed and kernel.closed[-2:] == [200, 100]
