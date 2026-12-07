"""Current-process factory invariants retained after profile retirement."""
import ctypes
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

import pytest

ENTRY = Path(__file__).resolve()


def wire(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Factory tests must not invoke native IO")

    monkeypatch.setattr(ctypes, "WinDLL", forbidden)
    api = import_module("service_lifecycle_engine")
    verifier = import_module("service_lifecycle_engine._host_entry")
    events, observer = [], object()

    def admit(entry_file):
        assert entry_file == ENTRY
        events.append("native")
        return observer

    monkeypatch.setattr(verifier, "_admission_state", "new")
    monkeypatch.setattr(verifier, "_enter_host_observer", admit)
    return SimpleNamespace(api=api, verifier=verifier, events=events, observer=observer)


def test_enter_observes_current_process_once(monkeypatch):
    harness = wire(monkeypatch)
    assert harness.api.HostObservationScope.enter(ENTRY) is harness.observer
    assert harness.events == ["native"]


@pytest.mark.parametrize("forged", [
    object(), {"entry_file": str(ENTRY), "bootstrap_complete": True},
    SimpleNamespace(entry_file=ENTRY, bootstrap_complete=True),
], ids=["object", "dict", "eligibility"])
def test_caller_evidence_never_selects_or_authorizes_entry(monkeypatch, forged):
    harness = wire(monkeypatch)
    with pytest.raises(harness.api.EntryProofError):
        harness.api.HostObservationScope.enter(forged)
    assert harness.events == []


def test_direct_reentry_cannot_start_a_new_coverage_interval(monkeypatch):
    harness = wire(monkeypatch)
    assert harness.api.HostObservationScope.enter(ENTRY) is harness.observer
    with pytest.raises(harness.api.EntryProofError):
        harness.api.HostObservationScope.enter(ENTRY)
    assert harness.events == ["native"]


def test_native_failure_preserves_cause_without_retry_or_fallback(monkeypatch):
    harness = wire(monkeypatch)
    fault = PermissionError("synthetic self-Job admission denied")

    def denied(entry_file):
        harness.events.append("native")
        raise fault

    monkeypatch.setattr(harness.verifier, "_enter_host_observer", denied)
    with pytest.raises(harness.api.EntryProofError) as error:
        harness.api.HostObservationScope.enter(ENTRY)
    assert error.value.code == "entry_observation_failed"
    assert error.value.__cause__ is fault
    assert harness.events == ["native"]
