"""Raw-IO refusal for explicitly selected lifecycle simulations."""
import ctypes
from contextlib import nullcontext
import os
import subprocess
from types import SimpleNamespace

import pytest
from service_lifecycle_engine import ProcessExitObservation


def unknown_process_exit(pid):
    return nullcontext(ProcessExitObservation(lambda: None))


@pytest.fixture
def no_native_process_io(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Lifecycle simulation reached native process IO")

    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(os, "kill", forbidden)
    monkeypatch.setattr(ctypes, "WinDLL", forbidden, raising=False)
    monkeypatch.setattr(
        ctypes, "windll",
        SimpleNamespace(kernel32=SimpleNamespace(OpenProcess=forbidden)),
        raising=False,
    )
