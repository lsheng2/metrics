"""Real Command/stop/exit orchestration; only module IO endpoints are doubled."""
import atexit
import importlib
import logging
import sys
import weakref
from types import ModuleType, SimpleNamespace

import pytest

from ai_host.tests.test_host_observation_cleanup_proposal import (
    ExplicitExit, boundary, snapshot, streams,
)


pytestmark = pytest.mark.xfail(reason="OWN-SERVE-WIRING producer registration not implemented")


@pytest.fixture
def serving(monkeypatch, tmp_path, boundary, streams):
    fence_module = importlib.import_module("ai_host._producer_fence")
    from ai_host.management.commands import serve
    from ai_host import lifecycle, serve_control, state
    from django.core.handlers import wsgi
    from django.core.management.base import BaseCommand
    from django.db import connections

    events = []
    mode = SimpleNamespace(failure=None, rollback=None, after_finalizer=False)
    final_result = SimpleNamespace(completed=True)
    options = {"host": "127.0.0.1", "port": 0, "stop_file": None,
               "lifetime_seconds": None, "drain_timeout_seconds": 0}
    monkeypatch.setattr(fence_module, "_active_fence", None)
    monkeypatch.setattr(fence_module, "_deadline_reader", None)
    monkeypatch.setattr(boundary.inventory, "_producer_status",
                        lambda: fence_module.current_fence().snapshot())
    monkeypatch.setattr(boundary.inventory, "_exit_deadline", fence_module.current_exit_deadline)

    def observe(**kwargs):
        assert kwargs["deadline"] == command._stop_budget.watchdog_deadline
        seal = fence_module.current_fence().snapshot()
        events.append((kwargs["phase"], seal.state))
        return snapshot("complete-nonempty" if mode.after_finalizer else "complete-empty")

    boundary.observer.snapshot = observe

    def module(name, **values):
        replacement = ModuleType(name)
        replacement.__dict__.update(values)
        monkeypatch.setitem(sys.modules, name, replacement)

    def event(name):
        events.append(name)

    class Listener:
        def setsockopt(self, *args):
            pass

        def bind(self, address):
            event("bind")

        def setblocking(self, value):
            pass

        def close(self):
            event("listener-close")

    class ServerThread:
        def __init__(self, *, target, args, name, daemon):
            assert target is lifecycle.run_http_server

        def start(self):
            event("http-thread-start")
            command._stop_event.set()  # External normal-stop IO signal.

        def is_alive(self):
            return False

        def join(self, timeout):
            pass

    class Project:
        def start(self):
            assert "project" in fence_module.current_fence().snapshot().pending
            event("project-start")

        def request_drain(self):
            event("project-drain")

        def request_stop(self):
            event("project-stop")
            return False

        def wait_stopped(self, timeout):
            return SimpleNamespace(stopped=True, unresolved=(), active_operation_id=None)

    operations = SimpleNamespace(
        pause_admission=lambda **kwargs: event("pause-admission"),
        outstanding_work=lambda **kwargs: SimpleNamespace(
            task_run_ids=(), chat_run_ids=(), admissions_in_flight=0,
            pending_cleanup=(), exposed_run_ids=(),
        ),
    )

    def close_http():
        event("http-close")
        assert fence_module.current_fence().snapshot().state == "unsealed"
        return SimpleNamespace(completed=True)

    handle = SimpleNamespace(
        stop_result=SimpleNamespace(completed=True), ended=SimpleNamespace(is_set=lambda: False),
        blocking=SimpleNamespace(task_runs=object(), operations=operations),
        close_http=close_http, wsgi_app=lambda: object(),
    )

    class Context:
        startup_failure = None

        def __enter__(self):
            assert "runtime" in fence_module.current_fence().snapshot().pending
            event("context-enter")
            if mode.failure == "enter":
                self.startup_failure = (
                    None if mode.rollback is None
                    else SimpleNamespace(rollback_result=mode.rollback)
                )
                raise RuntimeError("start failed")
            return handle

        def __exit__(self, *args):
            event("context-exit-enter")
            # This observes the real fence AFTER real stop_owned_resources has
            # returned, but BEFORE the runtime context produces its final result.
            assert fence_module.current_fence().snapshot().state == "unsealed"
            handle.stop_result = final_result
            if mode.failure == "exit":
                event("context-exit-failed")
                raise RuntimeError("context exit failed")
            event("context-exit-return")
            return False

    context = Context()
    module("ai_base_runtime", start_blocking=lambda *args, **kwargs: context)
    module("ai_host.admission", admit_runtime_candidate=lambda: {"version": "test-only"})
    module("ai_host.host", MetricsHost=lambda: SimpleNamespace(config=SimpleNamespace(state_dir=tmp_path)))
    module("ai_host.package", METRICS_APP=object())
    module("ai_host.principals", task_principal=object())
    module("ai_host.task_runs", RuntimeTaskRunPort=lambda *args, **kwargs: object(),
           admission_metadata_from_host_config=lambda *args: object())
    requests = SimpleNamespace(
        stop_accepting=lambda: event("request-admission-stopped"), wait_empty=lambda deadline: True,
    )
    module("ai_host.wiring", build_wsgi_application=lambda *args, **kwargs: SimpleNamespace(requests=requests))
    project = Project()
    module("project_management.runtime", build_project_runtime=lambda **kwargs: project,
           install_project_runtime=lambda value: value, clear_project_runtime=lambda value: event("project-clear"))
    server = object()
    def create_server(*args, **kwargs):
        assert "http" in fence_module.current_fence().snapshot().pending
        event("server-create")
        return server

    module("waitress", create_server=create_server)
    monkeypatch.setattr(wsgi, "WSGIHandler", lambda: object())
    monkeypatch.setattr(BaseCommand, "check", lambda *args, **kwargs: None)
    monkeypatch.setattr(serve.socket, "socket", lambda *args, **kwargs: Listener())
    monkeypatch.setattr(serve.signal, "getsignal", lambda signum: None)
    monkeypatch.setattr(serve.signal, "signal", lambda *args: None)
    monkeypatch.setattr(serve.threading, "Thread", ServerThread)
    monkeypatch.setattr(serve_control, "start_stop_monitor", lambda *args: None)
    monkeypatch.setattr(serve_control, "start_watchdog", lambda *args, **kwargs: event("watchdog-bound"))
    monkeypatch.setattr(boundary.settings, "build_runtime_settings", lambda: object())
    monkeypatch.setattr(boundary.settings, "body_limit_for_waitress", lambda *args: 1000)
    # IO scheduling endpoints only: preserve stop_owned_resources, drain logic,
    # Command.handle/_run_bound_server/_exit and serve_exit.explicit_exit.
    monkeypatch.setattr(lifecycle, "_stop_listener", lambda *args: event("listener-stop"))
    monkeypatch.setattr(lifecycle, "_flush_waitress_channels", lambda *args: event("channels-flush"))
    monkeypatch.setattr(lifecycle, "_close_server", lambda *args: event("server-close"))
    monkeypatch.setattr(state, "_LIFECYCLE", state.LifecycleSnapshot())
    monkeypatch.setattr(connections, "close_all", lambda: event("database-close"))
    monkeypatch.setattr(logging, "shutdown", lambda: event("logging-close"))
    command = serve.Command(stdout=streams[0], stderr=streams[1])
    # The isolated capture double contains only this test's owned registrations.
    boundary.capture.registration_count = atexit._ncallbacks()

    def run():
        with pytest.raises(ExplicitExit) as stopped:
            command.handle(**options)
        return stopped.value.code

    return SimpleNamespace(
        run=run, events=events, mode=mode, options=options, fence=fence_module,
        boundary=boundary, command=command, handle=handle, state=state, final_result=final_result,
    )


