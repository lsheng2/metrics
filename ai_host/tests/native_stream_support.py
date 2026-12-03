from contextlib import contextmanager
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import socket
import sys
import threading
import time

from ai_host.tests.conformance_server import MetricsConformanceStream
from ai_host.tests.conformance_runtime_probe import Events
from ai_host.tests.owned_console_host import owned_console_host, read_events
from service_lifecycle_engine import LaunchSpec, StdioSpec, StopFile


ROOT = Path(__file__).resolve().parents[2]


class NativeHost:
    def __init__(self, root, owned, port, log_path, stop, trigger):
        self.root, self.owned, self.port = root, owned, port
        self.log_path, self.stop_file, self.trigger = log_path, stop, trigger
        self.triggered_at = None

    def records(self):
        return read_events(self.log_path)

    def request(self, method, path, payload=None):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=3)
        try:
            body = None if payload is None else json.dumps(payload).encode()
            connection.request(method, path, body, {"Content-Type": "application/json", "Connection": "close"})
            response = connection.getresponse()
            data = response.read()
            assert response.status == 200, (response.status, data)
            return json.loads(data)
        finally:
            connection.close()

    def snapshot(self):
        return self.request("GET", "/ai/apps/metrics/api/qualification/snapshot")

    def stream(self, path):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=4)
        connection.connect()
        connection.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)
        try:
            connection.request("GET", path, headers={"Connection": "close"})
            response = connection.getresponse()
            assert response.status == 200, (response.status, response.read())
            return MetricsConformanceStream(connection, response)
        except BaseException:
            connection.close()
            raise

    def trigger_stop(self):
        self.triggered_at = time.monotonic()
        if self.trigger == "stop-file":
            self.stop_file.touch()
        elif self.trigger in {"SIGINT", "CTRL_BREAK_EVENT"}:
            self.triggered_at = self.owned.send(
                "interrupt" if self.trigger == "SIGINT" else "break", deadline=time.monotonic() + 4,
            ).sent_at
        elif self.trigger == "SIGTERM":
            (self.root / "signal").touch()
        elif self.trigger == "lifetime":
            ready = next(row for row in self.records() if row.get("event") == "stream_host_ready")
            self.triggered_at = ready["deadline"]
            assert time.monotonic() < self.triggered_at
        else:
            raise AssertionError("Unknown stream stop trigger")
        return self.triggered_at

    def wait_stopped(self):
        assert self.triggered_at is not None
        code = self.owned.wait_exit(expected_code=0, deadline=self.triggered_at + 10)
        exited_at = self.owned.exited_at
        assert code == 0, self.log_path.read_text(encoding="utf-8", errors="replace")
        assert exited_at - self.triggered_at <= 10
        self.owned.wait_empty(deadline=exited_at + 2)
        return exited_at


@contextmanager
def native_stream_host(root, *, control, endpoint="-", trigger="stop-file"):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    stop, log_path = root / "stop", root / "serve.log"
    command = (
        sys.executable, "-I", str(ROOT / "ai_host/tests/serve_stream_entry.py"),
        str(root), str(port), str(stop), endpoint, trigger,
    )
    spec = LaunchSpec(
        command, ROOT,
        tuple((key, value) for key, value in os.environ.items()
              if key.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH"}),
        StdioSpec(stdout=log_path, stderr="stdout"), StopFile(stop),
    )
    with owned_console_host(control, spec, artifacts=root) as owned:
        host = NativeHost(root, owned, port, log_path, stop, trigger)
        deadline = time.monotonic() + 40
        while True:
            assert owned.root.poll().state == "running", log_path.read_text(encoding="utf-8", errors="replace")
            try:
                host.request("GET", "/ai/api/apps")
                if any(row.get("event") == "stream_host_ready" for row in host.records()):
                    break
            except (OSError, HTTPException):
                pass
            assert time.monotonic() < deadline
            time.sleep(0.05)
        owned.mark_ready()
        yield host
    with socket.socket() as probe:
        probe.settimeout(1)
        assert probe.connect_ex(("127.0.0.1", port)) != 0
    records = host.records()
    cleaned = next(row for row in records if row.get("event") == "serve_exit_cleanup")
    assert not cleaned["errors"], cleaned
    stopped = next(row for row in records if row.get("event") == "project_runtime_stopped")
    assert stopped["stopped"] and not stopped["unresolved"] and stopped["active_operation_id"] is None
    assert not tuple((root / "tmp_ui_validation").iterdir())


class EventReader:
    def __init__(self, stream):
        self.stream = stream
        self.events, self.error, self.eof_at = [], None, None
        self.thread = threading.Thread(target=self._read, name="test-stream-reader", daemon=True)

    def start(self):
        self.thread.start()
        return self

    def _read(self):
        reader = Events(self.stream)
        try:
            while (event := reader.next(timeout=15)) is not None:
                self.events.append({"at": time.monotonic(), "payload": event})
            self.eof_at = time.monotonic()
        except Exception as error:
            self.error = repr(error)

    def finish(self):
        self.thread.join(timeout=12)
        assert not self.thread.is_alive()
        assert self.error is None, self.error
        assert self.eof_at is not None
        terminals = [item for item in self.events if item["payload"]["type"] == "stream.terminated"]
        assert len(terminals) == 1, [item["payload"]["type"] for item in self.events]
        assert self.events[-1] == terminals[0]
        assert terminals[0]["at"] <= self.eof_at
        assert terminals[0]["payload"]["reason"] == "http_closing"
        return {"events": self.events, "eof_at": self.eof_at, "terminal_at": terminals[0]["at"]}
