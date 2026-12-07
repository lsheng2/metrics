"""L0 models: real supervisor/file IO, no native process, HTTP, Django or browser."""
import hashlib
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest


def synthetic_chrome(monkeypatch, tmp_path):
    executable = tmp_path / "synthetic-chrome.exe"
    executable.write_bytes(b"synthetic browser; never executed")
    expected = hashlib.sha256(executable.read_bytes()).hexdigest()
    monkeypatch.setenv("AUTHORING_UI_CHROME_EXECUTABLE", str(executable))
    monkeypatch.setenv("AUTHORING_UI_CHROME_SHA256", expected)
    return executable, expected


def wired(monkeypatch, tmp_path):
    from scripts.validation import project_week_owned as subject

    state = {"now": 100., "handles": [], "launches": [], "ports": iter((49101, 49102))}
    monkeypatch.setattr(subject, "monotonic", lambda: state["now"])
    monkeypatch.setattr(subject, "sleep", lambda delay: state.update(now=state["now"] + delay))
    monkeypatch.setattr(subject, "free_port", lambda: next(state["ports"]))

    class Process:
        def __init__(self, argv, **kwargs):
            if state.get("launch_error"):
                raise OSError("synthetic launch failure")
            self.argv = argv
            self.code = None
            self.waits = []
            self.stop = Path(argv[argv.index("--stop-file") + 1])
            self.stdout = kwargs["stdout"].name
            self.model = "--connection-file" in argv
            if self.model:
                self.connection = Path(argv[argv.index("--connection-file") + 1])
                self.exit_file = Path(argv[argv.index("--exit-file") + 1])
                self.launch_id = argv[argv.index("--launch-id") + 1]
                self.connection.write_text(json.dumps({
                    "schema_version": 1, "qualification": "loopback_openai_compatible",
                    "pid": 8765, "base_url": "http://127.0.0.1:49101/v1",
                    "model": "scripted", "api_key": "synthetic-model-key",
                    "launch_id": self.launch_id, "stop_file": str(self.stop),
                    "exit_file": str(self.exit_file),
                }), encoding="utf-8")
            state["handles"].append(self)
            state["launches"].append((argv, kwargs))

        def poll(self):
            return self.code

        def wait(self, timeout):
            assert self.stop.exists(), "must request normal StopFile before waiting"
            self.waits.append(timeout)
            state["now"] += state.get("wait_cost", 1.)
            if state.get("wait_timeout"):
                raise subprocess.TimeoutExpired(self.argv, timeout)
            self.code = state.get("exit_code", 0)
            if self.model:
                self.exit_file.write_text(json.dumps({
                    "schema_version": 1, "service": "scripted-model",
                    "launch_id": self.launch_id, "pid": 8765,
                    "exit_code": self.code,
                }), encoding="utf-8")
            else:
                scope = {"complete": True, "state": "complete-empty", "role": "host",
                         "errors": [], "self_pid": 9123, "member_pids": [9123]}
                resources = {"errors": [], "scope": scope, "producers": {"state": "sealed"}}
                records = [
                    {"event": "project_runtime_stopped", "stopped": True, "unresolved": []},
                    {"event": "serve_exit_inventory", **resources},
                    {"event": "serve_exit_cleanup", "errors": [], "final_resources": resources},
                ]
                Path(self.stdout).write_text(
                    "\n".join(json.dumps(row) for row in records), encoding="utf-8")
            return self.code

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    def open_request(request, timeout):
        state["http_timeout"] = timeout
        if state.get("http_error"):
            raise OSError("not ready")
        return Response()

    monkeypatch.setattr(subject.subprocess, "Popen", Process)
    monkeypatch.setattr(subject, "build_opener", lambda *args: SimpleNamespace(open=open_request))
    run = tmp_path / "run"
    run.mkdir()
    owner = subject.OwnedWeek(run, deadline=400.)
    owner.manifest = {"routes": {"project_stage_reports": "/reports/"},
                      "auth": {"alice": {"username": "SYNTHETIC_ALICE",
                                         "password": "SYNTHETIC_ALICE_PASSWORD"}}}
    return subject, owner, state


