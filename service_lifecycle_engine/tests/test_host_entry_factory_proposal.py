"""Proposed one-shot entry gate; OS evidence and admission are IO doubles."""

from copy import deepcopy
from importlib import import_module
import ctypes
import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


ENTRY = Path(__file__).resolve()
IDENTITY = {
    "platform": "win32", "python_version": [3, 13, 10],
    "executable_sha256": "1" * 64,
    "bootstrap_files": {
        "pyvenv.cfg": "2" * 64,
        "site-packages/pywin32.pth": "3" * 64,
        "site-packages/win32/lib/pywin32_bootstrap.py": "4" * 64,
    },
}
PROFILE = {
    **deepcopy(IDENTITY), "schema_version": 1,
    "profile_id": "windows-isolated-serve-v1",
    "entry_files": {str(ENTRY): "5" * 64},
}
FACTS = {
    **deepcopy(IDENTITY),
    "isolated": True, "ignore_environment": True, "no_user_site": True,
    "safe_path": True, "bootstrap_complete": True, "customization_modules": [],
    "entry_file": str(ENTRY), "original_entry_file": str(ENTRY),
    "entry_sha256": "5" * 64, "invocation": "direct-file", "phase": "entry-prelude",
}


pending = pytest.mark.xfail(reason="OWN-ENTRY-ATOMIC correction awaits approval and implementation")


def wire(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Entry gate tests must not invoke the native kernel")

    monkeypatch.setattr(ctypes, "WinDLL", forbidden)
    api = import_module("service_lifecycle_engine")
    verifier = import_module("service_lifecycle_engine._host_entry")
    facts = deepcopy(FACTS)
    events = []
    observer = object()

    def policy(entry_file):
        assert entry_file == ENTRY
        events.append("policy")
        return deepcopy(PROFILE)

    def observe(entry_file):
        assert entry_file == ENTRY
        events.append("facts")
        return deepcopy(facts)

    def admit(entry_file):
        assert entry_file == ENTRY
        events.append("native")
        return observer

    monkeypatch.setattr(verifier, "_admission_state", "new")
    monkeypatch.setattr(verifier, "_read_entry_profile", policy)
    monkeypatch.setattr(verifier, "_read_current_entry_facts", observe)
    monkeypatch.setattr(verifier, "_enter_host_observer", admit)
    return SimpleNamespace(api=api, verifier=verifier, facts=facts, events=events, observer=observer)


@pending
def test_policy_location_is_bound_to_library_deployment_not_request_or_cwd(monkeypatch, tmp_path):
    api = import_module("service_lifecycle_engine")
    verifier = import_module("service_lifecycle_engine._host_entry")
    expected = (
        Path(api.__file__).resolve().parent.parent
        / "ops" / "entry" / "windows-isolated-serve-v1.json"
    )
    reads = []

    def open_policy(path, mode="r", *args, **kwargs):
        reads.append(path)
        assert path == expected
        content = json.dumps(PROFILE)
        return io.BytesIO(content.encode("utf-8")) if "b" in mode else io.StringIO(content)

    monkeypatch.chdir(tmp_path)
    with monkeypatch.context() as reader:
        reader.setattr(Path, "open", open_policy)
        result = verifier._read_entry_profile(tmp_path / "untrusted" / "manage.py")
    assert result == PROFILE
    assert reads == [expected]


@pending
def test_enter_verifies_actual_entry_before_single_native_admission(monkeypatch):
    harness = wire(monkeypatch)
    result = harness.api.HostObservationScope.enter(ENTRY)
    assert result is harness.observer
    assert harness.events == ["policy", "facts", "native"]


@pending
@pytest.mark.parametrize("forged", [
    object(), {"entry_file": str(ENTRY), "bootstrap_complete": True},
    SimpleNamespace(entry_file=ENTRY, bootstrap_complete=True),
], ids=["object", "dict", "eligibility"])
def test_caller_evidence_never_selects_or_authorizes_entry(monkeypatch, forged):
    harness = wire(monkeypatch)
    with pytest.raises(harness.api.EntryProofError):
        harness.api.HostObservationScope.enter(forged)
    assert harness.events == []


@pending
def test_direct_late_entry_is_refused_even_for_a_listed_path(monkeypatch):
    harness = wire(monkeypatch)
    harness.facts["phase"] = "application"
    with pytest.raises(harness.api.EntryProofError) as error:
        harness.api.HostObservationScope.enter(ENTRY)
    assert error.value.code == "entry_not_fresh"
    assert harness.events == ["policy", "facts"]


@pending
def test_factory_does_not_trust_an_earlier_application_eligibility_check(monkeypatch):
    harness = wire(monkeypatch)
    harness.facts["bootstrap_files"]["site-packages/pywin32.pth"] = "9" * 64
    with pytest.raises(harness.api.EntryProofError) as error:
        harness.api.HostObservationScope.enter(ENTRY)
    assert error.value.code == "entry_profile_mismatch"
    assert harness.events == ["policy", "facts"]


@pending
def test_direct_reentry_cannot_start_a_new_coverage_interval(monkeypatch):
    harness = wire(monkeypatch)
    assert harness.api.HostObservationScope.enter(ENTRY) is harness.observer
    with pytest.raises(harness.api.EntryProofError):
        harness.api.HostObservationScope.enter(ENTRY)
    assert harness.events == ["policy", "facts", "native"]


@pending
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
    assert harness.events == ["policy", "facts", "native"]
