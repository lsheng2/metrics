"""Self-only actor detachment; no console attachment, creation or event delivery."""
import ctypes
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("count,error,expected", [(1, 0, ["free-self"]), (0, 6, [])])
def test_actor_detaches_only_its_current_console(monkeypatch, count, error, expected):
    from scripts.validation.console_actor import detach_current_console

    calls = []

    def query(buffer, capacity):
        return count

    def free():
        calls.append("free-self")
        return 1

    kernel = SimpleNamespace(GetConsoleProcessList=query, FreeConsole=free)
    monkeypatch.setattr(ctypes, "WinDLL", lambda *args, **kwargs: kernel)
    monkeypatch.setattr(ctypes, "get_last_error", lambda: error)
    detach_current_console()
    assert calls == expected


def test_unknown_console_observation_does_not_authorize_detach(monkeypatch):
    from scripts.validation.console_actor import detach_current_console

    def query(buffer, capacity):
        return 0

    kernel = SimpleNamespace(GetConsoleProcessList=query)
    monkeypatch.setattr(ctypes, "WinDLL", lambda *args, **kwargs: kernel)
    monkeypatch.setattr(ctypes, "get_last_error", lambda: 5)
    with pytest.raises(OSError):
        detach_current_console()
