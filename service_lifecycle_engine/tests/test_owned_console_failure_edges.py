"""Interruption and redirected-stdio edge cases without native execution."""
import pytest

from service_lifecycle_engine.tests.test_owned_console_allocation import wired


def test_interrupted_allocation_is_unknown_not_permission_to_detach(monkeypatch):
    subject, kernel = wired(monkeypatch)
    original = kernel.AllocConsole

    def interrupted():
        original()
        raise KeyboardInterrupt()

    monkeypatch.setattr(kernel, "AllocConsole", interrupted)
    with pytest.raises(KeyboardInterrupt) as caught:
        subject.open_console()
    assert caught.value._console.uncertain
    assert "free" not in kernel.events


def test_interrupted_handle_close_never_retries_an_ambiguous_handle(monkeypatch):
    subject, kernel = wired(monkeypatch)
    original = kernel.CloseHandle

    def interrupted(handle):
        result = original(handle)
        if handle == 31 and kernel.events.count(("close", 31)) == 1:
            raise KeyboardInterrupt()
        return result

    monkeypatch.setattr(kernel, "CloseHandle", interrupted)
    with pytest.raises(KeyboardInterrupt):
        subject.open_console()
    assert kernel.events.count(("close", 31)) == 1
    assert ("close", 32) in kernel.events and ("close", 33) in kernel.events
    assert kernel.events.count("free") == 1


def test_existing_redirections_are_not_mistaken_for_new_console_handles(monkeypatch):
    subject, kernel = wired(monkeypatch)
    monkeypatch.setattr(kernel, "AllocConsole", lambda: True)
    console = subject.open_console()
    assert kernel.stdio == {-10: 11, -11: 12, -12: 13}
    assert not any(isinstance(item, tuple) and item[0] == "close" for item in kernel.events)
    subject.close_console(console)
