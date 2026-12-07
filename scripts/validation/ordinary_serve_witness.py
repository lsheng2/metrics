"""Export a committed candidate and supervise its ordinary-entry witness."""
import importlib.metadata
import json
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic
import zipfile

from service_lifecycle_engine import LaunchSpec, StdioSpec
from scripts.validation.ordinary_serve_harness import require_no_dotenv, witness_environment
from scripts.validation.owned_qualification_job import run_owned_job

ROOT = Path(__file__).resolve().parents[2]


def run_witness(candidate, output):
    if not re.fullmatch("[0-9a-f]{40}", candidate):
        raise ValueError("Witness requires an exact commit SHA")
    if (sys.version_info[:3] != (3, 13, 7)
            or importlib.metadata.version("ai-base-runtime") != "0.1.1.dev12"):
        raise ValueError("F1 requires released-dev12, not the private runtime lane")
    started = monotonic()
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    source = output / "source"
    source.mkdir()
    archive = output / "source.zip"
    subprocess.run(
        ["git", "archive", "--format=zip", "--output", str(archive), candidate],
        cwd=ROOT, check=True, timeout=30,
    )
    with zipfile.ZipFile(archive) as bundle:
        if any(Path(name).name.lower() == ".env" for name in bundle.namelist()):
            raise ValueError("Archive contains dotenv; contents were not read")
        bundle.extractall(source)
    require_no_dotenv(source)
    (output / "temp").mkdir()
    actor = source / "scripts/validation/ordinary_serve_harness.py"
    if not actor.is_file():
        raise ValueError("Candidate does not contain the reviewed repository harness")
    spec = LaunchSpec(
        (sys.executable, "-I", "-B", str(actor), "--source", str(source),
         "--output", str(output), "--python", sys.executable),
        source, tuple(witness_environment(output).items()),
        StdioSpec(stdout=output / "harness.stdout", stderr=output / "harness.stderr"),
    )
    with (output / "candidate.json").open("x", encoding="utf-8") as stream:
        json.dump({"candidate": candidate, "python": sys.executable,
                   "runtime": "0.1.1.dev12", "source": str(source)}, stream, indent=2)
    run_owned_job(spec, artifacts=output, deadline=started + 895)
    result = json.loads((output / "f1-receipt.json").read_text(encoding="utf-8"))
    if result.get("passed") is not True or result.get("exit_code") != 0:
        raise AssertionError("Ordinary entry witness did not pass")
    return result
