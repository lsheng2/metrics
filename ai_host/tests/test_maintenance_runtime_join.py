from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
from types import SimpleNamespace

import pytest
from pydantic import SecretStr
from ai_base_runtime import RuntimeOperationError, start_blocking
from ai_base_runtime.apps import AgentDefinition, AppPackage, TaskProfile
from ai_base_runtime.spi import HostConfig, LifecycleLimits, ModelConfig, PROVIDER_OPENAI_COMPATIBLE
from ai_base_runtime.testkit import InMemoryHost

from ai_host.lifecycle import stop_owned_resources
from ai_host.serve_control import StopBudget
from ai_host.settings import build_runtime_settings
from ai_host.task_runs import _principal, _request
from ai_host.tests.test_summary_runtime_join import completion
from ai_host.tests.test_task_run_port import PRINCIPAL, request
from ai_host.wiring import RequestTracker


def test_installed_runtime_drains_live_execution_refuses_new_key_and_preserves_old_key_on_restart(tmp_path):
    entered, release, paused = threading.Event(), threading.Event(), threading.Event()
    requests, failures = [], []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            requests.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
            entered.set()
            if not release.wait(10):
                self.send_error(504)
                return
            body = json.dumps(completion({'answer': 'ok'})).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    business = request()
    task = _request(business)
    principal = _principal(PRINCIPAL)
    package = AppPackage(
        app_id='metrics',
        agents=(AgentDefinition(name='probe', instructions='Return the synthetic answer.'),),
        task_profiles=(TaskProfile(
            id=business.profile_id, version=business.profile_version,
            definition_digest=business.profile_definition_sha256,
            instructions='Return the synthetic answer.',
            input_schema={'type': 'object'}, output_schema={'type': 'object'},
        ),),
    )
    host = InMemoryHost(HostConfig(
        state_dir=tmp_path, allowed_hosts=('127.0.0.1',),
        lifecycle=LifecycleLimits(stop_timeout_seconds=1),
        model=ModelConfig(provider=PROVIDER_OPENAI_COMPATIBLE, name='scripted',
                          base_url=f'http://127.0.0.1:{server.server_port}/v1',
                          api_key=SecretStr('synthetic-maintenance-key')),
    ))
    settings = build_runtime_settings()
    observer = None
    try:
        with start_blocking(settings, host, (package,), start_timeout=20) as handle:
            original = handle.blocking.task_runs.start(principal, task, timeout=5)
            assert entered.wait(5)
            operations = handle.blocking.operations

            def pause_admission(*, timeout):
                operations.pause_admission(timeout=timeout)
                paused.set()

            def reject_then_complete():
                try:
                    assert paused.wait(5)
                    new_task = replace(task, client_run_key='refused-during-drain')
                    with pytest.raises(RuntimeOperationError) as rejected:
                        handle.blocking.task_runs.start(principal, new_task, timeout=2)
                    assert rejected.value.code == 'admission_paused'
                    assert handle.blocking.task_runs.lookup(principal, new_task, timeout=2) is None
                    assert len(requests) == 1
                except BaseException as error:
                    failures.append(error)
                finally:
                    release.set()

            observer = threading.Thread(target=reject_then_complete)
            observer.start()
            observed_handle = SimpleNamespace(
                blocking=SimpleNamespace(operations=SimpleNamespace(
                    pause_admission=pause_admission, outstanding_work=operations.outstanding_work,
                )), close_http=handle.close_http, ended=handle.ended,
            )
            result = stop_owned_resources(
                handle=observed_handle, server=None, server_thread=None, project_runtime=None,
                requests=RequestTracker(), budget=StopBudget(), drain_timeout_seconds=10,
            )
            observer.join(5)
            assert not observer.is_alive() and not failures, failures
            assert result.exit_code == 0 and result.drain_completed
            assert handle.blocking.task_runs.get(principal, original.run_id, timeout=2).status == 'succeeded'
        assert handle.stop_result.completed
        with start_blocking(settings, host, (package,), start_timeout=20) as reopened:
            replay = reopened.blocking.task_runs.start(principal, task, timeout=2)
            assert replay.run_id == original.run_id
            assert len(requests) == 1
        assert reopened.stop_result.completed
    finally:
        release.set()
        if observer is not None:
            observer.join(5)
        server.shutdown()
        server.server_close()
        thread.join(5)
