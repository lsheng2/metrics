"""Pure policy negatives; bypassing strict evidence must never reach admission."""
from copy import deepcopy
from importlib import import_module

import pytest

from service_lifecycle_engine.tests.test_host_entry_factory_proposal import ENTRY, PROFILE, wire


@pytest.mark.parametrize("key,value,code", [
    ("isolated", 1, "entry_not_isolated"),
    ("ignore_environment", False, "entry_not_isolated"),
    ("no_user_site", "yes", "entry_not_isolated"),
    ("safe_path", False, "entry_not_isolated"),
    ("bootstrap_complete", "yes", "entry_bootstrap_unknown"),
    ("customization_modules", ["sitecustomize"], "entry_bootstrap_unknown"),
    ("platform", "linux", "entry_profile_mismatch"),
    ("python_version", [3, 13, 7], "entry_profile_mismatch"),
    ("executable_sha256", "9" * 64, "entry_profile_mismatch"),
    ("entry_sha256", "9" * 64, "entry_profile_mismatch"),
    pytest.param("original_entry_file", str(ENTRY.parent / "other.py"), "entry_not_direct",
                 id="foreign-original-entry"),
    ("invocation", "embedded", "entry_not_direct"),
    ("phase", "unknown", "entry_bootstrap_unknown"),
])
def test_strict_evidence_before_native(monkeypatch, key, value, code):
    harness = wire(monkeypatch)
    harness.facts[key] = value
    for _ in range(2):
        with pytest.raises(harness.api.EntryProofError) as caught:
            harness.api.HostObservationScope.enter(ENTRY)
        assert caught.value.code == code
    assert "native" not in harness.events


@pytest.mark.parametrize("failure,code", [
    (FileNotFoundError(), "entry_profile_unavailable"),
    (PermissionError(), "entry_profile_unavailable"),
    (ValueError(), "entry_profile_invalid"),
])
def test_primary_read_failure_mapping(monkeypatch, failure, code):
    harness = wire(monkeypatch)

    def fail(path):
        raise failure

    monkeypatch.setattr(harness.verifier, "_read_entry_profile", fail)
    with pytest.raises(harness.api.EntryProofError) as caught:
        harness.api.HostObservationScope.enter(ENTRY)
    assert caught.value.code == code
    assert caught.value.__cause__ is failure
    assert harness.events == []


@pytest.mark.parametrize("mutate", [
    lambda p: p.clear(),
    lambda p: p.update(schema_version=True),
    lambda p: p.update(profile_id="other"),
    lambda p: p.update(unapproved=True),
    lambda p: p.update(entry_files={}),
])
def test_malformed_envelope_refused(monkeypatch, mutate):
    harness = wire(monkeypatch)
    profile = deepcopy(PROFILE)
    mutate(profile)
    monkeypatch.setattr(harness.verifier, "_read_entry_profile", lambda path: profile)
    with pytest.raises(harness.api.EntryProofError) as caught:
        harness.api.HostObservationScope.enter(ENTRY)
    assert caught.value.code == "entry_profile_invalid"
    assert harness.events == []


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


def test_late_refusal_is_repeatable(monkeypatch):
    harness = wire(monkeypatch)
    harness.facts["phase"] = "application"
    for _ in range(2):
        with pytest.raises(harness.api.EntryProofError) as caught:
            harness.api.HostObservationScope.enter(ENTRY)
        assert caught.value.code == "entry_not_fresh"
    assert harness.verifier._admission_state == "new"


def test_no_issued_profile_is_fail_closed(monkeypatch, tmp_path):
    subject = import_module("service_lifecycle_engine._host_entry")
    monkeypatch.setattr(subject, "_policy_directory", lambda: tmp_path)
    with pytest.raises(FileNotFoundError):
        subject._read_entry_profile(ENTRY)


def test_duplicate_primary_fields_are_malformed_not_last_value_wins(monkeypatch, tmp_path):
    subject = import_module("service_lifecycle_engine._host_entry")
    monkeypatch.setattr(subject, "_policy_directory", lambda: tmp_path)
    (tmp_path / "windows-isolated-serve-v1.json").write_text(
        '{"schema_version": 2, "schema_version": 1}', encoding="utf-8")
    with pytest.raises(ValueError):
        subject._read_entry_profile(ENTRY)
