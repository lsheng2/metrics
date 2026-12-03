"""Deterministic lifetime/verdict checks; no operating-system process calls."""
from dataclasses import FrozenInstanceError
from importlib import import_module
from pathlib import Path

import pytest


def setup_scope(monkeypatch):
    api = import_module("service_lifecycle_engine")
    module = import_module("service_lifecycle_engine._ownership")
    from service_lifecycle_engine._windows_job_snapshot import JobObservation

    class IO:
        def __init__(self):
            self.events = []
            self.core = JobObservation("complete-empty", (), (), True)
            self.observation = api.RootObservation(
                "exited", api.NativeExit("windows-status", 0, None, None), ())
            self.close_errors = False

        def open_workload(self, profile):
            return object()

        def launch(self, scope, spec):
            return object()

        def poll(self, root):
            return self.observation

        def wait(self, root, deadline):
            self.events.append(("wait", deadline))
            return self.observation

        def snapshot(self, scope, **kwargs):
            self.events.append(("snapshot", kwargs))
            return self.core

        def request_stop(self, root, protocol, reason, deadline):
            self.events.append(("stop", protocol, deadline))
            return api.StopRequest("requested", ())

        def abort(self, scope, reason, deadline):
            self.events.append(("abort", reason, deadline))
            return api.AbortResult(reason, True, "complete-empty", True, ())

        def close_root(self, root):
            self.events.append(("close-root", root))
            if self.close_errors:
                raise OSError("root close failed")

        def close_scope(self, scope):
            self.events.append(("close-scope", scope))
            if self.close_errors:
                raise OSError("job close failed")

    io = IO()
    clock = [10.]
    monkeypatch.setattr(module, "_io", io)
    monkeypatch.setattr(module, "_monotonic", lambda: clock[0])
    scope = api.WorkloadScope.open(profile="windows-job-v1")
    spec = api.LaunchSpec(("worker",), Path("C:/owned"), (), api.StdioSpec())
    return api, scope, spec, io, clock


@pytest.mark.parametrize("change", [
    {"argv": ()}, {"argv": ["worker"]}, {"argv": ("bad\0arg",)},
    {"cwd": Path("relative")}, {"environment": (("Path", "a"), ("PATH", "b"))},
    {"environment": (("A=B", "x"),)}, {"environment": (("X", "a\0b"),)},
    {"environment": [("X", "a")]}, {"stdio": object()}, {"stop": object()},
])
def test_invalid_launch_values_fail_before_admission(change):
    api = import_module("service_lifecycle_engine")
    fields = dict(argv=("worker",), cwd=Path("C:/owned"), environment=(),
                  stdio=api.StdioSpec())
    fields.update(change)
    with pytest.raises((TypeError, ValueError)):
        api.LaunchSpec(**fields)


@pytest.mark.parametrize("fields", [
    {"stdin": Path("C:/input")}, {"stdout": "stdout"},
    {"stderr": Path("relative")}, {"stdout": Path("C:/bad\0file")},
])
def test_stdio_validation(fields):
    api = import_module("service_lifecycle_engine")
    with pytest.raises((TypeError, ValueError)):
        api.StdioSpec(**fields)


def test_values_are_immutable_and_profiles_refuse_before_io(monkeypatch):
    api, scope, spec, io, _ = setup_scope(monkeypatch)
    with pytest.raises(FrozenInstanceError):
        spec.argv = ("other",)
    assert not hasattr(spec, "__dict__")
    with pytest.raises(api.UnsupportedProfileError):
        api.WorkloadScope.open(profile="other")
    with pytest.raises(TypeError):
        api.WorkloadScope()
    with pytest.raises(ValueError):
        api.StopFile(Path("relative"))
    scope.close()


def test_normal_requires_sealed_own_exit_and_empty_observation(monkeypatch):
    api, scope, spec, io, _ = setup_scope(monkeypatch)
    root = scope.launch(spec)
    assert not scope.normal_result(root, deadline=11).normal
    scope.seal()
    assert scope.normal_result(root, deadline=11).normal
    other = api.WorkloadScope.open(profile="windows-job-v1")
    with pytest.raises(api.ScopeStateError):
        other.normal_result(root, deadline=11)
    snap = scope.snapshot(deadline=11, phase="final")
    assert (snap.role, snap.self_pid, snap.coverage_start, snap.phase) == (
        "workload", None, 10., "final")
    assert snap.scope_id and snap.observed_from == snap.observed_through == 10.
    with pytest.raises(FrozenInstanceError):
        snap.complete = False
    other.close()
    scope.close()


