"""Pure consumer guards; no console, process or native qualification is started."""
import json
from types import SimpleNamespace

import pytest
from service_lifecycle_engine import (
    AbortResult, ControlReceipt, LaunchSpec, NativeExit, ProcessScopeSnapshot,
    RootObservation, StdioSpec, WorkloadResult,
)


def wired(monkeypatch, tmp_path):
    from ai_host.tests import owned_console_host as subject

    events = []
    state = {"now": 100., "code": 0, "members": (), "complete": True}

    def wait(deadline):
        events.append(("wait", deadline))
        state["now"] = state.get("wait_end", 101.)
        return RootObservation("exited", NativeExit("exit-code", state["code"], None, None), ())

    root = SimpleNamespace(creation_pid=123, wait=wait)

    def snapshot(**kwargs):
        events.append(("snapshot", kwargs["deadline"]))
        if state.get("empty_at") is not None and state["now"] >= state["empty_at"]:
            state["members"] = ()
        return ProcessScopeSnapshot(
            "complete-empty" if not state["members"] else "complete-nonempty",
            state["members"], (), state["complete"], "workload", "synthetic", None,
            99., state["now"], state["now"], "final",
        )

    def normal(root, **kwargs):
        events.append("normal")
        return WorkloadResult(not state.get("errors"), state.get("errors", ()))

    def abort(reason, *, deadline):
        events.append(("abort", deadline))
        if state.get("abort_error"):
            raise state["abort_error"]
        return AbortResult(reason, True, "terminated", not state.get("abort_incomplete"), ())

    def close():
        events.append("scope-close")
        if state.get("close_error"):
            raise state["close_error"]

    scope = SimpleNamespace(snapshot=snapshot, normal_result=normal, abort=abort, close=close)

    def launch(given_scope, spec):
        assert given_scope is scope
        events.append("launch")
        if state.get("launch_error"):
            raise state["launch_error"]
        return root

    def send(given_root, *, event, sequence, deadline):
        assert given_root is root
        events.append(("send", event, sequence, deadline))
        return ControlReceipt(state.get("send_state", "requested"), event, sequence, 100., ())

    session = SimpleNamespace(
        launch=launch, send=send, mark_ready=lambda given: events.append("ready"),
        release=lambda given, **kwargs: events.append("release"),
        close=lambda **kwargs: events.append("session-close"),
    )
    monkeypatch.setattr(subject, "monotonic", lambda: state["now"])
    monkeypatch.setattr(subject, "sleep", lambda seconds: state.update(now=state["now"] + seconds), raising=False)
    monkeypatch.setattr(subject.WorkloadScope, "open", lambda: scope)
    spec = LaunchSpec(("synthetic.exe",), tmp_path, (), StdioSpec())
    return subject, session, spec, state, events


@pytest.mark.parametrize("code", [0, 130])
def test_verified_exit_releases_original_lineage_before_scope_close(monkeypatch, tmp_path, code):
    subject, session, spec, state, events = wired(monkeypatch, tmp_path)
    state["code"] = code
    with subject.owned_console_host(session, spec, artifacts=tmp_path) as host:
        host.mark_ready()
        assert host.send("interrupt", deadline=104.).state == "requested"
        assert host.send("break", deadline=104.).sequence == 2
        host.wait_exit(expected_code=code, deadline=110.)
        host.wait_empty(deadline=110.)
    assert ("wait", 110.) in events and ("snapshot", 110.) in events
    assert ("normal" in events) == (code == 0)
    assert events[-2:] == ["release", "scope-close"]
    receipt = json.loads((tmp_path / "owned-process.json").read_text())
    assert receipt["accepted_exit"] == code and receipt["completed"]
    assert receipt["normal_exit"] == (code == 0)
    assert [row["event"] for row in receipt["controls"]] == ["interrupt", "break"]


