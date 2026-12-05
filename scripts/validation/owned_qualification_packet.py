"""Advance one frozen Windows qualification job; never resume an uncertain job."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
from time import monotonic
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.compute_done import junit_key, load_results
from scripts.validation.owned_qualification_job import run_owned_job
from scripts.validation.owned_interpreter_links import verify_interpreter
from scripts.validation.windows_qualification_inputs import canonical
from service_lifecycle_engine import LaunchSpec, StdioSpec


ORDER = ("N1", "N2", "N3", "N4", "N5", "N6", "host", "nonhost")
CUMULATIVE_SECONDS = 9000
REQUIRED = (
    "scripts/validation/owned_qualification_packet.py",
    "scripts/validation/owned_qualification_job.py",
    "scripts/validation/owned_interpreter_links.py",
    "scripts/validation/run_report_authoring_tests.py", "scripts/compute_done.py",
    "service_lifecycle_engine/__init__.py", "ai_host/runtime_artifact.json",
    "ops/entry/windows-isolated-serve-v1.json", "ops/entry/windows-startup-closure-v1.json",
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate qualification field")
        result[key] = value
    return result


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def save(path, data):
    temporary = path.with_suffix(".new")
    with temporary.open("x", encoding="utf-8") as output:
        json.dump(data, output, indent=2, allow_nan=False)
    temporary.replace(path)


def verify_bindings(data):
    verify_interpreter(data)
    for name, expected in data["bindings"].items():
        path = Path(name) if name in data["interpreter_links"] else canonical(name)
        if not isinstance(expected, str) or digest(path) != expected:
            raise ValueError("Frozen qualification input changed")


def validate(data, output):
    if not isinstance(data, dict) or set(data) != {
        "schema_version", "source_root", "output_root", "python", "bindings", "jobs",
        "prior_seconds", "system_environment", "interpreter_links",
    } or type(data["schema_version"]) is not int or data["schema_version"] != 2:
        raise ValueError("Invalid qualification manifest")
    source, python = canonical(data["source_root"]), verify_interpreter(data)
    if canonical(data["output_root"], must_exist=False) != output:
        raise ValueError("Frozen packet output root cannot change")
    if source != ROOT.resolve() or output.is_relative_to(source) or source.is_relative_to(output):
        raise ValueError("Qualification source/output ownership mismatch")
    prior = data["prior_seconds"]
    if (type(prior) not in (int, float) or not math.isfinite(prior)
            or not 0 <= prior < CUMULATIVE_SECONDS):
        raise ValueError("Invalid previous native budget charge")
    env = data["system_environment"]
    if (not isinstance(env, dict) or "SYSTEMROOT" not in env
            or set(env) - {"SYSTEMROOT", "WINDIR", "PATH"}
            or any(not isinstance(value, str) or not value for value in env.values())):
        raise ValueError("Only reviewed Windows system environment is accepted")
    jobs = data["jobs"]
    if not isinstance(jobs, list) or [job.get("id") for job in jobs] != list(ORDER):
        raise ValueError("The exact six-probe/host/nonhost order is required")
    required = {python, *(source / name for name in REQUIRED)}
    for job in jobs:
        ceiling = 600 if job["id"] == "host" else 2700 if job["id"] == "nonhost" else 20
        if set(job) != {"id", "nodes", "seconds"} or type(job["seconds"]) is not int or job["seconds"] != ceiling:
            raise ValueError("Qualification job ceiling differs from the approved packet")
        nodes = job["nodes"]
        if not isinstance(nodes, list) or not nodes or any(not isinstance(node, str) for node in nodes):
            raise ValueError("Explicit collected node IDs are required")
        if len(set(nodes)) != len(nodes) or len({junit_key(node) for node in nodes}) != len(nodes):
            raise ValueError("Duplicate qualification node")
        host = job["id"] in {"N5", "N6", "host"}
        for node in nodes:
            filename, separator, name = node.partition("::")
            path = (source / filename).resolve()
            if (not separator or not name or not filename.endswith(".py")
                    or not path.is_relative_to(source) or "\\" in filename
                    or filename.startswith("ai_host/") != host):
                raise ValueError("Invalid or mixed-lane qualification node")
            required.add(path)
    if not isinstance(data["bindings"], dict) or not required <= {Path(name) for name in data["bindings"]}:
        raise ValueError("Required execution/profile/selected-test input is not bound")
    verify_bindings(data)


def check_junit(path, nodes):
    results = load_results([path])
    expected = {junit_key(node) for node in nodes}
    count = sum(1 for _ in ET.parse(path).getroot().iter("testcase"))
    if set(results) != expected or count != len(nodes) or any(value != "pass" for value in results.values()):
        raise AssertionError("Exact JUnit acceptance failed: missing, extra, duplicate, failed or skipped case")


def check_console_output(path):
    actors = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict) and row.get("event") == "owned_control_session_ready":
            actors.append(row.get("actor_pid"))
    if len(actors) != 1 or type(actors[0]) is not int or actors[0] <= 0:
        raise AssertionError("Actual actor acquisition/redirection receipt is missing or ambiguous")


def run_next(manifest: Path, output: Path) -> dict:
    manifest = canonical(manifest)
    output = canonical(output, must_exist=False)
    data = read(manifest)
    validate(data, output)
    identity = digest(manifest)
    try:
        output.mkdir()
    except FileExistsError:
        state = read(output / "state.json")
    else:
        state = {"manifest_sha256": identity, "consumed_seconds": data["prior_seconds"],
                 "next_index": 0, "failed": False, "inflight": None}
        save(output / "state.json", state)
    lock = output / "in-progress"
    with lock.open("x", encoding="utf-8") as claim:
        claim.write(identity)
    try:
        state = read(output / "state.json")
        if state["manifest_sha256"] != identity:
            raise ValueError("An existing packet cannot change its frozen manifest")
        if state["failed"] or state["inflight"] is not None:
            raise RuntimeError("Failed or uncertain packet requires explicit disposition, not retry")
        if state["next_index"] >= len(ORDER):
            raise RuntimeError("All eight jobs already completed")
        job = data["jobs"][state["next_index"]]
        remaining = CUMULATIVE_SECONDS - state["consumed_seconds"] - 5
        if remaining < job["seconds"]:
            raise TimeoutError("The complete declared job and cleanup do not fit the cumulative budget")
        artifacts = output / job["id"]
        artifacts.mkdir()
        for directory in ("temp", "home", "appdata"):
            (artifacts / directory).mkdir()
        environment = dict(data["system_environment"])
        for key, name in {
            "TEMP": "temp", "TMP": "temp", "HOME": "home", "USERPROFILE": "home",
            "APPDATA": "appdata", "LOCALAPPDATA": "appdata",
        }.items():
            environment[key] = str(artifacts / name)
        selectors = [str(Path(node.partition("::")[0])) + "::" + node.partition("::")[2]
                     for node in job["nodes"]]
        spec = LaunchSpec(
            (data["python"], "-I", str(ROOT / "scripts/validation/run_report_authoring_tests.py"),
             *selectors, "-s", "-x", "-q", "-p", "no:cacheprovider",
             "-o", "asyncio_default_fixture_loop_scope=function", "-o", "xfail_strict=true",
             "-o", "faulthandler_timeout=0", "--basetemp", str(artifacts / "temp/pytest"),
             "--junitxml", str(artifacts / "junit.xml")),
            ROOT, tuple(environment.items()),
            StdioSpec(stdout=artifacts / "stdout.log", stderr=artifacts / "stderr.log"),
            console_role="allocator" if job["id"] == "host" else "worker",
        )
        state["inflight"] = job["id"]
        save(output / "state.json", state)
        started = monotonic()
        failures = []
        try:
            result = run_owned_job(spec, artifacts=artifacts,
                                   deadline=started + job["seconds"])
            assert result["passed"], "Owned execution did not pass"
            check_junit(artifacts / "junit.xml", job["nodes"])
            if job["id"] == "host":
                check_console_output(artifacts / "stdout.log")
            verify_bindings(data)
        except BaseException as error:
            failures.append(error)
        elapsed = monotonic() - started
        state["consumed_seconds"] += elapsed
        if state["consumed_seconds"] > CUMULATIVE_SECONDS:
            failures.append(TimeoutError("Cumulative qualification budget exceeded"))
        receipt = {"id": job["id"], "passed": not failures, "elapsed_seconds": elapsed,
                   "consumed_seconds": state["consumed_seconds"],
                   "cumulative_seconds": CUMULATIVE_SECONDS,
                   "errors": [type(error).__name__ for error in failures]}
        try:
            save(artifacts / "qualification.json", receipt)
        except BaseException as error:
            failures.append(error)
        state["failed"], state["inflight"] = bool(failures), None
        if not failures:
            state["next_index"] += 1
        try:
            save(output / "state.json", state)
        except BaseException as error:
            failures.append(error)
        if len(failures) > 1:
            raise BaseExceptionGroup("Qualification packet failed", failures)
        if failures:
            raise failures[0]
        return receipt
    finally:
        lock.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run_next(args.manifest, args.output)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
