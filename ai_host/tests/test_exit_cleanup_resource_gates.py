import atexit
import io
import json
import logging
import sys
import tempfile
import threading
import weakref
from pathlib import Path
from types import SimpleNamespace

import pytest

from ai_host import exit_inventory, serve_exit, settings


def observed(children, phase):
    return SimpleNamespace(
        state='complete-nonempty' if children else 'complete-empty',
        complete=True, member_pids=(100, *(child['pid'] for child in children)), errors=(),
        role='host', scope_id='synthetic-r0-entry', self_pid=100,
        coverage_start=1.0, observed_from=2.0, observed_through=3.0, phase=phase,
    )


@pytest.fixture
def resource_boundary(monkeypatch, tmp_path):
    released = tmp_path / 'released'

    def release():
        released.write_text('released', encoding='ascii')

    module = SimpleNamespace(release=release)
    monkeypatch.setitem(sys.modules, 'synthetic_exit_owner', module)
    monkeypatch.setattr(settings, 'HOST_EXIT_CALLBACKS', (
        ('synthetic_exit_owner', 'release', 'synthetic_exit_owner', 'required'),
    ))
    capture = SimpleNamespace(
        callbacks=[(release, (), {}, 'synthetic_exit_owner')],
        thread_callbacks=[],
        preexisting_callbacks=0,
        preexisting_thread_callbacks=(),
        registration_count=atexit._ncallbacks(),
        register=atexit.register,
        unregister=atexit.unregister,
        register_thread=threading._register_atexit,
    )
    monkeypatch.setattr(exit_inventory, 'get_exit_capture', lambda: capture)
    monkeypatch.setattr(threading, '_threading_atexits', [])
    monkeypatch.setattr(threading, 'enumerate', lambda: [threading.main_thread()])
    monkeypatch.setattr(logging, '_handlerList', [])
    monkeypatch.setattr(weakref.finalize, '_registry', {})
    observer = SimpleNamespace(snapshot=lambda **kwargs: observed([], kwargs['phase']))
    monkeypatch.setattr(exit_inventory, '_host_observer', lambda: observer)
    monkeypatch.setattr(exit_inventory, '_producer_status', lambda: SimpleNamespace(
        state='sealed', pending=(), errors=(), startup_error=None,
    ))
    monkeypatch.setattr(exit_inventory, '_exit_deadline', lambda: 20.0)
    return SimpleNamespace(capture=capture, released=released, module=module, observer=observer)


@pytest.mark.parametrize('failure', [PermissionError, NotImplementedError])
def test_unknown_child_inventory_blocks_dependent_callback_but_not_owned_finalizer(
    monkeypatch, tmp_path, resource_boundary, failure,
):
    def denied(**kwargs):
        raise failure('synthetic observation failure')

    monkeypatch.setattr(resource_boundary.observer, 'snapshot', denied)
    temporary = tempfile.TemporaryDirectory(dir=tmp_path)
    owned_path = Path(temporary.name)
    try:
        inventory = exit_inventory.collect_exit_inventory()
        inventory.cleanup_callbacks()
        inventory.cleanup_finalizers()
        assert not resource_boundary.released.exists()
        assert not owned_path.exists()
        assert 'child_inventory_failed' in inventory.errors
        assert 'required_cleanup_blocked' in inventory.errors
    finally:
        temporary.cleanup()


@pytest.mark.parametrize('children,allowed', [([], True), ([{'pid': 101}], False)])
def test_complete_observation_gates_callback_on_actual_resources(
    monkeypatch, resource_boundary, children, allowed,
):
    monkeypatch.setattr(resource_boundary.observer, 'snapshot',
                        lambda **kwargs: observed(children, kwargs['phase']))
    inventory = exit_inventory.collect_exit_inventory()
    inventory.cleanup_callbacks()
    assert resource_boundary.released.exists() is allowed
    assert ('required_cleanup_blocked' in inventory.errors) is not allowed


class ExplicitExit(Exception):
    def __init__(self, code):
        self.code = code


