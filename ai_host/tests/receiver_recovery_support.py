"""Public installed-runtime values for an owned crash/recovery witness."""

from dataclasses import replace
from datetime import datetime

from ai_base_runtime import RuntimeLimits, RuntimeSettings
from ai_base_runtime.apps import AgentDefinition, AppPackage, RunSubmit, TaskProfile
from ai_base_runtime.contracts import canonical_digest
from ai_base_runtime.spi import HostConfig, LifecycleLimits, ModelConfig, Principal, PROVIDER_OPENAI_COMPATIBLE
from ai_base_runtime.testkit import InMemoryHost
from pydantic import SecretStr


def values(root, url):
    package = AppPackage(
        app_id='metrics', agents=(AgentDefinition(name='probe', instructions='Synthetic recovery witness.'),),
        task_profiles=(TaskProfile(
            id='metrics.receiver-probe', version='1', definition_digest='c' * 64,
            instructions='Return the supplied number as JSON answer.',
            input_schema={'type': 'object', 'required': ['number'], 'properties': {'number': {'type': 'integer'}}},
            output_schema={'type': 'object', 'required': ['answer'], 'properties': {'answer': {'type': 'integer'}}},
        ),),
    )
    settings = RuntimeSettings(limits=RuntimeLimits(
        max_concurrent_runs=1, max_tool_duration_seconds=60, max_captured_output_bytes=65536,
        max_input_tokens=65536, max_output_tokens=16384,
    ))
    host = InMemoryHost(HostConfig(
        state_dir=root, allowed_hosts=('127.0.0.1',),
        lifecycle=LifecycleLimits(stop_timeout_seconds=1),
        model=ModelConfig(provider=PROVIDER_OPENAI_COMPATIBLE, name='scripted', base_url=url,
                          api_key=SecretStr('scripted-test-key')),
    ))
    return settings, host, (package,), Principal(id='queue-owner', display_name='Queue Owner')


def request(key, number, deadline):
    value = {'number': number}
    return RunSubmit(
        app_id='metrics', profile_id='metrics.receiver-probe', profile_version='1',
        input=value, input_sha256=canonical_digest(value), client_run_key=key,
        timeout_seconds=120, not_after=datetime.fromisoformat(deadline),
        limits={}, minimum_result_retention_seconds=600,
    )
