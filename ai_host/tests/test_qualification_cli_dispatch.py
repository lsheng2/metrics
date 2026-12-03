"""The admitted CLI fixture dispatches Django without nesting manage.py."""
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

import pytest

from ai_host.tests.test_qualification_entry_order import wired


def test_admitted_cli_fixture_dispatches_once_without_reentering_production(monkeypatch, tmp_path):
    from django.core import management

    invoke, events, entry, _ = wired(monkeypatch, "conformance_cli_entry")
    monkeypatch.setattr(sys, "argv", [str(entry), str(tmp_path), "8123"])
    entry_pytest = SimpleNamespace(main=None)

    class Runner:
        def __init__(self):
            self.__globals__ = {}

        def __call__(self, arguments):
            assert self.__globals__["ROOT"] == tmp_path
            return entry_pytest.main(arguments)

    def environment(path, *args, **kwargs):
        assert Path(path).name == "run_report_authoring_tests.py", "nested production entry"
        events.append("environment")
        return {"run_tests": Runner(), "pytest": entry_pytest}

    monkeypatch.setattr(runpy, "run_path", environment)
    monkeypatch.setattr(management, "execute_from_command_line",
                        lambda argv: events.append(("dispatch", tuple(argv))))
    with pytest.raises(SystemExit) as raised:
        invoke()
    assert raised.value.code == 0
    assert events == [
        "capture", ("admit", entry), "restore", "environment",
        ("dispatch", ("manage.py", "serve", "--host", "127.0.0.1", "--port", "8123")),
    ]
