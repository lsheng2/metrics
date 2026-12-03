"""Wait for natural workload settlement without controlling or judging it."""
import math
from time import monotonic, sleep

from service_lifecycle_engine import ProcessScopeSnapshot, WorkloadScope


def wait_owned_empty(scope: WorkloadScope, *, deadline: float) -> ProcessScopeSnapshot:
    if type(deadline) not in (int, float) or not math.isfinite(deadline):
        raise ValueError("Settlement requires a finite absolute deadline")
    snapshot = None
    while True:
        if monotonic() >= deadline:
            raise TimeoutError("Original workload settlement deadline expired", snapshot)
        snapshot = scope.snapshot(deadline=deadline, phase="final")
        if monotonic() >= deadline:
            raise TimeoutError("Original workload settlement deadline expired", snapshot)
        assert snapshot.complete and not snapshot.errors and snapshot.role == "workload", snapshot
        if snapshot.state == "complete-empty" and not snapshot.member_pids:
            return snapshot
        assert snapshot.state == "complete-nonempty" and snapshot.member_pids, snapshot
        sleep(min(.01, max(0., deadline - monotonic())))