def test_stop_requires_original_handles_stopfiles_and_exit_reports(monkeypatch, tmp_path):
    _, owner, state = wired(monkeypatch, tmp_path)
    owner.start()
    model, app = state["handles"]
    assert owner.base_url == "http://127.0.0.1:49102"
    assert not model.stop.exists() and not app.stop.exists()
    owner.stop()
    assert [row.process for row in owner.children] == [model, app]
    assert all(row.stopped for row in owner.children)
    assert model.code == app.code == 0
    assert float(app.stop.read_text()) < float(model.stop.read_text())
    assert model.waits == app.waits == [15.]
    assert len(list((owner.run_dir / "lifecycle/launches").glob("*/normal-exit.json"))) == 2
    app_argv, app_options = state["launches"][1]
    assert app_argv[:3] == [str(Path(__import__("sys").executable)), "manage.py", "serve"]
    assert "-I" not in app_argv
    assert app_options["env"]["DJANGO_SETTINGS_MODULE"] == "scripts.validation.project_week_settings"
    assert app_options["env"]["METRICS_AI_MODEL_BASE_URL"] == "http://127.0.0.1:49101/v1"


def test_wednesday_restart_keeps_model_old_app_and_new_app_handles(monkeypatch, tmp_path):
    _, owner, state = wired(monkeypatch, tmp_path)
    owner.start()
    old = owner.app
    model = owner.model
    owner.restart_app()
    assert owner.model is model and model.process.code is None
    assert old.stopped and old.process.code == 0
    assert owner.app is not old and owner.app.port == old.port == 49102
    assert owner.app.launch.stop_file != old.launch.stop_file
    assert [row.process for row in owner.children] == state["handles"]
    owner.stop()
    assert len(old.process.waits) == 1
    assert all(row.stopped for row in owner.children)


@pytest.mark.parametrize("kind", ["unknown", "exited", "missing", "poll_error"])
def test_unowned_or_unobservable_handle_refused_without_stopfile(monkeypatch, tmp_path, kind):
    _, owner, _ = wired(monkeypatch, tmp_path)
    owner.start()
    child = owner.app
    if kind == "unknown":
        from dataclasses import replace
        child = replace(child)
    elif kind == "exited":
        child.process.code = 0
    elif kind == "missing":
        child.process = None
    else:
        child.process.poll = lambda: (_ for _ in ()).throw(OSError("unknown"))
    with pytest.raises((ValueError, OSError)):
        owner.stop_child(child)
    assert not child.launch.stop_file.exists()


def test_failed_restart_launch_keeps_every_prior_handle(monkeypatch, tmp_path):
    _, owner, state = wired(monkeypatch, tmp_path)
    owner.start()
    old = owner.app
    model = owner.model
    state["launch_error"] = True
    with pytest.raises(OSError):
        owner.restart_app()
    assert old.stopped and owner.model is model and model.process.code is None
    assert [row.process for row in owner.children[:2]] == state["handles"]
    assert owner.children[-1].process is None
    assert not owner.children[-1].stopped


def test_failure_after_creation_retains_new_handle_for_cleanup(monkeypatch, tmp_path):
    _, owner, state = wired(monkeypatch, tmp_path)
    owner.start()
    state["http_error"] = True
    with pytest.raises(TimeoutError):
        owner.restart_app()
    assert len(owner.children) == len(state["handles"]) == 3
    assert owner.children[-1].process is state["handles"][-1]
    assert owner.children[-1].process.code is None
    assert state["now"] <= 146.1
    owner.stop()
    assert all(child.stopped for child in owner.children)


def test_restart_accepts_populated_page_within_original_readiness_deadline(monkeypatch, tmp_path):
    subject, owner, state = wired(monkeypatch, tmp_path)
    owner.start()
    deadline = owner.deadline
    observed = []

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    def populated_page(request, timeout):
        observed.append(request.full_url)
        state["now"] += min(2., timeout)
        if timeout < 2:
            raise TimeoutError("synthetic populated page needs two seconds")
        return Response()

    monkeypatch.setattr(subject, "build_opener",
                        lambda *args: SimpleNamespace(open=populated_page))
    old = owner.app
    owner.restart_app()
    assert old.stopped and owner.app is not old
    assert observed == ["http://127.0.0.1:49102/reports/"]
    assert owner.deadline == deadline
    assert state["now"] == 103.
    receipt = json.loads((owner.app.launch.directory / "readiness.json").read_text())
    assert receipt["ready"] and receipt["attempts"] == 1
    assert receipt["last_status"] == 200 and receipt["elapsed_seconds"] == 2.
    owner.stop()


