"""Self-only admission to a private unnamed Job without kill-on-close."""
import ctypes as C
from dataclasses import dataclass
from threading import RLock
from time import monotonic
from uuid import uuid4

from . import _owned_win32 as win
from ._host_observer import HostObservationScope
from ._owned_cleanup import raise_failures


@dataclass(slots=True)
class _HostJob:
    resources: object
    query: object


def enter():
    # Allocate every holder and the returned role before acquiring native resources.
    resources = win.Resources()
    job, query = resources.add(), resources.add()
    observer = object.__new__(HostObservationScope)
    observer._native = _HostJob(resources, query)
    observer._lock = RLock()
    observer._scope_id = uuid4().hex
    observer._closed = observer._released = False
    api = "LoadLibraryW(kernel32)"
    try:
        kernel = win._kernel()
        api = "GetCurrentProcessId"
        observer._self_pid = kernel.GetCurrentProcessId()
        api = "GetCurrentProcess"
        process = kernel.GetCurrentProcess()
        api = "CreateJobObjectW"
        job.value = kernel.CreateJobObjectW(None, None)
        win.checked(job.value)
        api = "SetHandleInformation"
        win.checked(kernel.SetHandleInformation(job.value, 1, 0))
        # No SetInformationJobObject: default Job limits never kill members on close.
        api = "AssignProcessToJobObject"
        win.checked(kernel.AssignProcessToJobObject(job.value, process))
        observer._coverage_start = monotonic()
        api = "DuplicateHandle"
        win.checked(kernel.DuplicateHandle(
            process, job.value, process, C.byref(query), 4, False, 0))
        api = "CloseHandle"
        win.close_handle(job.value)
        job.value = None
        return observer
    except BaseException as cause:
        cause._host_api = api
        errors = resources.close()
        # Failed releases stay reachable on the original exception for owned retry.
        cause._host_resources = resources
        if errors:
            if not isinstance(cause, Exception) or any(
                    not isinstance(error, Exception) for error in errors):
                raise_failures("Host admission interrupted", [cause, *errors])
            raise cause from ExceptionGroup("Host admission release failed", errors)
        raise
