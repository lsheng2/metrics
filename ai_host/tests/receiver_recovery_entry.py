"""Owned child intentionally exits after genuine queued admission, without draining."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from datetime import UTC, datetime, timedelta
import json
import os
import time
from urllib.parse import urlsplit

from ai_host.receiver_binding import guarded_runtime
from ai_host.tests.receiver_recovery_support import request, values


def main():
    root, url = Path(sys.argv[1]), sys.argv[2]
    assert root.is_absolute() and urlsplit(url).hostname == '127.0.0.1'
    settings, host, apps, principal = values(root / 'state', url)
    deadline = (datetime.now(UTC) + timedelta(seconds=120)).isoformat()
    with guarded_runtime(settings, host, apps, start_timeout=20) as handle:
        first = handle.blocking.task_runs.start(principal, request('blocking-first', 1, deadline), timeout=3)
        until = time.monotonic() + 15
        while not (root / 'model-entered').exists():
            assert time.monotonic() < until
            time.sleep(0.01)
        queued_request = request('queued-original-key', 2, deadline)
        queued = handle.blocking.task_runs.start(principal, queued_request, timeout=3)
        assert queued.status == 'queued' and queued.dispatch.dispatched is False
        (root / 'queued-proof.json').write_text(json.dumps({
            'first_id': first.run_id, 'queued_id': queued.run_id, 'deadline': deadline,
            'client_run_key': queued_request.client_run_key, 'input_sha256': queued_request.input_sha256,
            'observed_status': queued.status, 'dispatched': queued.dispatch.dispatched,
        }), encoding='utf-8')
        os._exit(0)  # Crash witness only; deliberately NOT a normal runtime stop receipt.


if __name__ == '__main__':
    main()
