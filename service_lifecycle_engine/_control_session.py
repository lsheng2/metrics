"""A console lease composes existing creation capabilities, never discovers them."""
from __future__ import annotations

import math
from contextlib import contextmanager
from time import monotonic as _monotonic

from . import _control_state as state
from . import _owned_console as console_io
from ._owned_values import ControlReceipt, LaunchSpec, ScopeStateError, UnsupportedProfileError
from ._ownership import OwnedRoot, WorkloadScope


def _expired(deadline):
    return not math.isfinite(deadline) or _monotonic() >= deadline


class ControlSession:
    __slots__ = ("_native", "_scope", "_root", "_ready", "_failed", "_closed",
                 "_busy", "_receipts")

    def __new__(cls, *args, **kwargs):
        raise TypeError("Use ControlSession.open")

    @classmethod
    def open(cls, *, profile="windows-private-console-v1") -> ControlSession:
        if profile != "windows-private-console-v1":
            raise UnsupportedProfileError(profile)
        with state.lock:
            if state.attempted:
                raise ScopeStateError("console acquisition already attempted")
            session = object.__new__(cls)
            session._native = session._scope = session._root = None
            session._ready = session._failed = session._closed = session._busy = False
            session._receipts = {}
            state.active, state.attempted = session, True
            try:
                session._native = console_io.open_console()
            except BaseException as error:
                session._failed = True
                session._native = getattr(error, "_console", None)
                error._control_session = session
                raise
            return session

    def _check(self):
        if (self._closed or state.active is not self or self._native is None
                or self._native.uncertain):
            raise ScopeStateError("closed or uncertain console")

    @contextmanager
    def _operation(self, *, cleanup=False):
        self._check()
        if self._busy or (self._failed and not cleanup):
            raise ScopeStateError("failed or busy control session")
        self._busy = True
        try:
            yield
        finally:
            self._busy = False

    def _check_root(self, root):
        if not isinstance(root, OwnedRoot) or root is not self._root:
            raise ScopeStateError("foreign root")

    def launch(self, scope: WorkloadScope, spec) -> OwnedRoot:
        with state.lock, self._operation():
            if isinstance(spec, LaunchSpec) and spec.console_role == "allocator":
                raise ScopeStateError("a console session launches workers, not allocators")
            if self._scope is not None or not isinstance(scope, WorkloadScope):
                raise ScopeStateError("a fresh scope is required")
            with scope._lock:
                scope._check()
                if scope._roots or scope._sealed:
                    raise ScopeStateError("a fresh scope is required")
                self._scope = scope
                self._failed = True
                token = state.launching.set(state.LaunchPermit(scope))
                try:
                    self._root = scope.launch(spec)
                    scope.seal()
                    self._check()
                finally:
                    state.launching.reset(token)
                self._failed = False
                return self._root

    def mark_ready(self, root: OwnedRoot) -> None:
        """Caller has verified its real application handler-readiness protocol."""
        with state.lock, self._operation():
            self._check_root(root)
            observed = root.poll()
            if observed.state != "running":
                if observed.state == "unknown":
                    self._failed = True
                raise ScopeStateError("root is not running")
            self._check()
            self._ready = True

    def _record(self, event, sequence, status, sent_at=None, errors=()):
        result = ControlReceipt(status, event, sequence, sent_at, errors)
        self._receipts[sequence] = result
        if status == "unknown":
            self._failed = True
        return result

    def send(self, root: OwnedRoot, *, event: str, sequence: int,
             deadline: float) -> ControlReceipt:
        with state.lock:
            self._check()
            self._check_root(root)
            if event not in ("break", "interrupt") or type(sequence) is not int or sequence < 1:
                raise ValueError("invalid control event or sequence")
            previous = self._receipts.get(sequence)
            if previous is not None:
                if previous.event != event:
                    raise ValueError("sequence already bound to a different event")
                return previous
            with self._operation():
                if not self._ready:
                    raise ScopeStateError("handler readiness not confirmed")
                if sequence != len(self._receipts) + 1:
                    raise ValueError("control sequence is not the next event")
                with self._scope._lock:
                    return self._send_locked(root, event, sequence, deadline)

    def _send_locked(self, root, event, sequence, deadline):
        if _expired(deadline):
            return self._record(event, sequence, "unknown", errors=("deadline",))
        observed = root.poll()
        if _expired(deadline):
            return self._record(event, sequence, "unknown", errors=("deadline",))
        if observed.state == "unknown":
            return self._record(event, sequence, "unknown", errors=observed.errors)
        if observed.state == "exited":
            return self._record(event, sequence, "already-exited")
        sent_at = _monotonic()
        if sent_at >= deadline:
            return self._record(event, sequence, "unknown", errors=("deadline",))
        self._record(event, sequence, "unknown", sent_at, ("control_send_incomplete",))
        try:
            console_io.send_control(self._native, root._native, event)
            if self._native.uncertain:
                return self._record(event, sequence, "unknown", sent_at,
                                    ("console_attachment_unknown",))
            if _expired(deadline):
                return self._record(event, sequence, "unknown", sent_at, ("deadline_after_send",))
            result = self._record(event, sequence, "requested", sent_at)
            self._failed = False
            return result
        except OSError as error:
            return self._record(event, sequence, "unknown", sent_at,
                                (f"control_native_error:{error.winerror}",))

    def _require_empty(self, deadline):
        if self._scope is None:
            if _expired(deadline):
                raise ScopeStateError("cleanup deadline")
            return
        with self._scope._lock:
            if self._root is not None:
                observed = self._root.poll()
                if observed.state != "exited":
                    if observed.state == "unknown":
                        self._failed = True
                    raise ScopeStateError("original root has not exited")
            snapshot = self._scope.snapshot(deadline=deadline, phase="final")
            if not snapshot.complete or snapshot.state == "unknown":
                self._failed = True
                raise ScopeStateError("unknown console lineage")
            if snapshot.state != "complete-empty" or snapshot.member_pids:
                raise ScopeStateError("console lineage still populated")

    def release(self, root: OwnedRoot, *, deadline: float) -> None:
        with state.lock, self._operation():
            self._check_root(root)
            self._require_empty(deadline)
            if self._scope._errors:
                self._failed = True
                raise ScopeStateError("workload has recorded failures")
            self._scope = self._root = None
            self._ready = False
            self._receipts = {}

    def invalidate_attachment(self) -> None:
        with state.lock:
            self._check()
            console_io.invalidate_console(self._native)
            self._failed = True

    def close(self, *, deadline: float) -> None:
        """Release only the console; the caller still owns its WorkloadScope."""
        with state.lock:
            if self._closed:
                return
            with self._operation(cleanup=True):
                self._require_empty(deadline)
                self._failed = True
                console_io.close_console(self._native)
                self._closed = True
                state.active = None
