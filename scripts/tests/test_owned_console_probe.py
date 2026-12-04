"""Wrong allocation ownership and lossy observations must fail these guards."""
import ctypes as C
import json

import pytest

from scripts.validation import owned_console_probe as subject


class Kernel:
    def __init__(self, *, associated=True, fault=None):
        self.associated, self.fault = associated, fault
        self.allocations = self.releases = 0

    def GetConsoleProcessList(self, values, capacity):
        if self.fault == "oversized":
            return capacity + 1
        if not self.associated:
            C.set_last_error(6)
            return 0
        values[0] = 71
        return 1

    def GetConsoleWindow(self):
        return 0

    def GetStdHandle(self, key):
        return {-10: 11, -11: 12, -12: 13}[key]

    def GetFileType(self, handle):
        return 2 if handle == 11 else 1

    def GetConsoleMode(self, handle, mode):
        C.set_last_error(6)
        return False

    def AllocConsole(self):
        self.allocations += 1
        if self.associated:
            C.set_last_error(5)
            return False
        self.associated = True
        return True

    def FreeConsole(self):
        self.releases += 1
        if self.fault == "release":
            C.set_last_error(5)
            return False
        self.associated = False
        return True


@pytest.fixture
def clock(monkeypatch):
    monkeypatch.setattr(subject, "monotonic", lambda: 100.0, raising=False)
    monkeypatch.setattr(subject, "getpid", lambda: 71, raising=False)
    return 120.0


def test_hidden_window_and_redirected_stdio_do_not_erase_console_membership(tmp_path, clock):
    kernel, path = Kernel(), tmp_path / "probe.json"
    result = subject.collect(kernel, deadline=clock, output=path)
    assert isinstance(result, dict)
    assert result["before"]["window"] == 0
    assert result["before"]["processes"] == {
        "count": 1, "pids": [71], "complete": True, "last_error": 0}
    assert result["allocation"] == {"succeeded": False, "last_error": 5}
    assert result["released"] is None and kernel.releases == 0 and kernel.allocations == 1
    assert result["qualification_passed"] is False and result["complete"] is True
    assert json.loads(path.read_bytes()) == result
    assert [row["mode"]["last_error"] for row in result["before"]["stdio"]] == [6, 6, 6]


def test_only_a_successful_new_allocation_is_released(tmp_path, clock):
    kernel = Kernel(associated=False)
    result = subject.collect(kernel, deadline=clock, output=tmp_path / "probe.json")
    assert isinstance(result, dict)
    assert result["before"]["processes"] == {
        "count": 0, "pids": [], "complete": False, "last_error": 6}
    assert result["allocation"] == {"succeeded": True, "last_error": 0}
    assert result["after"]["processes"]["pids"] == [71]
    assert result["released"] is True and kernel.releases == kernel.allocations == 1


def test_oversized_list_is_unknown_not_partial_or_empty_success(tmp_path, clock):
    result = subject.collect(Kernel(fault="oversized"), deadline=clock, output=tmp_path / "probe.json")
    assert isinstance(result, dict)
    observed = result["before"]["processes"]
    assert observed["count"] > 1 and observed["pids"] == [] and observed["complete"] is False


def test_release_failure_is_preserved_and_never_retried(tmp_path, clock):
    kernel, path = Kernel(associated=False, fault="release"), tmp_path / "probe.json"
    with pytest.raises(OSError):
        subject.collect(kernel, deadline=clock, output=path)
    result = json.loads(path.read_bytes())
    assert result["complete"] is False and result["released"] is False
    assert result["errors"] == [{"phase": "release", "type": "PermissionError", "winerror": 5}]
    assert kernel.releases == 1


def test_existing_evidence_refuses_before_any_allocation(tmp_path, clock):
    path, kernel = tmp_path / "probe.json", Kernel()
    path.write_bytes(b"original")
    with pytest.raises(FileExistsError):
        subject.collect(kernel, deadline=clock, output=path)
    assert path.read_bytes() == b"original" and kernel.allocations == kernel.releases == 0


def test_expired_budget_refuses_allocation_and_retains_failure(tmp_path, clock):
    path, kernel = tmp_path / "probe.json", Kernel()
    with pytest.raises(TimeoutError):
        subject.collect(kernel, deadline=99.0, output=path)
    assert kernel.allocations == kernel.releases == 0
    assert json.loads(path.read_bytes())["complete"] is False


def test_error_after_successful_allocation_still_releases_and_preserves_cause(
        tmp_path, clock, monkeypatch):
    kernel, path = Kernel(associated=False), tmp_path / "probe.json"
    original = kernel.GetConsoleWindow

    def window():
        if kernel.allocations:
            raise RuntimeError("synthetic observation fault")
        return original()

    monkeypatch.setattr(kernel, "GetConsoleWindow", window)
    with pytest.raises(RuntimeError, match="synthetic observation fault"):
        subject.collect(kernel, deadline=clock, output=path)
    assert kernel.releases == 1
    record = json.loads(path.read_bytes())
    assert record["released"] is True and record["errors"][0]["phase"] == "after"
