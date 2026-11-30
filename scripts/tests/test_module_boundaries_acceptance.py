"""Acceptance tests for the enforce-dashboard-module-boundaries OpenSpec change.

The acceptance owner owns this file and feature_list.json; milestones only delete the xfail
markers of tests they turn green.
"""

from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import warnings
from datetime import date, timedelta
from io import StringIO
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GATE = ROOT / "scripts" / "check_module_boundaries.py"
CONFIG = ".github/module-boundaries.json"
BASELINE = ".github/module-boundaries.baseline.json"
EXCEPTIONS = ".github/module-boundaries.exceptions.json"
PRIVATE_IMPORT = "from alpha.internal import SECRET\n"
PRIVATE = {"path": "beta/impl.py", "rule": "not_public", "target": "alpha/internal.py"}
LEGACY = {"path": "beta/legacy.py", "rule": "not_public", "target": "alpha/internal.py"}
PROBES = {
    "ai_host": "ai_host/zz_probe.py",
    "bug_metrics": "bug_metrics/zz_probe.py",
    "forecast": "forecast/zz_probe.py",
    "jira_history": "jira_history/zz_probe.py",
    "jira_sync": "jira_sync/zz_probe.py",
    "metrics": "metrics/zz_probe.py",
    "project_management": "project_management/services/project_zz_probe.py",
    "provider_sync": "provider_sync/zz_probe.py",
    "pull_requests": "pull_requests/zz_probe.py",
    "service_lifecycle_engine": "service_lifecycle_engine/zz_probe.py",
    "tasks": "tasks/zz_probe.py",
    "ui_web": "ui_web/zz_probe.py",
    "velocity": "velocity/zz_probe.py",
}
SYS_PATH_MUTATORS = {"append", "insert", "extend", "remove", "pop", "clear"}
FIELD_CALLS = {"ForeignKey", "OneToOneField", "ManyToManyField"}
DOWNSTREAM_MODELS = {"provider_sync/models.py", "jira_sync/models.py"}


def _git_env(tmp_path: Path) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    empty = tmp_path / "empty.gitconfig"
    empty.write_text("", encoding="utf-8")
    env.update({
        "GIT_CEILING_DIRECTORIES": str(tmp_path),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": str(empty),
        "GIT_OPTIONAL_LOCKS": "0",
    })
    return env


def _run(command: list[str], cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        command, cwd=cwd, env=env, capture_output=True, encoding="utf-8", errors="replace", check=False,
    )


class SyntheticRepo:
    def __init__(self, tmp_path: Path) -> None:
        self.tmp = tmp_path
        self.root = tmp_path / "repo"
        self.root.mkdir()
        self.env = _git_env(tmp_path)
        self.reports = 0
        self.git("init", "-q", "--initial-branch=main")

    def git(self, *args: str) -> str:
        done = _run([
            "git", "-c", "core.autocrlf=false", "-c", "user.name=Synthetic",
            "-c", "user.email=synthetic@example.test", "-c", "commit.gpgsign=false", *args,
        ], self.root, self.env)
        assert done.returncode == 0, f"git {args}: {done.stderr}"
        return done.stdout

    def write(self, relative: str, text: str) -> None:
        self.write_bytes(relative, text.encode("utf-8"))

    def write_bytes(self, relative: str, data: bytes) -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def write_json(self, relative: str, value: object) -> None:
        self.write(relative, json.dumps(value, indent=2, sort_keys=True) + "\n")

    def read_bytes(self, relative: str) -> bytes:
        return (self.root / relative).read_bytes()

    def commit(self) -> None:
        self.git("add", "-A")
        self.git("commit", "--no-verify", "-q", "-m", "synthetic")

    def run(self, *args: str) -> int:
        return _run([sys.executable, "-I", str(GATE), "--root", str(self.root), *args], self.root, self.env).returncode

    def gate(self, *args: str) -> tuple[int, dict]:
        self.reports += 1
        output = self.tmp / f"report-{self.reports}.json"
        code = self.run("--gate", "--base-ref", "main", "--output", str(output), *args)
        assert output.is_file(), f"gate exited {code} without writing {output.name}"
        return code, json.loads(output.read_text(encoding="utf-8"))

    def fresh_output(self) -> str:
        self.reports += 1
        return str(self.tmp / f"report-{self.reports}.json")

    def write_baseline(self, *args: str) -> int:
        return self.run("--write-baseline", "--base-ref", "main", *args)