@pytest.mark.parametrize("drain", [0, 2], ids=["normal", "drain"])
def test_real_serve_seals_only_after_runtime_context_returns(serving, drain):
    serving.options["drain_timeout_seconds"] = drain
    assert serving.run() == 0
    assert serving.fence.current_fence().snapshot().state == "sealed"
    assert serving.state.get_lifecycle().runtime_result is serving.final_result
    events = serving.events
    assert events.index("server-close") < events.index("context-exit-enter")
    assert events.index("project-stop") < events.index("context-exit-enter")
    assert events.index("context-exit-return") < events.index(("pre-cleanup", "sealed"))
    assert events.count("watchdog-bound") == 1
    if drain:
        assert "pause-admission" in events and "project-drain" in events


def test_configuration_failure_records_zero_producers_without_claiming_startup_success(serving):
    serving.options["lifetime_seconds"] = -1
    assert serving.run() == 1
    status = serving.fence.current_fence().snapshot()
    assert status.state == "sealed" and status.startup_error == "configuration_invalid"
    assert "context-enter" not in serving.events and "bind" not in serving.events


@pytest.mark.parametrize("completed,expected", [(True, 1), (False, 3), (None, 3)],
                         ids=["complete", "incomplete", "unknown"])
def test_actual_context_enter_failure_requires_proven_rollback(serving, completed, expected):
    serving.mode.failure = "enter"
    serving.mode.rollback = None if completed is None else SimpleNamespace(completed=completed)
    assert serving.run() == expected
    status = serving.fence.current_fence().snapshot()
    assert status.state == ("sealed" if completed else "unknown")
    assert "context-exit-enter" not in serving.events and "project-start" not in serving.events
    if not completed:
        assert ("pre-cleanup", "unknown") in serving.events
        assert not serving.boundary.released.exists()


def test_context_exit_exception_keeps_real_serve_unsealed_despite_completed_handle(serving):
    serving.mode.failure = "exit"
    assert serving.run() == 3
    assert serving.handle.stop_result.completed is True
    assert serving.fence.current_fence().snapshot().state == "unknown"
    assert ("pre-cleanup", "unknown") in serving.events
    assert not serving.boundary.released.exists()


def test_real_serve_final_observation_follows_owned_finalizer(serving, monkeypatch):
    def finish():
        serving.events.append("owned-finalizer")
        serving.mode.after_finalizer = True

    class Resource:
        pass

    resource = Resource()
    serving.boundary.module.finish = finish
    monkeypatch.setattr(serving.boundary.settings, "HOST_EXIT_FINALIZERS",
                        (("synthetic_exit_owner", "finish", "required"),))
    finalizer = weakref.finalize(resource, finish)
    serving.boundary.capture.registration_count = atexit._ncallbacks()
    assert serving.run() == 3
    events = serving.events
    assert events.index("context-exit-return") < events.index("database-close")
    assert events.index("logging-close") < events.index("owned-finalizer")
    assert events.index("owned-finalizer") < events.index(("final", "sealed"))
    assert not finalizer.alive and serving.boundary.released.exists()
