"""Proposed ordinary-entry behavior; synthetic kernel only, not a server smoke."""
import ctypes
from importlib import import_module
import os
from pathlib import Path
import runpy
import subprocess
import sys
from types import SimpleNamespace

import pytest

from service_lifecycle_engine.tests.test_host_observer_adapter import adapter

ENTRY = Path(__file__).resolve().parents[2] / "manage.py"


@pytest.fixture
def ordinary_entry(monkeypatch, tmp_path):
    def forbidden(*args, **kwargs):
        raise AssertionError("No process, console or bootstrap inspection is authorized")

    native, kernel = adapter(monkeypatch)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(os, "kill", forbidden)
    for name in ("_exit", "execv", "execve", "spawnv", "spawnve", "startfile"):
        if hasattr(os, name):
            monkeypatch.setattr(os, name, forbidden)
    monkeypatch.setattr(import_module("_winapi"), "CreateProcess", forbidden)
    monkeypatch.setattr(ctypes, "WinDLL", forbidden)
    subject = import_module("ai_host.entry_admission")
    verifier = import_module("service_lifecycle_engine._host_entry")
    monkeypatch.setattr(subject, "_admitted_entry", None)
    monkeypatch.setattr(verifier, "_admission_state", "new")
    monkeypatch.setattr(verifier, "_policy_directory", lambda: tmp_path / "not-issued", raising=False)
    monkeypatch.setattr(verifier, "_read_current_entry_facts", forbidden, raising=False)
    events = []
    original_assign = kernel.AssignProcessToJobObject

    def assign(job, process):
        result = original_assign(job, process)
        events.append("observe-self")
        return result

    monkeypatch.setattr(kernel, "AssignProcessToJobObject", assign)
    try:
        yield SimpleNamespace(subject=subject, kernel=kernel, events=events, native=native)
    finally:
        observer = subject.get_admitted_observer()
        if observer is not None:
            observer.close()


def wire_manage(monkeypatch, harness, arguments):
    from ai_host import exit_inventory
    from django.core import management

    monkeypatch.setattr(exit_inventory, "install_exit_capture",
                        lambda: harness.events.append("capture"))

    def dispatch(argv):
        assert argv == arguments
        assert harness.subject.get_admitted_observer() is not None
        harness.events.append("dispatch")

    monkeypatch.setattr(management, "execute_from_command_line", dispatch)
    monkeypatch.setattr(sys, "argv", arguments)
    monkeypatch.setattr(sys, "path", sys.path[:])
    monkeypatch.setenv("DJANGO_SETTINGS_MODULE", "metrics.settings.test")
    return runpy.run_path(str(ENTRY), run_name="ordinary_entry_proposal")["main"]


@pytest.mark.xfail(reason="ORDINARY-SERVE-1 pending amended CP1", strict=True)
def test_manage_dispatches_without_profile_or_console_control(monkeypatch, ordinary_entry, tmp_path):
    arguments = [str(ENTRY), "serve", "--port", "0",
                 "--stop-file", str(tmp_path / "stop"), "--drain-timeout-seconds", "47"]
    main = wire_manage(monkeypatch, ordinary_entry, arguments)
    main()
    assert ordinary_entry.events == ["capture", "observe-self", "dispatch"]
    assert ordinary_entry.kernel.events.count(("assign", 100, -1)) == 1


@pytest.mark.xfail(reason="ORDINARY-SERVE-2 pending amended CP1", strict=True)
@pytest.mark.parametrize("relocated", [False, True], ids=["working-tree", "relocated"])
def test_observer_needs_no_path_bound_profile_and_is_reused(
        monkeypatch, ordinary_entry, tmp_path, relocated):
    entry = ENTRY
    if relocated:
        entry = tmp_path / "manage.py"
        entry.write_text("# Synthetic relocated entry\n", encoding="ascii")
    first = ordinary_entry.subject.admit_current_entry(entry)
    second = ordinary_entry.subject.admit_current_entry(entry)
    assert first is second
    assert ordinary_entry.kernel.events.count(("create",)) == 1
    assert ordinary_entry.kernel.events.count(("assign", 100, -1)) == 1
    assert ("query-only",) in ordinary_entry.kernel.events
    assert ("close", 100) in ordinary_entry.kernel.events


@pytest.mark.xfail(reason="ORDINARY-SERVE-3 pending amended CP1", strict=True)
def test_observation_failure_still_refuses_before_django_dispatch(monkeypatch, ordinary_entry):
    original = PermissionError("Synthetic self-observation admission denied")
    ordinary_entry.kernel.fault = original
    main = wire_manage(monkeypatch, ordinary_entry, [str(ENTRY), "serve", "--port", "0"])
    with pytest.raises(SystemExit) as caught:
        main()
    assert caught.value.code == 3
    assert ordinary_entry.events == ["capture"]
    assert ordinary_entry.subject.get_admitted_observer() is None
    assert ("create",) in ordinary_entry.kernel.events
    assert ("assign", 100, -1) in ordinary_entry.kernel.events
    assert ("close", 100) in ordinary_entry.kernel.events


@pytest.mark.xfail(reason="ORDINARY-SERVE-5 pending amended CP1", strict=True)
def test_observation_refusal_reports_api_and_win32_error(monkeypatch, ordinary_entry, capsys):
    fault = PermissionError("Synthetic native assignment denial")
    fault.winerror = 5
    ordinary_entry.kernel.fault = fault
    main = wire_manage(monkeypatch, ordinary_entry, [str(ENTRY), "serve", "--port", "0"])
    with pytest.raises(SystemExit) as caught:
        main()
    assert caught.value.code == 3
    stderr = capsys.readouterr().err
    assert "AssignProcessToJobObject" in stderr
    assert "winerror=5" in stderr
    assert "dispatch" not in ordinary_entry.events


@pytest.mark.xfail(reason="ORDINARY-SERVE-6 pending amended CP1", strict=True)
def test_non_windows_entry_refuses_explicitly_before_acquisition(
        monkeypatch, ordinary_entry, capsys):
    verifier = import_module("service_lifecycle_engine._host_entry")
    monkeypatch.setattr(verifier, "os", SimpleNamespace(name="posix"), raising=False)
    main = wire_manage(monkeypatch, ordinary_entry, [str(ENTRY), "serve", "--port", "0"])
    with pytest.raises(SystemExit) as caught:
        main()
    assert caught.value.code == 3
    assert "unsupported_platform" in capsys.readouterr().err
    assert ordinary_entry.kernel.events == []
    assert ordinary_entry.events == ["capture"]
