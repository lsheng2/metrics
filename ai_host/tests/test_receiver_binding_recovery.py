from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
import threading
import time

import pytest
from ai_base_runtime import start_blocking
from ai_base_runtime.testkit import scripted_model_endpoint

from ai_host.receiver_binding import ReceiverBindingError, guarded_runtime
from ai_host.tests.receiver_recovery_support import request, values
from ai_host.tests.test_summary_runtime_join import completion


def test_installed_guarded_queued_recovery_stays_with_original_receiver_and_key(tmp_path):
    released = threading.Event()

    class HoldFirst(dict):
        def __call__(self, value):
            (tmp_path / 'model-entered').write_text('owned loopback request observed', encoding='utf-8')
            assert released.wait(30), 'Owned child did not leave its genuine queue'
            return completion({'answer': 1})

    with scripted_model_endpoint([HoldFirst(), completion({'answer': 2})]) as endpoint:
        command = [
            sys.executable, '-I', '-B',
            str(Path(__file__).with_name('receiver_recovery_entry.py')), str(tmp_path), endpoint.model.base_url,
        ]
        try:
            child = subprocess.run(command, capture_output=True, text=True, timeout=45,
                                   creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
        finally:
            released.set()
        assert child.returncode == 0, child.stdout + child.stderr
        proof = json.loads((tmp_path / 'queued-proof.json').read_text())
        assert proof['observed_status'] == 'queued' and proof['dispatched'] is False
        assert len(endpoint.requests) == 1
        settings, host, apps, principal = values(tmp_path / 'state', endpoint.model.base_url)
        assert json.loads((host.config.state_dir / 'receiver-binding.json').read_text())['state'] == 'active_dirty'
        factories = []

        def factory(*args, **kwargs):
            factories.append(True)
            return start_blocking(*args, **kwargs)

        with scripted_model_endpoint([]) as other:
            _, changed, _, _ = values(host.config.state_dir, other.model.base_url)
            with pytest.raises(ReceiverBindingError) as denied:
                with guarded_runtime(settings, changed, apps, start_timeout=20, runtime_factory=factory):
                    pytest.fail('Changed URL reached initialization/recovery')
            assert denied.value.code == 'RECEIVER_TRANSITION_REQUIRED'
            assert factories == [] and not other.requests
        original = request(proof['client_run_key'], 2, proof['deadline'])
        with guarded_runtime(settings, host, apps, start_timeout=20, runtime_factory=factory) as recovered:
            port = recovered.blocking.task_runs
            until = time.monotonic() + 20
            while True:
                snapshot = port.lookup(principal, original, timeout=2)
                assert snapshot is not None and snapshot.run_id == proof['queued_id']
                if snapshot.status not in {'queued', 'running'}:
                    break
                assert time.monotonic() < until
                time.sleep(0.01)
            assert snapshot.status == 'succeeded'
            assert snapshot.effective_deadline_at == datetime.fromisoformat(proof['deadline'])
            result = port.result(principal, snapshot.run_id, timeout=2)
            assert result.status == 'succeeded'
            assert snapshot.input_sha256 == proof['input_sha256']
            assert len(endpoint.requests) == 2 and factories == [True]
        assert recovered.stop_result.completed and recovered.stop_result.persistent_state_flushed
        assert not recovered.stop_result.unclosed_resources
        assert json.loads((host.config.state_dir / 'receiver-binding.json').read_text())['state'] == 'active_dirty'


def test_actual_unbound_retained_store_is_not_adopted_from_current_configuration(tmp_path):
    import hashlib

    with scripted_model_endpoint([]) as endpoint:
        settings, host, apps, _ = values(tmp_path / 'legacy', endpoint.model.base_url)
        host.config.state_dir.mkdir()
        with start_blocking(settings, host, apps, start_timeout=20) as legacy:
            pass
        assert legacy.stop_result.completed and legacy.stop_result.persistent_state_flushed
        before = {path.relative_to(host.config.state_dir).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                  for path in host.config.state_dir.rglob('*') if path.is_file()}
        assert before and 'receiver-binding.json' not in before
        calls = []

        def forbidden(*args, **kwargs):
            calls.append(True)
            pytest.fail('Current labels are not evidence of the prior receiver')

        with pytest.raises(ReceiverBindingError) as denied:
            with guarded_runtime(settings, host, apps, start_timeout=20, runtime_factory=forbidden):
                pytest.fail('Unbound retained store was silently enrolled')
        assert denied.value.code == 'RECEIVER_BINDING_UNBOUND'
        assert not calls and not endpoint.requests
        assert not (host.config.state_dir / 'receiver-binding.json').exists()
        assert all(hashlib.sha256((host.config.state_dir / path).read_bytes()).hexdigest() == digest
                   for path, digest in before.items())
