from pathlib import Path
import stat

import pytest

from scripts.tests import test_check_module_boundaries as boundaries
from scripts.tests import test_jql_runtime_qualification as qualification
from scripts.tests import test_module_boundaries_acceptance as acceptance


def test_jql_qualification_fixture_keeps_readonly_inputs_unchanged(tmp_path, monkeypatch):
    source = tmp_path / "source"
    vendor = source / "provider_sync" / "out" / "_jql"
    vendor.mkdir(parents=True)
    originals = {
        "manifest.json": b'{"node_tested":"26.13.1"}',
        "parser.cjs": b"synthetic parser; never executed",
        "THIRD-PARTY-LICENSES.txt": b"synthetic notice",
    }
    for name, content in originals.items():
        (vendor / name).write_bytes(content)
        (vendor / name).chmod(stat.S_IREAD)
    monkeypatch.setattr(qualification, "ROOT", source)
    try:
        _, copied = qualification.vendor_root.__wrapped__(tmp_path / "case")
        assert qualification.json.loads((copied / "manifest.json").read_bytes())["node_tested"] == "22.18.0"
        for name in ("parser.cjs", "THIRD-PARTY-LICENSES.txt"):
            (copied / name).write_bytes(originals[name] + b"\nprivate mutation")
        assert {name: (vendor / name).read_bytes() for name in originals} == originals
        assert all(not (vendor / name).stat().st_mode & stat.S_IWRITE for name in originals)
    finally:
        for name in originals:
            (vendor / name).chmod(stat.S_IREAD | stat.S_IWRITE)


@pytest.mark.parametrize("fixture", ["unit", "acceptance"])
def test_module_gate_fixture_does_not_generate_source_bytecode(tmp_path, monkeypatch, fixture):
    root = Path(__file__).resolve().parents[2]
    source = tmp_path / "source"
    files = (
        "scripts/check_module_boundaries.py",
        "scripts/module_boundaries_support.py",
        "scripts/validation/project_full_stack_support.py",
    )
    for relative in files:
        target = source / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((root / relative).read_bytes())
        target.chmod(stat.S_IREAD)
    module = boundaries if fixture == "unit" else acceptance
    monkeypatch.setattr(module, "GATE", source / files[0])
    case = tmp_path / "case"
    case.mkdir()
    try:
        repo = boundaries.GitRepo(case) if fixture == "unit" else acceptance.SyntheticRepo(case)
        result = repo.run("--help")
        assert getattr(result, "returncode", result) == 0, result
        assert not list(source.rglob("__pycache__"))
        assert {str(path.relative_to(source)) for path in source.rglob("*") if path.is_file()} == {
            str(Path(relative)) for relative in files
        }
    finally:
        for relative in files:
            (source / relative).chmod(stat.S_IREAD | stat.S_IWRITE)
