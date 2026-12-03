"""Console allocation adapter witnesses; only raw Win32 calls are doubled."""
import ctypes
from importlib import import_module

import pytest

pytestmark = pytest.mark.xfail(reason="OWN-CONSOLE allocation pending")


class Kernel:
    def __init__(self):
        self.stdio = {-10: 11, -11: 12, -12: 13}
        self.events = []
        self.failure = None

    def GetStdHandle(self, key):
        return self.stdio[key]

    def AllocConsole(self):
        self.events.append("allocate")
        if self.failure == "allocate":
            ctypes.set_last_error(5)
            return False
        self.stdio = {-10: 31, -11: 32, -12: 33}
        return True

    def SetStdHandle(self, key, handle):
        self.events.append(("stdio", key, handle))
        if self.failure == "stdio" and key == -11:
            ctypes.set_last_error(5)
            return False
        self.stdio[key] = handle
        return True

    def SetConsoleCtrlHandler(self, callback, ignore):
        assert callback is None
        self.events.append(("ignore", ignore))
        if self.failure == "interrupt":
            raise KeyboardInterrupt()
        if self.failure == "ignore":
            ctypes.set_last_error(5)
            return False
        return True

    def CloseHandle(self, handle):
        self.events.append(("close", handle))
        return True

    def FreeConsole(self):
        self.events.append("free")
        if self.failure == "free":
            ctypes.set_last_error(5)
            return False
        return True


def wired(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("No native IO in console allocation tests")

    monkeypatch.setattr(ctypes, "WinDLL", forbidden)
    subject = import_module("service_lifecycle_engine._owned_console")
    native = import_module("service_lifecycle_engine._owned_win32")
    kernel = Kernel()
    monkeypatch.setattr(native, "_kernel", lambda: kernel)
    return subject, kernel


def test_existing_console_refusal_never_detaches_or_closes_borrowed_handles(monkeypatch):
    subject, kernel = wired(monkeypatch)
    kernel.failure = "allocate"
    with pytest.raises(subject.ScopeOpenError) as caught:
        subject.open_console()
    assert caught.value.__cause__.winerror == 5
    assert kernel.events == ["allocate"]
    assert kernel.stdio == {-10: 11, -11: 12, -12: 13}


def test_allocation_preserves_redirected_stdio_and_releases_only_new_handles(monkeypatch):
    subject, kernel = wired(monkeypatch)
    console = subject.open_console()
    assert kernel.stdio == {-10: 11, -11: 12, -12: 13}
    assert {item[1] for item in kernel.events if isinstance(item, tuple)
            and item[0] == "close"} == {31, 32, 33}
    assert ("ignore", True) in kernel.events and "free" not in kernel.events
    subject.close_console(console)
    subject.close_console(console)
    assert kernel.events.count("free") == 1


@pytest.mark.parametrize("failure", ["stdio", "ignore"])
def test_setup_failure_releases_only_the_new_allocation_and_preserves_cause(monkeypatch, failure):
    subject, kernel = wired(monkeypatch)
    kernel.failure = failure
    with pytest.raises(subject.ScopeOpenError) as caught:
        subject.open_console()
    assert caught.value.__cause__ is not None
    assert kernel.events.count("free") == 1
    assert not any(("close", value) in kernel.events for value in (11, 12, 13))
    assert ("stdio", -12, 13) in kernel.events


def test_interruption_after_allocation_rolls_back_without_swallowing_interrupt(monkeypatch):
    subject, kernel = wired(monkeypatch)
    kernel.failure = "interrupt"
    with pytest.raises(KeyboardInterrupt):
        subject.open_console()
    assert kernel.stdio == {-10: 11, -11: 12, -12: 13}
    assert kernel.events.count("free") == 1


def test_unknown_attachment_never_detaches_a_possibly_different_console(monkeypatch):
    subject, kernel = wired(monkeypatch)
    console = subject.open_console()
    subject.invalidate_console(console)
    with pytest.raises(subject.ScopeStateError):
        subject.close_console(console)
    assert "free" not in kernel.events


def test_failed_detach_cannot_be_retried_into_a_success_receipt(monkeypatch):
    subject, kernel = wired(monkeypatch)
    console = subject.open_console()
    kernel.failure = "free"
    with pytest.raises(OSError):
        subject.close_console(console)
    kernel.failure = None
    with pytest.raises(subject.ScopeStateError):
        subject.close_console(console)
    assert kernel.events.count("free") == 1