@pytest.mark.parametrize("problem", ["members", "unknown", "late", "prior-error", "wrong-code"])
def test_exit_observation_cannot_hide_unsettled_workload(monkeypatch, tmp_path, problem):
    subject, session, spec, state, events = wired(monkeypatch, tmp_path)
    if problem == "members":
        state["members"] = (456,)
    elif problem == "unknown":
        state["complete"] = False
    elif problem == "late":
        state["wait_end"] = 111.
    elif problem == "prior-error":
        state["errors"] = ("previous_unknown",)
    else:
        state["code"] = 3
    with pytest.raises((AssertionError, TimeoutError)):
        with subject.owned_console_host(session, spec, artifacts=tmp_path) as host:
            host.wait_exit(expected_code=0, deadline=110.)
            host.wait_empty(deadline=110.)
    assert "release" not in events
    assert [event for event in events if isinstance(event, tuple) and event[0] == "abort"]
    assert events[-2:] == ["session-close", "scope-close"]
    receipt = json.loads((tmp_path / "owned-process.json").read_text())
    assert not receipt["completed"] and not receipt["normal_exit"]


def test_partial_creation_and_cleanup_preserve_all_failures(monkeypatch, tmp_path):
    subject, session, spec, state, events = wired(monkeypatch, tmp_path)
    faults = [KeyboardInterrupt("creation"), OSError("abort"), OSError("close")]
    state.update(launch_error=faults[0], abort_error=faults[1], close_error=faults[2])
    with pytest.raises(BaseExceptionGroup) as caught:
        with subject.owned_console_host(session, spec, artifacts=tmp_path):
            pytest.fail("partial creation must not yield")
    assert list(caught.value.exceptions) == faults
    assert events == ["launch", ("abort", 103.), "session-close", "scope-close"]


def test_omitted_exit_assertion_cannot_become_cleanup_success(monkeypatch, tmp_path):
    subject, session, spec, _, events = wired(monkeypatch, tmp_path)
    with pytest.raises(AssertionError, match="exit"):
        with subject.owned_console_host(session, spec, artifacts=tmp_path):
            pass
    assert "release" not in events and events[-1] == "scope-close"


def test_unknown_control_is_recorded_and_stops_without_retry(monkeypatch, tmp_path):
    subject, session, spec, state, events = wired(monkeypatch, tmp_path)
    state["send_state"] = "unknown"
    with pytest.raises(AssertionError, match="control"):
        with subject.owned_console_host(session, spec, artifacts=tmp_path) as host:
            host.mark_ready()
            host.send("break", deadline=104.)
    assert len([row for row in events if isinstance(row, tuple) and row[0] == "send"]) == 1
    receipt = json.loads((tmp_path / "owned-process.json").read_text())
    assert receipt["controls"][0]["state"] == "unknown" and not receipt["completed"]


def test_forced_root_timing_is_separate_from_original_lineage_deadline(monkeypatch, tmp_path):
    subject, session, spec, state, events = wired(monkeypatch, tmp_path)
    state.update(code=130, wait_end=100.2, members=(456,), empty_at=101.2)
    with subject.owned_console_host(session, spec, artifacts=tmp_path) as host:
        host.wait_exit(expected_code=130, deadline=102.)
        assert host.exited_at - 100. <= 1.
        host.wait_empty(deadline=110.)
        assert state["now"] >= 101.2
    assert "normal" not in events
    assert events[-2:] == ["release", "scope-close"]
    receipt = json.loads((tmp_path / "owned-process.json").read_text())
    assert receipt["root_exited_at"] == 100.2 and receipt["lineage_empty_at"] >= 101.2
    assert receipt["lineage_deadline"] == 110. and not receipt["normal_exit"]


def test_abort_waits_original_root_before_releasing_console(monkeypatch, tmp_path):
    subject, session, spec, state, events = wired(monkeypatch, tmp_path)
    state["code"] = 1
    failure = ValueError("Synthetic workload failure")

    def close(*, deadline):
        assert ("wait", deadline) in events
        events.append("session-close")

    session.close = close
    with pytest.raises(ValueError) as caught:
        with subject.owned_console_host(session, spec, artifacts=tmp_path):
            raise failure
    assert caught.value is failure
    assert events[-2:] == ["session-close", "scope-close"]
