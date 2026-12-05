"""Creator intent must not masquerade as allocation or override a console lease."""
from dataclasses import replace
from pathlib import Path

import pytest

from service_lifecycle_engine.tests.test_owned_windows_adapter import wired
from service_lifecycle_engine.tests.test_control_session import exited, wired as session_wired

pytestmark = pytest.mark.xfail(reason="OWN-CONSOLE-ROLE exact contract pending implementation")


def allocator(api, spec):
    return replace(spec, console_role="allocator",
                   stdio=api.StdioSpec(stdout=Path("C:/owned/allocator.log"), stderr="stdout"))


def test_allocator_uses_unattached_creation_without_losing_job_or_stdio_authority(monkeypatch):
    api, _, kernel, spec = wired(monkeypatch)
    scope = api.WorkloadScope.open()
    try:
        request = allocator(api, spec)
        with pytest.raises(TypeError):
            api.LaunchSpec(spec.argv, spec.cwd, spec.environment, request.stdio, None, "allocator")
        root = scope.launch(request)
        assert root.creation_pid == 987
        assert kernel.flags == 0x00080408
        assert kernel.attributes[0x2000D] == (100,)
        inherited = kernel.attributes[0x20002]
        assert len(inherited) == 2 and not {100, 200, 201} & set(inherited)
        assert kernel.startup.StartupInfo.hStdOutput == kernel.startup.StartupInfo.hStdError
    finally:
        scope.close()


@pytest.mark.parametrize("role", [None, False, True, b"allocator", "ALLOCATOR", "detached"])
def test_invalid_console_intent_refuses_without_native_creation(monkeypatch, role):
    api, _, kernel, spec = wired(monkeypatch)
    with pytest.raises(ValueError):
        replace(spec, console_role=role)
    assert "create" not in kernel.events


@pytest.mark.parametrize("stream", ["stdin", "stdout", "stderr"])
def test_allocator_inherited_stdio_refuses_before_creation(monkeypatch, stream):
    api, _, kernel, spec = wired(monkeypatch)
    values = {"stdin": "null", "stdout": Path("C:/owned/allocator.log"), "stderr": "stdout"}
    values[stream] = "inherit"
    with pytest.raises(ValueError):
        replace(spec, console_role="allocator", stdio=api.StdioSpec(**values))
    assert "create" not in kernel.events


def test_allocator_intent_cannot_change_a_later_default_worker(monkeypatch):
    api, _, kernel, spec = wired(monkeypatch)
    scope = api.WorkloadScope.open()
    try:
        scope.launch(allocator(api, spec))
        assert kernel.flags == 0x00080408
        scope.launch(spec)
        assert spec.console_role == "worker" and kernel.flags == 0x08080400
    finally:
        scope.close()


def test_session_rejects_allocator_before_consuming_lease_or_native_creation(monkeypatch):
    api, kernel, spec, session, scope = session_wired(monkeypatch)
    with pytest.raises(api.ScopeStateError):
        session.launch(scope, allocator(api, spec))
    assert "create" not in kernel.events
    root = session.launch(scope, spec)
    assert kernel.flags == 0x00080600 and kernel.events.count("create") == 1
    exited(kernel)
    session.release(root, deadline=11.)
    scope.close()
    session.close(deadline=11.)


def test_allocator_native_admission_failure_keeps_original_error_and_no_root(monkeypatch):
    api, _, kernel, spec = wired(monkeypatch)
    scope = api.WorkloadScope.open()
    kernel.failure = "create"
    try:
        with pytest.raises(api.AdmissionError) as caught:
            scope.launch(allocator(api, spec))
        assert caught.value.native_error == 5 and caught.value.phase == "create"
        assert 200 not in kernel.closed
    finally:
        kernel.failure = None
        scope.close()
