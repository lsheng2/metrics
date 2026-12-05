"""Consume a verified UI packet through the existing creator-owned Job boundary."""
import hashlib
from pathlib import Path

from scripts.validation.owned_qualification_job import run_owned_job
from scripts.validation.windows_qualification_inputs import canonical
from service_lifecycle_engine import LaunchSpec, StdioSpec


OWNED_DIRECTORIES = ("TEMP", "TMP", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA")


def build_ui_launch_spec(packet, *, system_environment, artifacts):
    """The caller owns exact approval, interpreter admission and cumulative accounting."""
    if type(packet.get("schema_version")) is not int or packet["schema_version"] != 2:
        raise ValueError("UI qualification requires the current executable-binding schema")
    source = canonical(packet["source_root"])
    output = canonical(artifacts, must_exist=False)
    if (output != canonical(packet["output_root"], must_exist=False) or source.is_relative_to(output)
            or output.is_relative_to(source)):
        raise ValueError("UI source and owned output must remain separate")
    if packet["console_role"] != "worker":
        raise ValueError("UI qualification requires ordinary worker intent")
    if ("SYSTEMROOT" not in system_environment
            or set(system_environment) - {"SYSTEMROOT", "WINDIR", "PATH"}):
        raise ValueError("Only reviewed system environment may enter the UI plan")
    nodes = packet["nodes"]
    if not isinstance(nodes, list) or not nodes or len(set(nodes)) != len(nodes):
        raise ValueError("Explicit unique UI test nodes are required")
    selectors = []
    for node in nodes:
        filename, separator, test = node.partition("::")
        if (not separator or not test or not filename.startswith("ui_web/tests/")
                or not filename.endswith(".py")
                or not canonical(source / filename).is_relative_to(source)):
            raise ValueError("Only explicit UI test nodes belong in this lane")
        selectors.append(str(Path(filename)) + "::" + test)
    executable = canonical(packet["chrome_executable"])
    expected = packet["bindings"].get(str(executable))
    if (not isinstance(expected, str) or len(expected) != 64
            or any(char not in "0123456789abcdef" for char in expected)):
        raise ValueError("A frozen browser hash is required")
    with executable.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError("Frozen browser bytes changed")
    environment = dict(system_environment)
    environment.update({name: str(output / name.lower()) for name in OWNED_DIRECTORIES})
    environment.update({
        "APPDATA": str(output / "userprofile" / "AppData" / "Roaming"),
        "LOCALAPPDATA": str(output / "userprofile" / "AppData" / "Local"),
        "AUTHORING_UI_EVIDENCE_ROOT": str(output),
        "AUTHORING_UI_CHROME_EXECUTABLE": str(executable),
        "AUTHORING_UI_CHROME_SHA256": expected,
    })
    return LaunchSpec(
        (packet["actor_python"], "-I", "-B",
         str(source / "scripts/validation/run_report_authoring_tests.py"),
         *selectors, "-s", "-x", "-q", "-p", "no:cacheprovider",
         "-o", "asyncio_default_fixture_loop_scope=function", "-o", "xfail_strict=true",
         "-o", "faulthandler_timeout=0", "--basetemp", str(output / "pytest"),
         "--junitxml", str(output / "junit.xml")),
        source, tuple(environment.items()),
        StdioSpec(stdout=output / "stdout.log", stderr=output / "stderr.log"),
        console_role="worker",
    )


def run_ui_job(packet, *, system_environment, artifacts, deadline):
    spec = build_ui_launch_spec(packet, system_environment=system_environment, artifacts=artifacts)
    environment = dict(spec.environment)
    for name in OWNED_DIRECTORIES:
        Path(environment[name]).mkdir(parents=True, exist_ok=False)
    return run_owned_job(spec, artifacts=artifacts, deadline=deadline)
