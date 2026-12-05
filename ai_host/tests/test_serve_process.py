import hashlib
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import socket
import sys
import time
import urllib.error
import urllib.request

from ai_host.tests.owned_console_host import owned_console_host
from service_lifecycle_engine import LaunchSpec, StdioSpec, StopFile


def test_real_serve_stops_project_and_runtime_without_leaving_its_listener(tmp_path, owned_control_session):
    root = Path(__file__).resolve().parents[2]
    source_paths = (
        'ai_host/management/commands/serve.py', 'ai_host/lifecycle.py', 'ai_host/state.py',
        'ai_host/settings.py', 'ai_host/serve_control.py', 'ai_host/serve_exit.py',
        'ai_host/exit_inventory.py', 'service_lifecycle_engine/_ownership.py', 'ai_host/wiring.py',
        'ai_host/runtime_artifact.json', 'project_management/runtime.py',
        'project_management/app/api/run_factories.py', 'ai_host/tests/serve_test_entry.py',
        'ai_host/tests/owned_console_host.py',
        'ai_host/tests/test_serve_process.py', 'scripts/validation/run_report_authoring_tests.py',
    )

    def fingerprints():
        return {path: hashlib.sha256((root / path).read_bytes()).hexdigest() for path in source_paths}

    with socket.socket() as reservation:
        reservation.bind(('127.0.0.1', 0))
        port = reservation.getsockname()[1]
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    stop_file = tmp_path / 'stop.flag'
    log_file = tmp_path / 'serve.log'
    evidence = {'port': port, 'source_before': fingerprints(), 'responses': {}, 'forced_cleanup': None}
    command = [
        sys.executable, '-I', str(root / 'ai_host/tests/serve_test_entry.py'),
        str(tmp_path), str(port), str(stop_file),
    ]
    spec = LaunchSpec(
        tuple(command), root,
        tuple((key, value) for key, value in os.environ.items()
              if key.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH"}),
        StdioSpec(stdout=log_file, stderr="stdout"), StopFile(stop_file),
    )
    try:
        with owned_console_host(owned_control_session, spec, artifacts=tmp_path) as host:
            evidence['pid'] = host.root.creation_pid
            deadline = time.monotonic() + 40
            while True:
                assert host.root.poll().state == "running", log_file.read_text(encoding='utf-8', errors='replace')
                try:
                    with opener.open(f'http://127.0.0.1:{port}/', timeout=2) as response:
                        assert response.status == 200
                        evidence['responses']['/'] = response.status
                        break
                except (urllib.error.URLError, TimeoutError, HTTPException):
                    assert time.monotonic() < deadline, log_file.read_text(encoding='utf-8', errors='replace')
                    time.sleep(0.1)
            host.mark_ready()
            with opener.open(f'http://127.0.0.1:{port}/ai/', timeout=3) as response:
                evidence['responses']['/ai/'] = response.status
                html = response.read().decode('utf-8')
            assets = sorted(set(re.findall(r'(/ai/assets/[^"\']+\.(?:js|css))', html)))
            assert assets
            for asset in assets:
                with opener.open(f'http://127.0.0.1:{port}{asset}', timeout=3) as response:
                    evidence['responses'][asset] = response.status
                    assert response.status == 200
                    assert response.read()
            stopped_at = time.monotonic()
            stop_file.write_text('stop\n', encoding='utf-8')
            evidence['returncode'] = host.wait_exit(expected_code=0, deadline=stopped_at + 15)
            evidence['stop_seconds'] = host.exited_at - stopped_at
            host.wait_empty(deadline=stopped_at + 15)
    finally:
        evidence['source_after'] = fingerprints()
        receipt_path = tmp_path / 'owned-process.json'
        if receipt_path.exists():
            receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
            evidence['forced_cleanup'] = receipt['abort'] is not None
        (tmp_path / 'serve-evidence.json').write_text(json.dumps(evidence, indent=2), encoding='utf-8')
    output = log_file.read_text(encoding='utf-8', errors='replace')
    assert evidence['returncode'] == 0, output
    assert 'Traceback (most recent call last)' not in output
    assert evidence['forced_cleanup'] is False
    assert evidence['source_before'] == evidence['source_after']
    events = [json.loads(line) for line in output.splitlines() if line.startswith('{"schema_version"')]
    stopped = next(event for event in events if event.get('event') == 'project_runtime_stopped')
    assert stopped['stopped'] is True and stopped['unresolved'] == []
    with socket.socket() as probe:
        probe.settimeout(1)
        assert probe.connect_ex(('127.0.0.1', port)) != 0
    assert not tuple((tmp_path / 'tmp_ui_validation').iterdir())
