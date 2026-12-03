"""Unapproved neutral API oracle. IO doubles prove authority routing, not Windows."""
from importlib import import_module
from pathlib import Path
import pytest


pending = pytest.mark.xfail(reason="OWN-CAP proposal; capability implementation absent")


def wired(monkeypatch):
    api = import_module("service_lifecycle_engine")
    subject = import_module("service_lifecycle_engine._ownership")
    events = []
    job, root = object(), object()
    clock = [10.0]

    class IO:
        def open_workload(self, profile):
            assert profile == "windows-job-v1"
            events.append(("open", job))
            return job

        def launch(self, scope, spec):
            assert scope is job
            events.append(("launch", root))
            return root

        def poll(self, capability):
            assert capability is root, "PID or reconstructed identity substituted for root"
            events.append(("poll", root))
            return api.RootObservation(state="running", exit=None, errors=())

        def wait(self, capability, deadline):
            assert capability is root and deadline == 11.0
            events.append(("wait", root))
            return api.RootObservation(state="timeout", exit=None, errors=())

        def request_stop(self, capability, protocol, reason, deadline):
            assert capability is root and deadline == 11.0
            events.append(("stop", protocol))
            return api.StopRequest(state="requested", errors=())

        def close_root(self, capability):
            assert capability is root
            events.append(("close-root", root))

        def close_scope(self, capability):
            assert capability is job
            events.append(("close-scope", job))

    monkeypatch.setattr(subject, "_io", IO())
    monkeypatch.setattr(subject, "_monotonic", lambda: clock[0])
    scope = api.WorkloadScope.open(profile="windows-job-v1")
    spec = api.LaunchSpec(
        argv=("worker", "--stop-file", "stop"), cwd=Path("C:/owned"),
        environment=(("SYSTEMROOT", "C:/Windows"),),
        stdio=api.StdioSpec(stdin="null", stdout="null", stderr="stdout"),
        stop=api.StopFile(Path("C:/owned/stop")),
    )
    return api, scope, spec, events


@pending
def test_root_operations_retain_original_creation_capability(monkeypatch):
    _, scope, spec, events = wired(monkeypatch)
    root = scope.launch(spec)
    assert root.poll().state == "running"
    assert root.wait(11.0).state == "timeout"
    assert root.request_stop("normal", deadline=11.0).state == "requested"
    assert [row[0] for row in events] == ["open", "launch", "poll", "wait", "stop"]
    scope.close()
    assert [row[0] for row in events][-2:] == ["close-root", "close-scope"]


@pending
@pytest.mark.parametrize("method", ["adopt_pid", "from_pid", "from_snapshot"])
def test_discovery_cannot_construct_control_authority(monkeypatch, method):
    api, scope, _, events = wired(monkeypatch)
    assert not hasattr(scope, method)
    assert not hasattr(api.OwnedRoot, method)
    with pytest.raises(TypeError):
        api.OwnedRoot(pid=101)
    assert [row[0] for row in events] == ["open"]
    scope.close()


@pending
def test_seal_is_irreversible_and_close_does_not_certify_cleanup(monkeypatch):
    api, scope, spec, events = wired(monkeypatch)
    root = scope.launch(spec)
    scope.seal()
    scope.seal()
    with pytest.raises(api.ScopeStateError, match="sealed"):
        scope.launch(spec)
    assert sum(row[0] == "launch" for row in events) == 1
    assert scope.close() is None
    scope.close()
    assert sum(row[0] == "close-scope" for row in events) == 1
    with pytest.raises(api.ScopeStateError, match="closed"):
        root.poll()


@pending
def test_expired_stop_does_not_send_or_extend_deadline(monkeypatch):
    _, scope, spec, events = wired(monkeypatch)
    root = scope.launch(spec)
    result = root.request_stop("normal", deadline=9.0)
    assert result.state == "unknown" and result.errors
    assert not any(row[0] == "stop" for row in events)
    scope.close()


@pending
def test_host_role_has_no_control_or_conversion_api():
    api = import_module("service_lifecycle_engine")
    for name in ("launch", "abort", "terminate", "request_stop", "as_workload", "seal"):
        assert not hasattr(api.HostObservationScope, name)
    with pytest.raises(TypeError):
        api.HostObservationScope(pid=101, kill=False)
    with pytest.raises(api.EntryProofError):
        api.HostObservationScope.enter(object())


@pending
def test_public_launch_spec_does_not_accept_native_authority():
    api = import_module("service_lifecycle_engine")
    for keyword in ("pid", "creationflags", "startupinfo", "job_handle", "kill"):
        with pytest.raises(TypeError):
            api.LaunchSpec(argv=("worker",), cwd=Path("C:/owned"),
                           environment=(), stdio=api.StdioSpec(), **{keyword: 1})
