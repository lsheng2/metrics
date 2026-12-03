"""Run one frozen qualification command under its original private Job."""
from dataclasses import asdict
import json
import math
from pathlib import Path
from time import monotonic

from service_lifecycle_engine import LaunchSpec, ProcessScopeSnapshot, WorkloadScope
from scripts.validation.owned_workload_wait import wait_owned_empty


def run_owned_job(spec: LaunchSpec, *, artifacts: Path, deadline: float) -> dict:
    if type(deadline) not in (int, float) or not math.isfinite(deadline):
        raise ValueError("Qualification requires a finite absolute deadline")
    started = monotonic()
    scope = observed = snapshot = verdict = aborted = None
    creation_pid = None
    settled = False
    failures: list[BaseException] = []
    try:
        if monotonic() >= deadline:
            raise TimeoutError("Qualification budget expired before acquisition")
        scope = WorkloadScope.open()
        if monotonic() >= deadline:
            raise TimeoutError("Qualification budget expired before creation")
        root = scope.launch(spec)
        creation_pid = root.creation_pid
        scope.seal()
        observed = root.wait(deadline)
        if monotonic() >= deadline:
            raise TimeoutError("Qualification command exceeded its original deadline")
        assert observed.state == "exited" and observed.exit is not None, observed
        assert observed.exit.code == 0, observed
        snapshot = wait_owned_empty(scope, deadline=deadline)
        assert (
            snapshot.complete and snapshot.state == "complete-empty"
            and not snapshot.member_pids and not snapshot.errors
        ), snapshot
        verdict = scope.normal_result(root, deadline=deadline)
        assert verdict.normal and not verdict.errors, verdict
        if monotonic() >= deadline:
            raise TimeoutError("Qualification final observation exceeded its original deadline")
        settled = True
    except BaseException as error:
        if error.args and isinstance(error.args[-1], ProcessScopeSnapshot):
            snapshot = error.args[-1]
        failures.append(error)
    finally:
        cleanup_started = monotonic()
        cleanup_deadline = cleanup_started + 5
        if scope is not None:
            if not settled:
                try:
                    aborted = scope.abort("qualification-failure", deadline=cleanup_deadline)
                    if not aborted.cleanup_complete or aborted.errors:
                        raise AssertionError("Original Job cleanup is unproved")
                except BaseException as error:
                    failures.append(error)
            try:
                scope.close()
            except BaseException as error:
                failures.append(error)
        finished = monotonic()
        if finished >= cleanup_deadline:
            failures.append(TimeoutError("Qualification cleanup exceeded five seconds"))
    receipt = {
        "passed": not failures, "creation_pid": creation_pid,
        "started_at": started, "operation_deadline": deadline,
        "cleanup_started_at": cleanup_started, "cleanup_deadline": cleanup_deadline,
        "finished_at": finished, "elapsed_seconds": finished - started,
        "root": None if observed is None else asdict(observed),
        "scope": None if snapshot is None else asdict(snapshot),
        "verdict": None if verdict is None else asdict(verdict),
        "emergency_cleanup": None if aborted is None else asdict(aborted),
        "errors": [type(error).__name__ for error in failures],
    }
    try:
        with (artifacts / "job.json").open("x", encoding="utf-8") as output:
            json.dump(receipt, output, indent=2, allow_nan=False)
    except BaseException as error:
        failures.append(error)
    if len(failures) > 1:
        raise BaseExceptionGroup("Qualification command and cleanup failed", failures)
    if failures:
        raise failures[0]
    return receipt
