"""N5/N6 real bodies; profile issuance is a P2 prerequisite, not a skip/bypass."""
import json
import time

def launch_spec(mode, directory, deadline):
    import hashlib
    import os
    import sys
    from pathlib import Path
    from service_lifecycle_engine import LaunchSpec, StdioSpec
    root = Path(__file__).resolve().parents[2]
    entry = root / "ai_host/tests/owned_host_entry_proposal.py"
    path = root / "ops/entry/windows-isolated-serve-v1.json"
    raw = path.read_bytes()  # Missing real artifacts fail; never auto-issue or skip.
    profile = json.loads(raw)
    closure = json.loads((root / "ops/entry/windows-startup-closure-v1.json").read_bytes())
    assert profile["profile_id"] == "windows-isolated-serve-v1"
    assert profile["entry_files"][str(entry)] == hashlib.sha256(entry.read_bytes()).hexdigest()
    assert closure["profile_sha256"] == hashlib.sha256(raw).hexdigest()
    assert closure["purpose"] == "qualification"
    assert closure["issuer"] and closure["approval_reference"]
    return LaunchSpec(
        argv=(sys.executable, "-I", str(entry), mode, str(directory), str(deadline + 5)),
        cwd=root,
        environment=tuple((key, value) for key, value in os.environ.items()
                          if key.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP"}),
        stdio=StdioSpec(stdin="null", stdout=directory / "host.log", stderr="stdout"),
    )


def test_n5_observer_close_preserves_host_and_child_until_external_cleanup(tmp_path):
    from service_lifecycle_engine import WorkloadScope
    from service_lifecycle_engine.tests.native_member_classification import assert_members
    from service_lifecycle_engine.tests.test_owned_native_proposal import read, challenge, cleanup
    from service_lifecycle_engine.tests.owned_native_payload_proposal import publish
    deadline = time.monotonic() + 20
    specification = launch_spec("n5", tmp_path, deadline)
    external = WorkloadScope.open(profile="windows-job-v1")
    try:
        host = external.launch(specification)
        before = read(tmp_path / "before-close", deadline)
        publish(tmp_path, "close-observer", {})
        closed = read(tmp_path / "observer-closed", deadline)
        assert closed["pid"] == before["pid"]
        # Fresh nonces are created only AFTER close acknowledgement.
        assert challenge(tmp_path, "host", deadline) == before["pid"]
        assert challenge(tmp_path, "child", deadline) == before["child_pid"]
        assert host.poll().state == "running"
        observed = external.snapshot(deadline=deadline, phase="pre-cleanup")
        assert observed.complete
        assert_members(external, observed,
                       creators={host.creation_pid, before["child_creation_pid"]},
                       actors={before["pid"], before["child_pid"]}, deadline=deadline)
    finally:
        cleanup(external, deadline + 5)


def test_n6_late_child_refusal_cannot_backdate_parent_final_observation(tmp_path):
    from service_lifecycle_engine import WorkloadScope
    from ai_host.tests.host_member_classification import require_final_membership
    from service_lifecycle_engine.tests.native_member_classification import assert_members
    from service_lifecycle_engine.tests.test_owned_native_proposal import read, challenge, cleanup
    deadline = time.monotonic() + 20
    specification = launch_spec("n6", tmp_path, deadline)
    external = WorkloadScope.open(profile="windows-job-v1")
    try:
        host = external.launch(specification)
        before = read(tmp_path / "before-finalizer", deadline)
        refusal = read(tmp_path / "late-refusal", deadline)
        returned = read(tmp_path / "finalizer-return", deadline)
        assert refusal["code"] == "entry_not_fresh" and refusal["phase"] == "application"
        assert refusal["direct_library_code"] == "entry_not_fresh"
        assert refusal["entry_listed_and_matching"] is True
        assert refusal["native_admission_attempts"] == 0 and refusal["admitted_entry_absent"]
        assert returned["child_pid"] == refusal["pid"]
        assert host.wait(deadline).exit.code == 3
        assert challenge(tmp_path, "child", deadline) == refusal["pid"]
        rows = [json.loads(line) for line in (tmp_path / "host.log").read_text().splitlines()
                if line.startswith("{")]
        initial = next(row for row in rows if row["event"] == "serve_exit_inventory")
        final = next(row for row in rows if row["event"] == "serve_exit_cleanup")
        assert initial["errors"] == [] and initial["children"] == []
        assert initial["scope"]["state"] == "complete-empty"
        assert initial["scope"]["phase"] == "pre-cleanup"
        assert final["errors"] == ["unresolved_child"]
        resource = final["final_resources"]
        assert resource["producers"]["state"] == "sealed"
        assert resource["scope"]["phase"] == "final"
        assert resource["scope"]["state"] == "complete-nonempty"
        assert resource["scope"]["scope_id"] == before["scope_id"]
        assert resource["scope"]["coverage_start"] == before["coverage_start"]
        require_final_membership(
            tmp_path, resource["scope"], child_creation_pid=returned["child_creation_pid"],
            child_actor_pid=refusal["pid"], deadline=deadline,
        )
        assert any(row["callback"] == "__main__.late_finalizer" and row["cleanup"] == "completed"
                   for row in final["finalizers"])
        remaining = external.snapshot(deadline=deadline, phase="pre-cleanup")
        assert remaining.complete
        assert_members(external, remaining, creators={returned["child_creation_pid"]},
                       actors={refusal["pid"]}, deadline=deadline)
    finally:
        cleanup(external, deadline + 5)
