"""Creator diagnostics cannot replace retained control capabilities."""
import ctypes
import time

import pytest

from service_lifecycle_engine.tests.test_owned_windows_adapter import wired


pytestmark = pytest.mark.xfail(reason="OWN-CREATION-AUDIT implementation pending")


@pytest.mark.parametrize("creation_pid", [987, 654])
def test_creation_identity_is_diagnostic_not_control_authority(monkeypatch, creation_pid):
    api, _, kernel, specification = wired(monkeypatch)
    original = kernel.CreateProcessW

    def create(*args):
        result = original(*args)
        info = ctypes.cast(args[-1], ctypes.POINTER(kernel.native.PROCESS_INFORMATION)).contents
        info.dwProcessId = creation_pid
        return result

    monkeypatch.setattr(kernel, "CreateProcessW", create)
    scope = api.WorkloadScope.open(profile="windows-job-v1")
    try:
        root = scope.launch(specification)
        calls = tuple(kernel.events)
        assert root.creation_pid == creation_pid
        assert tuple(kernel.events) == calls
        with pytest.raises(AttributeError):
            root.creation_pid = 1
        with pytest.raises(api.ScopeStateError):
            scope.normal_result(creation_pid, deadline=time.monotonic() + 1)
        assert root.poll().state == "exited"
        # Kernel double requires handle200, never either diagnostic PID.
        assert kernel.events[-1] == ("wait", 0)
    finally:
        scope.close()


def test_closed_root_cannot_reexpose_creation_identity(monkeypatch):
    api, _, _, specification = wired(monkeypatch)
    scope = api.WorkloadScope.open(profile="windows-job-v1")
    root = scope.launch(specification)
    scope.close()
    with pytest.raises(api.ScopeStateError):
        _ = root.creation_pid
