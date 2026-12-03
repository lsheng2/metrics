"""Test the fixture's public capability composition without native processes."""
import json

import pytest

from service_lifecycle_engine import (
    AbortResult, NativeExit, ProcessScopeSnapshot, RootObservation, WorkloadResult,
)


def wired(monkeypatch, tmp_path):
    from ai_host.tests import owned_capture
    from scripts.validation import owned_workload_wait as waiting

    events, clock = [], [10.]

    class Root:
        creation_pid = 731
        observation = RootObservation("exited", NativeExit("windows", 0, None, None), ())

        def wait(self, deadline):
            events.append(("wait", deadline))
            return self.observation

    class Scope:
        root = Root()
        verdict = WorkloadResult(True, ())
        launch_error = abort_error = close_error = None
        abort_complete = True

        def launch(self, spec):
            events.append("launch")
            assert spec.argv == ("synthetic-python", "-I", "synthetic-entry")
            assert spec.cwd == tmp_path and spec.environment == (("SYNTHETIC", "test"),)
            assert spec.stdio.stdin == "null"
            assert spec.stdio.stdout.parent == spec.stdio.stderr.parent == tmp_path / "capture"
            if self.launch_error:
                raise self.launch_error
            spec.stdio.stdout.write_text("synthetic output", encoding="utf-8")
            spec.stdio.stderr.write_text("synthetic diagnostic", encoding="utf-8")
            return self.root

        def seal(self):
            events.append("seal")

        def normal_result(self, root, *, deadline):
            assert root is self.root
            events.append(("verdict", deadline))
            return self.verdict

        def snapshot(self, *, deadline, phase):
            events.append(("snapshot", deadline))
            return ProcessScopeSnapshot(
                "complete-empty", (), (), True, "workload", "synthetic", None,
                10., clock[0], clock[0], phase,
            )

        def abort(self, reason, *, deadline):
            events.append(("abort", deadline))
            if self.abort_error:
                raise self.abort_error
            return AbortResult(reason, True, "terminated", self.abort_complete, ())

        def close(self):
            events.append("close")
            if self.close_error:
                raise self.close_error

    scope = Scope()

    def opening():
        events.append("open")
        return scope

    monkeypatch.setattr(owned_capture.WorkloadScope, "open", opening)
    monkeypatch.setattr(owned_capture, "monotonic", lambda: clock[0])
    monkeypatch.setattr(waiting, "monotonic", lambda: clock[0])
    monkeypatch.setattr(waiting, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds))

    def run(timeout=12):
        return owned_capture.run_owned_capture(
            ("synthetic-python", "-I", "synthetic-entry"), cwd=tmp_path,
            environment=(("SYNTHETIC", "test"),), artifacts=tmp_path / "capture", timeout=timeout,
        )

    return owned_capture, scope, events, clock, run


@pytest.mark.parametrize("code", [0, 3])
def test_capture_returns_native_status_only_after_owned_empty_verdict_and_close(monkeypatch, tmp_path, code):
    _, scope, events, _, run = wired(monkeypatch, tmp_path)
    scope.root.observation = RootObservation("exited", NativeExit("windows", code, None, None), ())
    scope.verdict = WorkloadResult(code == 0, () if code == 0 else ("root_nonzero_exit",))
    result = run()
    assert (result.returncode, result.stdout, result.stderr) == (
        code, "synthetic output", "synthetic diagnostic",
    )
    assert events == [
        "open", "launch", "seal", ("wait", 22.), ("snapshot", 22.), ("verdict", 22.), "close",
    ]
    receipt = json.loads((tmp_path / "capture" / "receipt.json").read_text())
    assert receipt["completed"] and receipt["creation_pid"] == 731
    assert receipt["workload_normal"] is (code == 0) and receipt["abort"] is None
    assert "SYNTHETIC" not in json.dumps(receipt)


def test_capture_waits_for_natural_empty_before_its_single_final_verdict(monkeypatch, tmp_path):
    _, scope, _, clock, run = wired(monkeypatch, tmp_path)
    observed, verdicts = [], []
    members = iter([(456,), ()])

    def snapshot(*, deadline, phase):
        assert deadline == 22.
        current = next(members)
        result = ProcessScopeSnapshot(
            "complete-nonempty" if current else "complete-empty", current, (), True,
            "workload", "synthetic", None, 10., clock[0], clock[0], phase,
        )
        observed.append(result)
        return result

    def verdict(root, *, deadline):
        assert observed and observed[-1].state == "complete-empty"
        assert root is scope.root and deadline == 22.
        verdicts.append(True)
        return WorkloadResult(True, ())

    monkeypatch.setattr(scope, "snapshot", snapshot, raising=False)
    monkeypatch.setattr(scope, "normal_result", verdict)
    assert run().returncode == 0
    assert len(observed) == 2 and verdicts == [True]
    receipt = json.loads((tmp_path / "capture" / "receipt.json").read_text())
    assert receipt["abort"] is None


