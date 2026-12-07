"""Synthetic native acquisition boundary, without bootstrap/profile simulation."""
import ctypes
from importlib import import_module
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

ENTRY = Path(__file__).resolve().parents[2] / "manage.py"


def wire_admission(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Entry tests must not create native processes")

    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(ctypes, "WinDLL", forbidden)
    monkeypatch.setattr(sys, "path", sys.path[:])
    for name in ("_exit", "execv", "execve", "spawnv", "spawnve", "startfile"):
        if hasattr(os, name):
            monkeypatch.setattr(os, name, forbidden)
    subject = import_module("ai_host.entry_admission")
    verifier = import_module("service_lifecycle_engine._host_entry")
    events, observer = [], object()

    def enter(entry_file):
        assert entry_file == ENTRY
        events.append("observer-created")
        return observer

    monkeypatch.setattr(subject, "_admitted_entry", None)
    monkeypatch.setattr(verifier, "_admission_state", "new")
    monkeypatch.setattr(verifier, "_enter_host_observer", enter)
    return SimpleNamespace(subject=subject, verifier=verifier, events=events, observer=observer)
