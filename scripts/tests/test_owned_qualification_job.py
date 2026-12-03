"""The qualification controller never discovers or reopens process authority."""
import json
from types import SimpleNamespace

import pytest
from service_lifecycle_engine import (
    AbortResult, LaunchSpec, NativeExit, ProcessScopeSnapshot, RootObservation,
    StdioSpec, WorkloadResult,
)


def wired(monkeypatch, tmp_path):
    from scripts.validation import owned_qualification_job as subject
    from scripts.validation import owned_workload_wait as waiting

    events = []
    state = {"now": 100., "exit_code": 0, "root_state": "exited", "members": (), "complete": True}

    def wait(deadline):
        events.append(("wait", deadline))
        state["now"] = state.get("wait_end", 101.)
        return RootObservation(state["root_state"], NativeExit("exit-code", state["exit_code"], None, None), ())

    root = SimpleNamespace(creation_pid=123, wait=wait)

    def launch(spec):
        events.append("launch")
        if state.get("launch_error"):
            raise state["launch_error"]
        return root

    def snapshot(**kwargs):
        events.append(("snapshot", kwargs["deadline"]))
        if state.get("member_sequence"):
            state["members"] = state["member_sequence"].pop(0)
        return ProcessScopeSnapshot(
            "complete-empty" if not state["members"] else "complete-nonempty",
            state["members"], (), state["complete"], "workload", "synthetic", None,
            100., state["now"], state["now"], "final",
        )

    def abort(reason, *, deadline):
        events.append(("abort", deadline))
        if state.get("abort_error"):
            raise state["abort_error"]
        return AbortResult(reason, True, "terminated", not state.get("abort_incomplete"), ())

    def close():
        events.append("close")
        if state.get("close_error"):
            raise state["close_error"]
        state["now"] = state.get("close_end", state["now"])

    def verdict(*args, **kwargs):
        state["verdict_calls"] = state.get("verdict_calls", 0) + 1
        return WorkloadResult(not state.get("prior_errors"), state.get("prior_errors", ()))

    scope = SimpleNamespace(
        launch=launch, seal=lambda: events.append("seal"), snapshot=snapshot,
        normal_result=verdict,
        abort=abort, close=close,
    )
    monkeypatch.setattr(subject.WorkloadScope, "open", lambda: scope)
    monkeypatch.setattr(subject, "monotonic", lambda: state["now"])
    monkeypatch.setattr(waiting, "monotonic", lambda: state["now"])
    monkeypatch.setattr(waiting, "sleep", lambda seconds: state.update(now=state["now"] + seconds))
    spec = LaunchSpec(("synthetic.exe",), tmp_path, (), StdioSpec(
        stdout=tmp_path / "stdout.log", stderr=tmp_path / "stderr.log",
    ))
    return subject, spec, events, state


def test_normal_job_requires_original_root_exit_complete_job_and_handle_release(monkeypatch, tmp_path):
    subject, spec, events, _ = wired(monkeypatch, tmp_path)
    result = subject.run_owned_job(spec, artifacts=tmp_path, deadline=110.)
    assert result["passed"] and result["creation_pid"] == 123
    assert events == ["launch", "seal", ("wait", 110.), ("snapshot", 110.), "close"]
    assert json.loads((tmp_path / "job.json").read_text()) == json.loads(json.dumps(result))
    assert "argv" not in result and "environment" not in result


def test_normal_job_waits_for_natural_empty_within_original_deadline(monkeypatch, tmp_path):
    subject, spec, events, state = wired(monkeypatch, tmp_path)
    state["member_sequence"] = [(456,), ()]
    result = subject.run_owned_job(spec, artifacts=tmp_path, deadline=110.)
    assert result["passed"] and result["emergency_cleanup"] is None
    assert state["verdict_calls"] == 1
    assert events == [
        "launch", "seal", ("wait", 110.), ("snapshot", 110.), ("snapshot", 110.), "close",
    ]


@pytest.mark.parametrize("failure", ["nonzero", "timeout", "unknown", "members", "late", "prior"])
def test_root_or_family_failure_cannot_be_erased_by_successful_abort(monkeypatch, tmp_path, failure):
    subject, spec, events, state = wired(monkeypatch, tmp_path)
    changes = {
        "nonzero": {"exit_code": 3}, "timeout": {"root_state": "timeout"},
        "unknown": {"complete": False}, "members": {"members": (456,)},
        "late": {"wait_end": 111.}, "prior": {"prior_errors": ("previous_unknown",)},
    }
    state.update(changes[failure])
    with pytest.raises((AssertionError, TimeoutError)):
        subject.run_owned_job(spec, artifacts=tmp_path, deadline=110.)
    receipt = json.loads((tmp_path / "job.json").read_text())
    assert not receipt["passed"] and receipt["emergency_cleanup"]["cleanup_complete"]
    assert events[-2:] == [("abort", state["now"] + 5), "close"]
    if failure == "prior":
        assert state["verdict_calls"] == 1
    if failure in {"unknown", "members"}:
        assert receipt["scope"] is not None and not state.get("verdict_calls")


def test_partial_creation_retains_primary_and_all_cleanup_errors(monkeypatch, tmp_path):
    subject, spec, events, state = wired(monkeypatch, tmp_path)
    faults = [KeyboardInterrupt("creation"), OSError("abort"), OSError("close")]
    state.update(launch_error=faults[0], abort_error=faults[1], close_error=faults[2])
    with pytest.raises(BaseExceptionGroup) as caught:
        subject.run_owned_job(spec, artifacts=tmp_path, deadline=110.)
    assert list(caught.value.exceptions) == faults
    assert events == ["launch", ("abort", 105.), "close"]


def test_expired_budget_refuses_creation_and_does_not_restart_the_clock(monkeypatch, tmp_path):
    subject, spec, events, _ = wired(monkeypatch, tmp_path)
    with pytest.raises(TimeoutError):
        subject.run_owned_job(spec, artifacts=tmp_path, deadline=99.)
    assert "launch" not in events
    assert not json.loads((tmp_path / "job.json").read_text())["passed"]


def test_late_handle_release_remains_failure(monkeypatch, tmp_path):
    subject, spec, _, state = wired(monkeypatch, tmp_path)
    state["close_end"] = 107.
    with pytest.raises(TimeoutError):
        subject.run_owned_job(spec, artifacts=tmp_path, deadline=110.)
    assert not json.loads((tmp_path / "job.json").read_text())["passed"]
