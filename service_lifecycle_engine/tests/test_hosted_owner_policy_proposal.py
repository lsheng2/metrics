"""OWNER-POLICY proposal only; no hosting, pipe, native or deployment proof."""
import gc

import pytest

from service_lifecycle_engine.tests.hosted_owner_policy_support import (
    close_owner, dispatch, make_owner, request,
)


pytestmark = pytest.mark.xfail(
    reason="OWNER-POLICY-1..8: proposed interface, exact CP1 and implementation pending",
    raises=ImportError,
)


def test_registered_plan_boundary_rejects_wire_authority(monkeypatch, tmp_path):
    owner, kernel, _, _ = make_owner(monkeypatch, tmp_path)
    try:
        for field, value in (("argv", ["unsafe"]), ("environment", {"TOKEN": "synthetic"}),
                             ("pid", 987), ("path", "C:\\foreign"),
                             ("principal", "client-claim"), ("unexpected", "x")):
            result = dispatch(owner, request(1, **{field: value}))
            assert not result.accepted
            assert result.reason == "invalid_request"
        result = dispatch(owner, request(1, plan_digest="b" * 64))
        assert not result.accepted and result.reason == "unknown_plan"
        assert "job" not in kernel.events and "create" not in kernel.events
    finally:
        close_owner(owner, kernel)


def test_peer_and_namespace_mismatch_refuse_before_creation(monkeypatch, tmp_path):
    owner, kernel, _, _ = make_owner(monkeypatch, tmp_path)
    try:
        result = dispatch(owner, request(1), principal="foreign-principal")
        assert not result.accepted and result.reason == "principal_mismatch"
        for field in ("workspace_key", "instance_key", "epoch_id"):
            result = dispatch(owner, request(1, **{field: "foreign"}))
            assert not result.accepted and result.reason == "namespace_mismatch"
        assert "job" not in kernel.events and "create" not in kernel.events
    finally:
        close_owner(owner, kernel)


def test_request_replay_cannot_relaunch_or_renew_deadline(monkeypatch, tmp_path):
    owner, kernel, clock, paths = make_owner(monkeypatch, tmp_path)
    try:
        over_limit = dispatch(owner, request(1, deadline=41.0))
        assert not over_limit.accepted and over_limit.reason == "deadline_limit"
        assert "job" not in kernel.events and "create" not in kernel.events
        original = request(1)
        first = dispatch(owner, original)
        assert first.accepted and first.state == "ready"
        assert dispatch(owner, request(1)) == first
        original["deadline"] = 41.0
        changed = dispatch(owner, original)
        assert not changed.accepted and changed.reason == "request_conflict"
        for sequence, operation, excessive_deadline, expected_state in (
            (2, "status", 12.0, "ready"),
            (3, "stop", 26.0, "stopped"),
        ):
            before = tuple(kernel.events)
            rejected = dispatch(owner, request(
                sequence, operation, first.generation_id, deadline=excessive_deadline,
            ))
            assert not rejected.accepted and rejected.reason == "deadline_limit"
            assert tuple(kernel.events) == before
            assert not paths[-1].exists()
            valid = dispatch(owner, request(sequence, operation, first.generation_id))
            assert valid.accepted and valid.state == expected_state
        clock[0] = 12.0
        before = tuple(kernel.events)
        expired = dispatch(owner, request(4, "status", first.generation_id))
        assert not expired.accepted and expired.reason == "deadline"
        renewed = dispatch(owner, request(4, "status", first.generation_id, deadline=13.0))
        assert not renewed.accepted and renewed.reason == "request_conflict"
        assert tuple(kernel.events) == before
        assert kernel.events.count("create") == 1
    finally:
        close_owner(owner, kernel)


def test_evicted_request_is_unknown_and_never_executed_again(monkeypatch, tmp_path):
    owner, kernel, _, _ = make_owner(monkeypatch, tmp_path, capacity=1)
    try:
        first = dispatch(owner, request(1))
        assert first.state == "ready"
        observed = dispatch(owner, request(2, "status", first.generation_id))
        assert observed.state == "ready"
        repeated = dispatch(owner, request(1))
        assert not repeated.accepted
        assert repeated.state == "unknown" and repeated.reason == "receipt_evicted"
        assert kernel.events.count("create") == 1
    finally:
        close_owner(owner, kernel)


def test_owner_retains_generation_after_request_lifetime(monkeypatch, tmp_path):
    owner, kernel, _, _ = make_owner(monkeypatch, tmp_path)
    try:
        payload = request(1)
        receipt = dispatch(owner, payload)
        assert receipt.state == "ready" and receipt.generation_id
        del payload
        gc.collect()
        assert 200 not in kernel.closed and 100 not in kernel.closed
        observed = dispatch(owner, request(2, "status", receipt.generation_id))
        assert observed.state == "ready" and observed.generation_id == receipt.generation_id
        another = dispatch(owner, request(3))
        assert not another.accepted and another.reason == "generation_live"
        assert kernel.events.count("create") == 1
    finally:
        close_owner(owner, kernel)


def test_readiness_failure_aborts_and_closes_original_scope(monkeypatch, tmp_path):
    owner, kernel, _, _ = make_owner(monkeypatch, tmp_path, readiness_error=True)
    try:
        result = dispatch(owner, request(1))
        assert result.state == "aborted" and result.normal is False
        assert result.cleanup_complete is True
        assert ("terminate", 100) in kernel.events
        assert 200 in kernel.closed and 100 in kernel.closed
        assert kernel.events.count("create") == 1
    finally:
        close_owner(owner, kernel)


def test_normal_stop_uses_stopfile_and_original_capabilities(monkeypatch, tmp_path):
    owner, kernel, _, paths = make_owner(monkeypatch, tmp_path)
    try:
        started = dispatch(owner, request(1))
        assert started.state == "ready"
        stopped = dispatch(owner, request(2, "stop", started.generation_id))
        assert paths[-1].read_text(encoding="utf-8") == "10.0"
        assert stopped.state == "stopped" and stopped.normal is True
        assert stopped.forced is False and stopped.cleanup_complete is True
        assert ("terminate", 100) not in kernel.events
        assert 200 in kernel.closed and 100 in kernel.closed
    finally:
        close_owner(owner, kernel)


@pytest.mark.parametrize("outcome", ["query-denied", "nonzero", "remaining-member"])
def test_abnormal_stop_never_normalizes_failed_generation(monkeypatch, tmp_path, outcome):
    owner, kernel, _, _ = make_owner(monkeypatch, tmp_path)
    try:
        started = dispatch(owner, request(1))
        assert started.state == "ready"
        kernel.query_error = outcome == "query-denied"
        kernel.stop_outcome = outcome
        stopped = dispatch(owner, request(2, "stop", started.generation_id))
        assert stopped.state in ("unknown", "aborted") and stopped.normal is not True
        if outcome == "query-denied":
            replacement = dispatch(owner, request(3))
            assert not replacement.accepted
        assert kernel.events.count("create") == 1
    finally:
        close_owner(owner, kernel)
