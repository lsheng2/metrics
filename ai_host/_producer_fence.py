"""Evidence of producer shutdown, not a mechanism for stopping producers."""

from dataclasses import dataclass
import math
from threading import RLock
from typing import Callable, Literal


@dataclass(frozen=True, slots=True)
class ProducerSnapshot:
    state: Literal["unsealed", "sealed", "unknown"]
    pending: tuple[str, ...]
    errors: tuple[str, ...]
    startup_error: str | None


class ProducerFence:
    def __init__(self):
        self._started: set[str] = set()
        self._stopped: set[str] = set()
        self._errors: list[str] = []
        self._startup_error: str | None = None
        self._finishing = False
        self._lock = RLock()

    def begin(self, name: str) -> None:
        if name not in {"runtime", "project", "http"}:
            raise ValueError("Unknown producer")
        with self._lock:
            state = self.snapshot().state
            if state != "unsealed":
                raise RuntimeError(f"Producer fence is {state}")
            if self._finishing or name in self._started:
                raise RuntimeError("Producer admission has already ended or started")
            self._started.add(name)

    def _confirm(self, name: str, completed: bool) -> None:
        if name not in self._started:
            return
        if completed:
            self._stopped.add(name)
        else:
            self._errors.append(f"{name}_stop_unconfirmed")

    def start_failed(self, name: str) -> None:
        with self._lock:
            if name not in self._started:
                raise ValueError("Producer failure has no registered start attempt")
            self._errors.append(f"{name}_start_unconfirmed")

    def resources_stopped(self, outcome) -> None:
        with self._lock:
            self._finishing = True
            errors = getattr(outcome, "cleanup_errors", None)
            if not isinstance(errors, tuple) or any(not isinstance(error, str) for error in errors):
                self._errors.append("cleanup_result_invalid")
            else:
                self._errors.extend(errors)
            if getattr(outcome, "exit_code", None) != 0:
                self._errors.append("cleanup_failed")
            if getattr(outcome, "drain_completed", None) is False:
                self._errors.append("drain_incomplete")
            project = getattr(outcome, "project_result", None)
            self._confirm(
                "project",
                getattr(project, "stopped", None) is True
                and getattr(project, "unresolved", None) == (),
            )
            self._confirm("http", getattr(getattr(outcome, "http_result", None), "completed", None) is True)
            # A result sampled inside the runtime context cannot prove its exit.

    def runtime_exited(self, result, *, error: BaseException | None) -> None:
        with self._lock:
            self._finishing = True
            if "runtime" not in self._started:
                raise RuntimeError("Runtime exit has no registered start attempt")
            if error is not None:
                self._errors.append(f"runtime_context_exit_failed:{type(error).__name__}")
            else:
                self._confirm("runtime", getattr(result, "completed", None) is True)

    def startup_failed(self, code: str, *, rollback_result) -> None:
        if not isinstance(code, str) or not code:
            raise ValueError("Startup failure requires an error code")
        with self._lock:
            self._finishing = True
            if self._startup_error is None:
                self._startup_error = code
            self._confirm("runtime", getattr(rollback_result, "completed", None) is True)
            if self._started - self._stopped:
                self._errors.append("producer_rollback_unconfirmed")

    def snapshot(self) -> ProducerSnapshot:
        with self._lock:
            pending = tuple(sorted(self._started - self._stopped))
            state: Literal["unsealed", "sealed", "unknown"] = "unsealed"
            if self._errors:
                state = "unknown"
            elif self._finishing and not pending:
                state = "sealed"
            return ProducerSnapshot(
                state, pending, tuple(dict.fromkeys(self._errors)), self._startup_error,
            )


class ProducerStateError(RuntimeError):
    pass


class RuntimeProducerContext:
    """Record the context's actual return, even when its body raised."""

    def __init__(self, context, fence: ProducerFence):
        self.context, self.fence, self.handle = context, fence, None

    def __enter__(self):
        self.handle = type(self.context).__enter__(self.context)
        return self.handle

    def __exit__(self, *exception):
        try:
            result = type(self.context).__exit__(self.context, *exception)
        except BaseException as error:
            self.fence.runtime_exited(getattr(self.handle, "stop_result", None), error=error)
            raise
        self.fence.runtime_exited(getattr(self.handle, "stop_result", None), error=None)
        return result


_active_fence: ProducerFence | None = None
_deadline_reader: Callable[[], float] | None = None
_registry_lock = RLock()


def begin_command() -> ProducerFence:
    global _active_fence
    with _registry_lock:
        if _active_fence is not None:
            raise ProducerStateError("Host command already registered")
        _active_fence = ProducerFence()
        return _active_fence


def current_fence() -> ProducerFence:
    with _registry_lock:
        if _active_fence is None:
            raise ProducerStateError("Host command is not registered")
        return _active_fence


def bind_exit_deadline(reader: Callable[[], float]) -> None:
    global _deadline_reader
    with _registry_lock:
        current_fence()
        if _deadline_reader is not None:
            raise ProducerStateError("Host exit budget is already bound")
        if not callable(reader):
            raise TypeError("Host exit budget requires a reader")
        _deadline_reader = reader


def current_exit_deadline() -> float:
    with _registry_lock:
        if _deadline_reader is None:
            raise ProducerStateError("Host exit budget is not bound")
        reader = _deadline_reader
    value = reader()
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("Host exit budget must be a finite absolute deadline")
    return float(value)
