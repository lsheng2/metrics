from dataclasses import replace
from datetime import UTC, datetime, timedelta
import json
import time

import pytest
from ai_base_runtime import RuntimeOperationError, start_blocking
from ai_base_runtime.apps import AgentDefinition, AppPackage, TaskProfile
from ai_base_runtime.spi import HostConfig, LifecycleLimits
from ai_base_runtime.testkit import ControlledClock, InMemoryHost, scripted_model_endpoint

from ai_host.settings import build_runtime_settings
from ai_host.task_runs import _principal, _request
from ai_host.tests.test_task_run_port import PRINCIPAL, request
from project_management.app.domain.capture_values import canonical_bytes, decode_json
from project_management.app.domain.task_run_codec import request_from_record


@pytest.mark.xfail(reason='DEV12-1 fixed deadline mapping')
def test_persisted_request_replays_after_restart_pause_and_expiry(tmp_path):
    clock = ControlledClock(datetime.now(UTC))
    business = replace(request(), deadline_at=clock.utc_now() + timedelta(seconds=180))
    saved = canonical_bytes(business)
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
    response = {
        'id': 'deadline-probe', 'object': 'chat.completion', 'created': 1,
        'model': 'scripted', 'choices': [{
            'index': 0, 'message': {'role': 'assistant', 'content': json.dumps({'answer': 'ok'})},
            'finish_reason': 'stop',
        }],
        'usage': {'prompt_tokens': 10, 'completion_tokens': 5, 'total_tokens': 15},
    }
    with scripted_model_endpoint([response]) as endpoint:
        host = InMemoryHost(HostConfig(
            state_dir=tmp_path, allowed_hosts=('127.0.0.1',), clock=clock,
            lifecycle=LifecycleLimits(stop_timeout_seconds=1.0), model=endpoint.model,
        ))
        settings = build_runtime_settings()
        principal = _principal(PRINCIPAL)
        with start_blocking(settings, host, (package,), start_timeout=20) as handle:
            first = handle.blocking.task_runs.start(principal, _request(business), timeout=5)
            assert first.effective_deadline_at == business.deadline_at
            stop = time.monotonic() + 10
            while handle.blocking.task_runs.get(principal, first.run_id, timeout=5).status in {'queued', 'running'}:
                assert time.monotonic() < stop
                time.sleep(0.01)
            clock.advance(timedelta(seconds=5))
            restored = request_from_record(decode_json(saved))
            assert canonical_bytes(restored) == saved
            for method in (handle.blocking.task_runs.start, handle.blocking.task_runs.lookup):
                replay = method(principal, _request(restored), timeout=5)
                assert (replay.run_id, replay.effective_deadline_at) == (first.run_id, business.deadline_at)
            for changed in (
                replace(_request(restored), timeout_seconds=595.0),
                replace(_request(restored), not_after=business.deadline_at + timedelta(seconds=1)),
            ):
                with pytest.raises(RuntimeOperationError) as caught:
                    handle.blocking.task_runs.lookup(principal, changed, timeout=5)
                assert caught.value.code == 'idempotency_conflict'
        assert handle.stop_result.completed
        clock.advance(timedelta(seconds=180))
        with start_blocking(settings, host, (package,), start_timeout=20) as restarted:
            restored = request_from_record(decode_json(saved))
            restarted.blocking.operations.pause_admission(timeout=5)
            for method in (restarted.blocking.task_runs.start, restarted.blocking.task_runs.lookup):
                replay = method(principal, _request(restored), timeout=5)
                assert (replay.run_id, replay.effective_deadline_at) == (first.run_id, business.deadline_at)
            new_key = replace(_request(restored), client_run_key='different-key')
            with pytest.raises(RuntimeOperationError) as caught:
                restarted.blocking.task_runs.start(principal, new_key, timeout=5)
            assert caught.value.code == 'admission_paused'
            restarted.blocking.operations.resume_admission(timeout=5)
            with pytest.raises(RuntimeOperationError) as caught:
                restarted.blocking.task_runs.start(principal, new_key, timeout=5)
            assert caught.value.code == 'limit_exceeded'
            assert len(endpoint.requests) == 1
        assert restarted.stop_result.completed