@pytest.fixture
def exit_streams(monkeypatch):
    from django.core.management.base import OutputWrapper
    from django.db import connections

    def capture_exit(code):
        raise ExplicitExit(code)

    monkeypatch.setattr(serve_exit.os, '_exit', capture_exit)
    monkeypatch.setattr(connections, 'close_all', lambda: None)
    monkeypatch.setattr(logging, 'shutdown', lambda: None)
    return OutputWrapper(io.StringIO()), OutputWrapper(io.StringIO())


@pytest.mark.parametrize('phase', ['callback', 'finalizer'])
@pytest.mark.parametrize('late_state,error', [
    ('child', 'unresolved_child'),
    ('thread', 'unresolved_thread'),
    ('unknown', 'child_inventory_failed'),
    ('broken', 'final_resource_inventory_failed'),
])
def test_exit_observes_resources_after_cleanup(
    monkeypatch, resource_boundary, exit_streams, phase, late_state, error,
):
    children = []

    def create_late_resource():
        if late_state == 'child':
            children.append({'pid': 101})
        elif late_state == 'thread':
            thread = SimpleNamespace(name='late-worker', ident=101, daemon=False, is_alive=lambda: True)
            monkeypatch.setattr(threading, 'enumerate', lambda: [threading.main_thread(), thread])
        else:
            def denied(**kwargs):
                error_type = PermissionError if late_state == 'unknown' else ValueError
                raise error_type('synthetic final observation failure')
            monkeypatch.setattr(resource_boundary.observer, 'snapshot', denied)

    monkeypatch.setattr(resource_boundary.observer, 'snapshot',
                        lambda **kwargs: observed(children, kwargs['phase']))
    if phase == 'callback':
        resource_boundary.module.release = create_late_resource
        resource_boundary.capture.callbacks[:] = [
            (create_late_resource, (), {}, 'synthetic_exit_owner'),
        ]
    else:
        class Resource:
            pass

        resource = Resource()
        resource_boundary.module.finish = create_late_resource
        monkeypatch.setattr(settings, 'HOST_EXIT_FINALIZERS', (
            ('synthetic_exit_owner', 'finish', 'required'),
        ))
        finalizer = weakref.finalize(resource, create_late_resource)
    stdout, stderr = exit_streams
    with pytest.raises(ExplicitExit) as stopped:
        serve_exit.explicit_exit(0, stdout, stderr)
    assert stopped.value.code == 3
    rows = [json.loads(line) for line in stdout.getvalue().splitlines() if line.startswith('{')]
    cleanup = next(row for row in rows if row['event'] == 'serve_exit_cleanup')
    assert error in cleanup['errors']
    if phase == 'finalizer':
        assert not finalizer.alive


def test_clean_final_observation_preserves_normal_exit(resource_boundary, exit_streams):
    stdout, stderr = exit_streams
    with pytest.raises(ExplicitExit) as stopped:
        serve_exit.explicit_exit(0, stdout, stderr)
    assert stopped.value.code == 0
    assert resource_boundary.released.exists()


def test_later_empty_observation_cannot_erase_initial_failure(
    monkeypatch, resource_boundary, exit_streams,
):
    observations = iter([PermissionError('synthetic initial failure'), []])

    def observe(**kwargs):
        result = next(observations)
        if isinstance(result, Exception):
            raise result
        return observed(result, kwargs['phase'])

    monkeypatch.setattr(resource_boundary.observer, 'snapshot', observe)
    stdout, stderr = exit_streams
    with pytest.raises(ExplicitExit) as stopped:
        serve_exit.explicit_exit(0, stdout, stderr)
    assert stopped.value.code == 3
    assert not resource_boundary.released.exists()
    rows = [json.loads(line) for line in stdout.getvalue().splitlines() if line.startswith('{')]
    cleanup = next(row for row in rows if row['event'] == 'serve_exit_cleanup')
    assert 'child_inventory_failed' in cleanup['errors']
    assert cleanup['final_resources']['errors'] == []
