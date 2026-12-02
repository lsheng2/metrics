import pytest
import threading
from types import SimpleNamespace

from project_management.app.api.project_runs import ProjectRunRuntime, RunError
from project_management.tests.project_run_fixtures import ManualRunEnvironment
from project_management.tests.test_project_runtime import BlockingWorker, wait_for_state


def test_drain_refuses_new_work_without_canceling_the_active_operation(tmp_path):
    env = ManualRunEnvironment(tmp_path / 'archive', notifier=None)
    worker = BlockingWorker(env.worker)
    runtime = ProjectRunRuntime(env.run_service, worker)
    args = env.actor, env.project.id, env.stage.id
    runtime.start()
    try:
        operation = env.run_service.submit(*args, env.request())
        assert worker.started.wait(5)
        assert runtime.request_drain() is True
        before = tuple(env.archive.config.root.rglob('request.json'))
        with pytest.raises(RunError) as rejected:
            env.run_service.submit(*args, env.request())
        assert rejected.value.code == 'RUN_UNAVAILABLE'
        assert tuple(env.archive.config.root.rglob('request.json')) == before
        assert not env.run_service.get(*args, operation.operation_id).cancel_requested
        assert not runtime.wait_stopped(0).stopped
        worker.release.set()
        completed = wait_for_state(env, operation.operation_id, 'draft_ready')
        assert not completed.cancel_requested
        assert runtime.wait_stopped(5).stopped
    finally:
        worker.release.set()
        runtime.request_stop()
        runtime.wait_stopped(5)


def test_drain_deadline_cleanup_can_still_cancel_active_work(tmp_path):
    env = ManualRunEnvironment(tmp_path / 'archive', notifier=None)
    worker = BlockingWorker(env.worker)
    runtime = ProjectRunRuntime(env.run_service, worker)
    args = env.actor, env.project.id, env.stage.id
    runtime.start()
    try:
        operation = env.run_service.submit(*args, env.request())
        assert worker.started.wait(5)
        runtime.request_drain()
        pending = runtime.wait_stopped(0)
        assert not pending.stopped
        assert operation.operation_id in pending.unresolved
        runtime.request_stop()
        assert env.run_service.get(*args, operation.operation_id).cancel_requested
    finally:
        worker.release.set()
        runtime.request_stop()
        runtime.wait_stopped(5)


def test_drain_retains_notifications_already_queued():
    started, release = threading.Event(), threading.Event()
    completed = []

    def execute(actor, project_id, stage_id, operation_id):
        started.set()
        assert release.wait(5)
        completed.append(operation_id)

    service = SimpleNamespace(
        notifier=None, reconcile_interrupted=lambda: (),
        policy=SimpleNamespace(max_queued_operations=3),
    )
    runtime = ProjectRunRuntime(service, SimpleNamespace(execute=execute))
    runtime.start()
    try:
        runtime.notify(None, 'project', 'stage', 'first')
        assert started.wait(5)
        runtime.notify(None, 'project', 'stage', 'second')
        runtime.request_drain()
        with pytest.raises(RunError):
            runtime.notify(None, 'project', 'stage', 'third')
        release.set()
        result = runtime.wait_stopped(5)
        assert result.stopped and not result.unresolved
        assert completed == ['first', 'second']
    finally:
        release.set()
        runtime.request_stop()
        runtime.wait_stopped(5)