def _baseline_text(entries: list[dict]) -> str:
    if not entries:
        return "[]\n"
    return "[\n" + ",\n".join(json.dumps(entry, sort_keys=True) for entry in entries) + "\n]\n"


def _config(**allow: list[str]) -> dict:
    groups = {
        name: {"files": [f"{name}/**"], "tests": [], "allow": allow.get(name, []), "public": [f"{name}/api.py"]}
        for name in ("alpha", "beta", "gamma")
    }
    return {
        "schema_version": 1, "roots": ["."], "exclude": [], "roles": {"composition": []},
        "checks": {"test_edges": False}, "groups": groups,
    }


def _fixture(tmp_path: Path, *, legacy: bool = False) -> SyntheticRepo:
    repo = SyntheticRepo(tmp_path)
    for name in ("alpha", "beta", "gamma"):
        repo.write(f"{name}/__init__.py", "")
    repo.write("alpha/api.py", "VALUE = 1\n")
    repo.write("alpha/internal.py", "SECRET = 2\n")
    repo.write("beta/api.py", "from alpha.api import VALUE\n")
    repo.write("gamma/api.py", "")
    repo.write_json(CONFIG, _config(beta=["alpha"], gamma=["alpha"]))
    if legacy:
        repo.write("beta/legacy.py", PRIVATE_IMPORT)
    repo.write(BASELINE, _baseline_text([LEGACY] if legacy else []))
    repo.write_json(EXCEPTIONS, [])
    repo.commit()
    _assert_passed(*repo.gate())
    return repo


def _assert_passed(code: int, report: dict) -> None:
    assert (code, report["passed"]) == (0, True), report


def _problems(report: dict, code: str, **fields: str) -> list[dict]:
    return [
        problem for problem in report["problems"]
        if problem["code"] == code and all(problem.get(key) == value for key, value in fields.items())
    ]


def _exception(entry: dict, days: int) -> dict:
    expires_on = (date.today() + timedelta(days=days)).isoformat()
    return {**entry, "wp": "WP-TEST", "reason": "synthetic", "expires_on": expires_on}


def _repository_entries(relative: str) -> list[dict]:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def _parse(path: Path) -> ast.Module:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        return ast.parse(path.read_bytes(), filename=str(path))


def _git_repository(*args: str) -> str:
    done = _run(["git", "-C", str(ROOT), *args], ROOT)
    assert done.returncode == 0, done.stderr
    return done.stdout


def _is_test_file(relative: str) -> bool:
    parts = relative.split("/")
    return "tests" in parts[:-1] or parts[-1].startswith("test_") or parts[-1] == "conftest.py"


def _scripts_names() -> set[str]:
    scripts = ROOT / "scripts"
    names = {path.stem for path in scripts.glob("*.py") if path.stem != "__init__"}
    names |= {path.name for path in scripts.iterdir() if path.is_dir() and (path / "__init__.py").is_file()}
    return names | {"scripts"}


def _is_sys_path(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Attribute) and node.attr == "path"
        and isinstance(node.value, ast.Name) and node.value.id == "sys"
    )


def _imported_modules(node: ast.AST) -> list[str]:
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
        return [node.module]
    return []


def _sys_path_changes(node: ast.AST) -> bool:
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        if node.func.attr in SYS_PATH_MUTATORS and _is_sys_path(node.func.value):
            return True
    if isinstance(node, ast.Assign):
        targets = node.targets
    elif isinstance(node, (ast.AugAssign, ast.AnnAssign)):
        targets = [node.target]
    else:
        return False
    return any(_is_sys_path(target) or (isinstance(target, ast.Subscript) and _is_sys_path(target.value)) for target in targets)


def _production_offenders() -> list[str]:
    names = _scripts_names()
    listed = _git_repository("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*.py")
    offenders = []
    for relative in sorted({path for path in listed.split("\0") if path}):
        if "/" not in relative or relative.startswith("scripts/") or _is_test_file(relative):
            continue
        path = ROOT / relative
        if not path.is_file():
            continue
        for node in ast.walk(_parse(path)):
            if any(module.split(".")[0] in names for module in _imported_modules(node)):
                offenders.append(f"{relative}:{node.lineno} imports scripts")
            if _sys_path_changes(node):
                offenders.append(f"{relative}:{node.lineno} changes sys.path")
    return offenders


