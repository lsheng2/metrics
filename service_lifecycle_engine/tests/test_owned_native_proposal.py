"""N1-N4 executable draft bodies; NOT authorized, NEVER execute in draft checks.

N5/N6 live in ai_host/tests/test_owned_host_native_proposal.py to preserve the
host-only validation lane. Real profile issuance is required before P2, not here.
"""
import json
import time
import uuid

import pytest


def read(path, deadline):
    from service_lifecycle_engine.tests.owned_native_payload_proposal import read_text
    return json.loads(read_text(path, deadline))


def challenge(directory, name, deadline):
    nonce = uuid.uuid4().hex
    temporary = directory / (name + "-challenge.tmp")
    temporary.write_text(nonce, encoding="utf-8")
    temporary.replace(directory / (name + "-challenge"))
    while True:
        result = read(directory / (name + "-ack"), deadline)
        if result["nonce"] == nonce:
            return result["pid"]
        assert time.monotonic() < deadline
        time.sleep(0.01)


def cleanup(scope, deadline):
    # Called only AFTER verdict evidence, and bounded by the original +5s.
    try:
        result = scope.abort("test-finally", deadline=deadline)
        assert result.cleanup_complete, result
    finally:
        scope.close()


def test_n1_atomic_failure_normal_root_and_foreign_sentinel(tmp_path, monkeypatch):
    from importlib import import_module
    from service_lifecycle_engine import WorkloadScope, AdmissionError
    from service_lifecycle_engine.tests.owned_native_payload_proposal import spec, wait_empty
    deadline = time.monotonic() + 20
    foreign = WorkloadScope.open(profile="windows-job-v1")
    target = WorkloadScope.open(profile="windows-job-v1")
    try:
        sentinel = foreign.launch(spec("sentinel", tmp_path, deadline + 5))
        sentinel_pid = read(tmp_path / "sentinel-ready", deadline)["pid"]
        adapter = import_module("service_lifecycle_engine._windows_job")
        native_create = adapter._create_process
        failures = []

        def invalid_job(specification, *, job_handle):
            try:
                # Actual failing Win32 attribute/creation call, not a canned
                # AdmissionError. -1 is not a Job handle.
                return native_create(specification, job_handle=-1)
            except OSError as error:
                failures.append(error.winerror)
                raise

        with monkeypatch.context() as patch:
            patch.setattr(adapter, "_create_process", invalid_job)
            with pytest.raises(AdmissionError) as refused:
                target.launch(spec("canary", tmp_path, deadline + 5))
        assert failures and all(value for value in failures)
        assert refused.value.phase in ("attributes", "create")
        assert refused.value.native_error == failures[-1]
        assert not (tmp_path / "canary").exists()
        # Second and final target attempt uses the real native IO unchanged.
        root = target.launch(spec("canary", tmp_path, deadline + 5))
        assert root.wait(deadline).exit.code == 0
        assert read(tmp_path / "canary", deadline)["pid"] > 0
        target.seal()
        wait_empty(target, deadline=deadline)
        assert target.normal_result(root, deadline=deadline).normal
        assert target.abort("target-cleanup", deadline=deadline).cleanup_complete
        assert sentinel.poll().state == "running"
        assert challenge(tmp_path, "sentinel", deadline) == sentinel_pid
    finally:
        try:
            cleanup(target, deadline + 5)
        finally:
            cleanup(foreign, deadline + 5)


