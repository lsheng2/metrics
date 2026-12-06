"""Pending non-reserving offer oracles; no Windows service or pipe execution."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest

from service_lifecycle_engine.tests.hosted_owner_policy_support import (
    close_owner, dispatch, make_owner, request,
)
from service_lifecycle_engine.tests.test_owner_host_lifetime_proposal import reject_native_io


@pytest.mark.xfail(reason="OWNER-WIRE-3 pending exact CP1")
def test_offer_does_not_reserve_sequence_or_replace_replay_authority(monkeypatch, tmp_path):
    from service_lifecycle_engine import OwnerHostOffer

    owner, kernel, _, _ = make_owner(monkeypatch, tmp_path)
    try:
        for _ in range(2):
            assert owner.peek_next_sequence() == OwnerHostOffer(True, "ok", 1)
        payload = request(1, deadline=10.0)
        receipt = dispatch(owner, payload)
        assert receipt.reason == "deadline"
        assert owner.peek_next_sequence() == OwnerHostOffer(True, "ok", 2)
        assert dispatch(owner, payload) == receipt
        assert owner.peek_next_sequence() == OwnerHostOffer(True, "ok", 2)
    finally:
        close_owner(owner, kernel)
    assert owner.peek_next_sequence() == OwnerHostOffer(False, "owner_closed", None)


@pytest.mark.xfail(reason="OWNER-WIRE-3 pending exact CP1")
def test_offer_refuses_contention_without_waiting_for_dispatch():
    from service_lifecycle_engine import (
        HostedServiceOwner, OwnerHostOffer, OwnerNamespace, RegisteredWorkloadPlan,
    )

    entered, release = Event(), Event()
    clock_calls = []

    def clock():
        clock_calls.append(None)
        if len(clock_calls) == 2:
            entered.set()
            if not release.wait(5):
                raise TimeoutError("Synthetic dispatch was not released")
        return 10.0

    def forbidden(*args):
        raise AssertionError("Expired request must not launch or check a service")

    owner = HostedServiceOwner(
        OwnerNamespace("workspace-a", "instance-a", "epoch-a"),
        "synthetic-principal",
        {"api": RegisteredWorkloadPlan(
            "a" * 64, forbidden, forbidden,
            {"start": 30.0, "status": 1.0, "stop": 15.0},
        )},
        8, clock, 5.0,
    )
    with ThreadPoolExecutor(max_workers=2) as workers:
        pending = workers.submit(dispatch, owner, request(1, deadline=10.0))
        try:
            assert entered.wait(2), "Dispatch did not reach its clock boundary"
            offer = workers.submit(owner.peek_next_sequence).result(timeout=1)
            assert offer == OwnerHostOffer(False, "owner_busy", None)
            assert len(clock_calls) == 2
            assert not pending.done()
        finally:
            release.set()
            pending.result(timeout=2)
            owner.close(deadline=15.0)


@pytest.mark.xfail(reason="OWNER-WIRE-3 pending exact CP1")
def test_offer_does_not_read_clock_or_registered_plan_fields():
    from service_lifecycle_engine import (
        HostedServiceOwner, OwnerHostOffer, OwnerNamespace, RegisteredWorkloadPlan,
    )

    guarded, clock_calls = [False], []

    class GuardedPlan(RegisteredWorkloadPlan):
        def __getattribute__(self, name):
            if guarded[0] and name in {"plan_digest", "build_launch_spec", "readiness", "limits"}:
                raise AssertionError("Sequence offer must not inspect registered plan fields")
            return object.__getattribute__(self, name)

    def clock():
        clock_calls.append(None)
        return 10.0

    def forbidden(*args):
        raise AssertionError("Sequence offer must not create or inspect a workload")

    plan = GuardedPlan("a" * 64, forbidden, forbidden,
                       {"start": 30.0, "status": 1.0, "stop": 15.0})
    owner = HostedServiceOwner(OwnerNamespace("workspace-a", "instance-a", "epoch-a"),
                               "synthetic-principal", {"api": plan}, 8, clock, 5.0)
    guarded[0] = True
    try:
        before = len(clock_calls)
        assert owner.peek_next_sequence() == OwnerHostOffer(True, "ok", 1)
        assert owner.peek_next_sequence() == OwnerHostOffer(True, "ok", 1)
        assert len(clock_calls) == before
    finally:
        guarded[0] = False
        owner.close(deadline=15.0)
