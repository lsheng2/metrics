"""Verify external-oracle wiring without native creation or host activation."""
import json
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("scenario", ["n5", "n6", "n6-inner-extra"])
def test_host_oracle_classifies_only_external_workload_members(monkeypatch, tmp_path, scenario):
    from ai_host.tests import test_owned_host_native_proposal as subject
    from ai_host.tests import host_member_classification, host_member_test_evidence
    from service_lifecycle_engine import WorkloadScope
    from service_lifecycle_engine.tests import native_member_classification as classifier
    from service_lifecycle_engine.tests import test_owned_native_proposal as transport

    mode = "n5" if scenario == "n5" else "n6"
    events, classified = [], []
    root = SimpleNamespace(creation_pid=10, poll=lambda: SimpleNamespace(state="running"),
                           wait=lambda deadline: SimpleNamespace(exit=SimpleNamespace(code=3)))
    observed = SimpleNamespace(
        complete=True, member_pids=(10, 11, 20, 21, 50) if mode == "n5" else (20, 21, 50))

    class Scope:
        def launch(self, spec):
            assert spec == mode
            return root

        def snapshot(self, *, deadline, phase):
            assert phase == "pre-cleanup"
            return observed

        def abort(self, reason, *, deadline):
            events.append("abort")
            return SimpleNamespace(cleanup_complete=True)

        def close(self):
            events.append("close")

    scope = Scope()

    def open_scope(cls, *, profile):
        assert profile == "windows-job-v1"
        return scope

    def classify(actual_scope, actual_snapshot, *, creators, actors, deadline):
        assert actual_scope is scope and actual_snapshot is observed
        assert creators == ({10, 20} if mode == "n5" else {20})
        assert actors == ({11, 21} if mode == "n5" else {21})
        classified.append(mode)

    messages = {
        "before-close": {"pid": 11, "child_creation_pid": 20, "child_pid": 21},
        "observer-closed": {"pid": 11},
        "before-finalizer": {"scope_id": "original", "coverage_start": 1., "self_pid": 11},
        "late-refusal": {
            "code": "entry_not_fresh", "phase": "application", "pid": 21,
            "direct_library_code": "entry_not_fresh", "entry_listed_and_matching": True,
            "native_admission_attempts": 0, "admitted_entry_absent": True,
        },
        "finalizer-return": {"child_pid": 21, "child_creation_pid": 20},
    }
    initial = {"event": "serve_exit_inventory", "errors": [], "children": [],
               "scope": {"state": "complete-empty", "phase": "pre-cleanup"}}
    final = {
        "event": "serve_exit_cleanup", "errors": ["unresolved_child"],
        "final_resources": {
            "producers": {"state": "sealed"},
            "scope": {"phase": "final", "state": "complete-nonempty", "scope_id": "original",
                      "coverage_start": 1., "member_pids": [11, 20, 21],
                      "self_pid": 11, "role": "host", "complete": True, "errors": [],
                      "observed_from": 2.0, "observed_through": 3.0},
        },
        "finalizers": [{"callback": "__main__.late_finalizer", "cleanup": "completed"}],
    }
    if scenario == "n6-inner-extra":
        final["final_resources"]["scope"]["member_pids"].append(50)
    (tmp_path / "host.log").write_text(
        "\n".join(json.dumps(row) for row in (initial, final)), encoding="utf-8")
    (tmp_path / "final-members.json").write_text(json.dumps(host_member_test_evidence.record(
        final["final_resources"]["scope"], creation=20, actor=21, deadline=20.0)), encoding="utf-8")
    monkeypatch.setattr(WorkloadScope, "open", classmethod(open_scope))
    monkeypatch.setattr(subject, "launch_spec", lambda requested, directory, deadline: requested)
    monkeypatch.setattr(transport, "read", lambda path, deadline: messages[path.name])
    monkeypatch.setattr(transport, "challenge",
                        lambda directory, name, deadline: {"host": 11, "child": 21}[name])
    monkeypatch.setattr(classifier, "assert_members", classify)
    monkeypatch.setattr(host_member_classification, "_read_descriptor", host_member_test_evidence.descriptor)
    witness = (subject.test_n5_observer_close_preserves_host_and_child_until_external_cleanup
               if mode == "n5" else
               subject.test_n6_late_child_refusal_cannot_backdate_parent_final_observation)
    if scenario == "n6-inner-extra":
        with pytest.raises(AssertionError):
            witness(tmp_path)
        assert classified == []
    else:
        witness(tmp_path)
        assert classified == [mode]
    assert events == ["abort", "close"]


@pytest.mark.parametrize("mode", ["child", "late-child"])
def test_host_witness_child_keeps_headless_creation_policy(monkeypatch, tmp_path, mode):
    import subprocess
    from ai_host.tests import owned_host_entry_proposal as subject

    def create(argv, **kwargs):
        assert argv == [
            subject.sys.executable, "-I", str(subject.ENTRY), mode, str(tmp_path), "25.0"]
        assert kwargs.get("creationflags") == subprocess.CREATE_NO_WINDOW
        assert kwargs["close_fds"] is True
        assert (kwargs["stdin"], kwargs["stdout"], kwargs["stderr"]) == (
            subprocess.DEVNULL, subprocess.DEVNULL, subprocess.DEVNULL)
        return "owned-child"

    monkeypatch.setattr(subprocess, "Popen", create)
    assert subject.spawn_child(tmp_path, 25.0, mode) == "owned-child"
