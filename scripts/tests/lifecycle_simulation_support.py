"""Raw-IO refusal for explicitly selected lifecycle simulations."""
import ctypes
from contextlib import nullcontext
from dataclasses import fields
from functools import partial
import os
import subprocess
from types import SimpleNamespace

import pytest
from service_lifecycle_engine import PlatformOperationSet, ProcessExitObservation


def _unmodeled(name, *args, **kwargs):
    pytest.fail(f"Unmodeled simulation operation: {name}")


def simulation_operations(**overrides):
    defaults = {
        field.name: partial(_unmodeled, field.name)
        for field in fields(PlatformOperationSet)
        if callable(field.default) and field.name not in {"creation_flags", "process_group_id"}
    }
    return PlatformOperationSet(**{**defaults, **overrides})


def unknown_process_exit(pid):
    return nullcontext(ProcessExitObservation(lambda: None))


@pytest.fixture
def migration_process_model(monkeypatch):
    from scripts.validation import windows_migration_inventory as inventory

    monkeypatch.setattr(
        inventory, "PlatformOperationSet",
        lambda: simulation_operations(process_exists=lambda pid: False),
    )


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
