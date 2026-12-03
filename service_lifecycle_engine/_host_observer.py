"""Read-only host role; closing releases query authority, never terminates."""
import math
from pathlib import Path
from time import monotonic as _monotonic

from . import _windows_job_snapshot as query
from ._owned_cleanup import raise_failures
from ._owned_values import ProcessScopeSnapshot, ScopeStateError


class HostObservationScope:
    __slots__ = ("_native", "_self_pid", "_scope_id", "_coverage_start",
                 "_closed", "_released", "_lock")

    def __new__(cls, *args, **kwargs):
        raise TypeError("Use HostObservationScope.enter")

    @classmethod
    def enter(cls, entry_file: Path) -> "HostObservationScope":
        from ._host_entry import enter
        return enter(entry_file)

    def snapshot(self, *, deadline: float, phase: str) -> ProcessScopeSnapshot:
        with self._lock:
            if self._closed:
                raise ScopeStateError("closed")
            if phase not in ("observe", "pre-cleanup", "final"):
                raise ValueError("Invalid observation phase")
            start = _monotonic()
            try:
                core = query.read_job_snapshot(
                    self._native.query.value, role="host", self_pid=self._self_pid,
                    deadline=deadline)
            except (OSError, ValueError) as cause:
                core = query.JobObservation(
                    "unknown", (), (f"snapshot:{type(cause).__name__}",), False)
            end = _monotonic()
            state, complete, errors = core.state, core.complete, core.errors
            if not math.isfinite(deadline) or end >= deadline:
                state, complete, errors = "unknown", False, errors + ("deadline",)
            return ProcessScopeSnapshot(
                state, core.member_pids, errors, complete, "host", self._scope_id,
                self._self_pid, self._coverage_start, start, end, phase)

    def close(self) -> None:
        with self._lock:
            if self._released:
                return
            self._closed = True
            raise_failures("Host query handle release failed", self._native.resources.close())
            self._released = True
