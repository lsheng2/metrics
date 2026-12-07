"""Test composition of original creation and console capabilities, without PID discovery."""
from contextlib import contextmanager
from dataclasses import asdict
import json
from time import monotonic, sleep

from service_lifecycle_engine import WorkloadScope


def read_events(path):
    records = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict):
            records.append(value)
    return records


class ConsoleHost:
    def __init__(self, session, scope, root):
        self.session, self.scope, self.root = session, scope, root
        self.controls = []
        self.observation = self.snapshot = self.verdict = None
        self.accepted_exit = self.expected_exit = self.exit_deadline = None
        self.exited_at = self.lineage_empty_at = self.lineage_deadline = None

    def mark_ready(self):
        self.session.mark_ready(self.root)

    def send(self, event, *, deadline):
        receipt = self.session.send(
            self.root, event=event, sequence=len(self.controls) + 1, deadline=deadline,
        )
        self.controls.append(receipt)
        assert receipt.state == "requested" and receipt.sent_at is not None, (
            f"Owned control delivery unproved: {receipt}"
        )
        return receipt

    def wait_exit(self, *, expected_code, deadline):
        if expected_code not in (0, 130):
            raise ValueError("Only normal and explicit forced-stop witnesses are supported")
        assert self.observation is None, "Root exit observation already attempted"
        self.observation = self.root.wait(deadline)
        self.exited_at = monotonic()
        if self.exited_at >= deadline:
            raise TimeoutError("Owned host exit deadline expired")
        assert self.observation.state == "exited" and self.observation.exit is not None, self.observation
        assert self.observation.exit.code == expected_code, self.observation
        self.expected_exit, self.exit_deadline = expected_code, deadline
        return self.observation.exit.code

    def wait_empty(self, *, deadline):
        assert self.expected_exit is not None, "Original root exit is not verified"
        assert self.lineage_deadline is None, "Lineage deadline already bound"
        self.lineage_deadline = deadline
        while True:
            if monotonic() >= deadline:
                raise TimeoutError("Owned lineage exit deadline expired")
            self.snapshot = self.scope.snapshot(deadline=deadline, phase="final")
            assert self.snapshot.complete and not self.snapshot.errors, self.snapshot
            if self.snapshot.state == "complete-empty" and not self.snapshot.member_pids:
                break
            assert self.snapshot.state == "complete-nonempty" and self.snapshot.member_pids, self.snapshot
            sleep(min(0.02, max(0., deadline - monotonic())))
        self.lineage_empty_at = monotonic()
        if self.expected_exit == 0:
            self.verdict = self.scope.normal_result(self.root, deadline=deadline)
            assert self.verdict.normal and not self.verdict.errors, self.verdict
        if monotonic() >= deadline:
            raise TimeoutError("Owned host final observation deadline expired")
        self.accepted_exit = self.expected_exit


@contextmanager
def owned_console_host(session, spec, *, artifacts):
    scope = host = aborted = None
    creation_pid = None
    failures = []
    try:
        scope = WorkloadScope.open()
        root = session.launch(scope, spec)
        creation_pid = root.creation_pid
        host = ConsoleHost(session, scope, root)
        yield host
        assert host.accepted_exit is not None, "Owned host exit was not verified"
    except BaseException as error:
        failures.append(error)
    finally:
        cleanup_deadline = monotonic() + 3
        if scope is not None:
            if not failures:
                try:
                    session.release(host.root, deadline=min(cleanup_deadline, host.lineage_deadline))
                except BaseException as error:
                    failures.append(error)
            if failures:
                try:
                    aborted = scope.abort("console-fixture-failure", deadline=cleanup_deadline)
                    if not aborted.cleanup_complete or aborted.errors:
                        raise AssertionError("Owned console emergency cleanup unproved")
                except BaseException as error:
                    failures.append(error)
                try:
                    if host is not None:
                        stopped = host.root.wait(cleanup_deadline)
                        if stopped.state != "exited":
                            raise AssertionError("Original root exit after abort is unproved")
                    session.close(deadline=cleanup_deadline)
                except BaseException as error:
                    failures.append(error)
            try:
                scope.close()
            except BaseException as error:
                failures.append(error)
        if monotonic() >= cleanup_deadline:
            failures.append(TimeoutError("Owned console cleanup deadline expired"))
    receipt = {
        "completed": not failures, "creation_pid": creation_pid,
        "accepted_exit": None if host is None else host.accepted_exit,
        "normal_exit": not failures and host is not None and host.accepted_exit == 0,
        "root_exited_at": None if host is None else host.exited_at,
        "lineage_empty_at": None if host is None else host.lineage_empty_at,
        "lineage_deadline": None if host is None else host.lineage_deadline,
        "cleanup_deadline": cleanup_deadline,
        "observation": None if host is None or host.observation is None else asdict(host.observation),
        "snapshot": None if host is None or host.snapshot is None else asdict(host.snapshot),
        "controls": [] if host is None else [asdict(item) for item in host.controls],
        "abort": None if aborted is None else asdict(aborted),
        "errors": [type(error).__name__ for error in failures],
    }
    try:
        with (artifacts / "owned-process.json").open("x", encoding="utf-8") as output:
            json.dump(receipt, output, indent=2, allow_nan=False)
    except BaseException as error:
        failures.append(error)
    if len(failures) > 1:
        raise BaseExceptionGroup("Owned console workload and cleanup failed", failures)
    if failures:
        raise failures[0]
