"""Atomic Job-list launch, with an exact transient stdio inheritance list."""
import ctypes as C
from contextvars import ContextVar
from dataclasses import dataclass, field
from subprocess import list2cmdline
from threading import RLock

from . import _owned_win32 as win
from . import _control_state
from ._owned_cleanup import raise_failures

_creation_lock = RLock()
# Carries a pre-owned output record across the frozen _create_process seam.
# Scoped to this call, never a registry indexed by discovered PID or handle.
_active_creation = ContextVar("owned_creation", default=None)


@dataclass(slots=True)
class Process:
    information: win.PROCESS_INFORMATION = field(default_factory=win.PROCESS_INFORMATION)
    resources: win.Resources = field(default_factory=win.Resources)
    stop_request: object = None
    closed: bool = False

    def __post_init__(self):
        self.resources.information = self.information

    @property
    def handle(self):
        return self.information.hProcess


@dataclass(slots=True)
class _Attribute:
    buffer: object
    initialized: bool = False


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
        slot = resources.add(None)
        if value == "inherit":
            source = kernel.GetStdHandle((-10, -11, -12)[index])
            current = kernel.GetCurrentProcess()
            win.checked(kernel.DuplicateHandle(
                current, source, current, C.byref(slot), 0, True, 2))
        else:
            slot.value = kernel.CreateFileW(
                "NUL" if value == "null" else str(value),
                0x80000000 if index == 0 else 0x40000000,
                3, C.byref(security), 3 if value == "null" else 2, 0x80, None)
            if slot.value == C.c_void_p(-1).value:
                slot.value = None
                raise win.error()
        handles.append(slot.value)
    return handles


def create_process(spec, *, job_handle):
    # Serialize this adapter's transient inheritable copies. No control handle
    # is ever inheritable; HANDLE_LIST restricts this child's entire allowlist.
    with _creation_lock:
        process = _active_creation.get()
        if process is None:
            process = Process()
        resources, phase = process.resources, "stdio"
        try:
            handles = _stdio(spec.stdio, resources)
            kernel = win._kernel()
            phase = "attributes"
            size = win.S()
            ok = kernel.InitializeProcThreadAttributeList(None, 2, 0, C.byref(size))
            if ok or C.get_last_error() != 122 or not size.value:
                raise win.error()
            attributes = C.create_string_buffer(size.value)
            attribute = _Attribute(attributes)
            resources.attributes.append(attribute)
            win.checked(kernel.InitializeProcThreadAttributeList(
                attributes, 2, 0, C.byref(size)))
            attribute.initialized = True
            stdio_array = (win.H * len(set(handles)))(*dict.fromkeys(handles))
            job_array = (win.H * 1)(job_handle)
            for key, value in ((0x20002, stdio_array), (0x2000D, job_array)):
                win.checked(kernel.UpdateProcThreadAttribute(
                    attributes, 0, key, value, C.sizeof(value), None, None))
            startup = win.STARTUPINFOEX()
            startup.StartupInfo.cb = C.sizeof(startup)
            startup.StartupInfo.dwFlags = 0x100
            if spec.console_role == "allocator":
                startup.StartupInfo.dwFlags |= 0x1
                startup.StartupInfo.wShowWindow = 0
            (startup.StartupInfo.hStdInput, startup.StartupInfo.hStdOutput,
             startup.StartupInfo.hStdError) = handles
            startup.lpAttributeList = C.cast(attributes, win.P)
            environment = "\0".join(
                f"{key}={value}" for key, value in
                sorted(spec.environment, key=lambda pair: pair[0].upper())) + "\0\0"
            block = C.create_unicode_buffer(environment)
            command = C.create_unicode_buffer(list2cmdline(spec.argv))
            phase = "create"
            # An allocator needs no initial attachment, not merely no window.
            if _control_state.launching.get() is not None:
                console_flags = 0x200
            elif spec.console_role == "allocator":
                console_flags = 0x8
            else:
                console_flags = 0x08000000
            flags = 0x00080400 | console_flags
            win.checked(kernel.CreateProcessW(
                None, command, None, None, True, flags, block, str(spec.cwd),
                C.byref(startup), C.byref(process.information)))
        except BaseException as cause:
            errors = resources.close()
            if not isinstance(cause, Exception) or any(
                    not isinstance(error, Exception) for error in errors):
                raise_failures("Creation interrupted during cleanup", [cause, *errors])
            raise CreationFailure(
                cause, phase, resources, process if process.handle else None, errors) from cause
        errors = resources.close()
        if errors:
            if any(not isinstance(error, Exception) for error in errors):
                raise_failures("Creation cleanup interrupted", errors)
            raise CreationFailure(errors[0], "cleanup", resources, process, errors)
        return process
