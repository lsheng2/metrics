"""Rule model, ownership claims and import scan for scripts/check_module_boundaries.py."""

from __future__ import annotations

import ast
import re
import warnings
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

CONFIG_PATH = ".github/module-boundaries.json"
BASELINE_PATH = ".github/module-boundaries.baseline.json"
EXCEPTIONS_PATH = ".github/module-boundaries.exceptions.json"
SCHEMA_VERSION = 1
ENTRY_KEYS = ("path", "rule", "target")
VIOLATION_RULES = frozenset({"unclaimed", "ambiguous_claim", "unparseable", "not_allowed", "not_public"})
EXCEPTION_RULES = VIOLATION_RULES | {"config_relaxed"}
TOP_KEYS = ("schema_version", "roots", "exclude", "roles", "checks", "groups")
GROUP_FIELDS = ("files", "tests", "allow", "public")
EXCEPTION_KEYS = (*ENTRY_KEYS, "wp", "reason", "expires_on")
GROUP_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*\Z")
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
GLOB_TOKENS = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}
AMBIGUOUS = ("", "ambiguous")


class InputError(ValueError):
    """An invalid invocation or rule file: the gate exits 2 and writes nothing."""


def glob_regex(pattern: str) -> re.Pattern[str]:
    parts = re.split(r"(\*\*/|\*\*|\*|\?)", pattern)
    return re.compile("".join(GLOB_TOKENS.get(part, re.escape(part)) for part in parts) + r"\Z")


def specificity(pattern: str) -> tuple[int, int]:
    # The longest literal prefix wins; ties fall back to the total literal length.
    wild = [pattern.index(char) for char in "*?" if char in pattern]
    return (min(wild) if wild else len(pattern), sum(char not in "*?" for char in pattern))


def group_matches(pattern: str, name: str) -> bool:
    if pattern == "*":
        return "." not in name
    if pattern.endswith(".*"):
        return name == pattern[:-2] or name.startswith(pattern[:-1])
    return name == pattern


def top(name: str) -> str:
    return name.split(".", 1)[0]


def module_of(path: str) -> str:
    parts = path[:-3].split("/")
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


@dataclass(frozen=True, slots=True)
class Config:
    roots: tuple[str, ...]
    exclude: tuple[str, ...]
    composition: tuple[str, ...]
    test_edges: bool
    groups: dict[str, dict[str, tuple[str, ...]]]
    exclude_rx: tuple[re.Pattern[str], ...]
    composition_rx: tuple[re.Pattern[str], ...]
    public_rx: dict[str, tuple[re.Pattern[str], ...]]
    claims: tuple[tuple[re.Pattern[str], tuple[int, int], str, str], ...]

    def scanned(self, path: str) -> bool:
        under = any(root == "." or path.startswith(root.rstrip("/") + "/") for root in self.roots)
        return under and not any(regex.match(path) for regex in self.exclude_rx)

    def claim(self, path: str) -> tuple[str, str] | None:
        hits = [(rank, name, kind) for regex, rank, name, kind in self.claims if regex.match(path)]
        if not hits:
            return None
        best = max(rank for rank, _, _ in hits)
        winners = {(name, kind) for rank, name, kind in hits if rank == best}
        return winners.pop() if len(winners) == 1 else AMBIGUOUS

    def is_composition(self, path: str) -> bool:
        return any(regex.match(path) for regex in self.composition_rx)

    def edge_rule(self, group: str, target_group: str, target: str) -> str | None:
        if top(group) != top(target_group):
            group, target_group = top(group), top(target_group)
        if not any(group_matches(pattern, target_group) for pattern in self.groups[group]["allow"]):
            return "not_allowed"
        if not any(regex.match(target) for regex in self.public_rx[target_group]):
            return "not_public"
        return None


@dataclass(frozen=True, slots=True)
class BoundaryException:
    key: tuple[str, str, str]
    wp: str
    reason: str
    expires_on: date


def _exact_keys(value: object, keys: tuple[str, ...], where: str) -> dict:
    if not isinstance(value, dict):
        raise InputError(f"{where} must be a JSON object")
    unknown, missing = sorted(set(value) - set(keys)), sorted(set(keys) - set(value))
    if unknown or missing:
        raise InputError(f"{where}: unknown keys {unknown}, missing keys {missing}")
    return value


