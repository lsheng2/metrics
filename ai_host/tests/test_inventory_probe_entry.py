"""Pure ordering and budget wiring for the direct inventory test payload."""
import json
from pathlib import Path
import runpy
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
ENTRY = ROOT / "ai_host" / "tests" / "exit_inventory_entry.py"


def wired(monkeypatch, tmp_path, mode):
    from ai_host import _producer_fence as registry, entry_admission, exit_inventory

    events = []
    payload = tmp_path / "payload.py"
    payload.write_text(
        "from ai_host._producer_fence import bind_exit_deadline\n"
        + ("bind_exit_deadline(lambda: 444.)\n" if mode == "command-exit" else "")
        + "report, errors = collect_exit_inventory()\n"
        "assert report['sealed'] and not errors\n"
        + ("assert report['deadline'] == 444.\n" if mode == "command-exit" else "")
        + "print('inventory-payload-checked')\n", encoding="utf-8",
    )
    monkeypatch.setattr(sys, "path", sys.path[:])
    monkeypatch.setattr(sys, "argv", [str(ENTRY), str(ROOT), "synthetic-argument", mode, str(payload)])
    monkeypatch.setattr(registry, "_active_fence", None)
    monkeypatch.setattr(registry, "_deadline_reader", None)
    monkeypatch.setattr(exit_inventory, "install_exit_capture", lambda: events.append("capture"))
    monkeypatch.setattr(entry_admission, "admit_current_entry",
                        lambda path: events.append(("admit", path)))
    original_read = Path.read_text

    def read(path, *args, **kwargs):
        if path == payload:
            events.append("payload-read")
        return original_read(path, *args, **kwargs)

    def inspect():
        events.append("inspect")
        assert sys.argv == [str(ENTRY), str(ROOT), "synthetic-argument"]
        report = {
            "sealed": registry.current_fence().snapshot().state == "sealed",
            "deadline": registry.current_exit_deadline(),
        }
        return exit_inventory.ExitInventory(
            report, [], [({}, lambda: events.append("callbacks"))],
            [({}, lambda: events.append("finalizers"))],
        )

    monkeypatch.setattr(Path, "read_text", read)
    monkeypatch.setattr(exit_inventory, "collect_exit_inventory", inspect)
    return events, registry, entry_admission


@pytest.mark.parametrize("mode", ["inventory", "command-exit"])
def test_direct_probe_admits_before_payload_and_preserves_deadline_owner(monkeypatch, tmp_path, capsys, mode):
    events, _, _ = wired(monkeypatch, tmp_path, mode)
    with pytest.raises(SystemExit) as raised:
        runpy.run_path(str(ENTRY), run_name="__main__")
    assert raised.value.code == 0
    assert events == ["capture", ("admit", ENTRY), "payload-read", "inspect", "callbacks", "finalizers"]
    assert "inventory-payload-checked" in capsys.readouterr().out


def test_refused_direct_probe_does_not_read_payload_or_register_producers(monkeypatch, tmp_path, capsys):
    events, registry, admission = wired(monkeypatch, tmp_path, "inventory")
    fault = admission.EntryAdmissionError("synthetic_entry_refused")

    def refuse(path):
        events.append(("admit", path))
        raise fault

    monkeypatch.setattr(admission, "admit_current_entry", refuse)
    with pytest.raises(SystemExit) as raised:
        runpy.run_path(str(ENTRY), run_name="__main__")
    assert raised.value.code == 3 and raised.value.__cause__ is fault
    assert events == ["capture", ("admit", ENTRY)] and registry._active_fence is None
    assert "synthetic_entry_refused" in capsys.readouterr().err


@pytest.mark.parametrize("mode", ["inventory", "command-exit"])
def test_inventory_consumer_uses_direct_payload_with_owned_capture(monkeypatch, tmp_path, mode):
    from subprocess import CompletedProcess
    from ai_host.tests import test_serve_exit_inventory as cases

    calls = []

    def capture(argv, *, cwd, environment, artifacts, timeout):
        calls.append(argv)
        assert argv[:4] == (sys.executable, "-I", str(ENTRY), str(ROOT))
        assert argv[4:-2] == ("synthetic-argument",)
        assert argv[-2] == mode and Path(argv[-1]).read_text() == "print('synthetic')"
        assert artifacts.parent == tmp_path and cwd == ROOT and timeout == 12
        assert {key.upper() for key, _ in environment} <= {"SYSTEMROOT", "WINDIR", "TEMP", "TMP"}
        return CompletedProcess(argv, 0, json.dumps({"synthetic": True}), "")

    monkeypatch.setattr(cases, "run_owned_capture", capture)
    probe = cases.build_inventory_probe(tmp_path)
    assert json.loads(probe("print('synthetic')", "synthetic-argument", mode=mode).stdout) == {"synthetic": True}
    with pytest.raises(FileExistsError):
        probe("print('must-not-overwrite')", mode=mode)
    assert len(calls) == 1


def test_probe_cannot_seal_an_unexpected_application_producer(monkeypatch, tmp_path):
    _, registry, _ = wired(monkeypatch, tmp_path, "inventory")
    (tmp_path / "payload.py").write_text(
        "from ai_host._producer_fence import current_fence\n"
        "current_fence().begin('runtime')\n"
        "report, errors = collect_exit_inventory()\n"
        "assert not report['sealed']\n", encoding="utf-8",
    )
    with pytest.raises(SystemExit) as raised:
        runpy.run_path(str(ENTRY), run_name="__main__")
    assert raised.value.code == 0
    status = registry.current_fence().snapshot()
    assert status.state == "unsealed" and status.pending == ("runtime",)


def test_command_probe_cannot_replace_a_missing_command_deadline(monkeypatch, tmp_path):
    events, registry, _ = wired(monkeypatch, tmp_path, "command-exit")
    (tmp_path / "payload.py").write_text("collect_exit_inventory()\n", encoding="utf-8")
    with pytest.raises(registry.ProducerStateError, match="not bound"):
        runpy.run_path(str(ENTRY), run_name="__main__")
    assert registry._deadline_reader is None and "inspect" not in events


def test_manage_capture_order_witness_uses_owned_creation(monkeypatch, tmp_path):
    from subprocess import CompletedProcess
    from ai_host.tests import test_serve_exit_inventory as cases

    calls = []

    def capture(argv, *, cwd, environment, artifacts, timeout):
        calls.append(argv)
        assert cwd == ROOT and artifacts == tmp_path / "process" and timeout == 8
        assert argv[:3] == (sys.executable, "-I", "-c") and argv[-1] == str(ROOT)
        compile(argv[3], "<manage-capture-probe>", "exec")
        return CompletedProcess(argv, 0, "captured-before-django", "")

    def forbidden(*args, **kwargs):
        raise AssertionError("unowned subprocess execution")

    monkeypatch.setattr(cases, "run_owned_capture", capture)
    monkeypatch.setattr(cases.subprocess, "run", forbidden)
    cases.test_serve_manage_entry_captures_callbacks_before_importing_django(tmp_path)
    assert len(calls) == 1
