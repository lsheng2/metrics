"""Retained ordinary-entry identity, native-failure and dispatch invariants."""
from pathlib import Path
import runpy
import sys

import pytest

from ai_host.tests.entry_admission_support import ENTRY, wire_admission


def test_caller_assertion_is_not_an_entry_proof(monkeypatch):
    harness = wire_admission(monkeypatch)
    with pytest.raises(TypeError):
        harness.subject.admit_current_entry(ENTRY, no_children=True)
    assert harness.events == []


def test_eligible_entry_admits_once_and_reuses_original_scope(monkeypatch):
    harness = wire_admission(monkeypatch)
    first = harness.subject.admit_current_entry(ENTRY)
    second = harness.subject.admit_current_entry(ENTRY)
    assert first is harness.observer and second is first
    assert harness.events == ["observer-created"]


def test_existing_scope_does_not_admit_a_different_entry(monkeypatch):
    harness = wire_admission(monkeypatch)
    original = harness.subject.admit_current_entry(ENTRY)
    with pytest.raises(harness.subject.EntryAdmissionError) as refused:
        harness.subject.admit_current_entry(ENTRY.parent / "other.py")
    assert refused.value.code == "entry_identity_changed"
    assert original is harness.observer
    assert harness.events == ["observer-created"]


def test_failed_native_admission_has_no_fallback(monkeypatch):
    harness = wire_admission(monkeypatch)
    fault = PermissionError("synthetic native admission denied")

    def refuse(entry_file):
        harness.events.append("admission-attempt")
        raise fault

    monkeypatch.setattr(harness.verifier, "_enter_host_observer", refuse)
    with pytest.raises(harness.subject.EntryAdmissionError) as refused:
        harness.subject.admit_current_entry(ENTRY)
    assert refused.value.code == "entry_observation_failed"
    assert refused.value.__cause__ is fault
    assert harness.events == ["admission-attempt"]


def manage_module():
    return runpy.run_path(str(ENTRY), run_name="ownership_contract_import")


def test_manage_refusal_precedes_django_import_and_has_no_dispatch(monkeypatch):
    import builtins
    from ai_host import exit_inventory
    from django.core import management

    harness = wire_admission(monkeypatch)
    events = []

    def reject(entry_file):
        assert Path(entry_file).resolve() == ENTRY
        events.append("admission")
        raise harness.subject.EntryAdmissionError("entry_observation_failed")

    monkeypatch.setattr(harness.subject, "admit_current_entry", reject)
    monkeypatch.setattr(exit_inventory, "install_exit_capture", lambda: events.append("capture"))
    monkeypatch.setattr(management, "execute_from_command_line", lambda argv: events.append("dispatch"))
    monkeypatch.setattr(sys, "argv", [str(ENTRY), "serve", "--port", "0"])
    scope = manage_module()
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name == "django" or name.startswith("django."):
            events.append("django-import")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    with pytest.raises(SystemExit) as refused:
        scope["main"]()
    assert refused.value.code == 3
    assert events == ["capture", "admission"]


def test_manage_preserves_explicit_business_deadline_arguments(monkeypatch):
    from ai_host import exit_inventory
    from django.core import management

    harness = wire_admission(monkeypatch)
    events, calls = [], []
    arguments = [str(ENTRY), "serve", "--drain-timeout-seconds", "47", "--port", "0"]
    monkeypatch.setattr(exit_inventory, "install_exit_capture", lambda: events.append("capture"))

    def admit(entry_file):
        assert Path(entry_file).resolve() == ENTRY
        events.append("admission")
        return harness.observer

    def dispatch(argv):
        events.append("dispatch")
        calls.append(list(argv))

    monkeypatch.setattr(harness.subject, "admit_current_entry", admit)
    monkeypatch.setattr(management, "execute_from_command_line", dispatch)
    monkeypatch.setattr(sys, "argv", arguments[:])
    manage_module()["main"]()
    assert events == ["capture", "admission", "dispatch"]
    assert calls == [arguments]


def test_manage_uses_its_own_project_path_not_working_directory(monkeypatch, tmp_path):
    from ai_host import exit_inventory
    from django.core import management

    harness = wire_admission(monkeypatch)
    monkeypatch.setattr(exit_inventory, "install_exit_capture", lambda: None)
    monkeypatch.setattr(harness.subject, "admit_current_entry", lambda entry_file: harness.observer)
    seen = []
    monkeypatch.setattr(management, "execute_from_command_line", lambda argv: seen.append(sys.path[0]))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "path", [str(tmp_path), *[
        item for item in sys.path if Path(item or ".").resolve() != ENTRY.parent
    ]])
    monkeypatch.setattr(sys, "argv", [str(ENTRY), "serve"])
    manage_module()["main"]()
    assert seen == [str(ENTRY.parent)]


def test_nonserve_management_does_not_allocate_host_observation(monkeypatch):
    from ai_host import exit_inventory
    from django.core import management

    harness = wire_admission(monkeypatch)
    events = []
    monkeypatch.setattr(exit_inventory, "install_exit_capture", lambda: events.append("capture"))
    monkeypatch.setattr(harness.subject, "admit_current_entry", lambda entry_file: events.append("admission"))
    monkeypatch.setattr(management, "execute_from_command_line", lambda argv: events.append(tuple(argv)))
    monkeypatch.setattr(sys, "argv", [str(ENTRY), "check"])
    manage_module()["main"]()
    assert events == [(str(ENTRY), "check")]
