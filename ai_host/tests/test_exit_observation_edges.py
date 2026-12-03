"""Missing evidence must never unlock resource-dependent cleanup."""
import pytest

from ai_host.tests.test_host_observation_cleanup_proposal import boundary, snapshot


def test_absent_original_observer_does_not_attempt_late_admission(boundary, monkeypatch):
    from ai_host import entry_admission

    monkeypatch.setattr(entry_admission, "_admitted_entry", None)

    def forbidden(*args):
        raise AssertionError("exit cannot mint entry coverage")

    monkeypatch.setattr(entry_admission, "admit_current_entry", forbidden)
    monkeypatch.setattr(boundary.inventory, "_host_observer", entry_admission.get_admitted_observer)
    inventory = boundary.inventory.collect_exit_inventory()
    inventory.cleanup_callbacks()
    assert not boundary.released.exists()
    assert "child_inventory_failed" in inventory.errors
    assert inventory.report["scope"]["state"] == "unknown"


def test_missing_command_is_unknown_not_zero_producers(boundary, monkeypatch):
    from ai_host import _producer_fence

    monkeypatch.setattr(_producer_fence, "_active_fence", None)
    monkeypatch.setattr(boundary.inventory, "_producer_status",
                        lambda: _producer_fence.current_fence().snapshot())
    inventory = boundary.inventory.collect_exit_inventory()
    inventory.cleanup_callbacks()
    assert not boundary.released.exists()
    assert "producer_unsealed" in inventory.errors
    assert inventory.report["producers"]["state"] == "unknown"


@pytest.mark.parametrize("drift", ["missing-self", "wrong-role", "truthy-complete"])
def test_unbound_snapshot_cannot_certify_empty(boundary, drift):
    observation = snapshot()
    if drift == "missing-self":
        observation.member_pids = ()
    elif drift == "wrong-role":
        observation.role = "workload"
    else:
        observation.complete = "yes"
    boundary.observer.snapshot = lambda **kwargs: observation
    inventory = boundary.inventory.collect_exit_inventory()
    inventory.cleanup_callbacks()
    assert not boundary.released.exists()
    assert "child_inventory_failed" in inventory.errors
