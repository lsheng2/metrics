"""Private Windows adapter; only original creation handles authorize IO."""
import ctypes as C
from dataclasses import dataclass, field
import math
from time import monotonic as _monotonic, sleep as _sleep

from . import _owned_win32 as win
from . import _owned_creation as creation
from . import _windows_job_snapshot as query
from ._owned_cleanup import raise_failures
from ._owned_creation import (
    CreationFailure, _active_creation, create_process as _create_process,
)
from ._owned_values import (
    AbortResult, AdmissionError, NativeExit, RootObservation, ScopeOpenError,
    StopRequest, UnsupportedProfileError,
)


@dataclass(slots=True)
class _Job:
    handle: int
    roots: list = field(default_factory=list)
    closed: bool = False


def open_workload(profile):
    if profile != "windows-job-v1":
        raise UnsupportedProfileError(profile)
    resources = win.Resources()
    try:
        slot = resources.add(None)
        kernel = win._kernel()
        slot.value = kernel.CreateJobObjectW(None, None)
        handle = slot.value
        if not handle:
            raise win.error()
        win.checked(kernel.SetHandleInformation(handle, 1, 0))
        limits = win.JOB_LIMITS()
        limits.BasicLimitInformation.LimitFlags = 0x2000
        win.checked(kernel.SetInformationJobObject(handle, 9, C.byref(limits), C.sizeof(limits)))
        return _Job(handle)
    except BaseException as cause:
        errors = resources.close()
        if not isinstance(cause, Exception) or any(
                not isinstance(error, Exception) for error in errors):
            raise_failures("Job opening interrupted", [cause, *errors])
        failure = ScopeOpenError("Unable to create private kill-on-close Job")
        failure._resources = resources
        if errors:
            raise failure from ExceptionGroup("Job setup and release failed", [cause, *errors])
        raise failure from cause


def launch(scope, spec):
    if spec.stop is not None and spec.stop.path.exists():
        raise AdmissionError("stop_file_exists", "validation", None)
    # Registration and the native output buffer are retained BEFORE execution.
    try:
        record = creation.Process()
        scope.roots.append(record)
    except Exception as error:
        raise AdmissionError("admission_failed", "validation", None) from error
    token = _active_creation.set(record)
    try:
        root = _create_process(spec, job_handle=scope.handle)
    except CreationFailure as error:
        executed = error.process is not None
        phase = "cleanup" if executed or error.cleanup_errors else error.phase
        code = "post_creation_cleanup_failed" if executed else "admission_failed"
        raise AdmissionError(code, phase, error.winerror) from error
    except OSError as error:
        # The frozen N1 seam may rethrow the actual native failure unchanged.
        raise AdmissionError("admission_failed", getattr(error, "phase", "create"),
                             error.winerror) from error
    finally:
        _active_creation.reset(token)
    return root


def creation_pid(root) -> int:
    return root.information.dwProcessId


def _observe(root, milliseconds, timeout_state):
    kernel = win._kernel()
    try:
        status = kernel.WaitForSingleObject(root.handle, milliseconds)
        if status == 258:
            return RootObservation(timeout_state, None, ())
        if status != 0:
            raise win.error()
        code = win.D()
        win.checked(kernel.GetExitCodeProcess(root.handle, C.byref(code)))
        return RootObservation("exited", NativeExit("windows-status", code.value, None, None), ())
    except OSError as error:
        return RootObservation("unknown", None, (f"root_native_error:{error.winerror}",))


def poll(root):
    return _observe(root, 0, "running")


def wait(root, deadline):
    if not math.isfinite(deadline):
        return RootObservation("unknown", None, ("invalid-deadline",))
    while True:
        remaining = deadline - _monotonic()
        if remaining <= 0:
            return RootObservation("timeout", None, ())
        milliseconds = min(0xFFFFFFFE, max(1, math.ceil(remaining * 1000)))
        result = _observe(root, milliseconds, "timeout")
        if _monotonic() >= deadline and result.state != "unknown":
            return RootObservation("timeout", None, ())
        if result.state != "timeout" or milliseconds != 0xFFFFFFFE:
            return result


def request_stop(root, protocol, reason, deadline):
    if root.stop_request is not None:
        return root.stop_request
    if not math.isfinite(deadline) or _monotonic() >= deadline:
        return StopRequest("unknown", ("deadline",))
    observed = poll(root)
    if observed.state == "exited":
        return StopRequest("already-exited", ())
    if observed.state == "unknown":
        return StopRequest("unknown", observed.errors)
    if protocol is None:
        return StopRequest("unsupported", ())
    # Cache uncertainty before a potentially partially successful write.
    root.stop_request = StopRequest("unknown", ("stop_write_incomplete",))
    try:
        if _monotonic() >= deadline:
            return root.stop_request
        # Existing host protocol: UTF-8 str(monotonic()), no newline.
        with protocol.path.open("x", encoding="utf-8") as stream:
            stream.write(str(_monotonic()))
        root.stop_request = (StopRequest("unknown", ("deadline",))
                             if _monotonic() >= deadline else StopRequest("requested", ()))
    except OSError as error:
        root.stop_request = StopRequest("unknown", (f"stop_file:{error.errno}",))
    return root.stop_request


def snapshot(scope, *, role, self_pid, deadline):
    return query.read_job_snapshot(scope.handle, role=role, self_pid=self_pid, deadline=deadline)


def abort(scope, reason, deadline):
    requested, errors = False, []
    if not math.isfinite(deadline) or _monotonic() >= deadline:
        return AbortResult(reason, False, "unknown", False, ("deadline",))
    try:
        # Private termination status is not a public promise or normal exit.
        win.checked(win._kernel().TerminateJobObject(scope.handle, 1))
        requested = True
    except OSError as error:
        errors.append(f"terminate_native_error:{error.winerror}")
    while True:
        core = snapshot(scope, role="workload", self_pid=None, deadline=deadline)
        if core.complete and core.state == "complete-empty":
            return AbortResult(reason, requested, core.state, True, tuple(errors))
        if not core.complete or _monotonic() >= deadline:
            return AbortResult(reason, requested, core.state, False,
                               tuple(errors) + core.errors + ("cleanup_incomplete",))
        _sleep(min(.01, max(0, deadline - _monotonic())))


def close_root(root):
    errors = root.resources.close()
    if not root.closed and root.handle:
        try:
            win.close_handle(root.handle)
        except BaseException as error:
            errors.append(error)
        else:
            root.closed = True
    raise_failures("Creation handle release failed", errors)


def close_scope(scope):
    errors = []
    for root in scope.roots:
        try:
            close_root(root)
        except BaseException as error:
            errors.append(error)
    if not scope.closed:
        try:
            win.close_handle(scope.handle)
        except BaseException as error:
            errors.append(error)
        else:
            scope.closed = True
    raise_failures("Job handle release failed", errors)