@pytest.mark.parametrize("state", ["timeout", "unknown"])
def test_wait_failure_cleans_original_scope_without_becoming_success(monkeypatch, tmp_path, state):
    _, scope, events, _, run = wired(monkeypatch, tmp_path)
    scope.root.observation = RootObservation(state, None, ("synthetic",))
    with pytest.raises(AssertionError, match="did not exit"):
        run()
    assert events[-2:] == [("abort", 13.), "close"]
    receipt = json.loads((tmp_path / "capture" / "receipt.json").read_text())
    assert not receipt["completed"] and receipt["abort"]["cleanup_complete"]


@pytest.mark.parametrize("errors", [("owned_members_remaining",), ("unknown_observation",),
                                    ("root_nonzero_exit", "unknown_observation")])
def test_nonzero_or_cleanup_never_hides_prior_uncertainty(monkeypatch, tmp_path, errors):
    _, scope, events, _, run = wired(monkeypatch, tmp_path)
    scope.root.observation = RootObservation("exited", NativeExit("windows", 3, None, None), ())
    scope.verdict = WorkloadResult(False, errors)
    with pytest.raises(AssertionError, match="unsettled"):
        run()
    assert events[-2:] == [("abort", 13.), "close"]


def test_partial_creation_interrupt_retains_scope_cleanup_and_all_failures(monkeypatch, tmp_path):
    _, scope, events, _, run = wired(monkeypatch, tmp_path)
    original, abort, close = KeyboardInterrupt(), OSError("abort"), OSError("close")
    scope.launch_error, scope.abort_error, scope.close_error = original, abort, close
    with pytest.raises(BaseExceptionGroup) as raised:
        run()
    assert raised.value.exceptions == (original, abort, close)
    assert events == ["open", "launch", ("abort", 13.), "close"]
    receipt = json.loads((tmp_path / "capture" / "receipt.json").read_text())
    assert not receipt["completed"] and receipt["creation_pid"] is None


def test_expired_creation_budget_cannot_dispatch_with_a_new_deadline(monkeypatch, tmp_path):
    support, scope, events, clock, run = wired(monkeypatch, tmp_path)

    def slow_open():
        clock[0] = 23.
        return scope

    monkeypatch.setattr(support.WorkloadScope, "open", slow_open)
    with pytest.raises(TimeoutError):
        run()
    assert events == [("abort", 26.), "close"]


def test_incomplete_abort_remains_failure_after_handle_release(monkeypatch, tmp_path):
    _, scope, events, _, run = wired(monkeypatch, tmp_path)
    scope.root.observation = RootObservation("timeout", None, ())
    scope.abort_complete = False
    with pytest.raises(ExceptionGroup) as raised:
        run()
    assert len(raised.value.exceptions) == 2
    assert events[-1] == "close"
    receipt = json.loads((tmp_path / "capture" / "receipt.json").read_text())
    assert not receipt["completed"] and not receipt["abort"]["cleanup_complete"]


@pytest.mark.parametrize("timeout", [0, -1, True, float("inf"), float("nan")])
def test_invalid_capture_budget_refuses_before_native_acquisition(monkeypatch, tmp_path, timeout):
    _, _, events, _, run = wired(monkeypatch, tmp_path)
    with pytest.raises(ValueError):
        run(timeout)
    assert not events


def test_late_exit_observation_cannot_renew_the_workload_budget(monkeypatch, tmp_path):
    _, scope, events, clock, run = wired(monkeypatch, tmp_path)

    def late_wait(deadline):
        assert deadline == 22.
        clock[0] = 23.
        return scope.root.observation

    monkeypatch.setattr(scope.root, "wait", late_wait)
    with pytest.raises(TimeoutError):
        run()
    assert events == ["open", "launch", "seal", ("abort", 26.), "close"]


def test_prelude_consumer_reaches_owned_capture_not_subprocess_run(monkeypatch, tmp_path):
    from subprocess import CompletedProcess
    import sys
    from ai_host.tests import test_serve_exit_inventory as cases

    called = []

    def capture(argv, *, cwd, environment, artifacts, timeout):
        called.append(True)
        assert argv[:3] == (sys.executable, "-I", "-c")
        assert argv[-2:] == (str(cases.ROOT), "serve_signal_entry")
        assert cwd == cases.ROOT and artifacts == tmp_path / "process" and timeout == 12
        assert {key.upper() for key, _ in environment} <= {"SYSTEMROOT", "WINDIR", "TEMP", "TMP"}
        return CompletedProcess(argv, 0, json.dumps({
            "preexisting_callbacks": 0, "preexisting_thread_callbacks": 0,
        }), "")

    def forbidden(*args, **kwargs):
        raise AssertionError("unowned subprocess execution")

    monkeypatch.setattr(cases, "run_owned_capture", capture, raising=False)
    monkeypatch.setattr(cases.subprocess, "run", forbidden)
    cases.test_serve_fixture_preludes_do_not_register_cleanup_before_capture(
        "serve_signal_entry", tmp_path,
    )
    assert called == [True]
