"""Exercise N3 setup failures without creating any Windows object or process."""
import ctypes

import pytest


@pytest.mark.parametrize("failure", ["create", "assign", "worker-open", "close", "both-close"])
def test_nested_fixture_uses_unnamed_job_and_releases_it_on_setup_failure(monkeypatch, tmp_path, failure):
    import win32api
    import win32job
    from service_lifecycle_engine import WorkloadScope, _owned_win32 as native
    from service_lifecycle_engine.tests import owned_native_payload_proposal as payload

    events = []
    handle = 0x100000001

    def forbidden(*args, **kwargs):
        raise AssertionError("No native IO or process creation in this fixture guard")

    class Kernel:
        def CreateJobObjectW(self, attributes, name):
            assert attributes is None and name is None
            events.append("create")
            ctypes.set_last_error(5)
            return None if failure == "create" else handle

        def CloseHandle(self, value):
            assert value == handle
            events.append("close")
            ctypes.set_last_error(6)
            return failure not in {"close", "both-close"}

    def legacy_create(attributes, name):
        assert name is None
        raise TypeError("None is not a valid string in this context")

    def assign(job, process):
        assert job == handle and process == -1
        events.append("assign")
        if failure == "assign":
            raise OSError("assignment rejected")

    def open_worker(cls, *, profile):
        events.append("worker-open")
        if failure == "both-close":
            return WorkerScope()
        raise OSError("worker acquisition rejected")

    class WorkerScope:
        def launch(self, specification):
            events.append("worker-launch")
            raise OSError("worker launch rejected")

        def close(self):
            events.append("worker-close")
            raise OSError("worker release rejected")

    monkeypatch.setattr(ctypes, "WinDLL", forbidden)
    monkeypatch.setattr(payload.subprocess, "Popen", forbidden)
    monkeypatch.setattr(native, "_kernel", lambda: Kernel())
    monkeypatch.setattr(win32job, "CreateJobObject", legacy_create)
    monkeypatch.setattr(win32job, "AssignProcessToJobObject", assign)
    monkeypatch.setattr(win32api, "GetCurrentProcess", lambda: -1)
    monkeypatch.setattr(WorkloadScope, "open", classmethod(open_worker))

    with pytest.raises(OSError) as caught:
        payload.nested(tmp_path, 100.)

    expected = {
        "create": ["create"],
        "assign": ["create", "assign", "close"],
        "worker-open": ["create", "assign", "worker-open", "close"],
        "close": ["create", "assign", "worker-open", "close"],
        "both-close": ["create", "assign", "worker-open", "worker-launch", "worker-close", "close"],
    }
    assert events == expected[failure]
    if failure == "create":
        assert caught.value.winerror == 5
    elif failure == "assign":
        assert str(caught.value) == "assignment rejected"
    elif failure == "worker-open":
        assert str(caught.value) == "worker acquisition rejected"
    elif failure == "close":
        assert caught.value.winerror == 6
        assert str(caught.value.__context__) == "worker acquisition rejected"
    else:
        assert caught.value.winerror == 6
        assert str(caught.value.__context__) == "worker release rejected"
        assert str(caught.value.__context__.__context__) == "worker launch rejected"
