"""Self-only console setup must not acquire or control another process."""
from importlib import import_module

import pytest

from service_lifecycle_engine.tests.test_owned_console_allocation import wired

pytestmark = pytest.mark.xfail(reason="OWN-CONSOLE-RESTORE pending")


def test_restore_changes_only_current_process_ignore_state(monkeypatch):
    _, kernel = wired(monkeypatch)
    api = import_module("service_lifecycle_engine")
    api.enable_console_interrupts()
    assert kernel.events == [("ignore", False)]


@pytest.mark.parametrize("failure", ["ignore", "interrupt"])
def test_restore_failure_is_not_silenced_or_replaced_by_other_native_actions(monkeypatch, failure):
    _, kernel = wired(monkeypatch)
    api = import_module("service_lifecycle_engine")
    enable = api.enable_console_interrupts
    kernel.failure = failure
    with pytest.raises(OSError if failure == "ignore" else KeyboardInterrupt) as raised:
        enable()
    if failure == "ignore":
        assert raised.value.winerror == 5
    assert kernel.events == [("ignore", False)]
