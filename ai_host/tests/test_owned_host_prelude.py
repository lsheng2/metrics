"""Exercise native payload dispatch without creating any workload."""
import ctypes
import subprocess
import sys

import pytest


@pytest.mark.parametrize("mode", ["n5", "n6", "late-child"])
def test_application_refusal_keeps_the_same_capture_prelude(monkeypatch, tmp_path, mode):
    from ai_host import entry_admission, exit_inventory
    from ai_host.tests import owned_host_entry_proposal as payload

    def forbidden(*args, **kwargs):
        raise AssertionError("Pure prelude dispatch cannot invoke native IO")

    monkeypatch.setattr(ctypes, "WinDLL", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(sys, "argv", [str(payload.ENTRY), mode, str(tmp_path), "20"])
    monkeypatch.setattr(sys, "path", sys.path[:])
    events = []
    observer = object()

    def admit(entry):
        assert entry == payload.ENTRY
        events.append("admit")
        return observer

    def normal(value, directory, deadline):
        assert value is observer and directory == tmp_path and deadline == 20
        events.append("normal")

    def late(directory, deadline):
        assert directory == tmp_path and deadline == 20
        events.append("application")

    monkeypatch.setattr(exit_inventory, "install_exit_capture", lambda: events.append("capture"))
    monkeypatch.setattr(entry_admission, "admit_current_entry", admit)
    monkeypatch.setattr(payload, "observer_close", normal)
    monkeypatch.setattr(payload, "finalizer_late_child", normal)
    monkeypatch.setattr(payload, "late_child", late)
    payload.main()
    assert events == (["capture", "application"] if mode == "late-child"
                      else ["capture", "admit", "normal"])