def _string_scope_keys(tree: ast.Module) -> int:
    count = 0
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
        if name not in FIELD_CALLS:
            continue
        targets = node.args[:1] + [keyword.value for keyword in node.keywords if keyword.arg == "to"]
        if any(isinstance(target, ast.Constant) and target.value == "bug_metrics.JiraScopeConfig" for target in targets):
            count += 1
    return count


def _baseline_versions() -> list[str]:
    log = _git_repository("--no-replace-objects", "log", "--first-parent", "--format=%H", "--", BASELINE)
    versions = [_git_repository("show", f"{sha}:{BASELINE}") for sha in reversed(log.split())]
    working = ROOT / BASELINE
    if working.is_file():
        versions.append(working.read_text(encoding="utf-8"))
    return versions


@pytest.mark.xfail(reason="enforce-dashboard-module-boundaries EXP-1")
def test_exp1_new_private_import_fails_gate(tmp_path):
    repo = _fixture(tmp_path)
    repo.write("beta/impl.py", PRIVATE_IMPORT)

    code, report = repo.gate()

    assert code == 1
    assert report["passed"] is False
    assert _problems(report, "new_violation", **PRIVATE)


@pytest.mark.xfail(reason="enforce-dashboard-module-boundaries EXP-2")
def test_exp2_combined_gate_and_write_baseline_refused(tmp_path):
    repo = _fixture(tmp_path)
    repo.write("beta/impl.py", PRIVATE_IMPORT)
    before = repo.read_bytes(BASELINE)

    code, _ = repo.gate()
    assert code == 1
    assert repo.read_bytes(BASELINE) == before

    combined = repo.run("--gate", "--write-baseline", "--base-ref", "main", "--output", repo.fresh_output())
    assert combined == 2
    assert repo.read_bytes(BASELINE) == before
    assert repo.run("--base-ref", "main") == 2
    assert repo.read_bytes(BASELINE) == before


@pytest.mark.xfail(reason="enforce-dashboard-module-boundaries EXP-3")
def test_exp3_exception_expiry_decides_new_violation(tmp_path):
    repo = _fixture(tmp_path)
    repo.write("beta/impl.py", PRIVATE_IMPORT)

    allow_new = repo.run("--gate", "--base-ref", "main", "--output", repo.fresh_output(), "--allow-new", "beta")
    assert allow_new != 0

    repo.write_json(EXCEPTIONS, [_exception(PRIVATE, -1)])
    code, report = repo.gate()
    assert code == 1
    assert _problems(report, "exception_expired")
    assert _problems(report, "new_violation", **PRIVATE)

    repo.write_json(EXCEPTIONS, [_exception(PRIVATE, 30)])
    _assert_passed(*repo.gate())


@pytest.mark.xfail(reason="enforce-dashboard-module-boundaries EXP-4")
def test_exp4_moved_file_needs_registered_rename(tmp_path):
    repo = _fixture(tmp_path, legacy=True)
    repo.git("mv", "beta/legacy.py", "beta/moved.py")
    moved = {**LEGACY, "path": "beta/moved.py"}
    rename = ("--rename", "beta/legacy.py=beta/moved.py")

    code, report = repo.gate()
    assert code == 1
    assert _problems(report, "new_violation", path="beta/moved.py")
    assert _problems(report, "stale_baseline")

    before = repo.read_bytes(BASELINE)
    assert repo.write_baseline() == 2
    assert repo.read_bytes(BASELINE) == before

    assert repo.write_baseline(*rename) == 0
    assert json.loads(repo.read_bytes(BASELINE)) == [moved]
    _assert_passed(*repo.gate(*rename))

    code, report = repo.gate()
    assert code == 1
    assert _problems(report, "baseline_widened")

    wrong = repo.run("--gate", "--base-ref", "main", "--output", repo.fresh_output(), "--rename", "beta/api.py=beta/moved.py")
    assert wrong == 2


@pytest.mark.xfail(reason="enforce-dashboard-module-boundaries EXP-5")
def test_exp5_widened_baseline_rejected(tmp_path):
    repo = _fixture(tmp_path)
    repo.write("beta/impl.py", PRIVATE_IMPORT)
    original = repo.read_bytes(BASELINE)

    repo.write(BASELINE, _baseline_text([PRIVATE]))
    code, report = repo.gate()
    assert code == 1
    assert _problems(report, "baseline_widened")

    repo.write_bytes(BASELINE, original)
    assert repo.write_baseline() == 2
    assert repo.read_bytes(BASELINE) == original


