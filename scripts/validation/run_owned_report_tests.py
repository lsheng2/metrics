"""Run explicit repository pytest selectors in one retained, owned Job."""
import argparse
import json
import math
from pathlib import Path
import sys
from time import monotonic

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from service_lifecycle_engine import LaunchSpec, StdioSpec
from scripts.validation.ordinary_serve_harness import witness_environment
from scripts.validation.owned_qualification_job import run_owned_job


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--python", type=Path, required=True)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--timeout", type=float, required=True)
    parser.add_argument("--console-allocator", action="store_true")
    parser.add_argument("pytest_args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if not math.isfinite(args.timeout) or args.timeout <= 0:
        raise ValueError("A positive finite timeout is required")
    output = args.artifacts.resolve()
    output.mkdir(parents=True, exist_ok=False)
    (output / "temp").mkdir()
    selected = args.pytest_args
    if selected[:1] == ["--"]:
        selected = selected[1:]
    if not any(not arg.startswith("-") and arg.split("::", 1)[0].endswith(".py")
               for arg in selected):
        raise ValueError("Explicit pytest selectors are required")
    actor_options = ("--owned-console-actor",) if args.console_allocator else ()
    argv = (str(args.python), "-I", "-B",
            str(ROOT / "scripts/validation/run_report_authoring_tests.py"),
            *actor_options, *selected)
    spec = LaunchSpec(
        argv, ROOT, tuple(witness_environment(output).items()),
        StdioSpec(stdout=output / "stdout.log", stderr=output / "stderr.log"),
        console_role="allocator" if args.console_allocator else "worker",
    )
    with (output / "command.json").open("x", encoding="utf-8") as stream:
        json.dump({"argv": argv, "console_role": spec.console_role,
                   "timeout_seconds": args.timeout}, stream, indent=2)
    receipt = run_owned_job(spec, artifacts=output, deadline=monotonic() + args.timeout)
    print(json.dumps({"passed": receipt["passed"], "artifacts": str(output)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
