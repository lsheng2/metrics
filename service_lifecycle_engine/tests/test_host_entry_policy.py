"""Native acquisition attempts remain consumed on failure or interruption."""
import pytest

from service_lifecycle_engine.tests.test_host_entry_factory_proposal import ENTRY, wire


@pytest.mark.parametrize("fault", [PermissionError("denied"), KeyboardInterrupt(), MemoryError()])
def test_failed_native_attempt_is_consumed_even_on_interrupt(monkeypatch, fault):
    harness = wire(monkeypatch)

    def fail(path):
        harness.events.append("native")
        raise fault

    monkeypatch.setattr(harness.verifier, "_enter_host_observer", fail)
    expected = harness.api.EntryProofError if isinstance(fault, Exception) else type(fault)
    with pytest.raises(expected):
        harness.api.HostObservationScope.enter(ENTRY)
    with pytest.raises(harness.api.EntryProofError):
        harness.api.HostObservationScope.enter(ENTRY)
    assert harness.events.count("native") == 1
