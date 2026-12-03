"""New seam witnesses for the unchanged 14 R0 requirements; not kernel proof."""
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


pytestmark = pytest.mark.xfail(reason="OWN-HOST proposal; read-only scope seam absent")


def snapshot(state="complete-empty"):
    members = (100, 101) if state == "complete-nonempty" else (100,)
    return SimpleNamespace(
        state=state, complete=state != "unknown", member_pids=members,
        errors=("denied",) if state == "unknown" else (),
        role="host", scope_id="synthetic-entry-1", self_pid=100,
        coverage_start=1.0, observed_from=2.0, observed_through=3.0, phase="observe",
    )


@pytest.fixture
def boundary(monkeypatch, tmp_path):
    from ai_host import exit_inventory, exit_processes, settings
    released = tmp_path / "released"

    def release():
        released.touch()

    def forbidden(*args, **kwargs):
        raise AssertionError("discovery scanner is not the new observation seam")

    observer = SimpleNamespace(snapshot=lambda **kwargs: snapshot())
    seal = SimpleNamespace(state="sealed", pending=(), errors=(), startup_error=None)
    monkeypatch.setattr(exit_inventory, "_host_observer", lambda: observer)
    monkeypatch.setattr(exit_inventory, "_producer_status", lambda: seal)
    monkeypatch.setattr(exit_inventory, "_exit_deadline", lambda: 20.0)
    monkeypatch.setattr(exit_processes, "living_children", forbidden)
    module = SimpleNamespace(release=release)
    monkeypatch.setitem(sys.modules, "synthetic_exit_owner", module)
    monkeypatch.setattr(settings, "HOST_EXIT_CALLBACKS", (
        ("synthetic_exit_owner", "release", "synthetic_exit_owner", "required"),
    ))
    capture = SimpleNamespace(
        callbacks=[(release, (), {}, "synthetic_exit_owner")], thread_callbacks=[],
        preexisting_callbacks=0, preexisting_thread_callbacks=(),
        registration_count=atexit._ncallbacks(), register=atexit.register,
        unregister=atexit.unregister, register_thread=threading._register_atexit,
    )
    monkeypatch.setattr(exit_inventory, "get_exit_capture", lambda: capture)
    monkeypatch.setattr(threading, "_threading_atexits", [])
    monkeypatch.setattr(threading, "enumerate", lambda: [threading.main_thread()])
    monkeypatch.setattr(logging, "_handlerList", [])
    monkeypatch.setattr(weakref.finalize, "_registry", {})
    return SimpleNamespace(
        inventory=exit_inventory, observer=observer, seal=seal, released=released,
        capture=capture, module=module, settings=settings,
    )


@pytest.mark.parametrize("failure", [PermissionError, NotImplementedError],
                         ids=["denied", "unsupported"])
def test_unknown_blocks_callback_not_independent_finalizer(boundary, tmp_path, failure):
    def denied(**kwargs):
        raise failure("synthetic owned query")

    boundary.observer.snapshot = denied
    temporary = tempfile.TemporaryDirectory(dir=tmp_path)
    try:
        inventory = boundary.inventory.collect_exit_inventory()
        inventory.cleanup_callbacks()
        inventory.cleanup_finalizers()
        assert not boundary.released.exists()
        assert not Path(temporary.name).exists()
        assert "child_inventory_failed" in inventory.errors
        assert "required_cleanup_blocked" in inventory.errors
    finally:
        temporary.cleanup()


@pytest.mark.parametrize("state,allowed", [
    ("complete-empty", True), ("complete-nonempty", False),
], ids=["empty", "child"])
def test_complete_snapshot_controls_dependent_callback(boundary, state, allowed):
    boundary.observer.snapshot = lambda **kwargs: snapshot(state)
    inventory = boundary.inventory.collect_exit_inventory()
    inventory.cleanup_callbacks()
    assert boundary.released.exists() is allowed
    assert ("required_cleanup_blocked" in inventory.errors) is not allowed


