from __future__ import annotations

from pathlib import Path
import re

import pytest


ROOT = Path(__file__).resolve().parents[2]
SOURCE_SKILLS = ROOT / ".agents" / "skills"
CLAUDE_SKILLS = ROOT / ".claude" / "skills"


def _files(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }


def test_claude_skill_copies_are_byte_identical_to_agents_source():
    copies = sorted(path for path in CLAUDE_SKILLS.iterdir() if path.is_dir())
    assert copies
    for copy in copies:
        source = _files(SOURCE_SKILLS / copy.name)
        mirrored = _files(copy)
        assert sorted(mirrored) == sorted(source), copy.name
        assert [name for name in source if mirrored[name] != source[name]] == [], copy.name


def test_required_r2_skill_is_present_for_both_clients():
    for root in (SOURCE_SKILLS, CLAUDE_SKILLS):
        assert (root / "r2-change-loop" / "SKILL.md").is_file(), root


def _local_markdown_targets(path: Path) -> set[Path]:
    text = path.read_text(encoding="utf-8")
    targets = re.findall(r"\[[^\]\n]+\]\(([^)\n]+)\)", text)
    targets += re.findall(r"(?m)^@([^\s]+)\s*$", text)
    return {
        (path.parent / target.split("#", 1)[0]).resolve()
        for target in targets
        if not target.startswith(("https:", "http:", "mailto:", "#"))
    }


@pytest.mark.parametrize("entry", ["CLAUDE.md", ".github/copilot-instructions.md"])
def test_client_bootstraps_route_to_shared_agents(entry: str):
    path = ROOT / entry
    if path.exists():
        assert (ROOT / "AGENTS.md").resolve() in _local_markdown_targets(path)


def test_optional_claude_compatibility_entry_uses_a_real_import():
    path = ROOT / "CLAUDE.md"
    if path.exists():
        assert re.search(r"(?m)^@AGENTS\.md\s*$", path.read_text(encoding="utf-8"))


def test_shared_agents_entry_routes_to_single_contract():
    contract = ROOT / "AI_CONTRACT.md"
    assert contract.is_file()
    assert contract.resolve() in _local_markdown_targets(ROOT / "AGENTS.md")
