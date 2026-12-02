import time

from ai_host.settings import HOST_WAIT_SLICE_SECONDS


def wait_for_drained_work(operations, project_runtime, deadline):
    if project_runtime is not None:
        project_runtime.request_drain()
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        outstanding = operations.outstanding_work(timeout=min(HOST_WAIT_SLICE_SECONDS, remaining))
        project = None if project_runtime is None else project_runtime.wait_stopped(0)
        if not (
            outstanding.task_run_ids or outstanding.chat_run_ids or outstanding.admissions_in_flight
            or outstanding.pending_cleanup or outstanding.exposed_run_ids
        ) and (project is None or (project.stopped and not project.unresolved)):
            return time.monotonic() <= deadline
        remaining = deadline - time.monotonic()
        if remaining > 0:
            time.sleep(min(HOST_WAIT_SLICE_SECONDS, remaining))
