"""Pure guards for the repository-owned ordinary serve witness."""
import json

import pytest


def test_environment_is_explicit_and_uses_only_owned_state(monkeypatch, tmp_path):
    from scripts.validation.ordinary_serve_harness import witness_environment

    monkeypatch.setenv("SYNTHETIC_AMBIENT_CREDENTIAL", "must-not-inherit")
    env = witness_environment(tmp_path)
    assert "SYNTHETIC_AMBIENT_CREDENTIAL" not in env
    assert env["METRICS_STATE_DIR"] == str(tmp_path / "state")
    assert env["METRICS_SQLITE_DATABASE_PATH"] == str(tmp_path / "catalog.sqlite3")
    assert env["METRICS_AI_MODEL_API_KEY"] == ""
    assert env["METRICS_HSDES_LIVE_SYNC_ENABLED"] == "false"
    assert env["PYTHONDONTWRITEBYTECODE"] == "1"


def test_dotenv_guard_never_reads_found_file(tmp_path, monkeypatch):
    from scripts.validation.ordinary_serve_harness import require_no_dotenv

    parent = tmp_path / "owned"
    source = parent / "source"
    source.mkdir(parents=True)
    (parent / ".env").write_text("synthetic-not-to-be-read", encoding="ascii")

    def forbidden(*args, **kwargs):
        raise AssertionError("Credential file contents must not be read")

    monkeypatch.setattr(type(source), "read_text", forbidden)
    with pytest.raises(ValueError, match="dotenv"):
        require_no_dotenv(source)


def reports():
    scope = {"state": "complete-empty", "complete": True, "role": "host",
             "member_pids": [42], "self_pid": 42, "errors": []}
    resources = {"scope": scope, "producers": {"state": "sealed"}, "errors": []}
    return [
        {"event": "serve_exit_inventory", **resources},
        {"event": "serve_exit_cleanup", "errors": [], "final_resources": resources},
    ]


def test_clean_reports_are_accepted_without_rewriting_them():
    from scripts.validation.ordinary_serve_harness import validate_exit_reports

    text = "\n".join(json.dumps(row) for row in reports())
    assert validate_exit_reports(text)["event"] == "serve_exit_cleanup"


@pytest.mark.parametrize("fault", ["missing", "earlier-error", "unknown", "unsealed", "child"])
def test_incomplete_or_failed_reports_never_become_normal(fault):
    from scripts.validation.ordinary_serve_harness import validate_exit_reports

    rows = reports()
    if fault == "missing":
        rows.pop(0)
    elif fault == "earlier-error":
        rows[0]["errors"] = ["synthetic_failure"]
    elif fault == "unknown":
        rows[1]["final_resources"]["scope"]["complete"] = False
    elif fault == "unsealed":
        rows[1]["final_resources"]["producers"]["state"] = "open"
    else:
        rows[1]["final_resources"]["scope"]["member_pids"].append(43)
    with pytest.raises(ValueError):
        validate_exit_reports("\n".join(json.dumps(row) for row in rows))


@pytest.mark.parametrize("denied", [False, True])
def test_self_job_owns_only_current_process_and_keeps_success_handle(monkeypatch, denied):
    from scripts.validation import ordinary_serve_job as subject

    events = []

    class Kernel:
        def CreateJobObjectW(self, security, name):
            assert security is None and name is None
            return 100

        def SetHandleInformation(self, handle, mask, flags):
            assert (handle, mask, flags) == (100, 1, 0)
            return 1

        def SetInformationJobObject(self, handle, kind, limits, size):
            assert handle == 100 and kind == 9
            assert limits._obj.basic.flags == 0x2000
            events.append("kill-on-close")
            return 1

        def GetCurrentProcess(self):
            return -1

        def AssignProcessToJobObject(self, handle, process):
            assert (handle, process) == (100, -1)
            events.append("assign-self")
            if denied:
                raise PermissionError("Synthetic assignment denial")
            return 1

        def CloseHandle(self, handle):
            events.append(("close", handle))
            return 1

    monkeypatch.setattr(subject, "kernel", Kernel)
    if denied:
        with pytest.raises(PermissionError):
            subject.SelfJob()
        assert events == ["kill-on-close", "assign-self", ("close", 100)]
    else:
        job = subject.SelfJob()
        assert job.handle == 100
        assert events == ["kill-on-close", "assign-self"]
