"""Creator-only control capabilities. Audit values never become authority."""
from __future__ import annotations

import math
from threading import RLock
from time import monotonic as _monotonic
from uuid import uuid4

from . import _windows_job as _io
from ._owned_cleanup import raise_failures
from ._owned_values import (
    AbortResult, AdmissionError, EntryProofError, LaunchSpec, ProcessScopeSnapshot,
    RootObservation, ScopeStateError, StopRequest, UnsupportedProfileError, WorkloadResult,
)


def _expired(deadline):
    return not math.isfinite(deadline) or _monotonic() >= deadline


class WorkloadScope:
    __slots__ = ("_native", "_io", "_roots", "_closed", "_released", "_sealed", "_errors",
                 "_scope_id", "_coverage_start", "_lock", "_admission_failed")

    def __new__(cls, *args, **kwargs):
        raise TypeError("Use WorkloadScope.open")

    @classmethod
    def open(cls, *, profile: str = "windows-job-v1") -> WorkloadScope:
        if profile != "windows-job-v1":
            raise UnsupportedProfileError(profile)
        scope = object.__new__(cls)
        scope._io = _io
        scope._scope_id = uuid4().hex
        scope._roots, scope._errors = [], []
        scope._closed = scope._released = scope._sealed = False
        scope._admission_failed = False
        scope._lock = RLock()
        scope._native = scope._io.open_workload(profile)
        scope._coverage_start = _monotonic()
        return scope

    def _check(self):
        if self._closed:
            raise ScopeStateError("closed")

    def _remember(self, errors):
        for error in errors:
            if error not in self._errors:
                self._errors.append(error)

    def launch(self, spec: LaunchSpec) -> OwnedRoot:
        with self._lock:
            self._check()
            if self._sealed:
                raise ScopeStateError("sealed")
            if not isinstance(spec, LaunchSpec):
                raise TypeError("launch requires LaunchSpec")
            root = object.__new__(OwnedRoot)
            root._scope, root._stop, root._request = self, spec.stop, None
            root._native = None
            self._roots.append(root)
            try:
                root._native = self._io.launch(self._native, spec)
            except AdmissionError as error:
                if error.phase == "cleanup":
                    self._sealed = True
                    self._remember((error.code,))
                raise
            except BaseException:
                # A fixed flag remains writable even when allocation failed.
                # Retained adapter records, not a returned wrapper, own cleanup.
                self._sealed = self._admission_failed = True
                raise
            return root

    def seal(self) -> None:
        with self._lock:
            self._check()
            self._sealed = True

    def snapshot(self, *, deadline: float, phase: str) -> ProcessScopeSnapshot:
        with self._lock:
            self._check()
            if phase not in ("observe", "pre-cleanup", "final"):
                raise ValueError("Invalid observation phase")
            start = _monotonic()
            if _expired(deadline):
                state, members, errors, complete = "unknown", (), ("deadline",), False
            else:
                try:
                    core = self._io.snapshot(
                        self._native, role="workload", self_pid=None, deadline=deadline)
                except (OSError, ValueError) as error:
                    state, members, errors, complete = (
                        "unknown", (), (f"snapshot:{type(error).__name__}",), False)
                else:
                    state, members, errors, complete = (
                        core.state, core.member_pids, core.errors, core.complete)
                if _expired(deadline):
                    state, errors, complete = "unknown", errors + ("deadline",), False
            if not complete or state == "unknown":
                self._remember(errors or ("unknown_observation",))
            return ProcessScopeSnapshot(
                state, members, errors, complete, "workload", self._scope_id, None,
                self._coverage_start, start, _monotonic(), phase)

    def normal_result(self, root: OwnedRoot, *, deadline: float) -> WorkloadResult:
        with self._lock:
            self._check()
            if not isinstance(root, OwnedRoot) or root._scope is not self:
                raise ScopeStateError("foreign root")
            observed = root.poll()
            snapshot = self.snapshot(deadline=deadline, phase="final")
            errors = list(self._errors)
            if self._admission_failed:
                errors.append("admission_interrupted")
            if not self._sealed:
                errors.append("unsealed")
            if observed.state != "exited" or observed.exit is None:
                errors.append("root_not_exited")
            else:
                if observed.exit.code != 0:
                    self._remember(("root_nonzero_exit",))
                if snapshot.complete and snapshot.member_pids:
                    self._remember(("owned_members_remaining",))
            errors.extend(self._errors)
            return WorkloadResult(not errors, tuple(dict.fromkeys(errors)))

    def abort(self, reason: str, *, deadline: float) -> AbortResult:
        with self._lock:
            self._check()
            self._sealed = True
            self._remember(("emergency_cleanup",))
            if _expired(deadline):
                return AbortResult(reason, False, "unknown", False, ("deadline",))
            result = self._io.abort(self._native, reason, deadline)
            self._remember(result.errors)
            if not result.cleanup_complete:
                self._remember(("cleanup_incomplete",))
            return result

    def close(self) -> None:
        with self._lock:
            if self._released:
                return
            self._closed = True
            errors = []
            for root in self._roots:
                if root._native is None:
                    continue
                try:
                    self._io.close_root(root._native)
                except BaseException as error:
                    errors.append(error)
            try:
                self._io.close_scope(self._native)
            except BaseException as error:
                errors.append(error)
            raise_failures("Owned resource close failed", errors)
            self._released = True


class OwnedRoot:
    __slots__ = ("_scope", "_native", "_stop", "_request")

    def __new__(cls, *args, **kwargs):
        raise TypeError("OwnedRoot is created only by WorkloadScope.launch")

    def _observe(self, result):
        if result.state == "unknown":
            self._scope._remember(result.errors or ("unknown_root",))
        return result

    def poll(self) -> RootObservation:
        with self._scope._lock:
            self._scope._check()
            return self._observe(self._scope._io.poll(self._native))

    def wait(self, deadline: float) -> RootObservation:
        with self._scope._lock:
            self._scope._check()
            if _expired(deadline):
                return RootObservation("timeout", None, ())
            return self._observe(self._scope._io.wait(self._native, deadline))

    def request_stop(self, reason: str, *, deadline: float) -> StopRequest:
        with self._scope._lock:
            self._scope._check()
            if self._request is not None:
                return self._request
            if _expired(deadline):
                result = StopRequest("unknown", ("deadline",))
            elif self._stop is None:
                result = StopRequest("unsupported", ())
            else:
                result = self._scope._io.request_stop(
                    self._native, self._stop, reason, deadline)
                self._request = result
            if result.state == "unknown":
                self._scope._remember(result.errors or ("unknown_stop",))
            return result


class HostObservationScope:
    __slots__ = ()

    def __new__(cls, *args, **kwargs):
        raise TypeError("Host observation requires verified entry")

    @classmethod
    def enter(cls, entry_proof: object) -> HostObservationScope:
        # Positive admission requires a separately approved verifier bridge.
        # No caller-asserted proof, dynamic import, or success-shaped substitute.
        raise EntryProofError("Verified-entry proof bridge is not implemented")
