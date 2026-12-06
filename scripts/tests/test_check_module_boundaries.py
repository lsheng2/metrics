"""Focused tests for the module boundary gate (scripts/check_module_boundaries.py)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections import Counter
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path

import pytest

from scripts import check_module_boundaries as gate
from scripts import module_boundaries_support as support

GATE = Path(__file__).resolve().parents[2] / "scripts" / "check_module_boundaries.py"
CONFIG, BASELINE, EXCEPTIONS = support.CONFIG_PATH, support.BASELINE_PATH, support.EXCEPTIONS_PATH
TODAY = date(2026, 12, 1)
PRIVATE = ("beta/impl.py", "not_public", "alpha/internal.py")


def _group(files, *, tests=(), allow=(), public=()):
    return {"files": list(files), "tests": list(tests), "allow": list(allow), "public": list(public)}


def _config_data(groups, **overrides):
    data = {
        "schema_version": 1, "roots": ["."], "exclude": [], "roles": {"composition": []},
        "checks": {"test_edges": False}, "groups": groups,
    }
    data.update(overrides)
    return data


def _three_groups(**allow):
    return {
        name: _group([f"{name}/**"], tests=[f"{name}/tests/**"], allow=allow.get(name, []), public=[f"{name}/api.py"])
        for name in ("alpha", "beta", "gamma")
    }


def _violations(data, files):
    config = support.parse_config(data)
    encoded = {path: text if isinstance(text, bytes) else text.encode("utf-8") for path, text in files.items()}
    return support.find_violations(config, sorted(encoded), encoded.__getitem__)


def _keys(violations):
    return sorted((item["path"], item["rule"], item["target"]) for item in violations)


def _exception(**overrides):
    entry = {
        "path": PRIVATE[0], "rule": PRIVATE[1], "target": PRIVATE[2],
        "wp": "WP-TEST", "reason": "synthetic", "expires_on": "2026-12-31",
    }
    entry.update(overrides)
    return entry


def _violation(path, target, line=1, rule="not_public"):
    return {
        "path": path, "line": line, "rule": rule, "target": target,
        "source_group": path.split("/")[0], "target_group": target.split("/")[0],
    }


@pytest.mark.parametrize("pattern,matches,misses", [
    ("alpha/**", ["alpha/a.py", "alpha/x/y/z.py"], ["alphabet/a.py", "beta/alpha/a.py"]),
    ("**/tests/**", ["tests/a.py", "ui/tests/a.py", "ui/x/tests/y/a.py"], ["ui/testsx/a.py"]),
    ("*/container.py", ["pm/container.py"], ["container.py", "pm/x/container.py"]),
    ("pm/services/report_*.py", ["pm/services/report_a.py"], ["pm/services/report_a/b.py", "pm/services/xreport_a.py"]),
    ("manage.py", ["manage.py"], ["x/manage.py", "manageXpy"]),
])
def test_glob_regex_follows_the_prototype_translation(pattern, matches, misses):
    regex = support.glob_regex(pattern)
    assert all(regex.match(path) for path in matches)
    assert not any(regex.match(path) for path in misses)


def test_group_matches_star_only_for_top_level_groups():
    assert support.group_matches("*", "alpha")
    assert not support.group_matches("*", "alpha.sub")
    assert support.group_matches("alpha.*", "alpha")
    assert support.group_matches("alpha.*", "alpha.sub.deep")
    assert not support.group_matches("alpha.*", "alphabet")
    assert support.group_matches("alpha", "alpha")
    assert not support.group_matches("alpha", "alpha.sub")


def test_claim_prefers_the_most_specific_pattern_and_flags_ties():
    groups = {
        "app": _group(["app/**"], tests=["app/tests/**"]),
        "app.core": _group(["app/core/*.py"], public=["app/core/*.py"]),
        "left": _group(["shared/*.py"]),
        "right": _group(["shared/*.py"]),
    }
    config = support.parse_config(_config_data(groups))

    assert config.claim("app/views.py") == ("app", "files")
    assert config.claim("app/core/models.py") == ("app.core", "files")
    assert config.claim("app/tests/test_views.py") == ("app", "tests")
    assert config.claim("shared/x.py") is support.AMBIGUOUS
    assert config.claim("other/x.py") is None


def _add(path, value):
    def mutate(data):
        target = data
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value
    return mutate


def _drop(*path):
    def mutate(data):
        target = data
        for key in path[:-1]:
            target = target[key]
        del target[path[-1]]
    return mutate


INVALID_CONFIGS = {
    "unknown-top-level-key": _add(["forbidden_imports"], []),
    "missing-top-level-key": _drop("exclude"),
    "unknown-group-key": _add(["groups", "alpha", "external"], {}),
    "missing-public": _drop("groups", "alpha", "public"),
    "unknown-check": _add(["checks", "private_symbol"], False),
    "unknown-role": _add(["roles", "entry"], []),
    "schema-version": _add(["schema_version"], 2),
    "boolean-schema-version": _add(["schema_version"], True),
    "dotted-without-parent": _add(["groups", "ghost.child"], _group(["ghost/**"])),
    "unknown-allow-target": _add(["groups", "alpha", "allow"], ["delta"]),
    "unknown-allow-prefix": _add(["groups", "alpha", "allow"], ["delta.*"]),
    "top-level-cycle": _add(["groups", "alpha", "allow"], ["gamma"]),
    "pattern-list-is-text": _add(["groups", "alpha", "files"], "alpha/**"),
    "empty-pattern": _add(["groups", "alpha", "files"], [""]),
    "test-edges-text": _add(["checks", "test_edges"], "false"),
    "no-roots": _add(["roots"], []),
    "groups-not-object": _add(["groups"], []),
}


@pytest.mark.parametrize("mutate", INVALID_CONFIGS.values(), ids=INVALID_CONFIGS.keys())
def test_parse_config_rejects_invalid_configs(mutate):
    data = _config_data(_three_groups(beta=["alpha"], gamma=["beta"]))
    support.parse_config(deepcopy(data))
    mutate(data)

    with pytest.raises(support.InputError):
        support.parse_config(data)


def test_parse_config_does_not_count_wildcard_allows_as_cycle_edges():
    data = _config_data(_three_groups(alpha=["*"], beta=["alpha", "gamma.*"], gamma=["beta"]))

    assert set(support.parse_config(data).groups) == {"alpha", "beta", "gamma"}


def test_find_violations_resolves_the_longest_indexed_module():
    files = {
        "alpha/__init__.py": "",
        "alpha/api.py": "",
        "alpha/internal.py": "",
        "alpha/pkg/__init__.py": "",
        "alpha/pkg/deep.py": "",
        "beta/__init__.py": "",
        "beta/api.py": "",
        "beta/one.py": "from alpha.pkg.deep import Thing\n",
        "beta/two.py": "from alpha.pkg import deep\n",
        "beta/three.py": "import alpha.missing.name\n",
        "beta/four.py": "from alpha import api, internal\n",
        "beta/five.py": "import os\nimport django.db\nfrom alpha import *\n",
        "beta/regex.py": 'import re\nPATTERN = "\\d"\nfrom alpha.internal import SECRET\n',
        "beta/pkg/__init__.py": "from .. import one\n",
        "beta/pkg/mod.py": "from ..four import x\nfrom . import helper\n",
        "gamma/impl.py": "from beta.api import VALUE\n",
    }

    assert _keys(_violations(_config_data(_three_groups(beta=["alpha"])), files)) == [
        ("beta/five.py", "not_public", "alpha/__init__.py"),
        ("beta/four.py", "not_public", "alpha/internal.py"),
        ("beta/one.py", "not_public", "alpha/pkg/deep.py"),
        ("beta/regex.py", "not_public", "alpha/internal.py"),
        ("beta/three.py", "not_public", "alpha/__init__.py"),
        ("beta/two.py", "not_public", "alpha/pkg/deep.py"),
        ("gamma/impl.py", "not_allowed", "beta/api.py"),
    ]


def test_find_violations_compares_subgroups_inside_one_top_level_group():
    groups = {
        "alpha": _group(["alpha/**"], public=["alpha/api.py"]),
        "pm": _group([], tests=["pm/tests/**"], allow=["alpha"], public=["pm/api/**"]),
        "pm.reports": _group(["pm/reports/**"], allow=["pm.store"], public=["pm/reports/api.py"]),
        "pm.store": _group(["pm/store/**"], public=["pm/store/api.py"]),
    }
    files = {
        "alpha/api.py": "",
        "alpha/internal.py": "",
        "pm/reports/api.py": "from ..store import api\nfrom ..store.internal import X\n",
        "pm/reports/uses_alpha.py": "from alpha.internal import Y\nfrom alpha import api\n",
        "pm/store/api.py": "from pm.reports import api\n",
        "pm/store/internal.py": "",
    }

    violations = _violations(_config_data(groups), files)

    assert _keys(violations) == [
        ("pm/reports/api.py", "not_public", "pm/store/internal.py"),
        ("pm/reports/uses_alpha.py", "not_public", "alpha/internal.py"),
        ("pm/store/api.py", "not_allowed", "pm/reports/api.py"),
    ]
    store = next(item for item in violations if item["path"] == "pm/store/api.py")
    assert (store["source_group"], store["target_group"], store["line"]) == ("pm.store", "pm.reports", 1)


def test_find_violations_skips_same_group_composition_and_test_edges_unless_enabled():
    files = {
        "alpha/api.py": "",
        "alpha/internal.py": "",
        "alpha/uses_self.py": "from alpha.internal import X\n",
        "beta/container.py": "from alpha.internal import X\n",
        "beta/tests/test_x.py": "from alpha.internal import X\n",
    }
    data = _config_data(_three_groups(beta=["alpha"]), roles={"composition": ["*/container.py"]})

    assert _violations(data, files) == []
    data["checks"]["test_edges"] = True
    assert _keys(_violations(data, files)) == [("beta/tests/test_x.py", "not_public", "alpha/internal.py")]


def test_find_violations_counts_each_statement_once_per_target():
    files = {
        "alpha/api.py": "",
        "alpha/internal.py": "",
        "beta/impl.py": "from alpha.internal import A, B\nimport alpha.internal\n",
    }

    violations = _violations(_config_data(_three_groups(beta=["alpha"])), files)

    assert sorted((item["line"], item["target"]) for item in violations) == [
        (1, "alpha/internal.py"), (2, "alpha/internal.py"),
    ]


def test_find_violations_reports_file_level_rules_with_an_empty_target():
    groups = {"alpha": _group(["alpha/**"]), "left": _group(["shared/*.py"]), "right": _group(["shared/*.py"])}
    files = {
        "alpha/bad_bytes.py": b"\xff",
        "alpha/broken.py": "def broken(:\n",
        "loose.py": "",
        "shared/x.py": "",
    }

    violations = _violations(_config_data(groups), files)

    assert sorted((item["path"], item["line"], item["rule"], item["target"]) for item in violations) == [
        ("alpha/bad_bytes.py", 0, "unparseable", ""),
        ("alpha/broken.py", 1, "unparseable", ""),
        ("loose.py", 0, "unclaimed", ""),
        ("shared/x.py", 0, "ambiguous_claim", ""),
    ]


def test_relaxations_report_every_d8_key_and_ignore_tightening():
    old_data = _config_data(
        {
            "alpha": _group(["alpha/**"], tests=["alpha/tests/**"], public=["alpha/api.py"]),
            "beta": _group(["beta/**"], allow=["alpha"], public=["beta/api.py"]),
            "gamma": _group(["gamma/**"], allow=["*"]),
        },
        roots=["alpha", "beta", "gamma"], exclude=["**/fixtures/**"], roles={"composition": ["*/container.py"]},
        checks={"test_edges": True},
    )
    new_data = deepcopy(old_data)
    new_data["roots"] = ["alpha", "beta"]
    new_data["exclude"].append("**/generated/**")
    new_data["roles"]["composition"].append("beta/wiring.py")
    new_data["checks"]["test_edges"] = False
    alpha, beta, gamma = (new_data["groups"][name] for name in ("alpha", "beta", "gamma"))
    alpha["tests"].append("alpha/checks/**")
    alpha["public"].append("alpha/internal.py")
    alpha["files"].append("shared/**")
    beta["files"] = []
    beta["allow"] = ["alpha", "gamma"]
    gamma["allow"] = ["*", "alpha", "beta.*"]
    new_data["groups"]["delta"] = _group(["delta/**"], public=["delta/api.py"])
    old, new = support.parse_config(old_data), support.parse_config(new_data)

    assert [key for key, _ in support.relaxations(old, new)] == sorted([
        "allow:beta->gamma", "allow:gamma->beta.*", "check:test_edges", "composition:beta/wiring.py",
        "exclude:**/generated/**", "files:alpha:shared/**", "files:beta:beta/**", "files:delta:delta/**",
        "public:alpha:alpha/internal.py", "public:delta:delta/api.py", "root:gamma", "tests:alpha:alpha/checks/**",
    ])
    assert [key for key, _ in support.relaxations(new, old)] == [
        "files:alpha:shared/**", "files:beta:beta/**", "files:delta:delta/**",
    ]
    assert support.relaxations(old, old) == []


MALFORMED_EXCEPTIONS = {
    "missing-field": {key: value for key, value in _exception().items() if key != "wp"},
    "extra-field": {**_exception(), "owner": "someone"},
    "blank-wp": _exception(wp=" "),
    "empty-reason": _exception(reason=""),
    "short-date": _exception(expires_on="2026-2-1"),
    "impossible-date": _exception(expires_on="2026-02-30"),
    "numeric-date": _exception(expires_on=20261231),
    "unknown-rule": _exception(rule="forbidden_import"),
    "empty-path": _exception(path=""),
}


@pytest.mark.parametrize("entry", MALFORMED_EXCEPTIONS.values(), ids=MALFORMED_EXCEPTIONS.keys())
def test_parse_exceptions_rejects_malformed_entries(entry):
    with pytest.raises(support.InputError):
        support.parse_exceptions([entry])


def test_parse_exceptions_and_baseline_accept_only_exact_entries():
    parsed = support.parse_exceptions([_exception()])
    assert (parsed[0].key, parsed[0].expires_on) == (PRIVATE, date(2026, 12, 31))
    assert support.parse_baseline([{"path": "a.py", "rule": "unclaimed", "target": ""}]) == [("a.py", "unclaimed", "")]
    for malformed in (
        {"path": "a.py", "rule": "unclaimed", "target": ""},
        [{"path": "a.py", "rule": "unclaimed", "target": "", "line": 3}],
        [{"path": "a.py", "rule": "config_relaxed", "target": "allow:a->b"}],
        [{"path": "a.py", "rule": "not_public", "target": 7}],
    ):
        with pytest.raises(support.InputError):
            support.parse_baseline(malformed)


def test_evaluate_assigns_statuses_and_sorts_problems():
    violations = [
        _violation("gamma/c.py", "alpha/x.py", 2), _violation("beta/b.py", "alpha/x.py", 7),
        _violation("beta/a.py", "alpha/x.py", 9), _violation("beta/a.py", "alpha/x.py", 3),
    ]
    baseline = [("zeta/z.py", "not_public", "alpha/x.py"), ("beta/a.py", "not_public", "alpha/x.py")]
    exceptions = support.parse_exceptions([_exception(path="gamma/c.py", target="alpha/x.py")])

    statuses, problems = gate.evaluate(violations, baseline, exceptions, Counter(baseline), [], TODAY)

    assert [(item["path"], item["line"], item["status"]) for item in statuses] == [
        ("beta/a.py", 3, "baselined"), ("beta/a.py", 9, "new"), ("beta/b.py", 7, "new"), ("gamma/c.py", 2, "excepted"),
    ]
    assert [(item["code"], item["path"], item["rule"], item["target"]) for item in problems] == [
        ("new_violation", "beta/a.py", "not_public", "alpha/x.py"),
        ("new_violation", "beta/b.py", "not_public", "alpha/x.py"),
        ("stale_baseline", "zeta/z.py", "not_public", "alpha/x.py"),
    ]
    assert all(set(item) == {"code", "path", "rule", "target", "detail"} for item in problems)


def test_evaluate_reports_each_expired_exception_once_and_ignores_it():
    expired = _exception(path="beta/a.py", target="alpha/x.py", expires_on="2026-11-30")
    last_day = _exception(path="gamma/c.py", target="alpha/x.py", expires_on="2026-12-01")
    violations = [
        _violation("beta/a.py", "alpha/x.py", 1), _violation("beta/a.py", "alpha/x.py", 5),
        _violation("gamma/c.py", "alpha/x.py", 2),
    ]

    statuses, problems = gate.evaluate(violations, [], support.parse_exceptions([expired, last_day]), None, [], TODAY)

    assert [item["status"] for item in statuses] == ["new", "new", "excepted"]
    assert [(item["code"], item["path"]) for item in problems] == [
        ("exception_expired", "beta/a.py"), ("new_violation", "beta/a.py"), ("new_violation", "beta/a.py"),
    ]


def test_evaluate_compares_baselines_as_multisets():
    key = ("beta/a.py", "not_public", "alpha/x.py")
    violations = [_violation("beta/a.py", "alpha/x.py", 1), _violation("beta/a.py", "alpha/x.py", 2)]

    _, widened = gate.evaluate(violations, [key, key], [], Counter([key]), [], TODAY)
    _, unchecked = gate.evaluate(violations, [key, key], [], None, [], TODAY)
    _, stale = gate.evaluate(violations, [key, key, key], [], Counter([key, key, key]), [], TODAY)

    assert [item["code"] for item in widened] == ["baseline_widened"]
    assert unchecked == []
    assert [item["code"] for item in stale] == ["stale_baseline"]


def test_evaluate_requires_an_unexpired_exception_for_each_relaxation():
    relaxed = [("allow:beta->gamma", "added allow target"), ("public:alpha:alpha/x.py", "added public pattern")]
    covering = _exception(path=CONFIG, rule="config_relaxed", target="allow:beta->gamma")

    _, problems = gate.evaluate([], [], support.parse_exceptions([covering]), None, relaxed, TODAY)

    assert [(item["code"], item["path"], item["rule"], item["target"]) for item in problems] == [
        ("config_relaxed", CONFIG, "config_relaxed", "public:alpha:alpha/x.py"),
    ]


def test_map_renames_moves_the_path_and_target_of_merge_base_entries():
    entries = [("beta/legacy.py", "not_public", "alpha/old.py"), ("gamma/c.py", "not_allowed", "alpha/old.py"),
               ("x.py", "unclaimed", "")]

    mapped = gate.map_renames(entries, {"beta/legacy.py": "beta/moved.py", "alpha/old.py": "alpha/new.py"})

    assert mapped == Counter([("beta/moved.py", "not_public", "alpha/new.py"),
                              ("gamma/c.py", "not_allowed", "alpha/new.py"), ("x.py", "unclaimed", "")])


def test_baseline_text_writes_one_sorted_entry_per_line():
    keys = Counter([("b.py", "not_public", "a.py"), ("a.py", "unclaimed", ""), ("b.py", "not_public", "a.py")])

    assert gate.baseline_text(Counter()) == "[]\n"
    assert gate.baseline_text(keys) == (
        '[\n{"path": "a.py", "rule": "unclaimed", "target": ""},\n'
        '{"path": "b.py", "rule": "not_public", "target": "a.py"},\n'
        '{"path": "b.py", "rule": "not_public", "target": "a.py"}\n]\n'
    )


class GitRepo:
    def __init__(self, tmp_path: Path) -> None:
        self.tmp = tmp_path
        self.root = tmp_path / "repo"
        self.root.mkdir()
        empty = tmp_path / "empty.gitconfig"
        empty.write_text("", encoding="utf-8")
        self.env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        self.env.update({"GIT_CEILING_DIRECTORIES": str(tmp_path), "GIT_CONFIG_NOSYSTEM": "1",
                         "GIT_CONFIG_GLOBAL": str(empty), "GIT_OPTIONAL_LOCKS": "0"})
        self.outputs = 0
        self.git("init", "-q", "--initial-branch=main")

    def git(self, *args: str) -> None:
        done = subprocess.run(
            ["git", "-c", "user.name=Synthetic", "-c", "user.email=synthetic@example.test",
             "-c", "commit.gpgsign=false", *args],
            cwd=self.root, env=self.env, capture_output=True, encoding="utf-8", check=False,
        )
        assert done.returncode == 0, done.stderr

    def write(self, relative: str, text: str) -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def read(self, relative: str) -> bytes:
        return (self.root / relative).read_bytes()

    def commit(self) -> None:
        self.git("add", "-A")
        self.git("commit", "--no-verify", "-q", "-m", "synthetic")

    def output(self) -> Path:
        self.outputs += 1
        return self.tmp / f"report-{self.outputs}.json"

    def run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-I", "-B", str(GATE), "--root", str(self.root), *args],
            cwd=self.tmp, env=self.env, capture_output=True, encoding="utf-8", check=False,
        )

    def gate(self, *args: str) -> tuple[int, dict]:
        output = self.output()
        done = self.run("--gate", "--base-ref", "main", "--output", str(output), *args)
        assert output.is_file(), done.stderr
        return done.returncode, json.loads(output.read_text(encoding="utf-8"))


def _repo(tmp_path: Path, *, baseline: str | None = "[]\n", **config) -> GitRepo:
    repo = GitRepo(tmp_path)
    repo.write("alpha/api.py", "VALUE = 1\n")
    repo.write("alpha/internal.py", "SECRET = 2\n")
    repo.write("beta/api.py", "from alpha.api import VALUE\n")
    repo.write(CONFIG, json.dumps(_config_data(_three_groups(beta=["alpha"]), **config)))
    repo.write(EXCEPTIONS, "[]\n")
    if baseline is not None:
        repo.write(BASELINE, baseline)
    repo.commit()
    return repo


def test_cli_requires_a_new_json_output_in_gate_mode_only(tmp_path):
    repo = _repo(tmp_path)
    existing = tmp_path / "existing.json"
    existing.write_text("{}", encoding="utf-8")
    refused = tmp_path / "refused.json"

    assert repo.run("--gate", "--base-ref", "main", "--output", str(existing)).returncode == 2
    assert existing.read_text(encoding="utf-8") == "{}"
    assert repo.run("--gate", "--base-ref", "main", "--output", str(tmp_path / "report.txt")).returncode == 2
    assert repo.run("--gate", "--base-ref", "main").returncode == 2
    assert repo.run("--write-baseline", "--base-ref", "main", "--output", str(refused)).returncode == 2
    assert not refused.exists()

    output = repo.output()
    done = repo.run("--gate", "--base-ref", "main", "--output", str(output))
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == {"passed": True, "checked_files": 3, "violations": 0, "output": str(output)}
    report = json.loads(output.read_text(encoding="utf-8"))
    assert set(report) == {"schema_version", "passed", "base", "counts", "violations", "problems"}
    assert report["counts"] == {"checked_files": 3, "violations": 0, "problems": 0}
    assert report["base"]["ref"] == "main" and len(report["base"]["merge_base"]) == 40


MALFORMED_RULE_FILES = {
    "config-json": (CONFIG, "{"),
    "config-unknown-key": (CONFIG, json.dumps({**_config_data(_three_groups(beta=["alpha"])), "external_owners": {}})),
    "baseline-line-number": (BASELINE, '[{"path": "a.py", "line": 1, "rule": "unclaimed", "target": ""}]\n'),
    "exceptions-object": (EXCEPTIONS, "{}\n"),
}


@pytest.mark.parametrize("relative,text", MALFORMED_RULE_FILES.values(), ids=MALFORMED_RULE_FILES.keys())
def test_cli_rejects_malformed_rule_files_without_writing(tmp_path, relative, text):
    repo = _repo(tmp_path)
    repo.write(relative, text)
    before = {name: repo.read(name) for name in (CONFIG, BASELINE, EXCEPTIONS)}

    assert repo.run("--gate", "--base-ref", "main", "--output", str(repo.output())).returncode == 2
    assert repo.run("--write-baseline", "--base-ref", "main").returncode == 2
    assert {name: repo.read(name) for name in (CONFIG, BASELINE, EXCEPTIONS)} == before


def test_cli_rejects_unknown_base_refs_and_invalid_renames(tmp_path):
    repo = _repo(tmp_path)
    repo.git("mv", "beta/api.py", "beta/moved.py")

    def code(*args):
        return repo.run("--gate", "--base-ref", "main", "--output", str(repo.output()), *args).returncode

    assert repo.run("--gate", "--base-ref", "no-such-ref", "--output", str(repo.output())).returncode == 2
    for rename in ("beta/api.py", "beta\\api.py=beta/moved.py", "../api.py=beta/moved.py", "/beta/api.py=beta/moved.py",
                   "alpha/missing.py=beta/moved.py", "alpha/api.py=beta/moved.py", "beta/api.py=alpha/api.py",
                   "beta/api.py=beta/absent.py"):
        assert code("--rename", rename) == 2, rename
    assert code("--rename", "beta/api.py=beta/moved.py", "--rename", "beta/api.py=beta/moved.py") == 2
    assert code("--rename", "beta/api.py=beta/moved.py") == 0


def test_cli_write_baseline_creates_the_first_baseline_then_only_shrinks(tmp_path):
    repo = _repo(tmp_path, baseline=None)
    repo.write(BASELINE, "[]\n")
    repo.write("beta/impl.py", "from alpha.internal import SECRET\n")
    repo.write("gamma/impl.py", "from beta.api import VALUE\n")
    future = (date.today() + timedelta(days=30)).isoformat()
    covering = _exception(path="gamma/impl.py", rule="not_allowed", target="beta/api.py", expires_on=future)
    repo.write(EXCEPTIONS, json.dumps([covering]))

    done = repo.run("--write-baseline", "--base-ref", "main")
    assert done.returncode == 0, done.stderr
    assert json.loads(repo.read(BASELINE)) == [dict(zip(("path", "rule", "target"), PRIVATE))]
    code, report = repo.gate()
    assert (code, report["passed"]) == (0, True), report
    assert sorted(item["status"] for item in report["violations"]) == ["baselined", "excepted"]
    repo.commit()

    repo.write("beta/impl.py", "")
    code, report = repo.gate()
    assert code == 1
    assert [item["code"] for item in report["problems"]] == ["stale_baseline"]
    assert repo.run("--write-baseline", "--base-ref", "main").returncode == 0
    assert repo.read(BASELINE) == b"[]\n"
    assert repo.gate()[0] == 0


def test_cli_scans_git_listed_files_but_not_ignored_excluded_or_deleted_ones(tmp_path):
    repo = _repo(tmp_path, exclude=["**/generated/**"])
    repo.write("beta/gone.py", "from alpha.internal import SECRET\n")
    repo.write(".gitignore", "ignored/\n")
    repo.commit()
    (repo.root / "beta" / "gone.py").unlink()
    repo.write("ignored/hidden.py", "from alpha.internal import SECRET\n")
    repo.write("beta/generated/out.py", "from alpha.internal import SECRET\n")
    repo.write("loose/new.py", "")

    code, report = repo.gate()

    assert code == 1
    assert report["counts"]["checked_files"] == 4
    assert [(item["path"], item["rule"], item["status"]) for item in report["violations"]] == [
        ("loose/new.py", "unclaimed", "new"),
    ]