@pytest.mark.xfail(reason="enforce-dashboard-module-boundaries EXP-6")
def test_exp6_relaxed_config_needs_exception(tmp_path):
    repo = _fixture(tmp_path)

    repo.write_json(CONFIG, _config(beta=["alpha", "gamma"], gamma=["alpha"]))
    code, report = repo.gate()
    assert code == 1
    assert _problems(report, "config_relaxed", target="allow:beta->gamma")

    relaxed = {"path": CONFIG, "rule": "config_relaxed", "target": "allow:beta->gamma"}
    repo.write_json(EXCEPTIONS, [_exception(relaxed, 30)])
    _assert_passed(*repo.gate())

    repo.write_json(EXCEPTIONS, [])
    repo.write_json(CONFIG, _config(beta=["alpha"], gamma=[]))
    _assert_passed(*repo.gate())


@pytest.mark.xfail(reason="enforce-dashboard-module-boundaries EXP-7")
def test_exp7_production_modules_cannot_import_scripts(tmp_path):
    config_bytes = (ROOT / CONFIG).read_bytes()
    groups = json.loads(config_bytes)["groups"]
    assert {name for name in groups if "." not in name} - {"tooling"} == set(PROBES)

    repo = SyntheticRepo(tmp_path)
    repo.write_bytes(CONFIG, config_bytes)
    repo.write(BASELINE, "[]\n")
    repo.write_json(EXCEPTIONS, [])
    repo.write("scripts/helper.py", "X = 1\n")
    repo.commit()
    _assert_passed(*repo.gate())

    for probe in PROBES.values():
        repo.write(probe, "from scripts.helper import X\n")
    code, report = repo.gate()
    assert code == 1
    for group, probe in PROBES.items():
        assert _problems(report, "new_violation", path=probe, target="scripts/helper.py"), probe
        sources = {item["source_group"].split(".")[0] for item in report["violations"] if item["path"] == probe}
        assert sources == {group}, probe

    assert not [entry for entry in _repository_entries(BASELINE) if entry["target"].startswith("scripts/")]
    offenders = _production_offenders()
    assert offenders == [], offenders


@pytest.mark.xfail(reason="enforce-dashboard-module-boundaries EXP-8")
def test_exp8_scope_config_foreign_keys_use_string_reference(django_db_blocker):
    from django.core.management import call_command

    tree = _parse(ROOT / "jira_history" / "models.py")
    imported = [module for node in ast.walk(tree) for module in _imported_modules(node)]
    relative = [node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.level and node.module]
    assert not [module for module in imported + relative if module.split(".")[0] == "bug_metrics"]
    assert not [node for node in ast.walk(tree) if isinstance(node, ast.Name) and node.id == "JiraScopeConfig"]
    assert _string_scope_keys(tree) >= 3

    stdout = StringIO()
    with django_db_blocker.unblock():
        try:
            call_command("makemigrations", "jira_history", "bug_metrics", check=True, dry_run=True, stdout=stdout)
        except SystemExit as exit_error:
            pytest.fail(f"makemigrations reported changes ({exit_error.code}): {stdout.getvalue()}")

    assert not [
        entry for entry in _repository_entries(BASELINE)
        if entry["path"] == "jira_history/models.py" and entry["target"] == "bug_metrics/models.py"
    ]


@pytest.mark.xfail(reason="enforce-dashboard-module-boundaries EXP-9")
def test_exp9_repository_passes_gate_and_baseline_never_grows(tmp_path):
    output = tmp_path / "repository.json"
    done = _run([
        sys.executable, "-I", str(GATE), "--root", str(ROOT), "--gate", "--base-ref", "HEAD", "--output", str(output),
    ], ROOT)
    assert done.returncode == 0, done.stdout + done.stderr
    assert json.loads(output.read_text(encoding="utf-8"))["passed"] is True

    counts = [len(json.loads(text)) for text in _baseline_versions()]
    assert counts, "the baseline has no version"
    assert all(older >= newer for older, newer in zip(counts, counts[1:])), counts


@pytest.mark.xfail(reason="enforce-dashboard-module-boundaries EXP-10")
def test_exp10_cleared_module_edges_stay_cleared():
    for relative in (BASELINE, EXCEPTIONS):
        entries = _repository_entries(relative)
        assert not [entry for entry in entries if entry["path"].startswith("ui_web/")], relative
        assert not [
            entry for entry in entries
            if entry["path"].startswith("bug_metrics/app/api/") and entry["target"] in DOWNSTREAM_MODELS
        ], relative
