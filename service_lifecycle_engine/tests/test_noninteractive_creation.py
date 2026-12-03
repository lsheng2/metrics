"""Console participation is selected by the owned session, not ambient state."""
from dataclasses import replace
from pathlib import Path

import pytest

from service_lifecycle_engine.tests.test_control_session import exited, wired as console_wired
from service_lifecycle_engine.tests.test_owned_windows_adapter import wired

pytestmark = pytest.mark.xfail(reason="OWN-NONINTERACTIVE pending", run=False)


def test_plain_public_launch_is_headless_with_explicit_log_and_original_job(monkeypatch):
    api, _, kernel, spec = wired(monkeypatch)
    log = Path("C:\\owned\\runner.log")
    spec = replace(spec, stdio=api.StdioSpec(stdout=log, stderr="stdout"))
    scope = api.WorkloadScope.open()
    try:
        root = scope.launch(spec)
        assert root.creation_pid == 987
        assert kernel.flags == 0x08080400
        assert kernel.attributes[0x2000D] == (100,)
        inherited = kernel.attributes[0x20002]
        assert len(inherited) == 2 and not {100, 200, 201} & set(inherited)
        assert kernel.startup.StartupInfo.hStdOutput == kernel.startup.StartupInfo.hStdError
        assert ("file", str(log), 0x40000000, 2) in kernel.events
    finally:
        scope.close()


def test_session_public_launch_keeps_console_and_excludes_headless_creation(monkeypatch):
    api, kernel, spec, session, scope = console_wired(monkeypatch)
    spec = replace(spec, stdio=api.StdioSpec(stdout=Path("C:\\owned\\actor.log"), stderr="stdout"))
    root = session.launch(scope, spec)
    assert root.creation_pid == 987
    assert kernel.flags == 0x00080600
    assert kernel.attributes[0x2000D] == (100,)
    inherited = kernel.attributes[0x20002]
    assert len(inherited) == 2 and not {100, 200, 201} & set(inherited)
    assert kernel.startup.StartupInfo.hStdOutput == kernel.startup.StartupInfo.hStdError
    exited(kernel)
    session.release(root, deadline=11.)
    scope.close()
    session.close(deadline=11.)