def test_n2_root_exit_does_not_erase_live_grandchild_or_leak_verdict(tmp_path):
    from service_lifecycle_engine import WorkloadScope
    from service_lifecycle_engine.tests.owned_native_payload_proposal import spec
    deadline = time.monotonic() + 20
    scope = WorkloadScope.open(profile="windows-job-v1")
    try:
        root = scope.launch(spec("root-exit", tmp_path, deadline + 5))
        assert root.wait(deadline).exit.code == 0
        child_pid = challenge(tmp_path, "child", deadline)
        scope.seal()
        observed = scope.snapshot(deadline=deadline, phase="pre-cleanup")
        assert observed.complete and observed.state == "complete-nonempty"
        assert child_pid in observed.member_pids
        before = scope.normal_result(root, deadline=deadline)
        assert not before.normal and "owned_members_remaining" in before.errors
        assert scope.abort("observed-leak", deadline=deadline).cleanup_complete
        assert scope.snapshot(deadline=deadline, phase="final").state == "complete-empty"
        after = scope.normal_result(root, deadline=deadline)
        assert not after.normal
        assert set(before.errors) <= set(after.errors)
        assert "emergency_cleanup" in after.errors
    finally:
        cleanup(scope, deadline + 5)


def test_n3_outer_self_and_nested_worker_jobs_refuse_breakaway(tmp_path):
    from service_lifecycle_engine import WorkloadScope
    from service_lifecycle_engine.tests.native_member_classification import assert_members
    from service_lifecycle_engine.tests.owned_native_payload_proposal import spec, wait_empty
    deadline = time.monotonic() + 20
    outer = WorkloadScope.open(profile="windows-job-v1")
    try:
        root = outer.launch(spec("nested", tmp_path, deadline + 5))
        ready = read(tmp_path / "nested-ready", deadline)
        root_pid = ready["pid"]
        worker_pid = challenge(tmp_path, "worker", deadline)
        refusal = read(tmp_path / "breakaway", deadline)
        assert refusal == {"winerror": 5, "executed": False}
        assert not (tmp_path / "escape-canary").exists()
        observed = outer.snapshot(deadline=deadline, phase="observe")
        assert observed.complete
        assert_members(outer, observed, creators={root.creation_pid, ready["worker_creation_pid"]},
                       actors={root_pid, worker_pid}, deadline=deadline)
        (tmp_path / "nested-release").touch()
        assert root.wait(deadline).exit.code == 0
        outer.seal()
        wait_empty(outer, deadline=deadline)
        assert outer.normal_result(root, deadline=deadline).normal
    finally:
        cleanup(outer, deadline + 5)


def test_n4_controller_death_closes_last_inner_handle_without_verifier_help(tmp_path):
    from service_lifecycle_engine import WorkloadScope
    from service_lifecycle_engine.tests.native_member_classification import assert_members
    from service_lifecycle_engine.tests.owned_native_payload_proposal import spec
    deadline = time.monotonic() + 20
    recovery = WorkloadScope.open(profile="windows-job-v1")
    try:
        # Payload lifetimes extend to the cleanup boundary, not the witness
        # boundary; natural timeout must not masquerade as last-close cleanup.
        controller = recovery.launch(spec("controller", tmp_path, deadline + 5))
        ready = read(tmp_path / "controller-ready", deadline)
        controller_pid = ready["pid"]
        root_pid = challenge(tmp_path, "root", deadline)
        child_pid = challenge(tmp_path, "child", deadline)
        root_ready = read(tmp_path / "root-ready", deadline)
        assert root_ready["pid"] == root_pid and root_ready["child_pid"] == child_pid
        before = recovery.snapshot(deadline=deadline, phase="observe")
        assert before.complete
        assert_members(
            recovery, before,
            creators={controller.creation_pid, ready["root_creation_pid"], root_ready["child_creation_pid"]},
            actors={controller_pid, root_pid, child_pid}, deadline=deadline,
        )
        (tmp_path / "controller-die").touch()
        assert controller.wait(deadline).exit.code == 0
        while True:
            after = recovery.snapshot(deadline=deadline, phase="final")
            assert after.complete, after
            if after.state == "complete-empty":
                break
            assert time.monotonic() < deadline
            time.sleep(0.01)
        # No abort/close/termination before this assertion. No extra inner
        # handle in this verifier; inherited inner handles would prevent zero.
        assert after.member_pids == ()
    finally:
        cleanup(recovery, deadline + 5)
