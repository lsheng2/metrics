"""A background allocator requests hidden display without losing explicit stdio."""
from dataclasses import replace
from pathlib import Path

from service_lifecycle_engine.tests.test_owned_windows_adapter import wired


def test_allocator_requests_hidden_future_console_and_keeps_stdio_bindings(monkeypatch):
    api, _, kernel, spec = wired(monkeypatch)
    spec = replace(spec, console_role="allocator",
                   stdio=api.StdioSpec(stdout=Path("C:/owned/controller.log"), stderr="stdout"))
    scope = api.WorkloadScope.open()
    try:
        scope.launch(spec)
        assert kernel.startup.StartupInfo.dwFlags == 0x101
        assert kernel.startup.StartupInfo.wShowWindow == 0
        assert kernel.flags == 0x00080408
        assert kernel.attributes[0x2000D] == (100,)
        assert kernel.startup.StartupInfo.hStdOutput == kernel.startup.StartupInfo.hStdError
    finally:
        scope.close()
