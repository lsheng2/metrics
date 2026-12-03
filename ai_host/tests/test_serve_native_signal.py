from dataclasses import asdict
import json
from http.client import HTTPException
import os
from pathlib import Path
import socket
import sys
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

import pytest
from ai_host.tests.owned_console_host import owned_console_host, read_events
from service_lifecycle_engine import LaunchSpec, StdioSpec, StopFile

ROOT = Path(__file__).resolve().parents[2]


def phase_reached(marker, phase):
    try:
        return marker.read_text(encoding='utf-8') == phase
    except FileNotFoundError:
        return False


def wait_until_ready(process, opener, port, log_file, marker, trigger, phase):
    deadline = time.monotonic() + 40
    while True:
        assert process.poll().state == "running", log_file.read_text(encoding='utf-8')
        ready = any(row.get("event") == "signal_host_ready" for row in read_events(log_file))
        # A lifetime stop can close the listener before the parent's first probe.
        if ready and trigger == 'lifetime' and phase != 'normal' and phase_reached(marker, phase):
            return
        try:
            with opener.open(f'http://127.0.0.1:{port}/', timeout=1) as response:
                assert response.status == 200
                if ready:
                    return
        except (URLError, TimeoutError, HTTPException):
            pass
        assert time.monotonic() < deadline
        time.sleep(0.1)


def native_stop_case(tmp_path, *, control, trigger, phase):
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        port = listener.getsockname()[1]
    stop_file, marker = tmp_path / 'stop', tmp_path / 'phase'
    log_file = tmp_path / 'serve.log'
    command = (
        sys.executable, '-I', str(ROOT / 'ai_host/tests/serve_signal_entry.py'),
        str(tmp_path), str(port), str(stop_file), str(marker), phase, trigger,
    )
    spec = LaunchSpec(
        command, ROOT,
        tuple((key, value) for key, value in os.environ.items()
              if key.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH"}),
        StdioSpec(stdout=log_file, stderr="stdout"), StopFile(stop_file),
    )
    with owned_console_host(control, spec, artifacts=tmp_path) as host:
        opener = build_opener(ProxyHandler({}))
        wait_until_ready(host.root, opener, port, log_file, marker, trigger, phase)
        host.mark_ready()
        triggered_at = time.monotonic()
        sent = None
        if trigger == 'stop-file':
            stop_file.write_text('stop', encoding='utf-8')
        elif trigger == 'SIGTERM':
            marker.with_suffix('.signal').touch()
        elif trigger in {'SIGINT', 'CTRL_BREAK_EVENT'}:
            sent = host.send(
                "interrupt" if trigger == "SIGINT" else "break", deadline=time.monotonic() + 4,
            )
            triggered_at = sent.sent_at
        if phase != 'normal':
            deadline = time.monotonic() + 8
            while not phase_reached(marker, phase):
                assert host.root.poll().state == "running", log_file.read_text(encoding='utf-8')
                assert time.monotonic() < deadline
                time.sleep(0.02)
            sent = host.send("interrupt" if phase == "final" else "break", deadline=time.monotonic() + 4)
            triggered_at = sent.sent_at
        expected = 0 if phase == 'normal' else 130
        host.wait_exit(expected_code=expected, deadline=triggered_at + (15 if phase == 'normal' else 2))
        elapsed = host.exited_at - triggered_at
        assert elapsed <= (10.0 if phase == 'normal' else 1.0)
        host.wait_empty(deadline=triggered_at + 10.)
        (tmp_path / 'signal.json').write_text(json.dumps({
            'pid': host.root.creation_pid, 'returncode': expected,
            'trigger': trigger, 'phase': phase,
            'elapsed': elapsed, 'event': None if sent is None else asdict(sent), 'forced_cleanup': False,
        }, indent=2), encoding='utf-8')
    output = log_file.read_text(encoding='utf-8')
    if phase == 'normal':
        events = []
        for line in output.splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                continue
        stopped = next(item for item in events if item.get('event') == 'project_runtime_stopped')
        assert stopped['stopped'] and not stopped['unresolved']
        assert 'serve_exit_inventory' in output
        assert 'serve cleanup failed.' not in output
        assert not tuple((tmp_path / 'tmp_ui_validation').iterdir())
    else:
        assert 'serve forced exit.' in output
    with socket.socket() as probe:
        assert probe.connect_ex(('127.0.0.1', port)) != 0


@pytest.mark.parametrize('trigger', ['stop-file', 'lifetime', 'SIGINT', 'SIGTERM', 'CTRL_BREAK_EVENT'])
def test_native_normal_stop_triggers_complete_cleanup_and_exit_zero(tmp_path, trigger, owned_control_session):
    native_stop_case(tmp_path, control=owned_control_session, trigger=trigger, phase='normal')


@pytest.mark.parametrize('trigger', ['stop-file', 'lifetime', 'SIGINT', 'SIGTERM', 'CTRL_BREAK_EVENT'])
@pytest.mark.parametrize('phase', ['drain', 'flush'])
def test_native_second_signal_during_cleanup_exits_130_in_one_second(tmp_path, trigger, phase, owned_control_session):
    native_stop_case(tmp_path, control=owned_control_session, trigger=trigger, phase=phase)


def test_native_second_control_event_after_stop_file_exits_130_in_one_second(tmp_path, owned_control_session):
    native_stop_case(tmp_path, control=owned_control_session, trigger='stop-file', phase='final')
