"""Private allocation ownership; never detach or adopt an ambient console."""
from dataclasses import dataclass, field

from . import _owned_win32 as win
from . import _control_state
from ._owned_cleanup import raise_failures
from ._owned_values import ScopeOpenError, ScopeStateError


_STD_KEYS = (-10, -11, -12)
_INVALID = win.H(-1).value


def enable_console_interrupts() -> None:
    """Restore only this process; a live controller must keep ignoring CTRL_C."""
    with _control_state.lock:
        if _control_state.active is not None:
            raise ScopeStateError("controller console interrupts must remain ignored")
        win.checked(win._kernel().SetConsoleCtrlHandler(None, False))


@dataclass(slots=True)
class Console:
    kernel: object
    borrowed: tuple = ()
    generated: list = field(default_factory=lambda: [win.H() for _ in _STD_KEYS])
    close_attempted: set = field(default_factory=set)
    allocation_attempted: bool = False
    allocated: bool = False
    uncertain: bool = False
    closed: bool = False


def _release_generated(console):
    errors, attempted = [], console.close_attempted
    for slot in console.generated:
        handle = slot.value
        if handle is None or handle in attempted:
            continue
        attempted.add(handle)
        try:
            win.checked(console.kernel.CloseHandle(handle))
        except BaseException as error:
            errors.append(error)
        else:
            for candidate in console.generated:
                if candidate.value == handle:
                    candidate.value = None
    return errors


def _preserve_stdio(console):
    errors = []
    for index, key in enumerate(_STD_KEYS):
        try:
            handle = console.kernel.GetStdHandle(key)
            if handle in (-1, _INVALID):
                raise win.error()
            if handle and handle not in console.borrowed:
                console.generated[index].value = handle
        except BaseException as error:
            errors.append(error)
    # Attempt every restoration even if another slot failed; borrowed handles
    # belong to Python/CRT and must never enter our release list.
    for key, handle in zip(_STD_KEYS, console.borrowed, strict=True):
        try:
            win.checked(console.kernel.SetStdHandle(key, handle))
        except BaseException as error:
            errors.append(error)
    errors.extend(_release_generated(console))
    raise_failures("Console stdio restoration failed", errors)


def open_console():
    console = Console(win._kernel())
    try:
        console.borrowed = tuple(console.kernel.GetStdHandle(key) for key in _STD_KEYS)
        if any(handle in (-1, _INVALID) for handle in console.borrowed):
            raise win.error()
        console.allocation_attempted = True
        win.checked(console.kernel.AllocConsole())
        console.allocated = True
        _preserve_stdio(console)
        win.checked(console.kernel.SetConsoleCtrlHandler(None, True))
        return console
    except BaseException as cause:
        if console.allocation_attempted and not console.allocated:
            console.uncertain = True
        errors = _release_generated(console)
        if console.allocated:
            try:
                close_console(console)
            except BaseException as error:
                errors.append(error)
        cause._console = console
        if not isinstance(cause, Exception) or any(
                not isinstance(error, Exception) for error in errors):
            raise_failures("Console acquisition interrupted", [cause, *errors])
        failure = ScopeOpenError("Unable to acquire a new private console")
        failure._console = console
        if errors:
            raise failure from ExceptionGroup("Console setup and rollback failed", [cause, *errors])
        raise failure from cause


def send_control(console, process, event):
    if console.closed or console.uncertain or not console.allocated:
        raise ScopeStateError("closed or uncertain console")
    group = process.information.dwProcessId
    if not group:
        raise ScopeStateError("missing original creation group")
    if event not in ("break", "interrupt"):
        raise ValueError("invalid console event")
    win.checked(console.kernel.GenerateConsoleCtrlEvent(
        1 if event == "break" else 0, group if event == "break" else 0))


def invalidate_console(console):
    console.uncertain = True


def close_console(console):
    if console.uncertain:
        raise ScopeStateError("Console attachment is not known-owned")
    if console.closed:
        return
    if not console.allocated:
        raise ScopeStateError("Console attachment is not known-owned")
    try:
        win.checked(console.kernel.FreeConsole())
        console.allocated = False
        console.closed = True
    except BaseException:
        console.uncertain = True
        raise
