"""Production entrances must reach the binding fence before runtime initialization."""

import importlib
import json
from types import SimpleNamespace as NS

from django.test import override_settings
import pytest

from ai_host.package import METRICS_APP as REGISTERED_APP
from ai_host.tests.test_host_observation_cleanup_proposal import boundary, streams  # noqa: F401
from ai_host.tests.test_serve_producer_wiring_proposal import serving  # noqa: F401


@pytest.mark.django_db(transaction=True)
def test_local_entry_fences_before_factory_and_denies_changed_receiver(tmp_path, monkeypatch):
    from ai_host import local_runtime
    from project_management.app.api.project_runs import RunError
    import ai_base_runtime

    calls = []

    class Context:
        startup_failure = None

        def __init__(self, host):
            self.host = host
            self.handle = NS(blocking=NS(task_runs=object()), stop_result=None)

        def __enter__(self):
            path = self.host.config.state_dir / 'receiver-binding.json'
            assert path.exists(), 'Local runtime factory reached unbound state'
            assert json.loads(path.read_text())['state'] == 'active_dirty'
            calls.append(self.host.config.state_dir)
            return self.handle

        def __exit__(self, *exception):
            self.handle.stop_result = NS(completed=True, persistent_state_flushed=True, unclosed_resources=())

    factory = lambda settings, host, apps, **kwargs: Context(host)
    monkeypatch.setattr(ai_base_runtime, 'start_blocking', factory)
    monkeypatch.setattr(local_runtime, 'start_blocking', factory, raising=False)
    with override_settings(
        METRICS_STATE_DIR=str(tmp_path), METRICS_AI_MODEL_BASE_URL='',
        METRICS_AI_MODEL_NAME='', METRICS_AI_MODEL_API_KEY='', METRICS_BASIC_AUTH_USERS=None,
    ):
        with local_runtime.local_task_run_port():
            pass
        assert len(calls) == 1
        assert json.loads((calls[0] / 'receiver-binding.json').read_text())['state'] == 'active_dirty'
        with override_settings(
            METRICS_AI_MODEL_BASE_URL='http://127.0.0.1:19001/v1',
            METRICS_AI_MODEL_NAME='scripted', METRICS_AI_MODEL_API_KEY='synthetic-only',
        ), pytest.raises(RunError) as denied:
            with local_runtime.local_task_run_port():
                pytest.fail('Changed receiver entered the public local context')
        assert denied.value.code == 'RUN_UNAVAILABLE' and len(calls) == 1


@pytest.mark.parametrize('drain', [0, 2], ids=['normal-stays-dirty', 'full-drain-allows-transition'])
def test_serve_entry_keeps_binding_and_producer_fence_through_actual_context_exit(serving, tmp_path, monkeypatch, drain):
    root = tmp_path / 'receiver'
    host_module = importlib.import_module('ai_host.host')
    package_module = importlib.import_module('ai_host.package')
    sdk = importlib.import_module('ai_base_runtime')
    monkeypatch.setattr(host_module, 'MetricsHost', lambda: NS(config=NS(state_dir=root, model=None)))
    monkeypatch.setattr(package_module, 'METRICS_APP', REGISTERED_APP)
    serving.final_result.persistent_state_flushed = True
    serving.final_result.unclosed_resources = ()
    original_factory = sdk.start_blocking
    calls = []

    def factory(*args, **kwargs):
        path = root / 'receiver-binding.json'
        assert path.exists(), 'Serve runtime factory reached unbound state'
        assert json.loads(path.read_text())['state'] == 'active_dirty'
        calls.append('factory')
        return original_factory(*args, **kwargs)

    monkeypatch.setattr(sdk, 'start_blocking', factory)
    serving.options['drain_timeout_seconds'] = drain
    assert serving.run() == 0
    assert calls == ['factory']
    assert serving.fence.current_fence().snapshot().state == 'sealed'
    assert serving.events.index('context-exit-return') < serving.events.index(('pre-cleanup', 'sealed'))
    assert json.loads((root / 'receiver-binding.json').read_text())['state'] == (
        'safe_transition' if drain else 'active_dirty'
    )


def test_serve_pre_factory_refusal_records_no_started_runtime_producer(serving, tmp_path, monkeypatch):
    root = tmp_path / 'unbound'
    root.mkdir()
    retained = root / 'retained-state'
    retained.write_bytes(b'unknown old state must stay unchanged')
    host_module = importlib.import_module('ai_host.host')
    package_module = importlib.import_module('ai_host.package')
    sdk = importlib.import_module('ai_base_runtime')
    monkeypatch.setattr(host_module, 'MetricsHost', lambda: NS(config=NS(state_dir=root, model=None)))
    monkeypatch.setattr(package_module, 'METRICS_APP', REGISTERED_APP)

    def forbidden(*args, **kwargs):
        pytest.fail('Unbound store reached runtime factory')

    monkeypatch.setattr(sdk, 'start_blocking', forbidden)
    assert serving.run() == 1
    status = serving.fence.current_fence().snapshot()
    assert status.state == 'sealed' and status.pending == ()
    assert status.startup_error == 'RECEIVER_BINDING_UNBOUND'
    assert retained.read_bytes() == b'unknown old state must stay unchanged'
    assert not (root / 'receiver-binding.json').exists()


@pytest.mark.django_db(transaction=True)
def test_local_entry_returns_busy_while_an_actual_same_store_owner_is_live(tmp_path):
    from ai_host.local_runtime import local_task_run_port
    from project_management.app.api.project_runs import RunError

    with override_settings(
        METRICS_STATE_DIR=str(tmp_path), METRICS_AI_MODEL_BASE_URL='',
        METRICS_AI_MODEL_NAME='', METRICS_AI_MODEL_API_KEY='', METRICS_BASIC_AUTH_USERS=None,
    ):
        with local_task_run_port():
            with pytest.raises(RunError) as denied:
                with local_task_run_port():
                    pytest.fail('A second owner started for the occupied store')
            assert denied.value.code == 'RUN_BUSY'
