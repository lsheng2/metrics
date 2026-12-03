"""Atomic Job-list launch, with an exact transient stdio inheritance list."""
import ctypes as C
from dataclasses import dataclass, field
from subprocess import list2cmdline
from threading import RLock

from . import _owned_win32 as win

_creation_lock = RLock()


@dataclass(slots=True)
class Process:
    handle: int
    resources: win.Resources = field(default_factory=win.Resources)
    stop_request: object = None
    closed: bool = False


class CreationFailure(OSError):
    def __init__(self, cause, phase, resources, process, cleanup_errors):
        native = getattr(cause, "winerror", None)
        super().__init__(native or 0, str(cause), None, native)
        self.phase, self.resources, self.process = phase, resources, process
        self.cleanup_errors = tuple(cleanup_errors)


def _stdio(spec, resources):
    kernel = win._kernel()
    security = win.SECURITY_ATTRIBUTES(C.sizeof(win.SECURITY_ATTRIBUTES), None, True)
    handles = []
    for index, value in enumerate((spec.stdin, spec.stdout, spec.stderr)):
        if value == "stdout":
            handles.append(handles[1])
            continue
        if value == "inherit":
            source = kernel.GetStdHandle((-10, -11, -12)[index])
            duplicate = win.H()
            current = kernel.GetCurrentProcess()
            win.checked(kernel.DuplicateHandle(
                current, source, current, C.byref(duplicate), 0, True, 2))
            handle = duplicate.value
        else:
            handle = kernel.CreateFileW(
                "NUL" if value == "null" else str(value),
                0x80000000 if index == 0 else 0x40000000,
                3, C.byref(security), 3 if value == "null" else 2, 0x80, None)
            if handle == C.c_void_p(-1).value:
                raise win.error()
        handles.append(resources.add(handle))
    return handles


def create_process(spec, *, job_handle):
    # Serialize this adapter's transient inheritable copies. No control handle
    # is ever inheritable; HANDLE_LIST restricts this child's entire allowlist.
    with _creation_lock:
        resources, process, phase = win.Resources(), None, "stdio"
        try:
            handles = _stdio(spec.stdio, resources)
            kernel = win._kernel()
            phase = "attributes"
            size = win.S()
            ok = kernel.InitializeProcThreadAttributeList(None, 2, 0, C.byref(size))
            if ok or C.get_last_error() != 122 or not size.value:
                raise win.error()
            attributes = C.create_string_buffer(size.value)
            win.checked(kernel.InitializeProcThreadAttributeList(
                attributes, 2, 0, C.byref(size)))
            resources.attributes.append(attributes)
            stdio_array = (win.H * len(set(handles)))(*dict.fromkeys(handles))
            job_array = (win.H * 1)(job_handle)
            for key, value in ((0x20002, stdio_array), (0x2000D, job_array)):
                win.checked(kernel.UpdateProcThreadAttribute(
                    attributes, 0, key, value, C.sizeof(value), None, None))
            startup = win.STARTUPINFOEX()
            startup.StartupInfo.cb = C.sizeof(startup)
            startup.StartupInfo.dwFlags = 0x100
            (startup.StartupInfo.hStdInput, startup.StartupInfo.hStdOutput,
             startup.StartupInfo.hStdError) = handles
            startup.lpAttributeList = C.cast(attributes, win.P)
            environment = "\0".join(
                f"{key}={value}" for key, value in
                sorted(spec.environment, key=lambda pair: pair[0].upper())) + "\0\0"
            block = C.create_unicode_buffer(environment)
            command = C.create_unicode_buffer(list2cmdline(spec.argv))
            info = win.PROCESS_INFORMATION()
            phase = "create"
            prepared = Process(0, resources)
            resources.add(None)  # Reserve thread-handle storage before execution.
            win.checked(kernel.CreateProcessW(
                None, command, None, None, True, 0x00080400, block, str(spec.cwd),
                C.byref(startup), C.byref(info)))
            # Register original creation handles before any fallible cleanup.
            process = prepared
            process.handle = info.hProcess
            resources.handles[-1] = info.hThread
        except Exception as cause:
            errors = resources.close()
            raise CreationFailure(cause, phase, resources, process, errors) from cause
        errors = resources.close()
        if errors:
            raise CreationFailure(errors[0], "cleanup", resources, process, errors)
        return process
