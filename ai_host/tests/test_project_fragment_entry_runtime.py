"""Ordinary Run joins installed dev12; only the loopback model replies are scripted."""
from dataclasses import replace
from importlib.metadata import version
import json
import threading
import time

from ai_host.tests.test_summary_fragment_runtime_join_proposal import (
    RecordingNativePort, all_strings, delivered_input,
)
from project_management.tests.summary_fragment_support import (
    FRAGMENT_PROFILE, MERGE_PROFILE, VERIFICATION, expected_outputs,
)
from project_management.tests.test_project_fragment_entry_binding import selected_request
from project_management.tests.test_project_fragment_entry_worker import environment_for


class OperationNativePort(RecordingNativePort):
    def __init__(self, native, env):
        super().__init__(native, env.archive.config.root, None)
        self.env, self.operation_id = env, None
        self.outputs, self.native_deadline = {}, None

    def start(self, principal, request, *, timeout=None):
        if self.attempt is None:
            args = self.env.actor, self.env.project.id, self.env.stage.id
            operation = self.env.run_service.get(*args, self.operation_id)
            assert len(operation.item_results) == 1
            attempt_id = operation.item_results[0].attempt_id
            assert attempt_id is not None
            self.attempt = self.env.archive.read_analysis_attempt(*args, attempt_id)
            outputs, merge = expected_outputs(self.attempt.plan, self.attempt.prepared.input_content)
            self.outputs = dict(zip((part.client_run_key for part in self.attempt.plan.fragments), outputs, strict=True))
            self.outputs[self.attempt.plan.merge_key] = merge
            self.native_deadline = time.monotonic() + 60
        assert time.monotonic() < self.native_deadline
        return super().start(principal, request, timeout=timeout)

    def result(self, principal, request, run_id, *, timeout=None):
        result = super().result(principal, request, run_id, timeout=timeout)
        assert time.monotonic() < self.native_deadline
        return result


class ModelReply(dict):
    """The installed scripted endpoint supports callable mappings as reply bodies."""
    def __init__(self, holder):
        super().__init__()
        self.holder = holder

    def __call__(self, wire):
        from ai_host.tests.test_summary_runtime_join import completion
        port = self.holder['port']
        request = port.starts[-1]
        assert delivered_input(wire, json.loads(request.input_json))
        return completion(port.outputs[request.client_run_key])


def test_ordinary_fragment_run_uses_installed_runtime_and_reopens_its_draft(tmp_path):
    from ai_base_runtime import start_blocking
    from ai_base_runtime.spi import HostConfig, LifecycleLimits
    from ai_base_runtime.testkit import InMemoryHost, scripted_model_endpoint
    from pydantic import SecretStr
    from ai_host.package import METRICS_APP
    from ai_host.settings import RUNTIME_START_SECONDS, build_runtime_settings
    from ai_host.task_runs import RuntimeTaskRunPort
    from ai_host.tests.output_schema_wire import assert_output_schema_delivered
    from ai_host.tests.test_summary_runtime_join import ADMISSION
    from project_management.app.api.ai_profiles import load_task_profile

    assert version('ai-base-runtime') == '0.1.1.dev12'
    env, _unused_scripted_port = environment_for(tmp_path / 'archive')
    args = env.actor, env.project.id, env.stage.id
    threads = {thread.ident for thread in threading.enumerate()}
    holder = {}
    secret = 'SYNTHETIC_ENTRY_MODEL_KEY_NOT_PROMPT'
    state = tmp_path / 'SYNTHETIC_ENTRY_PRIVATE_STATE'
    state.mkdir()
    with scripted_model_endpoint([ModelReply(holder) for _ in range(17)]) as endpoint:
        config = HostConfig(
            state_dir=state, allowed_hosts=('127.0.0.1',),
            lifecycle=LifecycleLimits(stop_timeout_seconds=1.0),
            model=replace(endpoint.model, api_key=SecretStr(secret)),
        )
        with start_blocking(build_runtime_settings(), InMemoryHost(config), [METRICS_APP],
                            start_timeout=RUNTIME_START_SECONDS) as handle:
            port = OperationNativePort(RuntimeTaskRunPort(
                handle.blocking.task_runs,
                admission_metadata=replace(ADMISSION, runtime_version=version('ai-base-runtime')),
            ), env)
            holder['port'] = port
            env.install_summary_service(port)
            operation = env.run_service.submit(*args, selected_request(env))
            port.operation_id = operation.operation_id
            completed = env.worker.execute(*args, operation.operation_id)
            assert completed.state == 'draft_ready', (completed.state, completed.error_code, completed.item_results)
            assert completed.item_results[0].state == 'accepted'
            assert len(port.attempt.prepared.input_content.encode('utf-8')) > 65536
            assert 2 <= len(port.attempt.plan.fragments) <= 16
            assert len(endpoint.requests) == len(port.starts) == len(port.attempt.plan.fragments) + 1
            assert [request.profile_id for request in port.starts] == (
                [FRAGMENT_PROFILE] * len(port.attempt.plan.fragments) + [MERGE_PROFILE]
            )
            assert len({request.client_run_key for request in port.starts}) == len(port.starts)
            for request, wire in zip(port.starts, endpoint.requests, strict=True):
                assert len(request.input_json.encode('utf-8')) <= 65536
                profile = load_task_profile(request.profile_id, version=request.profile_version,
                                            definition_sha256=request.profile_definition_sha256)
                assert_output_schema_delivered(wire, profile.output_schema)
                assert all(secret not in text and state.name not in text for text in all_strings(wire))
                result = port.results[request.client_run_key]
                assert result.source_input_sha256 == request.input_sha256
                assert result.usage.total_tokens == 138 and result.usage.source == 'provider_reported'
            rendered = env.draft_service.render(*args, completed.draft_id, revision=completed.draft_revision)
            assert VERIFICATION in rendered.plain_text
            reopened, _ = environment_for(env.archive.config.root, project=env.project, stage=env.stage)
            reopened.install_summary_service(port)
            assert reopened.run_service.get(*args, operation.operation_id) == completed
            assert reopened.draft_service.render(*args, completed.draft_id,
                                                  revision=completed.draft_revision).plain_text == rendered.plain_text
            assert reopened.run_service.submit(*args, selected_request(reopened, operation.command_id)) == completed
            assert len(endpoint.requests) == len(port.starts)
            assert env.provider.open_count == 1
        assert handle.stop_result.completed and handle.stop_result.persistent_state_flushed
        assert handle.stop_result.unclosed_resources == ()
    assert [t.name for t in threading.enumerate() if t.ident not in threads] == []
