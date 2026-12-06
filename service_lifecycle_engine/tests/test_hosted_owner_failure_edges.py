from importlib import import_module
from pathlib import Path

import pytest

from service_lifecycle_engine import (
    HostedServiceOwner, LaunchSpec, OwnerNamespace, RegisteredWorkloadPlan, StdioSpec, StopFile,
)
from service_lifecycle_engine.tests.hosted_owner_policy_support import (
    close_owner, dispatch, make_owner, request,
)


def custom_owner(monkeypatch, tmp_path, readiness):
    unused, kernel, clock, paths = make_owner(monkeypatch, tmp_path)
    unused.close(deadline=15.0)

    def build(generation_id):
        path = tmp_path / generation_id
        path.mkdir()
        paths.append(path / "stop")
        return LaunchSpec(("worker",), Path("C:\\owned"), (), StdioSpec(),
                          stop=StopFile(paths[-1]))

    plan = RegisteredWorkloadPlan(
        "a" * 64, build, lambda root, deadline: readiness(root, deadline, clock),
        {"start": 30.0, "status": 1.0, "stop": 15.0},
    )
    owner = HostedServiceOwner(OwnerNamespace("workspace-a", "instance-a", "epoch-a"),
                               "synthetic-principal", {"api": plan}, 8, lambda: clock[0], 5.0)
    return owner, kernel, clock, paths


def test_late_readiness_never_publishes_ready(monkeypatch, tmp_path):
    def late(root, deadline, clock):
        clock[0] = deadline
        return True

    owner, kernel, _, _ = custom_owner(monkeypatch, tmp_path, late)
    try:
        result = dispatch(owner, request(1))
        assert result.state == "aborted" and result.normal is False
        assert result.cleanup_complete is True
        assert dispatch(owner, request(1)) == result
        assert kernel.events.count("create") == 1
    finally:
        close_owner(owner, kernel)


def test_readiness_interruption_preserves_non_replayable_failure(monkeypatch, tmp_path):
    def interrupted(root, deadline, clock):
        raise KeyboardInterrupt("synthetic interruption")

    owner, kernel, _, _ = custom_owner(monkeypatch, tmp_path, interrupted)
    try:
        with pytest.raises(KeyboardInterrupt):
            dispatch(owner, request(1))
        replay = dispatch(owner, request(1))
        assert replay.state in ("unknown", "aborted") and replay.normal is not True
        assert replay.cleanup_complete is True
        assert kernel.events.count("create") == 1
    finally:
        close_owner(owner, kernel)


def test_close_preserves_cleanup_interruption_after_releasing_handles(monkeypatch, tmp_path):
    owner, kernel, _, _ = make_owner(monkeypatch, tmp_path)
    started = dispatch(owner, request(1))
    assert started.state == "ready"

    def interrupted(*args):
        raise KeyboardInterrupt("cleanup interrupted")

    monkeypatch.setattr(kernel, "TerminateJobObject", interrupted)
    try:
        with pytest.raises(KeyboardInterrupt):
            owner.close(deadline=15.0)
        assert 200 in kernel.closed and 100 in kernel.closed
        assert not dispatch(owner, request(2)).accepted
    finally:
        close_owner(owner, kernel)


def test_new_request_failure_never_reuses_previous_normal_receipt(monkeypatch, tmp_path):
    owner, kernel, _, _ = make_owner(monkeypatch, tmp_path)
    try:
        started = dispatch(owner, request(1))
        stopped = dispatch(owner, request(2, "stop", started.generation_id))
        assert stopped.normal is True

        def failed_identity():
            raise OSError("synthetic identity allocation failure")

        monkeypatch.setattr(import_module("service_lifecycle_engine._hosted_owner"),
                            "uuid4", failed_identity)
        failed = dispatch(owner, request(3))
        assert failed.state == "unknown" and failed.normal is False
        assert failed.generation_id is None
        assert failed.errors == ("OSError",)
        assert dispatch(owner, request(3)) == failed
        assert dispatch(owner, request(2, "stop", started.generation_id)) == stopped
        assert kernel.events.count("create") == 1
    finally:
        close_owner(owner, kernel)


def test_foreign_generation_and_sequence_gap_have_no_io(monkeypatch, tmp_path):
    owner, kernel, _, paths = make_owner(monkeypatch, tmp_path)
    try:
        started = dispatch(owner, request(1))
        before = tuple(kernel.events)
        rejected = dispatch(owner, request(3, "stop", started.generation_id))
        assert not rejected.accepted and rejected.reason == "sequence_gap"
        rejected = dispatch(owner, request(2, "stop", "foreign-generation"))
        assert not rejected.accepted and rejected.reason == "generation_mismatch"
        assert tuple(kernel.events) == before and not paths[-1].exists()
        assert dispatch(owner, request(3, "status", started.generation_id)).state == "ready"
    finally:
        close_owner(owner, kernel)


def test_non_string_peer_cannot_impersonate_registered_principal(monkeypatch, tmp_path):
    class ForgedPeer:
        def __eq__(self, other):
            return True

    owner, kernel, _, _ = make_owner(monkeypatch, tmp_path)
    try:
        result = dispatch(owner, request(1), principal=ForgedPeer())
        assert not result.accepted and result.reason == "principal_mismatch"
        assert "job" not in kernel.events
    finally:
        close_owner(owner, kernel)