@pytest.mark.parametrize("remaining_seconds", [2., 200.])
def test_stalled_readiness_preserves_deadline_and_failure_evidence(monkeypatch, tmp_path, remaining_seconds):
    subject, owner, state = wired(monkeypatch, tmp_path)
    owner.start()
    started = state["now"]
    owner.deadline = started + remaining_seconds

    def stalled_page(request, timeout):
        state["now"] += timeout
        raise TimeoutError("synthetic credential must not be recorded")

    monkeypatch.setattr(subject, "build_opener",
                        lambda *args: SimpleNamespace(open=stalled_page))
    with pytest.raises(TimeoutError):
        owner.restart_app()
    expected_limit = min(started + remaining_seconds, started + 1. + 45.)
    assert state["now"] == pytest.approx(expected_limit)
    text = (owner.app.launch.directory / "readiness.json").read_text()
    receipt = json.loads(text)
    assert not receipt["ready"] and receipt["last_status"] is None
    assert receipt["last_error"] == "TimeoutError"
    assert receipt["deadline"] == expected_limit
    assert "credential" not in text and "PASSWORD" not in text
    assert all(child.process in state["handles"] for child in owner.children)


@pytest.mark.parametrize("failure", ["nonzero", "timeout", "late", "stop_ceiling"])
def test_bad_exit_never_becomes_normal_or_restarts(monkeypatch, tmp_path, failure):
    _, owner, state = wired(monkeypatch, tmp_path)
    owner.start()
    state.update({"nonzero": {"exit_code": 3},
                  "timeout": {"wait_timeout": True},
                  "late": {"wait_cost": 301.},
                  "stop_ceiling": {"wait_cost": 16.}}[failure])
    with pytest.raises((ValueError, TimeoutError, subprocess.TimeoutExpired)):
        owner.restart_app()
    assert len(state["handles"]) == 2
    assert not owner.app.stopped
    assert not (owner.app.launch.directory / "normal-exit.json").exists()


def test_restart_refuses_dead_model_before_touching_app(monkeypatch, tmp_path):
    _, owner, state = wired(monkeypatch, tmp_path)
    owner.start()
    owner.model.process.code = 0
    with pytest.raises(ValueError):
        owner.restart_app()
    assert len(state["handles"]) == 2 and not owner.app.launch.stop_file.exists()


def test_deadline_is_shared_and_never_renewed(monkeypatch, tmp_path):
    _, owner, state = wired(monkeypatch, tmp_path)
    owner.start()
    state["now"] = 398.
    state["wait_cost"] = .5
    owner.stop()
    assert owner.children[1].process.waits == [2.]
    # App consumes half a second; model cannot be credited another full stop budget.
    assert owner.children[0].process.waits == [1.5]


def test_expired_budget_refuses_launch(monkeypatch, tmp_path):
    _, owner, state = wired(monkeypatch, tmp_path)
    state["now"] = 400.
    with pytest.raises(TimeoutError):
        owner.start()
    assert not state["handles"]


