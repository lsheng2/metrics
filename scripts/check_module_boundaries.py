"""Module boundary gate: grouped import rules with a ratchet baseline that only shrinks.

Usage:
    python -I scripts/check_module_boundaries.py --root <repo>
        (--gate --output <new.json> | --write-baseline) [--base-ref <ref>] [--rename OLD=NEW ...]

The rule files live at fixed paths under .github/. The merge-base of HEAD and --base-ref supplies the
baseline and config that the working versions may not exceed; the gate never fetches.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path

if __name__ == "__main__":
    sys.dont_write_bytecode = True

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.module_boundaries_support import (
    BASELINE_PATH, CONFIG_PATH, ENTRY_KEYS, EXCEPTIONS_PATH, SCHEMA_VERSION, BoundaryException, Config, InputError,
    find_violations, parse_baseline, parse_config, parse_exceptions, relaxations,
)
from scripts.validation.project_full_stack_support import reject_reparse_components, write_json

DEFAULT_BASE_REF = "origin/main"


@dataclass(frozen=True, slots=True)
class Inputs:
    merge_base: str
    paths: list[str]
    violations: list[dict]
    baseline: list[tuple[str, str, str]]
    exceptions: list[BoundaryException]
    base_baseline: Counter | None
    relaxed: list[tuple[str, str]]


def git(root: Path, *args: str) -> bytes:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=False)
    if done.returncode:
        message = done.stderr.decode("utf-8", "replace").strip()
        raise InputError(f"git {args[0]} failed: {message}")
    return done.stdout


def load_json(data: bytes, where: str) -> object:
    try:
        return json.loads(data.decode("utf-8-sig"))
    except ValueError as error:
        raise InputError(f"{where} is not valid JSON: {error}") from error


def working_json(root: Path, relative: str) -> object:
    path = root / relative
    if not path.is_file():
        raise InputError(f"{relative} is missing")
    return load_json(path.read_bytes(), relative)


def base_json(root: Path, sha: str, base_paths: set[str], relative: str) -> object | None:
    if relative not in base_paths:
        return None
    return load_json(git(root, "show", f"{sha}:{relative}"), f"{relative} at {sha}")


def _relative(path: str) -> bool:
    return bool(path) and "\\" not in path and ":" not in path and all(
        part not in {"", ".", ".."} for part in path.split("/")
    )


def parse_renames(values: list[str], root: Path, base_paths: set[str]) -> dict[str, str]:
    renames: dict[str, str] = {}
    for value in values:
        old, separator, new = value.partition("=")
        if not separator or not _relative(old) or not _relative(new):
            raise InputError(f"--rename needs OLD=NEW repository-relative POSIX file paths: {value!r}")
        if old in renames or new in renames.values():
            raise InputError(f"--rename names a path twice: {value!r}")
        if old not in base_paths or (root / old).exists():
            raise InputError(f"--rename OLD must exist at the merge-base and not in the working tree: {old}")
        if new in base_paths or not (root / new).is_file():
            raise InputError(f"--rename NEW must exist in the working tree and not at the merge-base: {new}")
        renames[old] = new
    return renames


def map_renames(entries: list[tuple[str, str, str]], renames: dict[str, str]) -> Counter:
    return Counter((renames.get(path, path), rule, renames.get(target, target)) for path, rule, target in entries)


def scan_paths(root: Path, config: Config) -> list[str]:
    listed = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard").decode("utf-8")
    return sorted(
        path for path in set(listed.split("\0"))
        if path.endswith(".py") and config.scanned(path) and (root / path).is_file()
    )


def load_inputs(root: Path, base_ref: str, rename_values: list[str]) -> Inputs:
    if not base_ref or base_ref.startswith("-"):
        raise InputError(f"invalid --base-ref {base_ref!r}")
    if git(root, "rev-parse", "--show-prefix").strip():
        raise InputError("--root must be the top level of a Git work tree")
    config = parse_config(working_json(root, CONFIG_PATH))
    baseline = parse_baseline(working_json(root, BASELINE_PATH))
    exceptions = parse_exceptions(working_json(root, EXCEPTIONS_PATH))
    sha = git(root, "merge-base", "HEAD", base_ref).decode("ascii").strip()
    base_paths = set(git(root, "ls-tree", "-r", "-z", "--name-only", sha).decode("utf-8").split("\0")) - {""}
    renames = parse_renames(rename_values, root, base_paths)
    base_config = base_json(root, sha, base_paths, CONFIG_PATH)
    base_baseline = base_json(root, sha, base_paths, BASELINE_PATH)
    paths = scan_paths(root, config)
    return Inputs(
        merge_base=sha, paths=paths,
        violations=find_violations(config, paths, lambda relative: (root / relative).read_bytes()),
        baseline=baseline, exceptions=exceptions,
        base_baseline=None if base_baseline is None else map_renames(parse_baseline(base_baseline), renames),
        relaxed=[] if base_config is None else relaxations(parse_config(base_config), config),
    )


def _problem(code: str, key: tuple[str, str, str], detail: str) -> dict:
    return {"code": code, **dict(zip(ENTRY_KEYS, key)), "detail": detail}


def _violation_order(item: dict) -> tuple:
    return item["path"], item["line"], item["rule"], item["target"], item["source_group"], item["target_group"]


def _problem_order(item: dict) -> tuple:
    return item["code"], item["path"], item["rule"], item["target"], item["detail"]


def active_exceptions(exceptions: list[BoundaryException], today: date) -> set[tuple[str, str, str]]:
    return {entry.key for entry in exceptions if today <= entry.expires_on}


def evaluate(violations, baseline, exceptions, base_baseline, relaxed, today):
    """Return (violations with status, sorted problems) for the gate decision."""
    active = active_exceptions(exceptions, today)
    problems = [
        _problem("exception_expired", entry.key, f"{entry.wp} expired after {entry.expires_on.isoformat()}")
        for entry in exceptions if today > entry.expires_on
    ]
    remaining = Counter(baseline)
    statuses = []
    for item in sorted(violations, key=_violation_order):
        key = (item["path"], item["rule"], item["target"])
        if remaining[key] > 0:
            remaining[key] -= 1
            status = "baselined"
        elif key in active:
            status = "excepted"
        else:
            status = "new"
            edge = f": {item['source_group']} -> {item['target_group']}" if item["target_group"] else ""
            problems.append(_problem("new_violation", key, f"line {item['line']}{edge}"))
        statuses.append({**item, "status": status})
    problems.extend(_problem("stale_baseline", key, "no current violation") for key in remaining.elements())
    if base_baseline is not None:
        problems.extend(
            _problem("baseline_widened", key, "not in the merge-base baseline")
            for key in (Counter(baseline) - base_baseline).elements()
        )
    problems.extend(
        _problem("config_relaxed", (CONFIG_PATH, "config_relaxed", key), detail)
        for key, detail in relaxed if (CONFIG_PATH, "config_relaxed", key) not in active
    )
    return statuses, sorted(problems, key=_problem_order)


def baseline_text(keys: Counter) -> str:
    rows = [json.dumps(dict(zip(ENTRY_KEYS, key)), sort_keys=True) for key in sorted(keys.elements())]
    return "[\n" + ",\n".join(rows) + "\n]\n" if rows else "[]\n"


def run_gate(root: Path, base_ref: str, renames: list[str]) -> dict:
    inputs = load_inputs(root, base_ref, renames)
    statuses, problems = evaluate(
        inputs.violations, inputs.baseline, inputs.exceptions, inputs.base_baseline, inputs.relaxed, date.today(),
    )
    return {
        "schema_version": SCHEMA_VERSION, "passed": not problems,
        "base": {"ref": base_ref, "merge_base": inputs.merge_base},
        "counts": {"checked_files": len(inputs.paths), "violations": len(statuses), "problems": len(problems)},
        "violations": statuses, "problems": problems,
    }


def run_write_baseline(root: Path, base_ref: str, renames: list[str]) -> int:
    inputs = load_inputs(root, base_ref, renames)
    active = active_exceptions(inputs.exceptions, date.today())
    keys = Counter(
        key for key in ((item["path"], item["rule"], item["target"]) for item in inputs.violations)
        if key not in active
    )
    if inputs.base_baseline is not None and keys - inputs.base_baseline:
        widened = "; ".join(" ".join(key) for key in sorted((keys - inputs.base_baseline).elements()))
        raise InputError(f"the baseline may only shrink; not in the merge-base baseline: {widened}")
    (root / BASELINE_PATH).write_text(baseline_text(keys), encoding="utf-8", newline="\n")
    return sum(keys.values())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("--root", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--gate", action="store_true", help="check the tree and write a report to --output")
    mode.add_argument("--write-baseline", action="store_true", help="rewrite the baseline; it may only shrink")
    parser.add_argument("--output", type=Path, help="new JSON report path; gate mode only")
    parser.add_argument("--base-ref", default=DEFAULT_BASE_REF, help=f"merge-base reference (default {DEFAULT_BASE_REF})")
    parser.add_argument("--rename", action="append", default=[], metavar="OLD=NEW",
                        help="register a file move since the merge-base; repeatable")
    args = parser.parse_args(argv)
    if args.gate != (args.output is not None):
        parser.error("--output is required with --gate and only valid with it")
    try:
        root = args.root.resolve()
        if args.write_baseline:
            entries = run_write_baseline(root, args.base_ref, args.rename)
            print(json.dumps({"baseline": BASELINE_PATH, "entries": entries}))
            return 0
        reject_reparse_components(args.output)
        if args.output.suffix != ".json" or args.output.exists():
            raise InputError("A new JSON output path is required")
        report = run_gate(root, args.base_ref, args.rename)
        write_json(args.output, report)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps({
        "passed": report["passed"], "checked_files": report["counts"]["checked_files"],
        "violations": len(report["violations"]), "output": str(args.output),
    }))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
