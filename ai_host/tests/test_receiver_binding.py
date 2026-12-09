import json
from types import SimpleNamespace as NS

import pytest

from ai_host.receiver_binding import (
    ReceiverBindingError, authorize_receiver_transition, guarded_runtime,
)
from ai_host.tests.test_receiver_binding_amendment import APPS, RuntimeBoundary, host


def test_installed_public_operations_confirm_guarded_stop_before_profile_change(tmp_path):
    from ai_base_runtime.apps import AgentDefinition, AppPackage, TaskProfile
    from ai_base_runtime.spi import HostConfig, LifecycleLimits
    from ai_base_runtime.testkit import InMemoryHost
    from ai_host.settings import build_runtime_settings

    def package(version):
        return AppPackage(
            app_id='metrics',
            agents=(AgentDefinition(name='probe', instructions='Synthetic offline witness.'),),
            task_profiles=(TaskProfile(
                id='metrics.probe', version=version, definition_digest=version * 64,
                instructions='Synthetic offline witness.',
                input_schema={'type': 'object'}, output_schema={'type': 'object'},
            ),),
        )

    selected = InMemoryHost(HostConfig(
        state_dir=tmp_path / 'runtime', allowed_hosts=('127.0.0.1',),
        lifecycle=LifecycleLimits(stop_timeout_seconds=1),
    ))
    settings = build_runtime_settings()
    with guarded_runtime(settings, selected, (package('1'),), start_timeout=20) as original:
        authorize_receiver_transition(original, timeout=5)
    assert original.stop_result.completed and original.stop_result.persistent_state_flushed
    with guarded_runtime(settings, selected, (package('2'),), start_timeout=20) as changed:
        authorize_receiver_transition(changed, timeout=5)
    assert changed.stop_result.completed


def test_failed_final_inventory_never_reuses_earlier_drain_proof(tmp_path):
    runtime = RuntimeBoundary()
    selected = host(tmp_path / 'state')
    with pytest.raises(ReceiverBindingError) as denied:
        with guarded_runtime(None, selected, APPS, start_timeout=1, runtime_factory=runtime) as handle:
            authorize_receiver_transition(handle, timeout=2)
            runtime.outstanding = 'exposure'
    assert denied.value.code == 'RECEIVER_DRAIN_INCOMPLETE'
    assert handle.stop_result.completed
    assert json.loads((selected.config.state_dir / 'receiver-binding.json').read_text())['state'] == 'active_dirty'
    with pytest.raises(ReceiverBindingError):
        with guarded_runtime(None, host(selected.config.state_dir, model='other'), APPS,
                             start_timeout=1, runtime_factory=runtime):
            pytest.fail('Stale inventory proof admitted a new receiver')
    assert len(runtime.calls) == 1


def test_unowned_handle_cannot_authorize_transition():
    with pytest.raises(ReceiverBindingError) as denied:
        authorize_receiver_transition(NS(), timeout=1)
    assert denied.value.code == 'RECEIVER_DRAIN_INCOMPLETE'


@pytest.mark.parametrize('fault', ['corrupt', 'missing', 'copied-root'])
def test_binding_damage_never_initializes_an_existing_store(tmp_path, fault):
    runtime = RuntimeBoundary()
    selected = host(tmp_path / 'state')
    with guarded_runtime(None, selected, APPS, start_timeout=1, runtime_factory=runtime):
        pass
    path = selected.config.state_dir / 'receiver-binding.json'
    if fault == 'missing':
        path.unlink()
    elif fault == 'corrupt':
        path.write_text('{}')
    else:
        other = tmp_path / 'other'
        other.mkdir()
        (other / 'receiver-binding.json').write_bytes(path.read_bytes())
        selected = host(other)
    with pytest.raises(ReceiverBindingError):
        with guarded_runtime(None, selected, APPS, start_timeout=1, runtime_factory=runtime):
            pytest.fail('Unverified binding reached runtime')
    assert len(runtime.calls) == 1


def test_failed_factory_leaves_durable_dirty_binding(tmp_path):
    selected = host(tmp_path / 'state')

    def fail(*args, **kwargs):
        raise OSError('synthetic runtime construction failure')

    with pytest.raises(OSError):
        with guarded_runtime(None, selected, APPS, start_timeout=1, runtime_factory=fail):
            pytest.fail('Factory failed')
    assert json.loads((selected.config.state_dir / 'receiver-binding.json').read_text())['state'] == 'active_dirty'
    runtime = RuntimeBoundary()
    with guarded_runtime(None, selected, APPS, start_timeout=1, runtime_factory=runtime):
        pass
    assert len(runtime.calls) == 1


def test_missing_model_has_distinct_binding_and_no_credential_access(tmp_path):
    selected = host(tmp_path / 'state')
    selected.config.model = None
    calls = []

    from contextlib import contextmanager

    @contextmanager
    def factory(*args, **kwargs):
        calls.append(True)
        yield NS(stop_result=None)

    with guarded_runtime(None, selected, APPS, start_timeout=1, runtime_factory=factory):
        pass
    with pytest.raises(ReceiverBindingError) as denied:
        with guarded_runtime(None, host(selected.config.state_dir), APPS,
                             start_timeout=1, runtime_factory=factory):
            pytest.fail('Missing model became configured without transition')
    assert denied.value.code == 'RECEIVER_TRANSITION_REQUIRED' and calls == [True]