@pytest.mark.parametrize("state", ["unsealed", "unknown"])
def test_empty_job_without_producer_seal_blocks_dependent_callback(boundary, state):
    boundary.seal.state = state
    inventory = boundary.inventory.collect_exit_inventory()
    inventory.cleanup_callbacks()
    assert not boundary.released.exists()
    assert "producer_unsealed" in inventory.errors


class ExplicitExit(Exception):
    def __init__(self, code):
        self.code = code


@pytest.fixture
def streams(monkeypatch):
    from ai_host import serve_exit
    from django.core.management.base import OutputWrapper
    from django.db import connections

    def exit_now(code):
        raise ExplicitExit(code)

    monkeypatch.setattr(serve_exit.os, "_exit", exit_now)
    monkeypatch.setattr(connections, "close_all", lambda: None)
    monkeypatch.setattr(logging, "shutdown", lambda: None)
    return OutputWrapper(io.StringIO()), OutputWrapper(io.StringIO())


def run_exit(streams):
    from ai_host import serve_exit
    with pytest.raises(ExplicitExit) as stopped:
        serve_exit.explicit_exit(0, *streams)
    rows = [json.loads(line) for line in streams[0].getvalue().splitlines()
            if line.startswith("{")]
    cleanup = next(row for row in rows if row["event"] == "serve_exit_cleanup")
    return stopped.value.code, cleanup


@pytest.mark.parametrize("phase", ["callback", "finalizer"])
@pytest.mark.parametrize("late,error", [
    ("child", "unresolved_child"), ("thread", "unresolved_thread"),
    ("unknown", "child_inventory_failed"), ("broken", "final_resource_inventory_failed"),
], ids=["child", "thread", "unknown", "broken"])
def test_final_observation_follows_cleanup(boundary, streams, monkeypatch, phase, late, error):
    calls = []
    original = boundary.observer.snapshot

    def observe(**kwargs):
        calls.append(kwargs["phase"])
        return original(**kwargs)

    boundary.observer.snapshot = observe

    def create_late():
        calls.append(phase)
        if late == "child":
            boundary.observer.snapshot = lambda **kwargs: snapshot("complete-nonempty")
        elif late == "thread":
            worker = SimpleNamespace(name="late-worker", ident=101, daemon=False, is_alive=lambda: True)
            monkeypatch.setattr(threading, "enumerate", lambda: [threading.main_thread(), worker])
        else:
            def denied(**kwargs):
                raise (PermissionError if late == "unknown" else ValueError)("late query")
            boundary.observer.snapshot = denied

    if phase == "callback":
        boundary.module.release = create_late
        boundary.capture.callbacks[:] = [(create_late, (), {}, "synthetic_exit_owner")]
    else:
        class Resource:
            pass
        resource = Resource()
        boundary.module.finish = create_late
        monkeypatch.setattr(boundary.settings, "HOST_EXIT_FINALIZERS",
                            (("synthetic_exit_owner", "finish", "required"),))
        finalizer = weakref.finalize(resource, create_late)
    code, cleanup = run_exit(streams)
    assert code == 3 and error in cleanup["errors"]
    assert calls[0] == "pre-cleanup" and phase in calls
    if phase == "finalizer":
        assert not finalizer.alive


def test_clean_final_check_preserves_normal_exit(boundary, streams):
    code, cleanup = run_exit(streams)
    assert code == 0 and cleanup["final_resources"]["errors"] == []
    assert boundary.released.exists()


def test_later_empty_cannot_erase_initial_unknown(boundary, streams):
    observations = iter([snapshot("unknown"), snapshot()])
    boundary.observer.snapshot = lambda **kwargs: next(observations)
    code, cleanup = run_exit(streams)
    assert code == 3 and not boundary.released.exists()
    assert "child_inventory_failed" in cleanup["errors"]
    assert cleanup["final_resources"]["errors"] == []
