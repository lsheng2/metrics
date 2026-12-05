"""Exercise real fixture orchestration with process and network IO replaced."""
from contextlib import contextmanager
import json
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace

import pytest
from service_lifecycle_engine import ControlReceipt, RootObservation


class Socket:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def bind(self, address):
        pass

    def getsockname(self):
        return ("127.0.0.1", 12345)

    def settimeout(self, value):
        pass

    def connect_ex(self, address):
        return 1


def wired(monkeypatch, tmp_path, module, phase="normal"):
    events = []
    clock = [10.]
    session = object()
    (tmp_path / "tmp_ui_validation").mkdir()
    tools = tmp_path / "reviewed-tools"
    tools.mkdir()
    git = tools / "git.exe"
    git.write_bytes(b"synthetic-not-executed")
    monkeypatch.setenv("PATH", str(tools))
    monkeypatch.setenv("UNREVIEWED_QUALIFICATION_INPUT", "do-not-forward")

    def send(event, *, deadline):
        assert events[-1] == "ready" or events[-1] == "interrupt"
        events.append(event)
        return ControlReceipt("requested", event, len(events), 10., ())

    def wait_exit(*, expected_code, deadline):
        assert expected_code == (0 if phase == "normal" else 130)
        assert deadline > clock[0]
        clock[0] = 10.2
        host.exited_at = clock[0]
        events.append("wait")
        records = [
            {"schema_version": 1, "event": "serve_exit_cleanup", "errors": []},
            {"schema_version": 1, "event": "project_runtime_stopped", "stopped": True, "unresolved": [],
             "active_operation_id": None},
            {"schema_version": 1, "event": "serve_exit_inventory"},
        ]
        output = "\n".join(json.dumps(row) for row in records) + "\n"
        if phase != "normal":
            output += "serve forced exit.\n"
        (tmp_path / "serve.log").write_text(output, encoding="utf-8")
        return expected_code

    def wait_empty(*, deadline):
        assert deadline > clock[0]
        clock[0] = 11.2
        events.append("empty")

    host = SimpleNamespace(
        root=SimpleNamespace(poll=lambda: RootObservation("running", None, ()), creation_pid=123),
        mark_ready=lambda: events.append("ready"), send=send, wait_exit=wait_exit,
        wait_empty=wait_empty, exited_at=None,
    )

    @contextmanager
    def owned(given, spec, *, artifacts):
        assert given is session and artifacts == tmp_path
        assert spec.stdio.stdin == "null" and spec.stdio.stderr == "stdout"
        assert spec.stdio.stdout == tmp_path / "serve.log"
        environment = dict(spec.environment)
        discovered = shutil.which("git", path=environment.get("PATH", ""))
        assert discovered is not None and Path(discovered).samefile(git)
        assert "UNREVIEWED_QUALIFICATION_INPUT" not in environment
        assert {key.upper() for key, _ in spec.environment} <= {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH"}
        assert "-I" in spec.argv and "-c" not in spec.argv
        (tmp_path / "serve.log").write_text('{"event":"stream_host_ready"}\n')
        events.append("launch")
        yield host
        events.append("release")
        (artifacts / "owned-process.json").write_text(json.dumps({"abort": None}), encoding="utf-8")

    def forbidden(*args, **kwargs):
        raise AssertionError("raw process creation is forbidden")

    monkeypatch.setattr(module, "owned_console_host", owned, raising=False)
    monkeypatch.setattr(module.socket, "socket", Socket)
    monkeypatch.setattr(module.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    return session, events


def test_stop_file_fixture_uses_original_owned_capability(monkeypatch, tmp_path):
    from ai_host.tests import test_serve_process as cases

    session, events = wired(monkeypatch, tmp_path, cases)
    original_owned = cases.owned_console_host

    @contextmanager
    def exact_entry(control, spec, *, artifacts):
        root = Path(cases.__file__).resolve().parents[2]
        assert spec.cwd == root
        assert spec.argv[:3] == (sys.executable, "-I", str(root / "ai_host/tests/serve_test_entry.py"))
        assert spec.stop.path == tmp_path / "stop.flag"
        with original_owned(control, spec, artifacts=artifacts) as host:
            yield host

    monkeypatch.setattr(cases, "owned_console_host", exact_entry)

    @contextmanager
    def response(url, **kwargs):
        body = b'<script src="/ai/assets/app.js"></script>' if url.endswith('/ai/') else b"synthetic"
        yield SimpleNamespace(status=200, read=lambda: body)

    monkeypatch.setattr(cases.urllib.request, "build_opener",
                        lambda *args: SimpleNamespace(open=response))
    cases.test_real_serve_stops_project_and_runtime_without_leaving_its_listener(
        tmp_path, owned_control_session=session)
    assert events == ["launch", "ready", "wait", "empty", "release"]
    evidence = json.loads((tmp_path / "serve-evidence.json").read_text())
    assert evidence["pid"] == 123 and evidence["returncode"] == 0
    assert evidence["forced_cleanup"] is False
    assert evidence["source_before"] == evidence["source_after"]


@pytest.mark.parametrize("trigger,phase,event", [
    ("SIGINT", "normal", "interrupt"),
    ("CTRL_BREAK_EVENT", "normal", "break"),
    ("stop-file", "final", "interrupt"),
])
def test_signal_fixture_uses_original_console_capability(monkeypatch, tmp_path, trigger, phase, event):
    from ai_host.tests import test_serve_native_signal as cases

    session, events = wired(monkeypatch, tmp_path, cases, phase)
    monkeypatch.setattr(cases, "wait_until_ready", lambda *args: events.append("protocol-ready"))
    monkeypatch.setattr(cases, "phase_reached", lambda *args: True)
    cases.native_stop_case(tmp_path, control=session, trigger=trigger, phase=phase)
    assert events == ["launch", "protocol-ready", "ready", event, "wait", "empty", "release"]
    assert not (tmp_path / "phase.signal").exists()


@pytest.mark.parametrize("trigger,event", [("SIGINT", "interrupt"), ("CTRL_BREAK_EVENT", "break")])
def test_stream_fixture_uses_original_console_capability(monkeypatch, tmp_path, trigger, event):
    from ai_host.tests import native_stream_support as cases

    session, events = wired(monkeypatch, tmp_path, cases)
    monkeypatch.setattr(cases.NativeHost, "request", lambda *args: {})
    with cases.native_stream_host(tmp_path, control=session, trigger=trigger) as host:
        assert host.trigger_stop() == 10.
        assert host.wait_stopped() == 10.2
    assert events == ["launch", "ready", event, "wait", "empty", "release"]
    assert not (tmp_path / "signal").exists()


@pytest.mark.parametrize("kind", ["signal", "stream"])
def test_sigint_actor_exposes_readiness_without_synthetic_signal_thread(monkeypatch, tmp_path, capsys, kind):
    import sys
    import threading
    from ai_host import exit_inventory
    from ai_host.management.commands.serve import Command
    import ai_host.wiring

    def forbidden(*args, **kwargs):
        raise AssertionError("SIGINT must arrive through the owned console")

    monkeypatch.setattr(threading, "Thread", forbidden)
    monkeypatch.setattr(Command, "_wait_for_stop", lambda *args: "original-stop")
    monkeypatch.setattr(exit_inventory, "install_exit_capture", lambda: None)
    if kind == "signal":
        from ai_host.tests import serve_signal_entry as entry
        monkeypatch.setattr(sys, "argv", ["entry", str(tmp_path), "12345", "stop",
                                        str(tmp_path / "phase"), "normal", "SIGINT"])
    else:
        import waitress
        from ai_host import lifecycle, package
        from ai_host.tests import conformance_runtime_probe, serve_stream_entry as entry
        for obj, names in [
            (waitress, ["create_server"]), (package, ["METRICS_APP"]),
            (Command, ["_run_bound_server", "_exit"]),
            (lifecycle, ["stop_owned_resources", "_flush_waitress_channels"]),
            (exit_inventory, ["collect_exit_inventory"]),
        ]:
            for name in names:
                monkeypatch.setattr(obj, name, getattr(obj, name))
        probe = SimpleNamespace(
            package=lambda *, base: base,
            server=SimpleNamespace(adj=SimpleNamespace(threads=14)),
        )
        monkeypatch.setattr(conformance_runtime_probe, "RuntimeProbe", lambda: probe)
        monkeypatch.setattr(sys, "argv", ["entry", str(tmp_path), "12345", "stop", "-", "SIGINT"])
    entry.prepare()
    assert Command._wait_for_stop(None, threading.Event(), None, 424., object()) == "original-stop"
    output = capsys.readouterr().out
    assert f'"{kind}_host_ready"' in output


@pytest.mark.parametrize("kind", ["signal", "stream"])
def test_http_success_without_handler_protocol_cannot_mark_ready(monkeypatch, tmp_path, kind):
    from ai_host.tests import native_stream_support, test_serve_native_signal

    cases = test_serve_native_signal if kind == "signal" else native_stream_support
    session, events = wired(monkeypatch, tmp_path, cases)
    clock = [10.]
    monkeypatch.setattr(cases.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(cases.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + 50))
    if kind == "signal":
        @contextmanager
        def response(*args, **kwargs):
            yield SimpleNamespace(status=200)

        log = tmp_path / "serve.log"
        log.write_text("")
        with pytest.raises(AssertionError):
            cases.wait_until_ready(
                SimpleNamespace(poll=lambda: RootObservation("running", None, ())),
                SimpleNamespace(open=response), 12345, log, tmp_path / "phase", "SIGINT", "normal",
            )
    else:
        original = cases.owned_console_host

        @contextmanager
        def without_protocol(*args, **kwargs):
            with original(*args, **kwargs) as host:
                (tmp_path / "serve.log").write_text("")
                yield host

        monkeypatch.setattr(cases, "owned_console_host", without_protocol)
        monkeypatch.setattr(cases.NativeHost, "request", lambda *args: {})
        with pytest.raises(AssertionError):
            with cases.native_stream_host(tmp_path, control=session):
                pytest.fail("HTTP alone granted readiness")
    assert "ready" not in events
