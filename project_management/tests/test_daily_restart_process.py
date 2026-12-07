"""RA68: two owned processes, one durable daily preparation across local midnight."""
import json
from pathlib import Path
import subprocess
import sys

from scripts.validation.ordinary_serve_harness import witness_environment
from project_management.tests.daily_restart_process_support import require_job


def test_daily_restart_reuses_original_request_across_midnight(tmp_path):
    require_job()
    root = tmp_path.resolve()
    assert not any((parent / '.git').exists() for parent in (root, *root.parents))
    (root / 'temp').mkdir()
    helper = Path(__file__).with_name('daily_restart_process_support.py').resolve()
    receipts = []
    for phase in ('before', 'after'):
        argv = [sys.executable, '-I', '-B', str(helper), str(root), phase]
        environment = witness_environment(root)
        (root / f'{phase}-command.json').write_text(json.dumps({
            'argv': argv, 'cwd': str(root), 'environment': environment, 'timeout': 120,
        }, indent=2), encoding='utf-8')
        try:
            result = subprocess.run(
                argv, cwd=root, env=environment, capture_output=True, timeout=120,
            )
        except subprocess.TimeoutExpired as error:
            (root / f'{phase}.stdout').write_bytes(error.stdout or b'')
            (root / f'{phase}.stderr').write_bytes(error.stderr or b'')
            raise
        (root / f'{phase}.stdout').write_bytes(result.stdout)
        (root / f'{phase}.stderr').write_bytes(result.stderr)
        assert result.returncode == 0, (
            phase, result.returncode, result.stdout.decode('utf-8', errors='replace'),
            result.stderr.decode('utf-8', errors='replace'),
        )
        receipts.append(json.loads((root / f'{phase}.json').read_text(encoding='utf-8')))

    before, after = receipts
    assert before['pid'] != after['pid']
    assert before['in_job'] and after['in_job']
    assert before['store'] == after['store'] == str(root)
    assert before['local_now'] == '2026-11-02T23:59:30+08:00'
    assert after['local_now'] == '2026-11-03T00:00:30+08:00'
    assert before['binding'] == after['binding']
    assert before['state'] == 'analyzing'
    assert after['state'] == 'draft_ready'
    assert before['draft_count'] == 0
    assert after['draft_count'] == 1
    assert after['capture_count'] == after['attempt_count'] == 1
    assert after['meeting_date'] == after['report_date'] == '2026-11-02'
    assert after['source_as_of'] == before['binding']['cutoff']
    assert after['replay_unchanged']
    calls = [json.loads(line) for line in (root / 'spi.jsonl').read_text().splitlines()]
    assert [row['method'] for row in calls] == ['capture', 'start', 'lookup', 'result']
    requests = [row['request'] for row in calls if 'request' in row]
    assert len(requests) == 3 and requests[0] == requests[1] == requests[2]
    assert requests[0]['client_run_key'] == before['binding']['run_key']
