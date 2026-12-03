"""Bounded capture for short native fixtures, using only creator capabilities."""
from dataclasses import asdict
import json
import math
from pathlib import Path
from subprocess import CompletedProcess
from time import monotonic

from service_lifecycle_engine import LaunchSpec, ProcessScopeSnapshot, StdioSpec, WorkloadScope
from scripts.validation.owned_workload_wait import wait_owned_empty


def run_owned_capture(
    argv: tuple[str, ...], *, cwd: Path, environment: tuple[tuple[str, str], ...],
    artifacts: Path, timeout: float,
) -> CompletedProcess[str]:
    if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("Capture timeout must be finite and positive")
    deadline = monotonic() + timeout
    artifacts.mkdir()
    stdout, stderr = artifacts / "stdout.log", artifacts / "stderr.log"
    spec = LaunchSpec(argv, cwd, environment, StdioSpec(stdout=stdout, stderr=stderr))
    scope = observed = snapshot = verdict = aborted = result = creation_pid = None
    cleanup_deadline = None
    settled = False
    failures: list[BaseException] = []
    try:
        scope = WorkloadScope.open()
        if monotonic() >= deadline:
            raise TimeoutError("Capture budget expired before creation")
        root = scope.launch(spec)
        creation_pid = root.creation_pid
        scope.seal()
        observed = root.wait(deadline)
        if monotonic() >= deadline:
            raise TimeoutError("Capture budget expired while waiting for exit")
        if observed.state != "exited" or observed.exit is None or type(observed.exit.code) is not int:
            raise AssertionError(f"Owned workload did not exit: {observed.state}")
        snapshot = wait_owned_empty(scope, deadline=deadline)
        verdict = scope.normal_result(root, deadline=deadline)
        if not verdict.normal and not (
            observed.exit.code != 0 and verdict.errors == ("root_nonzero_exit",)
        ):
            raise AssertionError(f"Owned workload unsettled: {verdict.errors}")
        if monotonic() >= deadline:
            raise TimeoutError("Capture final observation exceeded its original deadline")
        settled = True
        result = CompletedProcess(
            argv, observed.exit.code,
            stdout.read_text(encoding="utf-8", errors="replace"),
            stderr.read_text(encoding="utf-8", errors="replace"),
        )
    except BaseException as error:
        if error.args and isinstance(error.args[-1], ProcessScopeSnapshot):
            snapshot = error.args[-1]
        failures.append(error)
    finally:
        if cleanup_deadline is None:
            cleanup_deadline = monotonic() + 3
        if scope is not None:
            if not settled:
                try:
                    aborted = scope.abort("capture-failure", deadline=cleanup_deadline)
                    if not aborted.cleanup_complete or aborted.errors:
                        raise AssertionError("Owned capture emergency cleanup unproved")
                except BaseException as error:
                    failures.append(error)
            try:
                scope.close()
            except BaseException as error:
                failures.append(error)
        if monotonic() >= cleanup_deadline:
            failures.append(TimeoutError("Owned capture cleanup budget expired"))
    receipt = {
        "completed": not failures, "creation_pid": creation_pid,
        "operation_deadline": deadline, "cleanup_deadline": cleanup_deadline,
        "observation": None if observed is None else asdict(observed),
        "snapshot": None if snapshot is None else asdict(snapshot),
        "workload_normal": None if verdict is None else verdict.normal,
        "workload_errors": None if verdict is None else verdict.errors,
        "abort": None if aborted is None else asdict(aborted),
        "errors": [type(error).__name__ for error in failures],
    }
    try:
        (artifacts / "receipt.json").write_text(
            json.dumps(receipt, indent=2, allow_nan=False), encoding="utf-8",
        )
    except BaseException as error:
        failures.append(error)
    if len(failures) > 1:
        raise BaseExceptionGroup("Owned capture and cleanup failed", failures)
    if failures:
        raise failures[0]
    assert result is not None
    return result
