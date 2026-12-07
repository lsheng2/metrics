"""One fresh synthetic week; retained creator handles, never saved-PID control."""
import argparse
import base64
from dataclasses import dataclass
import math
import os
from pathlib import Path
import socket
import subprocess
import sys
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.validation.project_full_stack_identity import create_launch, fresh_worker_event, validate_manifest
from scripts.validation.project_full_stack_support import (
    base_environment, create_run_dir, digest_file, ensure_data_root, environment_digest,
    initialize_run_dir, json_lines, read_json, require_owned_run_dir, write_json,
)
from scripts.validation.ordinary_serve_harness import validate_exit_reports
from scripts.validation.project_validation_identity import source_identity


WEEK_OPERATION_SECONDS = 2700


def remaining(deadline, ceiling):
    seconds = deadline - monotonic()
    if not math.isfinite(seconds) or seconds <= 0:
        raise TimeoutError("Original full-week deadline exhausted")
    return min(seconds, ceiling)


def week_environment(run_dir):
    env = base_environment(run_dir / "environment/owned")
    # Windows shell-folder resolution checks these USERPROFILE-relative directories.
    for key, folder in (("APPDATA", "Roaming"), ("LOCALAPPDATA", "Local")):
        directory = Path(env["USERPROFILE"]) / "AppData" / folder
        directory.mkdir(parents=True, exist_ok=True)
        env[key] = str(directory)
    env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT="0", METRICS_HSDES_LIVE_SYNC_ENABLED="false")
    return env


def free_port():
    with socket.socket() as lease:
        if os.name == "nt":
            lease.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        lease.bind(("127.0.0.1", 0))
        return lease.getsockname()[1]


@dataclass(slots=True, eq=False)
class Child:
    launch: object
    port: int
    stdout: Path
    process: object = None
    stopped: bool = False


