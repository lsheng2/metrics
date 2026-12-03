"""Manage-entry ordering with raw self-console IO doubled; no host is started."""
import builtins
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.xfail(reason="OWN-HOST-CONSOLE pending")


def wired(monkeypatch):
    import service_lifecycle_engine as api
    from service_lifecycle_engine import _owned_win32 as native
    from ai_host import entry_admission, exit_inventory
    from django.core import management

    enable = api.enable_console_interrupts
    events = []
    entry = Path(__file__).resolve().parents[2] / "manage.py"
    scope = runpy.run_path(str(entry), run_name="console_restore_contract_import")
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


def test_admitted_serve_restores_before_django_without_rewriting_arguments(monkeypatch):
    main, events, entry, _, _ = wired(monkeypatch)
    argv = [str(entry), "serve", "--port", "0", "--drain-timeout-seconds", "47"]
    monkeypatch.setattr(sys, "argv", argv)
    main()
    assert events == ["capture", "admit", "restore", "django-import", ("dispatch", tuple(argv))]


def test_restore_failure_keeps_native_cause_and_refuses_django(monkeypatch, capsys):
    main, events, entry, _, native = wired(monkeypatch)
    fault = OSError("synthetic console control refusal")

    def refuse(callback, ignore):
        events.append("restore")
        raise fault

    monkeypatch.setattr(native, "_kernel", lambda: SimpleNamespace(SetConsoleCtrlHandler=refuse))
    monkeypatch.setattr(sys, "argv", [str(entry), "serve"])
    with pytest.raises(SystemExit) as raised:
        main()
    assert raised.value.code == 3 and raised.value.__cause__ is fault
    assert events == ["capture", "admit", "restore"]
    assert "console_interrupt_restore_failed" in capsys.readouterr().err


@pytest.mark.parametrize("entry_kind", ["nonserve", "refused"])
def test_nonserve_or_refused_entry_never_changes_console(monkeypatch, entry_kind):
    main, events, entry, admission, _ = wired(monkeypatch)
    argv = [str(entry), "check" if entry_kind == "nonserve" else "serve"]
    monkeypatch.setattr(sys, "argv", argv)
    if entry_kind == "refused":
        def refuse(path):
            events.append("admit")
            raise admission.EntryAdmissionError("entry_not_isolated")
        monkeypatch.setattr(admission, "admit_current_entry", refuse)
        with pytest.raises(SystemExit) as raised:
            main()
        assert raised.value.code == 3 and events == ["capture", "admit"]
    else:
        main()
        assert events == ["django-import", ("dispatch", tuple(argv))]
