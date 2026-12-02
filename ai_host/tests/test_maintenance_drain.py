from types import SimpleNamespace
import time

import pytest

from ai_host.lifecycle import stop_owned_resources
from ai_host.management.commands.serve import Command
from ai_host.serve_control import StopBudget
from ai_host.tests.test_lifecycle import FakeHandle, FakeRuntime, FakeServer, FakeThread
from project_management.app.domain.run_contracts import RuntimeStopResult


def inventory(**changes):
    return SimpleNamespace(**{
        'task_run_ids': (), 'chat_run_ids': (), 'admissions_in_flight': 0,
        'pending_cleanup': 0, 'exposed_run_ids': (), **changes,
    })


class Operations:
    def __init__(self, snapshots):
        self.snapshots = list(snapshots)
        self.calls = []
        self.paused = False

    def pause_admission(self, *, timeout):
        self.calls.append(('pause', timeout))
        self.paused = True

    def outstanding_work(self, *, timeout):
        assert self.paused
        self.calls.append(('inventory', timeout))
        return self.snapshots.pop(0) if len(self.snapshots) > 1 else self.snapshots[0]


def resources(snapshots):
    operations = Operations(snapshots)
    handle = FakeHandle()
    handle.blocking = SimpleNamespace(operations=operations)
    runtime = FakeRuntime(RuntimeStopResult(True, None, ()))
    runtime.draining = False

    def request_drain():
        assert handle.closed_http
        assert operations.paused
        runtime.draining = True
        return True

    runtime.request_drain = request_drain
    return handle, runtime, operations


def test_maintenance_stops_admission_then_waits_without_canceling_live_work():
    handle, runtime, operations = resources([inventory(task_run_ids=('active',)), inventory()])
    original_inventory = operations.outstanding_work

    def observe(*, timeout):
        assert runtime.draining and not runtime.requested
        return original_inventory(timeout=timeout)

    operations.outstanding_work = observe
    requests = SimpleNamespace(
        stop_accepting=lambda: setattr(requests, 'accepting', False),
        wait_empty=lambda deadline: not requests.accepting,
        accepting=True,
    )
    result = stop_owned_resources(
        handle=handle, server=FakeServer(), server_thread=FakeThread(), project_runtime=runtime,
        requests=requests, budget=StopBudget(), drain_timeout_seconds=1,
    )
    assert result.exit_code == 0
    assert result.drain_completed is True
    assert not requests.accepting
    assert operations.calls[0][0] == 'pause'
    assert all(0 < timeout <= 2 for _, timeout in operations.calls)
    assert runtime.requested and runtime.waited


@pytest.mark.parametrize('remaining', [
    {'task_run_ids': ('active',)}, {'chat_run_ids': ('active',)},
    {'admissions_in_flight': 1}, {'pending_cleanup': 1}, {'exposed_run_ids': ('unknown',)},
])
def test_deadline_never_treats_outstanding_work_or_exposure_as_drained(remaining):
    handle, runtime, operations = resources([inventory(**remaining)])
    result = stop_owned_resources(
        handle=handle, server=FakeServer(), server_thread=FakeThread(), project_runtime=runtime,
        budget=StopBudget(), drain_timeout_seconds=0.01,
    )
    assert result.exit_code == 3
    assert result.drain_completed is False
    assert 'runtime_drain_incomplete' in result.cleanup_errors
    assert runtime.requested and operations.paused
    assert vars(operations.snapshots[0]) == vars(inventory(**remaining))


def test_failed_pause_is_not_successful_drain_and_does_not_skip_cleanup():
    handle, runtime, operations = resources([inventory()])

    def fail(*, timeout):
        raise RuntimeError('synthetic admission failure')

    operations.pause_admission = fail
    result = stop_owned_resources(
        handle=handle, server=FakeServer(), server_thread=FakeThread(), project_runtime=runtime,
        budget=StopBudget(), drain_timeout_seconds=0.01,
    )
    assert result.exit_code == 3 and result.drain_completed is False
    assert 'runtime_admission_pause_failed' in result.cleanup_errors
    assert runtime.requested and handle.closed_http
    assert not operations.calls


@pytest.mark.parametrize('seconds', [-1, 601, float('inf'), float('nan'), True])
def test_maintenance_rejects_unbounded_or_invalid_timeouts(seconds):
    with pytest.raises(ValueError):
        Command()._drain_timeout(seconds)


def test_maintenance_cli_reaches_the_owned_lifecycle(monkeypatch):
    from ai_host.tests.test_serve_lifecycle import ControlledRuntime, configured_command
    runtime = ControlledRuntime(RuntimeStopResult(True, None, ()))
    runtime.request_drain = lambda: False
    command, handle, _ = configured_command(monkeypatch, runtime)
    operations = Operations([inventory()])
    handle.blocking.operations = operations
    result = command._run_bound_server(object(), {
        'stop_file': None, 'lifetime_seconds': None, 'drain_timeout_seconds': 1,
    })
    assert result == 0
    assert operations.paused
    assert '"drain_completed":true' in command.stdout._out.getvalue()


def test_completed_base_only_drain_restores_the_final_cleanup_watchdog():
    handle, _, _ = resources([inventory()])
    budget = StopBudget()
    result = stop_owned_resources(
        handle=handle, server=None, server_thread=None, project_runtime=None,
        budget=budget, drain_timeout_seconds=1,
    )
    assert result.drain_completed
    assert budget.watchdog_deadline <= time.monotonic() + 1.2


def test_empty_runtime_inventory_cannot_hide_active_project_work():
    handle, runtime, _ = resources([inventory()])
    runtime.result = RuntimeStopResult(False, 'project-run', ('project-run',))
    result = stop_owned_resources(
        handle=handle, server=None, server_thread=None, project_runtime=runtime,
        budget=StopBudget(), drain_timeout_seconds=0.01,
    )
    assert result.drain_completed is False and result.exit_code == 3
    assert 'runtime_drain_incomplete' in result.cleanup_errors
    assert runtime.requested


def test_failed_inventory_read_never_produces_a_drain_receipt():
    handle, runtime, operations = resources([inventory()])

    def failed_inventory(*, timeout):
        raise RuntimeError('synthetic inventory read failure')

    operations.outstanding_work = failed_inventory
    result = stop_owned_resources(
        handle=handle, server=None, server_thread=None, project_runtime=runtime,
        budget=StopBudget(), drain_timeout_seconds=1,
    )
    assert result.drain_completed is False and result.exit_code == 3
    assert 'runtime_drain_failed' in result.cleanup_errors
    assert runtime.requested
