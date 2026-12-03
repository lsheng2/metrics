"""Exercise existing script preludes, stopping before any test environment IO."""
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.xfail(reason="OWN-QUAL-ENTRY pending")

ROOT = Path(__file__).resolve().parents[2]
ENTRIES = [
    "serve_test_entry", "serve_signal_entry", "serve_stream_entry", "serve_failure_entry",
    "runtime_recovery_entry", "failed_shutdown_recovery_entry", "publication_serve_entry",
    "workbench_serve_entry", "conformance_cli_entry",
]


class EnvironmentBoundary(RuntimeError):
    pass


def wired(monkeypatch, name, *, refusal=None):
    from ai_host import entry_admission, exit_inventory
    from service_lifecycle_engine import _owned_win32

    events = []
    entry = ROOT / "ai_host" / "tests" / (name + ".py")
    original_run_path = runpy.run_path
    fault = OSError("synthetic console setup failure")
    monkeypatch.setattr(sys, "path", sys.path[:])
    monkeypatch.setattr(sys, "argv", [str(entry)])
    monkeypatch.setattr(exit_inventory, "install_exit_capture", lambda: events.append("capture"))

    def admit(path):
        events.append(("admit", path))
        if refusal == "admission":
            raise entry_admission.EntryAdmissionError("entry_profile_unavailable")
        return object()

    def restore(callback, ignore):
        assert callback is None and ignore is False
        events.append("restore")
        if refusal == "console":
            raise fault
        return True

    def environment(path, *args, **kwargs):
        assert Path(path).name == "run_report_authoring_tests.py"
        events.append("environment")
        raise EnvironmentBoundary()

    monkeypatch.setattr(entry_admission, "admit_current_entry", admit)
    monkeypatch.setattr(_owned_win32, "_kernel", lambda: SimpleNamespace(SetConsoleCtrlHandler=restore))
    monkeypatch.setattr(runpy, "run_path", environment)
    return lambda: original_run_path(str(entry), run_name="__main__"), events, entry, fault


@pytest.mark.parametrize("entry_name", ENTRIES)
def test_existing_direct_entry_is_admitted_before_loading_test_environment(monkeypatch, entry_name):
    invoke, events, entry, _ = wired(monkeypatch, entry_name)
    with pytest.raises(EnvironmentBoundary):
        invoke()
    assert events[-3:] == [("admit", entry), "restore", "environment"]
    assert events[0] == "capture"
    assert events.count(("admit", entry)) == 1


@pytest.mark.parametrize("refusal", ["admission", "console"])
def test_qualification_entry_refusal_never_loads_environment_or_falls_back(monkeypatch, capsys, refusal):
    invoke, events, entry, fault = wired(monkeypatch, "serve_signal_entry", refusal=refusal)
    with pytest.raises(SystemExit) as raised:
        invoke()
    assert raised.value.code == 3
    assert "environment" not in events and events.count(("admit", entry)) == 1
    if refusal == "console":
        assert raised.value.__cause__ is fault
    else:
        assert "restore" not in events
    assert ("console_interrupt_restore_failed" if refusal == "console"
            else "entry_profile_unavailable") in capsys.readouterr().err