class OwnedWeek:
    def __init__(self, run_dir, *, deadline):
        remaining(deadline, WEEK_OPERATION_SECONDS)
        self.run_dir, self.deadline = run_dir, deadline
        self.children = []
        self.model = self.app = None
        self.connection = self.manifest = None

    def require_live(self, child):
        if (not any(item is child for item in self.children) or child.process is None
                or child.stopped or child.process.poll() is not None):
            raise ValueError("No live retained creation handle; refusing control")

    @property
    def base_url(self):
        self.require_live(self.app)
        return f"http://127.0.0.1:{self.app.port}"

    def launch(self, service, port):
        remaining(self.deadline, WEEK_OPERATION_SECONDS)
        model = service == "scripted-model"
        descriptor = create_launch(self.run_dir, service, connection=model)
        child = Child(descriptor, port, descriptor.directory / "stdout.log")
        # Record intent before creation; never discard an earlier or uncertain launch.
        self.children.append(child)
        env = week_environment(self.run_dir)
        if model:
            argv = [sys.executable, "-I", "-B", str(ROOT / "scripts/validation/project_model_fixture.py"),
                    "--run-dir", str(self.run_dir), "--fixture", str(self.run_dir / "fixture-vector.json"),
                    "--connection-file", str(descriptor.connection_file),
                    "--exit-file", str(descriptor.exit_file), "--launch-id", descriptor.launch_id,
                    "--lifetime-seconds", str(math.ceil(remaining(self.deadline, WEEK_OPERATION_SECONDS)))]
        else:
            env.update(DJANGO_SETTINGS_MODULE="scripts.validation.project_week_settings",
                       METRICS_PROJECT_FULL_STACK_RUN_DIR=str(self.run_dir),
                       METRICS_AI_MODEL_BASE_URL=self.connection["base_url"],
                       METRICS_AI_MODEL_NAME=self.connection["model"],
                       METRICS_AI_MODEL_API_KEY=self.connection["api_key"])
            argv = [sys.executable, "manage.py", "serve", "--host", "127.0.0.1"]
        argv += ["--port", str(port), "--stop-file", str(descriptor.stop_file)]
        write_json(descriptor.directory / "invocation.json", {
            "argv": argv, "cwd": str(ROOT), "environment_keys": sorted(env),
            "environment_digest": environment_digest(env), "deadline": self.deadline,
        })
        with child.stdout.open("xb") as stdout, (descriptor.directory / "stderr.log").open("xb") as stderr:
            remaining(self.deadline, WEEK_OPERATION_SECONDS)
            child.process = subprocess.Popen(
                argv, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        self.require_live(child)
        return child

    def model_connection(self, child):
        value = read_json(child.launch.connection_file)
        expected = {
            "schema_version": 1, "qualification": "loopback_openai_compatible",
            "launch_id": child.launch.launch_id, "stop_file": str(child.launch.stop_file),
            "exit_file": str(child.launch.exit_file), "base_url": f"http://127.0.0.1:{child.port}/v1",
            "model": "scripted", "api_key": "synthetic-model-key",
        }
        if (set(value) != {*expected, "pid"} or type(value["pid"]) is not int
                or any(value.get(key) != wanted for key, wanted in expected.items())):
            raise ValueError("Scripted model connection does not match this launch")
        return value  # The actor PID is evidence only, never process authority.

    def wait_ready(self, child):
        model = child is self.model
        started = monotonic()
        limit = min(self.deadline, started + (20 if model else 45))
        opener = build_opener(ProxyHandler({}))
        url = f"http://127.0.0.1:{child.port}"
        headers = {}
        if not model:
            auth = self.manifest["auth"]["alice"]
            token = base64.b64encode(f'{auth["username"]}:{auth["password"]}'.encode()).decode()
            headers["Authorization"] = "Basic " + token
        url += "/health" if model else self.manifest["routes"]["project_stage_reports"]
        ready, attempts, last_status, last_error = False, 0, None, None
        try:
            while True:
                self.require_live(child)
                remaining(limit, 1)
                if not model or child.launch.connection_file.exists():
                    if model:
                        self.connection = self.model_connection(child)
                    attempts += 1
                    last_status = last_error = None
                    try:
                        # The populated report page is not a constant-cost health endpoint.
                        timeout = remaining(limit, 1 if model else 45)
                        with opener.open(Request(url, headers=headers), timeout=timeout) as response:
                            last_status = response.status
                            if response.status == 200:
                                self.require_live(child)
                                remaining(limit, 1)
                                ready = True
                                return
                    except (URLError, TimeoutError, OSError) as error:
                        last_status = error.code if isinstance(error, HTTPError) else None
                        last_error = type(error).__name__
                sleep(remaining(limit, .05))
        finally:
            write_json(child.launch.directory / "readiness.json", {
                "ready": ready, "attempts": attempts, "deadline": limit,
                "elapsed_seconds": monotonic() - started,
                "last_status": last_status, "last_error": last_error,
            })

    def start(self):
        if self.children:
            raise ValueError("A week owner cannot be started again")
        self.model = self.launch("scripted-model", free_port())
        self.wait_ready(self.model)
        write_json(self.run_dir / "model/connection.json", self.connection)
        self.app = self.launch("project-app", free_port())
        self.wait_ready(self.app)

    def stop_child(self, child):
        self.require_live(child)
        limit = min(self.deadline, monotonic() + 15)
        remaining(limit, 15)
        with child.launch.stop_file.open("x", encoding="utf-8") as stop:
            stop.write(str(monotonic()))
        code = child.process.wait(timeout=remaining(limit, 15))
        remaining(limit, 15)
        if code != 0:
            raise ValueError("Owned service did not exit normally")
        if child.launch.service == "project-app":
            evidence = validate_exit_reports(child.stdout.read_text(encoding="utf-8"))
            fresh_worker_event(child.stdout, 0)
        else:
            evidence = read_json(child.launch.exit_file)
            if (evidence.get("schema_version") != 1 or evidence.get("service") != "scripted-model"
                    or evidence.get("launch_id") != child.launch.launch_id
                    or evidence.get("exit_code") != 0
                    or evidence.get("pid") != self.connection["pid"]):
                raise ValueError("Scripted model exit receipt mismatch")
        remaining(limit, 15)
        write_json(child.launch.directory / "normal-exit.json",
                   {"exit_code": code, "evidence": evidence, "forced_cleanup": False})
        child.stopped = True

    def restart_app(self):
        self.require_live(self.model)
        self.require_live(self.app)
        before = self.model_connection(self.model)
        count = len(json_lines(self.run_dir / "model/executor-observations.jsonl"))
        port = self.app.port
        self.stop_child(self.app)
        self.app = self.launch("project-app", port)
        self.wait_ready(self.app)
        self.require_live(self.model)
        if (self.model_connection(self.model) != before
                or len(json_lines(self.run_dir / "model/executor-observations.jsonl")) != count):
            raise ValueError("Restart changed model connection or dispatch count")
        write_json(self.app.launch.directory / "restart.json", {"model_unchanged": True, "port": port})

    def stop(self):
        failures = []
        for child in reversed(self.children):
            if not child.stopped:
                try:
                    self.stop_child(child)
                except BaseException as error:
                    failures.append(error)
        if failures:
            raise BaseExceptionGroup("Owned week normal stop failed; outer Job owns failure cleanup", failures)


def prepare(run_dir):
    os.environ.update(DJANGO_SETTINGS_MODULE="scripts.validation.project_week_settings",
                      METRICS_PROJECT_FULL_STACK_RUN_DIR=str(run_dir),
                      METRICS_PROJECT_FULL_STACK_BOOTSTRAP="1")
    import django
    django.setup()
    from django.conf import settings
    from django.core.management import call_command
    from django.urls import reverse
    from scripts.validation.project_week_fixture import prepare_catalog

    call_command("migrate", interactive=False, verbosity=0)
    catalog = prepare_catalog(run_dir)
    manifest = {
        "schema_version": 2, "scenario": "full-week", "run_dir": str(run_dir),
        "repository": str(ROOT), "app_python": sys.executable, "catalog": catalog,
        "auth": {name: {"username": f"SYNTHETIC_{name.upper()}",
                        "password": f"SYNTHETIC_{name.upper()}_PASSWORD"} for name in ("alice", "bob")},
        "cookies": {"session": settings.SESSION_COOKIE_NAME, "csrf": settings.CSRF_COOKIE_NAME,
                    "language": settings.LANGUAGE_COOKIE_NAME},
        "routes": {"project_stage_reports": reverse("ui_web:project_stage_reports", kwargs={
            "project_id": catalog["project_id"], "stage_id": catalog["stage_id"]})},
        "lifetime_seconds": None,
    }
    write_json(run_dir / "runtime-manifest.json", manifest)
    validate_manifest(run_dir, manifest, root=ROOT, app_python=Path(sys.executable))
    return manifest


def candidate_identity(chrome_executable, chrome_sha256):
    from ai_host.admission import admit_runtime_candidate
    from scripts.validation.project_week_browser import chrome_launch_options

    chrome = chrome_launch_options(chrome_executable, chrome_sha256)
    runtime = admit_runtime_candidate()
    if sys.version_info[:3] != (3, 13, 7) or runtime["version"] != "0.1.1.dev12":
        raise ValueError("Full week requires the admitted CPython3.13.7/released-dev12 lane")
    source = source_identity()
    for path in [ROOT / "manage.py", *sorted((ROOT / "service_lifecycle_engine").rglob("*.py"))]:
        source["files"][path.relative_to(ROOT).as_posix()] = digest_file(path)
    return {"source": source, "runtime": runtime, "python": sys.executable, "version": sys.version,
            "chrome": {"executable": chrome["executable_path"], "sha256": chrome_sha256},
            "python_sha256": digest_file(Path(sys.executable))}


def worker(run_dir, deadline):
    from scripts.validation.project_week_browser import run_week

    owner = OwnedWeek(run_dir, deadline=deadline)
    failures = []
    before = None
    chrome = (os.environ.get("AUTHORING_UI_CHROME_EXECUTABLE"), os.environ.get("AUTHORING_UI_CHROME_SHA256"))
    try:
        before = read_json(run_dir / "evidence/candidate.json")
        if candidate_identity(*chrome) != before:
            raise ValueError("Candidate changed before worker start")
        remaining(deadline, WEEK_OPERATION_SECONDS)
        owner.manifest = prepare(run_dir)
        remaining(deadline, WEEK_OPERATION_SECONDS)
        owner.start()
        result = run_week(run_dir, lifecycle=owner)
        if result["status"] != "passed":
            raise ValueError("Full original week did not pass")
    except BaseException as error:
        failures.append(error)
    finally:
        try:
            owner.stop()
        except BaseException as error:
            failures.append(error)
    try:
        if candidate_identity(*chrome) != before:
            raise ValueError("Candidate changed during full week")
        remaining(deadline, WEEK_OPERATION_SECONDS)
    except BaseException as error:
        failures.append(error)
    write_json(run_dir / "evidence/owned-week.json",
               {"passed": not failures, "errors": [type(error).__name__ for error in failures],
                "deadline": deadline, "finished": monotonic(), "launches": [
                    {"launch_id": child.launch.launch_id, "stopped": child.stopped,
                     "retained": child.process is not None} for child in owner.children]})
    if failures:
        raise BaseExceptionGroup("Full week failed; no resumed or partial acceptance", failures)


def run(data_root, *, chrome_executable, chrome_sha256):
    from service_lifecycle_engine import LaunchSpec, StdioSpec
    from scripts.validation.owned_qualification_job import run_owned_job

    deadline = monotonic() + WEEK_OPERATION_SECONDS
    root = ensure_data_root(data_root)
    run_dir = create_run_dir(root)
    initialize_run_dir(run_dir, root)
    print(str(run_dir), flush=True)
    write_json(run_dir / "evidence/candidate.json", candidate_identity(chrome_executable, chrome_sha256))
    env = week_environment(run_dir)
    env.update(AUTHORING_UI_CHROME_EXECUTABLE=str(chrome_executable), AUTHORING_UI_CHROME_SHA256=chrome_sha256)
    argv = (sys.executable, "-I", "-B", str(Path(__file__).resolve()),
            "--worker", str(run_dir), "--deadline", str(deadline))
    write_json(run_dir / "evidence/invocation.json", {
        "argv": argv, "environment_keys": sorted(env), "environment_digest": environment_digest(env),
        "operation_deadline": deadline, "operation_seconds": WEEK_OPERATION_SECONDS, "failure_cleanup_seconds": 5,
    })
    spec = LaunchSpec(argv, ROOT, tuple(env.items()), StdioSpec(
        stdout=run_dir / "logs/worker.stdout", stderr=run_dir / "logs/worker.stderr"))
    run_owned_job(spec, artifacts=run_dir / "evidence", deadline=deadline)
    return run_dir


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--data-root", type=Path)
    group.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--deadline", type=float, help=argparse.SUPPRESS)
    parser.add_argument("--chrome-executable", type=Path)
    parser.add_argument("--chrome-sha256")
    args = parser.parse_args()
    if args.worker:
        if args.chrome_executable is not None or args.chrome_sha256 is not None:
            parser.error("Worker browser binding comes only from the owned launch environment")
        if args.deadline is None or not 0 < args.deadline - monotonic() <= WEEK_OPERATION_SECONDS:
            parser.error("Worker requires the original finite operation deadline")
        worker(require_owned_run_dir(args.worker), args.deadline)
    else:
        if args.deadline is not None:
            parser.error("The full-week operation budget cannot be overridden")
        if args.chrome_executable is None or args.chrome_sha256 is None:
            parser.error("Explicit --chrome-executable and --chrome-sha256 are required")
        run(args.data_root, chrome_executable=args.chrome_executable, chrome_sha256=args.chrome_sha256)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
