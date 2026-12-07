"""Manage-entry ordering with raw self-console IO doubled; no host is started."""
import builtins
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

import pytest


def wired(monkeypatch):
    from service_lifecycle_engine import _owned_win32 as native
    from ai_host import entry_admission, exit_inventory
    from django.core import management

    events = []
    entry = Path(__file__).resolve().parents[2] / "manage.py"
    scope = runpy.run_path(str(entry), run_name="console_restore_contract_import")
    monkeypatch.setattr(sys, "path", sys.path[:])
    monkeypatch.setattr(exit_inventory, "install_exit_capture", lambda: events.append("capture"))
    monkeypatch.setattr(entry_admission, "admit_current_entry", lambda path: events.append("admit"))
    monkeypatch.setattr(management, "execute_from_command_line",
                        lambda argv: events.append(("dispatch", tuple(argv))))

    def restore(callback, ignore):
        assert callback is None and ignore is False
        events.append("restore")
        return True

    monkeypatch.setattr(native, "_kernel", lambda: SimpleNamespace(SetConsoleCtrlHandler=restore))
    original = builtins.__import__

    def importing(name, *args, **kwargs):
        if name == "django.core.management":
            events.append("django-import")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", importing)
    return scope["main"], events, entry, entry_admission, native


@pytest.mark.parametrize("entry_kind", ["nonserve", "refused"])
def test_nonserve_or_refused_entry_never_changes_console(monkeypatch, entry_kind):
    main, events, entry, admission, _ = wired(monkeypatch)
    argv = [str(entry), "check" if entry_kind == "nonserve" else "serve"]
    monkeypatch.setattr(sys, "argv", argv)
    if entry_kind == "refused":
        def refuse(path):
            events.append("admit")
            raise admission.EntryAdmissionError("entry_observation_failed")
        monkeypatch.setattr(admission, "admit_current_entry", refuse)
        with pytest.raises(SystemExit) as raised:
            main()
        assert raised.value.code == 3 and events == ["capture", "admit"]
    else:
        main()
        assert events == ["django-import", ("dispatch", tuple(argv))]