@pytest.mark.parametrize("unknown", [False, True])
def test_unknown_and_terminal_leak_survive_later_empty_cleanup(monkeypatch, unknown):
    api, scope, spec, io, _ = setup_scope(monkeypatch)
    from service_lifecycle_engine._windows_job_snapshot import JobObservation
    root = scope.launch(spec)
    scope.seal()
    io.core = (JobObservation("unknown", (42,), ("denied",), False) if unknown
               else JobObservation("complete-nonempty", (42,), (), True))
    before = scope.normal_result(root, deadline=11)
    assert not before.normal
    assert ("denied" if unknown else "owned_members_remaining") in before.errors
    assert scope.abort("leak", deadline=11).cleanup_complete
    io.core = JobObservation("complete-empty", (), (), True)
    after = scope.normal_result(root, deadline=11)
    assert not after.normal and set(before.errors) <= set(after.errors)
    assert "emergency_cleanup" in after.errors
    scope.close()


def test_exploratory_nonempty_is_not_terminal_leak(monkeypatch):
    api, scope, spec, io, _ = setup_scope(monkeypatch)
    from service_lifecycle_engine._windows_job_snapshot import JobObservation
    root = scope.launch(spec)
    io.core = JobObservation("complete-nonempty", (42,), (), True)
    io.observation = api.RootObservation("running", None, ())
    assert scope.snapshot(deadline=11, phase="observe").complete
    assert not scope.normal_result(root, deadline=11).normal
    io.core = JobObservation("complete-empty", (), (), True)
    io.observation = api.RootObservation(
        "exited", api.NativeExit("windows-status", 0, None, None), ())
    scope.seal()
    assert scope.normal_result(root, deadline=11).normal
    scope.close()


def test_unknown_root_observation_sticks(monkeypatch):
    api, scope, spec, io, _ = setup_scope(monkeypatch)
    root = scope.launch(spec)
    io.observation = api.RootObservation("unknown", None, ("poll-denied",))
    root.poll()
    io.observation = api.RootObservation(
        "exited", api.NativeExit("windows-status", 0, None, None), ())
    scope.seal()
    result = scope.normal_result(root, deadline=11)
    assert not result.normal and "poll-denied" in result.errors
    scope.close()


def test_stop_is_once_and_unsupported_never_sends(monkeypatch, tmp_path):
    api, scope, spec, io, _ = setup_scope(monkeypatch)
    io.observation = api.RootObservation("running", None, ())
    unsupported = scope.launch(spec).request_stop("normal", deadline=11)
    assert unsupported.state == "unsupported" and not io.events
    spec = api.LaunchSpec(spec.argv, spec.cwd, (), spec.stdio,
                          api.StopFile(tmp_path / "stop"))
    root = scope.launch(spec)
    assert root.request_stop("normal", deadline=11).state == "requested"
    assert root.request_stop("again", deadline=11).state == "requested"
    assert len(io.events) == 1
    scope.close()


def test_expired_wait_abort_and_invalid_phase_never_issue_io(monkeypatch):
    api, scope, spec, io, _ = setup_scope(monkeypatch)
    root = scope.launch(spec)
    assert root.wait(9).state == "timeout"
    result = scope.abort("late", deadline=9)
    assert not result.requested and not result.cleanup_complete
    with pytest.raises(ValueError):
        scope.snapshot(deadline=11, phase="fiction")
    assert not io.events
    scope.seal()
    assert not scope.normal_result(root, deadline=11).normal
    scope.close()


def test_close_continues_all_owned_resources_and_invalidates(monkeypatch):
    api, scope, spec, io, _ = setup_scope(monkeypatch)
    roots = [scope.launch(spec), scope.launch(spec)]
    io.close_errors = True
    with pytest.raises(ExceptionGroup) as caught:
        scope.close()
    assert len(caught.value.exceptions) == 3
    assert [row[0] for row in io.events] == ["close-root", "close-root", "close-scope"]
    io.close_errors = False
    scope.close()
    for operation in (
        roots[0].poll, lambda: roots[0].wait(11),
        lambda: roots[0].request_stop("x", deadline=11), scope.seal,
        lambda: scope.launch(spec), lambda: scope.snapshot(deadline=11, phase="final"),
        lambda: scope.abort("x", deadline=11),
        lambda: scope.normal_result(roots[0], deadline=11),
    ):
        with pytest.raises(api.ScopeStateError, match="closed"):
            operation()
