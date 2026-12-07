"""Ordinary dev12 serve/StopFile witness; never targets a discovered PID."""
import argparse
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def require_no_dotenv(source):
    source = source.resolve()
    if any((parent / ".env").exists() for parent in (source, *source.parents)):
        raise ValueError("dotenv exists in source/ancestor; contents were not read")
    if any(source.rglob(".env")):
        raise ValueError("dotenv exists in archive; contents were not read")


def witness_environment(output):
    root = os.environ["SystemRoot"]
    paths = [str(Path(root) / "System32"), str(Path(sys.executable).parent)]
    for tool in ("git", "node"):
        found = shutil.which(tool)
        if found:
            paths.append(str(Path(found).parent))
    return {
        "SystemRoot": root, "WINDIR": root,
        "TEMP": str(output / "temp"), "TMP": str(output / "temp"),
        "PATH": os.pathsep.join(dict.fromkeys(paths)), "PATHEXT": ".COM;.EXE;.BAT;.CMD",
        "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8",
        "SECRET_KEY": "synthetic-ordinary-serve-witness-only",
        "METRICS_STATE_DIR": str(output / "state"),
        "METRICS_SQLITE_DATABASE_PATH": str(output / "catalog.sqlite3"),
        "METRICS_PROJECT_ARCHIVE_ROOT": str(output / "archive"),
        "METRICS_HSDES_LIVE_SYNC_ENABLED": "false",
        "METRICS_AI_MODEL_BASE_URL": "", "METRICS_AI_MODEL_NAME": "",
        "METRICS_AI_MODEL_API_KEY": "", "ALLOWED_HOSTS": "127.0.0.1,localhost",
        "DEBUG": "false",
    }


def validate_exit_reports(text):
    records = []
    for line in text.splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict):
            records.append(value)
    inventories = [r for r in records if r.get("event") == "serve_exit_inventory"]
    cleanups = [r for r in records if r.get("event") == "serve_exit_cleanup"]
    if len(inventories) != 1 or len(cleanups) != 1:
        raise ValueError("Missing or duplicate exit reports")
    for row in (inventories[0], cleanups[0]):
        if row.get("errors") != []:
            raise ValueError("Exit report contains errors")
    for row in (inventories[0], cleanups[0].get("final_resources", {})):
        scope = row.get("scope", {})
        if (row.get("errors") != [] or scope.get("complete") is not True
                or scope.get("state") != "complete-empty" or scope.get("role") != "host"
                or scope.get("errors") != [] or type(scope.get("self_pid")) is not int
                or scope.get("member_pids") != [scope["self_pid"]]
                or row.get("producers", {}).get("state") != "sealed"):
            raise ValueError("Resources are not proved clean")
    return cleanups[0]


def run(source, output, python):
    from scripts.validation.ordinary_serve_job import SelfJob

    require_no_dotenv(source)
    job = SelfJob()
    env = witness_environment(output)
    for name in ("temp", "state", "archive"):
        (output / name).mkdir(exist_ok=name == "temp")
    flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    with (output / "migrate.stdout").open("wb") as stdout, (output / "migrate.stderr").open("wb") as stderr:
        migration = subprocess.Popen(
            [str(python), "manage.py", "migrate", "--noinput", "--verbosity", "0"],
            cwd=source, env=env, stdout=stdout, stderr=stderr, creationflags=flags,
        )
        if migration.wait(timeout=120) != 0:
            raise ValueError("Temporary database migration failed")
    with socket.socket() as lease:
        lease.bind(("127.0.0.1", 0))
        port = lease.getsockname()[1]
    stop = output / "serve.stop"
    argv = [str(python), "manage.py", "serve", "--host", "127.0.0.1",
            "--port", str(port), "--stop-file", str(stop)]
    (output / "invocation.json").write_text(json.dumps({
        "argv": argv, "cwd": str(source), "creationflags": flags,
        "environment_keys": sorted(env), "harness_pid": os.getpid(),
    }, indent=2), encoding="utf-8")
    with (output / "serve.stdout").open("wb") as stdout, (output / "serve.stderr").open("wb") as stderr:
        process = subprocess.Popen(argv, cwd=source, env=env, stdout=stdout,
                                   stderr=stderr, creationflags=flags)
        deadline = monotonic() + 30
        opener = build_opener(ProxyHandler({}))
        while True:
            if process.poll() is not None:
                raise ValueError("Ordinary serve exited before HTTP readiness")
            try:
                with opener.open(f"http://127.0.0.1:{port}/", timeout=1) as response:
                    if response.status == 200:
                        break
            except (URLError, TimeoutError, OSError):
                pass
            if monotonic() >= deadline:
                raise TimeoutError("Ordinary serve readiness exceeded 30 seconds")
            sleep(0.05)
        stop.write_text(str(monotonic()), encoding="utf-8")
        code = process.wait(timeout=15)
        if code != 0:
            raise ValueError(f"Ordinary serve returned {code}")
    cleanup = validate_exit_reports((output / "serve.stdout").read_text(encoding="utf-8"))
    settlement = monotonic() + 3
    while True:
        members = job.members()
        if members == [os.getpid()]:
            break
        if monotonic() >= settlement:
            raise ValueError("Unexpected members remain in harness Job")
        sleep(0.02)
    return {"passed": True, "exit_code": code, "job_members_before_harness_exit": members,
            "cleanup": cleanup, "forced_cleanup": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--python", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = run(args.source.resolve(), args.output.resolve(), args.python.resolve())
    except Exception as error:
        result = {"passed": False, "error_type": type(error).__name__,
                  "error": str(error), "forced_cleanup": True,
                  "cleanup_owner": "Held kill-on-close Jobs; no PID or console control"}
    with (args.output / "f1-receipt.json").open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
