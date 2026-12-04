"""Real P2 payloads, never imported/executed by collection.

Only a future explicitly authorized P2 run may invoke this file. There is no
receipt simulator: files below are process handshakes and native call results.
"""
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time


def publish(directory, name, value):
    temporary = directory / (name + ".tmp")
    temporary.write_text(json.dumps(value), encoding="utf-8")
    temporary.replace(directory / name)


def read_text(path, deadline):
    if type(deadline) not in (int, float) or not math.isfinite(deadline):
        raise ValueError("Handshake requires a finite absolute deadline")
    last_error = None
    while time.monotonic() < deadline:
        try:
            value = path.read_text(encoding="utf-8")
        except (FileNotFoundError, PermissionError) as error:
            last_error = error
        else:
            if time.monotonic() < deadline:
                return value
            break
        time.sleep(min(.01, max(0., deadline - time.monotonic())))
    raise TimeoutError(f"Native handshake unreadable before deadline: {path.name}") from last_error


def await_file(path, deadline):
    while not path.exists():
        if time.monotonic() >= deadline:
            raise TimeoutError(str(path))
        time.sleep(0.01)


def command(mode, directory, deadline):
    return [sys.executable, "-I", str(Path(__file__).resolve()),
            "--proposal-native-authorized", mode, str(directory), str(deadline)]


def hold(directory, deadline, name="child", *, ready=None):
    publish(directory, name + "-ready", {"pid": os.getpid()} if ready is None else ready)
    last = None
    while time.monotonic() < deadline:
        challenge = directory / (name + "-challenge")
        if challenge.exists():
            value = read_text(challenge, deadline)
            if value != last:
                publish(directory, name + "-ack", {"nonce": value, "pid": os.getpid()})
                last = value
        if (directory / (name + "-stop")).exists():
            return
        time.sleep(0.01)
    raise TimeoutError("payload lifetime expired")


def root_with_child(directory, deadline, *, stay):
    child = subprocess.Popen(command("child", directory, deadline), close_fds=True)
    await_file(directory / "child-ready", deadline)
    child_ready = json.loads(read_text(directory / "child-ready", deadline))
    ready = {
        "pid": os.getpid(), "child_creation_pid": child.pid, "child_pid": child_ready["pid"],
    }
    if stay:
        hold(directory, deadline, "root", ready=ready)
    else:
        publish(directory, "root-ready", ready)
    # N2 deliberately leaves its live descendant in the creator's Job.


def spec(mode, directory, deadline):
    from service_lifecycle_engine import LaunchSpec, StdioSpec, StopFile
    return LaunchSpec(
        argv=tuple(command(mode, directory, deadline)),
        cwd=Path(__file__).resolve().parents[2],
        environment=tuple((key, value) for key, value in os.environ.items()
                          if key.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP"}),
        stdio=StdioSpec(stdin="null", stdout="null", stderr="null"),
        stop=StopFile(directory / ("worker-stop" if mode == "worker" else "root-stop")),
    )


def wait_empty(scope, *, deadline):
    if type(deadline) not in (int, float) or not math.isfinite(deadline):
        raise ValueError("Reference observation requires a finite deadline")
    last = None
    while time.monotonic() < deadline:
        last = scope.snapshot(deadline=deadline, phase="final")
        assert last.complete and not last.errors and last.role == "workload", last
        if time.monotonic() >= deadline:
            break
        if last.state == "complete-empty":
            assert not last.member_pids, last
            return last
        assert last.state == "complete-nonempty" and last.member_pids, last
        time.sleep(min(.01, max(0., deadline - time.monotonic())))
    raise TimeoutError("Reference workload did not settle before its original deadline", last)


def controller(directory, deadline):
    from service_lifecycle_engine import WorkloadScope
    inner = WorkloadScope.open(profile="windows-job-v1")
    root = inner.launch(spec("root-stay", directory, deadline))
    await_file(directory / "root-ready", deadline)
    publish(directory, "controller-ready", {
        "pid": os.getpid(), "root_creation_pid": root.creation_pid,
    })
    await_file(directory / "controller-die", deadline)
    # No finally/close/abort: Windows must close the last inner Job handle.
    # The verifier owns an OUTER recovery Job, never an inner duplicate.
    os._exit(0)


def nested(directory, deadline):
    from contextlib import ExitStack
    import win32api
    import win32job
    from service_lifecycle_engine import WorkloadScope, _owned_win32 as native
    with ExitStack() as cleanup:
        self_job = native._kernel().CreateJobObjectW(None, None)
        native.checked(self_job)
        cleanup.callback(native.close_handle, self_job)
        win32job.AssignProcessToJobObject(self_job, win32api.GetCurrentProcess())
        worker_scope = WorkloadScope.open(profile="windows-job-v1")
        cleanup.callback(worker_scope.close)
        worker = worker_scope.launch(spec("worker", directory, deadline))
        await_file(directory / "worker-ready", deadline)
        try:
            escaped = subprocess.Popen(
                command("escape-canary", directory, deadline), close_fds=True,
                creationflags=subprocess.CREATE_BREAKAWAY_FROM_JOB,
            )
        except OSError as error:
            publish(directory, "breakaway", {"winerror": error.winerror, "executed": False})
        else:
            # Unexpected success stops qualification, not a retry. Retain the
            # creator's Popen handle for cleanup even if containment is broken.
            escaped.terminate()
            escaped.wait(timeout=max(0.01, deadline - time.monotonic()))
            raise AssertionError("breakaway unexpectedly created a process")
        publish(directory, "nested-ready", {
            "pid": os.getpid(), "worker_creation_pid": worker.creation_pid,
        })
        await_file(directory / "nested-release", deadline)
        worker.request_stop("normal", deadline=deadline)
        assert worker.wait(deadline).exit.code == 0
        worker_scope.seal()
        wait_empty(worker_scope, deadline=deadline)
        assert worker_scope.normal_result(worker, deadline=deadline).normal


def main():
    if len(sys.argv) != 5 or sys.argv[1] != "--proposal-native-authorized":
        raise SystemExit("Not a standalone qualification entry")
    _, _, mode, directory, raw_deadline = sys.argv
    directory, deadline = Path(directory), float(raw_deadline)
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    if mode == "canary" or mode == "escape-canary":
        publish(directory, mode, {"pid": os.getpid()})
    elif mode in ("child", "sentinel", "worker"):
        hold(directory, deadline, mode)
    elif mode in ("root-exit", "root-stay"):
        root_with_child(directory, deadline, stay=mode == "root-stay")
    elif mode == "controller":
        controller(directory, deadline)
    elif mode == "nested":
        nested(directory, deadline)
    else:
        raise ValueError(mode)


if __name__ == "__main__":
    main()