def test_environment_discards_credentials_and_redirects_mutable_paths(monkeypatch, tmp_path):
    subject, owner, _ = wired(monkeypatch, tmp_path)
    monkeypatch.setenv("METRICS_AI_MODEL_API_KEY", "do-not-inherit")
    monkeypatch.setenv("DJANGO_SETTINGS_MODULE", "metrics.settings.production")
    monkeypatch.setenv("HTTP_PROXY", "http://untrusted.invalid")
    env = subject.week_environment(owner.run_dir)
    assert not {"METRICS_AI_MODEL_API_KEY", "DJANGO_SETTINGS_MODULE", "HTTP_PROXY"} & env.keys()
    for key in ("TEMP", "TMP", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA"):
        assert Path(env[key]).is_relative_to(owner.run_dir)
    assert env["GIT_CONFIG_NOSYSTEM"] == "1"
    assert env["GIT_CONFIG_GLOBAL"] == __import__("os").devnull


@pytest.mark.parametrize("key,folder", [("LOCALAPPDATA", "Local"), ("APPDATA", "Roaming")])
def test_isolated_environment_creates_windows_resolvable_profile_folders(monkeypatch, tmp_path, key, folder):
    from scripts.validation.project_week_owned import week_environment
    import os

    before = dict(os.environ)
    run_dir = tmp_path / "fresh-owned-run"
    env = week_environment(run_dir)
    profile = Path(env["USERPROFILE"])
    standard_folder = profile / "AppData" / folder
    # SHGetFolderPathW(CURRENT), unlike DONT_VERIFY, requires this to exist.
    assert standard_folder.is_dir()
    assert Path(env[key]) == standard_folder
    assert profile.is_relative_to(run_dir)
    assert env["HOME"] == str(profile)
    assert dict(os.environ) == before


def test_browser_requires_owner_and_never_uses_legacy_lifecycle(monkeypatch, tmp_path):
    import sys
    from scripts.validation import project_week_browser as browser
    from scripts.validation import project_full_stack as legacy
    synthetic_chrome(monkeypatch, tmp_path)

    def forbidden(*args, **kwargs):
        raise AssertionError("legacy lifecycle reached")

    def browser_boundary():
        raise RuntimeError("browser boundary reached")

    for name in ("trusted_manifest", "status_result", "restart_app", "stop"):
        monkeypatch.setattr(legacy, name, forbidden)
    monkeypatch.setattr(browser, "source_identity", lambda: {})
    monkeypatch.setitem(sys.modules, "playwright.sync_api",
                        SimpleNamespace(sync_playwright=browser_boundary))
    owner = SimpleNamespace(manifest={"scenario": "full-week"}, base_url="http://127.0.0.1:49102")
    (tmp_path / "evidence").mkdir()
    with pytest.raises(TypeError):
        browser.run_week(tmp_path)
    with pytest.raises(RuntimeError, match="browser boundary reached"):
        browser.run_week(tmp_path, lifecycle=owner)


def test_outer_runner_uses_one_deadline_and_retained_job(monkeypatch, tmp_path):
    subject, _, state = wired(monkeypatch, tmp_path)
    from scripts.validation import owned_qualification_job as job

    seen = []
    executable, expected = synthetic_chrome(monkeypatch, tmp_path)
    def identity(chrome_executable, chrome_sha256):
        assert (chrome_executable, chrome_sha256) == (executable, expected)
        state["now"] += 9.
        return {"source": "synthetic"}

    def run_job(spec, *, artifacts, deadline):
        seen.append((spec, artifacts, deadline))

    monkeypatch.setattr(subject, "candidate_identity", identity)
    monkeypatch.setattr(job, "run_owned_job", run_job)
    run_dir = subject.run(tmp_path / "outside", chrome_executable=executable, chrome_sha256=expected)
    spec, artifacts, deadline = seen[0]
    assert deadline == 2800. and state["now"] == 109.
    assert artifacts == run_dir / "evidence"
    assert spec.argv[-2:] == ("--deadline", "2800.0")
    assert spec.argv[1:3] == ("-I", "-B")
    assert spec.console_role == "worker"
    assert Path(dict(spec.environment)["TEMP"]).is_relative_to(run_dir)
    assert dict(spec.environment)["AUTHORING_UI_CHROME_EXECUTABLE"] == str(executable)
    assert dict(spec.environment)["AUTHORING_UI_CHROME_SHA256"] == expected
    assert not {"PROGRAMFILES", "HOMEDRIVE", "HTTP_PROXY"} & dict(spec.environment).keys()
    receipt = json.loads((artifacts / "invocation.json").read_text())
    assert receipt["operation_seconds"] == 2700 and receipt["failure_cleanup_seconds"] == 5


def test_model_lifetime_uses_remaining_journey_budget_not_a_fresh_budget(monkeypatch, tmp_path):
    subject, original, state = wired(monkeypatch, tmp_path)
    owner = subject.OwnedWeek(original.run_dir, deadline=2800.)
    owner.manifest = original.manifest
    state["now"] = 650.
    owner.start()
    argv = state["launches"][0][0]
    assert argv[argv.index("--lifetime-seconds") + 1] == "2150"
    invocation = json.loads((owner.model.launch.directory / "invocation.json").read_text())
    assert invocation["deadline"] == 2800.
    owner.stop()
    assert all(process.waits == [15.] for process in state["handles"])


@pytest.mark.parametrize("deadline,accepted", [
    ("2800", True), ("2801", False), ("100", False), ("nan", False), ("inf", False),
])
def test_worker_entry_keeps_the_finite_original_journey_deadline(monkeypatch, tmp_path, deadline, accepted):
    subject, _, _ = wired(monkeypatch, tmp_path)
    root = subject.ensure_data_root(tmp_path / "outside")
    run_dir = subject.create_run_dir(root)
    subject.initialize_run_dir(run_dir, root)
    seen = []
    monkeypatch.setattr(subject, "worker", lambda run, limit: seen.append((run, limit)))
    monkeypatch.setattr(subject.sys, "argv", ["week", "--worker", str(run_dir), "--deadline", deadline])
    if accepted:
        assert subject.main() == 0
        assert seen == [(run_dir, 2800.)]
    else:
        with pytest.raises(SystemExit) as failure:
            subject.main()
        assert failure.value.code == 2
        assert not seen


@pytest.mark.parametrize("failure", ["week", "cleanup", "source", "none"])
def test_worker_preserves_oracle_and_cleanup_failures(monkeypatch, tmp_path, failure):
    subject, owner, state = wired(monkeypatch, tmp_path)
    from scripts.validation import project_week_browser as browser

    evidence = owner.run_dir / "evidence"
    evidence.mkdir()
    (evidence / "candidate.json").write_text('{"source": "before"}', encoding="utf-8")
    calls = []
    executable, expected = synthetic_chrome(monkeypatch, tmp_path)
    def identity(chrome_executable, chrome_sha256):
        assert (chrome_executable, chrome_sha256) == (str(executable), expected)
        calls.append("identity")
        return {"source": "after" if failure == "source" and len(calls) > 1 else "before"}

    def week(run_dir, *, lifecycle):
        assert lifecycle is owner and lifecycle.model.process.code is None
        assert run_dir == owner.run_dir
        if failure == "week":
            raise AssertionError("original business assertion failed")
        if failure == "cleanup":
            state["exit_code"] = 3
        return {"status": "passed"}

    monkeypatch.setattr(subject, "OwnedWeek", lambda *args, **kwargs: owner)
    monkeypatch.setattr(subject, "candidate_identity", identity)
    monkeypatch.setattr(subject, "prepare", lambda run_dir: owner.manifest)
    monkeypatch.setattr(browser, "run_week", week)
    if failure == "none":
        subject.worker(owner.run_dir, 400.)
    else:
        with pytest.raises(BaseExceptionGroup):
            subject.worker(owner.run_dir, 400.)
    receipt = json.loads((evidence / "owned-week.json").read_text())
    assert receipt["passed"] is (failure == "none")
    assert all(process.stop.exists() for process in state["handles"])
    assert all(row["retained"] for row in receipt["launches"])


def test_initial_launch_failure_is_not_an_empty_normal_stack(monkeypatch, tmp_path):
    _, owner, state = wired(monkeypatch, tmp_path)
    state["launch_error"] = True
    with pytest.raises(OSError):
        owner.start()
    with pytest.raises(BaseExceptionGroup):
        owner.stop()
    assert not state["handles"] and len(owner.children) == 1
    assert not owner.children[0].launch.stop_file.exists()


def test_stop_still_attempts_owned_model_when_app_exit_is_unknown(monkeypatch, tmp_path):
    _, owner, state = wired(monkeypatch, tmp_path)
    owner.start()
    owner.app.process.code = 3
    with pytest.raises(BaseExceptionGroup):
        owner.stop()
    assert owner.model.stopped and not owner.app.stopped
    assert not owner.app.launch.stop_file.exists()
    assert state["handles"][0].waits == [15.]


@pytest.mark.parametrize("field,value", [("base_url", "http://untrusted.invalid"),
                                        ("launch_id", "foreign"), ("model", "real-model")])
def test_wrong_model_binding_is_refused_without_control(monkeypatch, tmp_path, field, value):
    _, owner, state = wired(monkeypatch, tmp_path)
    owner.start()
    path = owner.model.launch.connection_file
    connection = json.loads(path.read_text())
    connection[field] = value
    path.write_text(json.dumps(connection), encoding="utf-8")
    with pytest.raises(ValueError):
        owner.restart_app()
    assert len(state["handles"]) == 2 and not owner.app.launch.stop_file.exists()


def test_missing_clean_exit_reports_cannot_qualify_normal_stop(monkeypatch, tmp_path):
    _, owner, _ = wired(monkeypatch, tmp_path)
    owner.start()
    original = owner.app.process.wait
    def wait(timeout):
        code = original(timeout)
        owner.app.stdout.write_text("", encoding="utf-8")
        return code
    owner.app.process.wait = wait
    with pytest.raises(ValueError):
        owner.stop_child(owner.app)
    assert not owner.app.stopped
    assert not (owner.app.launch.directory / "normal-exit.json").exists()


def test_restart_refuses_dispatch_during_restart(monkeypatch, tmp_path):
    _, owner, _ = wired(monkeypatch, tmp_path)
    owner.start()
    original = owner.wait_ready
    def ready(child):
        original(child)
        (owner.run_dir / "model/executor-observations.jsonl").write_text(
            '{"kind": "project_summary"}\n', encoding="utf-8")
    owner.wait_ready = ready
    with pytest.raises(ValueError, match="dispatch"):
        owner.restart_app()
    assert len(owner.children) == 3 and not owner.app.stopped
    owner.stop()


@pytest.mark.parametrize("binding", [
    "valid", "mismatch", "missing_executable", "missing_path", "missing_hash", "invalid_hash",
])
def test_full_week_launch_consumes_verified_executable_not_ambient_channel(monkeypatch, tmp_path, binding):
    import sys
    from scripts.validation import project_week_browser as browser

    executable, _ = synthetic_chrome(monkeypatch, tmp_path)
    if binding == "mismatch":
        executable.write_bytes(b"changed after approval")
    elif binding == "missing_executable":
        executable.unlink()
    elif binding == "missing_path":
        monkeypatch.delenv("AUTHORING_UI_CHROME_EXECUTABLE")
    elif binding == "missing_hash":
        monkeypatch.delenv("AUTHORING_UI_CHROME_SHA256")
    elif binding == "invalid_hash":
        monkeypatch.setenv("AUTHORING_UI_CHROME_SHA256", "not-a-hash")
    # Match the isolated worker environment that broke native channel discovery.
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "isolated-localappdata"))
    monkeypatch.delenv("PROGRAMFILES", raising=False)
    monkeypatch.delenv("HOMEDRIVE", raising=False)
    launches = []

    class LaunchBoundaryReached(Exception):
        pass

    def launch(**options):
        launches.append(options)
        raise LaunchBoundaryReached

    class Engine:
        def __enter__(self):
            return SimpleNamespace(chromium=SimpleNamespace(launch=launch))

        def __exit__(self, *args):
            pass

    monkeypatch.setitem(sys.modules, "playwright.sync_api", SimpleNamespace(sync_playwright=Engine))
    monkeypatch.setattr(browser, "source_identity", lambda: {})
    (tmp_path / "evidence").mkdir()
    owner = SimpleNamespace(manifest={"scenario": "full-week"}, base_url="http://127.0.0.1:49102")
    if binding == "valid":
        with pytest.raises(LaunchBoundaryReached):
            browser.run_week(tmp_path, lifecycle=owner)
        assert launches == [{"headless": True, "executable_path": str(executable)}]
    else:
        with pytest.raises(ValueError):
            browser.run_week(tmp_path, lifecycle=owner)
        assert launches == []
