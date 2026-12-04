"""Preserve real witness failure inputs without invoking native process creation."""
import json
import os
from dataclasses import asdict
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("case", ["unknown", "extra", "missing", "complete"])
def test_n5_persists_snapshot_before_membership_assertion(monkeypatch, tmp_path, case):
    from ai_host.tests import owned_host_entry_proposal as subject
    from ai_host.tests import host_member_classification, host_member_identity, host_member_test_evidence
    from service_lifecycle_engine import ProcessScopeSnapshot

    host_pid = os.getpid()
    members = {
        "unknown": (host_pid, 701, 702),
        "extra": (host_pid, 701, 702, 703),
        "missing": (host_pid, 701),
        "complete": (host_pid, 701, 702),
    }[case]
    snapshot = ProcessScopeSnapshot(
        state="unknown" if case == "unknown" else "complete-nonempty",
        member_pids=members,
        errors=("members:OSError:5",) if case == "unknown" else (),
        complete=case != "unknown", role="host", scope_id="test-scope",
        self_pid=host_pid, coverage_start=1.0, observed_from=2.0,
        observed_through=3.0, phase="observe",
    )
    closed = []

    def observe(*, deadline, phase):
        assert deadline == 20.0 and phase == "observe"
        return snapshot

    def spawn(directory, deadline, mode):
        assert directory == tmp_path and deadline == 25.0 and mode == "child"
        return SimpleNamespace(pid=701)

    observer = SimpleNamespace(snapshot=observe, close=lambda: closed.append(True))
    monkeypatch.setattr(subject, "spawn_child", spawn)
    monkeypatch.setattr(subject, "respond", lambda *args: None)
    monkeypatch.setattr(host_member_classification, "_read_descriptor", host_member_test_evidence.descriptor)
    monkeypatch.setattr(host_member_identity, "capture_host_members",
                        lambda observer, value, **kwargs: host_member_test_evidence.record(
                            asdict(value), creation=701, actor=702, deadline=kwargs["deadline"]))
    subject.publish(tmp_path, "child-ready", {"pid": 702})
    subject.publish(tmp_path, "close-observer", {})
    if case == "complete":
        subject.observer_close(observer, tmp_path, 25.0)
    else:
        with pytest.raises(AssertionError):
            subject.observer_close(observer, tmp_path, 25.0)

    evidence = json.loads((tmp_path / "before-close-observation").read_text())
    assert evidence == {
        "pid": host_pid, "child_creation_pid": 701, "child_pid": 702,
        "deadline": 25.0, "observation_deadline": 20.0,
        "snapshot": {
            "state": "unknown" if case == "unknown" else "complete-nonempty",
            "member_pids": list(members),
            "errors": ["members:OSError:5"] if case == "unknown" else [],
            "complete": case != "unknown", "role": "host", "scope_id": "test-scope",
            "self_pid": host_pid, "coverage_start": 1.0,
            "observed_from": 2.0, "observed_through": 3.0, "phase": "observe",
        },
    }
    assert (tmp_path / "before-close").exists() is (case == "complete")
    assert closed == ([True] if case == "complete" else [])