def _strings(value: object, where: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise InputError(f"{where} must be a list of non-empty strings")
    return tuple(value)


def allow_cycles(groups: dict[str, dict[str, tuple[str, ...]]]) -> list[list[str]]:
    # Wildcard allows ("*", "x.*") mark entry or composition style groups, not layering edges.
    names = sorted(name for name in groups if "." not in name)
    edges = {
        name: sorted({
            other for pattern in groups[name]["allow"] if pattern != "*" and not pattern.endswith(".*")
            for other in names if other != name and group_matches(pattern, other)
        })
        for name in names
    }
    cycles: list[list[str]] = []
    state: dict[str, int] = {}

    def visit(node: str, stack: list[str]) -> None:
        state[node] = 1
        for successor in edges[node]:
            if state.get(successor) == 1:
                cycles.append(stack[stack.index(successor):] + [successor])
            elif not state.get(successor):
                visit(successor, stack + [successor])
        state[node] = 2

    for name in names:
        if not state.get(name):
            visit(name, [name])
    return cycles


def parse_config(data: object) -> Config:
    data = _exact_keys(data, TOP_KEYS, "config")
    version = data["schema_version"]
    if type(version) is not int or version != SCHEMA_VERSION:
        raise InputError(f"config schema_version must be {SCHEMA_VERSION}")
    roots = _strings(data["roots"], "config roots")
    if not roots:
        raise InputError("config roots must not be empty")
    exclude = _strings(data["exclude"], "config exclude")
    composition = _strings(_exact_keys(data["roles"], ("composition",), "config roles")["composition"],
                           "config roles.composition")
    test_edges = _exact_keys(data["checks"], ("test_edges",), "config checks")["test_edges"]
    if type(test_edges) is not bool:
        raise InputError("config checks.test_edges must be a boolean")
    if not isinstance(data["groups"], dict) or not data["groups"]:
        raise InputError("config groups must be a non-empty JSON object")
    groups = {}
    for name, spec in data["groups"].items():
        if not GROUP_NAME.match(name):
            raise InputError(f"invalid group name {name!r}")
        spec = _exact_keys(spec, GROUP_FIELDS, f"group {name}")
        groups[name] = {field: _strings(spec[field], f"group {name} {field}") for field in GROUP_FIELDS}
    for name, spec in groups.items():
        if "." in name and name.rsplit(".", 1)[0] not in groups:
            raise InputError(f"group {name} has no parent group")
        for target in spec["allow"]:
            if not any(group_matches(target, other) for other in groups):
                raise InputError(f"group {name} allows unknown group {target}")
    cycles = allow_cycles(groups)
    if cycles:
        raise InputError(f"top-level allow graph has cycles: {cycles}")
    return Config(
        roots=roots, exclude=exclude, composition=composition, test_edges=test_edges, groups=groups,
        exclude_rx=tuple(map(glob_regex, exclude)), composition_rx=tuple(map(glob_regex, composition)),
        public_rx={name: tuple(map(glob_regex, spec["public"])) for name, spec in groups.items()},
        claims=tuple(
            (glob_regex(pattern), specificity(pattern), name, kind)
            for name, spec in groups.items() for kind in ("files", "tests") for pattern in spec[kind]
        ),
    )


def _entry_key(entry: dict, where: str, rules: frozenset[str]) -> tuple[str, str, str]:
    if not all(isinstance(entry[key], str) for key in ENTRY_KEYS) or not entry["path"]:
        raise InputError(f"{where} needs a non-empty string path and string rule and target")
    if entry["rule"] not in rules:
        raise InputError(f"{where} has unknown rule {entry['rule']!r}")
    return entry["path"], entry["rule"], entry["target"]


def parse_baseline(data: object) -> list[tuple[str, str, str]]:
    if not isinstance(data, list):
        raise InputError("baseline must be a JSON array")
    return [
        _entry_key(_exact_keys(entry, ENTRY_KEYS, f"baseline entry {index}"), f"baseline entry {index}", VIOLATION_RULES)
        for index, entry in enumerate(data)
    ]


def parse_exceptions(data: object) -> list[BoundaryException]:
    if not isinstance(data, list):
        raise InputError("exceptions must be a JSON array")
    parsed = []
    for index, entry in enumerate(data):
        where = f"exception entry {index}"
        key = _entry_key(_exact_keys(entry, EXCEPTION_KEYS, where), where, EXCEPTION_RULES)
        if not all(isinstance(entry[field], str) and entry[field].strip() for field in ("wp", "reason")):
            raise InputError(f"{where} needs a non-empty wp and reason")
        expires = entry["expires_on"]
        try:
            if not isinstance(expires, str) or not ISO_DATE.match(expires):
                raise ValueError("expected YYYY-MM-DD")
            expires_on = date.fromisoformat(expires)
        except ValueError as error:
            raise InputError(f"{where} has an invalid expires_on: {error}") from error
        parsed.append(BoundaryException(key, entry["wp"], entry["reason"], expires_on))
    return parsed


def relaxations(old: Config, new: Config) -> list[tuple[str, str]]:
    """Return (key, detail) for each way the new config admits more than the old one."""
    found: list[tuple[str, str]] = []

    def added(prefix: str, before: tuple[str, ...], after: tuple[str, ...], label: str) -> None:
        found.extend((f"{prefix}:{pattern}", f"added {label}") for pattern in set(after) - set(before))

    added("exclude", old.exclude, new.exclude, "exclude pattern")
    added("composition", old.composition, new.composition, "composition pattern")
    found.extend((f"root:{root}", "removed root") for root in set(old.roots) - set(new.roots))
    if old.test_edges and not new.test_edges:
        found.append(("check:test_edges", "disabled test edge checks"))
    empty = dict.fromkeys(GROUP_FIELDS, ())
    for name in set(old.groups) | set(new.groups):
        before, after = old.groups.get(name, empty), new.groups.get(name, empty)
        added(f"tests:{name}", before["tests"], after["tests"], "tests pattern")
        added(f"public:{name}", before["public"], after["public"], "public pattern")
        found.extend(
            (f"files:{name}:{pattern}", "added files pattern" if pattern in after["files"] else "removed files pattern")
            for pattern in set(before["files"]) ^ set(after["files"])
        )
        found.extend(
            (f"allow:{name}->{target}", "added allow target")
            for target in set(after["allow"]) - set(before["allow"])
            if not ("*" in before["allow"] and "." not in target)
        )
    return sorted(found)


def parse_source(data: bytes, path: str) -> ast.Module:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        return ast.parse(data.decode("utf-8-sig"), filename=path)


def absolute_module(node: ast.ImportFrom, path: str) -> str:
    if not node.level:
        return node.module or ""
    package = module_of(path).split(".")
    if not path.endswith("__init__.py"):
        package = package[:-1]
    package = package[:max(0, len(package) - node.level + 1)]
    return ".".join([*package, *([node.module] if node.module else [])])


def imported_modules(node: ast.AST, path: str, index: dict[str, str]) -> list[str]:
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    if not isinstance(node, ast.ImportFrom):
        return []
    base = absolute_module(node, path)
    modules = []
    for alias in node.names:
        full = f"{base}.{alias.name}".strip(".")
        modules.append(full if full in index else base)
    return modules


def resolve(module: str, index: dict[str, str]) -> str | None:
    """Resolve an imported module to the longest indexed module that contains it."""
    parts = module.split(".") if module else []
    for size in range(len(parts), 0, -1):
        found = index.get(".".join(parts[:size]))
        if found:
            return found
    return None


def violation(path: str, line: int, rule: str, target: str, source_group: str, target_group: str) -> dict:
    return {
        "path": path, "line": line, "rule": rule, "target": target,
        "source_group": source_group, "target_group": target_group,
    }


def find_violations(config: Config, paths: list[str], read: Callable[[str], bytes]) -> list[dict]:
    index = {module_of(path): path for path in paths}
    claims: dict[str, tuple[str, str]] = {}
    found = []
    for path in paths:
        claim = config.claim(path)
        if claim is None or claim is AMBIGUOUS:
            found.append(violation(path, 0, "unclaimed" if claim is None else "ambiguous_claim", "", "", ""))
        else:
            claims[path] = claim
    for path, (group, kind) in claims.items():
        try:
            tree = parse_source(read(path), path)
        except (SyntaxError, ValueError) as error:
            found.append(violation(path, getattr(error, "lineno", 0) or 0, "unparseable", "", group, ""))
            continue
        if config.is_composition(path) or (kind == "tests" and not config.test_edges):
            continue
        for node in ast.walk(tree):
            seen = set()
            for module in imported_modules(node, path, index):
                target = resolve(module, index)
                if target is None or target == path or target in seen or target not in claims:
                    continue
                seen.add(target)
                target_group = claims[target][0]
                rule = None if target_group == group else config.edge_rule(group, target_group, target)
                if rule:
                    found.append(violation(path, node.lineno, rule, target, group, target_group))
    return found
