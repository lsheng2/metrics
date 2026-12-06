import hashlib
import importlib.util
import json
import marshal
from pathlib import Path
import stat
import sys
import zipfile

import pytest

from scripts.validation.frozen_source_inputs import verify_source_tree


ENTRY = "ai_host/tests/serve_test_entry.py"
COLLECTOR = "service_lifecycle_engine/_entry_facts.py"


def inputs(tmp_path, *, member=ENTRY, admitted=False):
    archive = tmp_path / "source.zip"
    entry_bytes = b"raise AssertionError('candidate entry must not execute in construction')\n"
    collector = b"def _collect(entry, directory):\n    return _read_closure(directory)\n"
    with zipfile.ZipFile(archive, "x") as output:
        output.writestr(member, entry_bytes)
        output.writestr(COLLECTOR, collector)
    actor = tmp_path / "actor.exe"
    actor.write_bytes(b"synthetic actor, never executed")
    primary = tmp_path / "primary.json"
    primary.write_text(json.dumps({
        "schema_version": 1, "profile_id": "windows-isolated-serve-v1",
        "platform": "win32", "python_version": [3, 13, 10],
        "executable_sha256": hashlib.sha256(actor.read_bytes()).hexdigest(),
        "bootstrap_files": {"python.exe": "a" * 64},
        "entry_files": {str(tmp_path / ("serve_test_entry.py" if admitted else "manage.py")): "b" * 64},
    }), encoding="utf-8")
    paths = (archive, actor, primary, Path(sys.executable))
    expected = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    return {
        "archive": archive, "destination": tmp_path / "candidate",
        "primary_profile": primary, "actor_python": actor,
        "wrapper_python": Path(sys.executable), "expected_hashes": expected,
    }, entry_bytes, collector


def build(values):
    from scripts.validation.host_observation_candidate import prepare_candidate
    return prepare_candidate(**values)


def test_builder_preserves_entry_and_freezes_caches_without_importing_candidate(tmp_path):
    values, entry_bytes, collector = inputs(tmp_path)
    manifest_path = build(values)
    manifest = json.loads(manifest_path.read_bytes())
    source = values["destination"] / "source"
    assert (source / ENTRY).read_bytes() == entry_bytes
    instrumented = (source / COLLECTOR).read_bytes()
    assert instrumented != collector
    assert instrumented.index(b'diagnostic_observation_only') < instrumented.index(b"_read_closure")
    assert (source / "ops/entry/windows-isolated-serve-v1.json").read_bytes() == values["primary_profile"].read_bytes()
    assert not (source / "ops/entry/windows-startup-closure-v1.json").exists()
    assert manifest["argv"] == [
        str(values["actor_python"]), "-I", str(source / ENTRY),
        str(values["destination"] / "run-once/temp"), "0",
        str(values["destination"] / "run-once/stop.flag"),
    ]
    assert manifest["qualification_passed"] is False
    assert manifest["prebound_cache_files"] == 2
    for cache in source.rglob("*.pyc"):
        code = marshal.loads(cache.read_bytes()[16:])
        assert code.co_filename == importlib.util.source_from_cache(str(cache))
    assert verify_source_tree(source, manifest["bindings"]) == 5
    approval = json.loads((values["destination"] / "approval.json").read_bytes())
    assert approval["approved"] is False
    assert approval["manifest_sha256"] == hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    assert not (values["destination"] / "run-once").exists()


@pytest.mark.parametrize("fault", ["wrong-hash", "existing-destination", "admitted-entry", "unsafe-member"])
def test_builder_refuses_invalid_inputs_before_creating_candidate(tmp_path, fault):
    values, _, _ = inputs(
        tmp_path, member="../escape.py" if fault == "unsafe-member" else ENTRY,
        admitted=fault == "admitted-entry",
    )
    if fault == "wrong-hash":
        values["expected_hashes"][str(values["archive"])] = "0" * 64
    elif fault == "existing-destination":
        values["destination"].mkdir()
        (values["destination"] / "keep").write_bytes(b"unrelated existing work")
    with pytest.raises(ValueError):
        build(values)
    if fault == "existing-destination":
        assert (values["destination"] / "keep").read_bytes() == b"unrelated existing work"
    else:
        assert not values["destination"].exists()
    assert not (tmp_path / "escape.py").exists()


@pytest.mark.parametrize("fault", ["extra-cache", "missing-cache", "changed-cache", "writable-cache"])
def test_existing_closed_guard_rejects_cache_drift_after_construction(tmp_path, fault):
    values, _, _ = inputs(tmp_path)
    manifest = json.loads(build(values).read_bytes())
    source = values["destination"] / "source"
    cache = next(source.rglob("*.pyc"))
    if fault == "extra-cache":
        (cache.parent / "unbound.cpython-313.pyc").write_bytes(b"unexpected")
    else:
        cache.chmod(stat.S_IREAD | stat.S_IWRITE)
        if fault == "missing-cache":
            cache.unlink()
        elif fault == "changed-cache":
            cache.write_bytes(b"changed")
            cache.chmod(stat.S_IREAD)
    with pytest.raises(ValueError):
        verify_source_tree(source, manifest["bindings"])


@pytest.mark.parametrize("fault", ["admitted-entry", "cache-directory", "cache-suffix", "dotenv"])
def test_windows_case_aliases_cannot_bypass_input_refusals(tmp_path, fault):
    values, _, _ = inputs(tmp_path)
    if fault == "admitted-entry":
        path = values["primary_profile"]
        profile = json.loads(path.read_bytes())
        profile["entry_files"] = {str(tmp_path / "SERVE_TEST_ENTRY.PY"): "b" * 64}
        path.write_text(json.dumps(profile), encoding="utf-8")
    else:
        path = values["archive"]
        name = {
            "cache-directory": "__PYCACHE__/unexpected.bin",
            "cache-suffix": "entry.PYC",
            "dotenv": ".ENV",
        }[fault]
        with zipfile.ZipFile(path, "a") as archive:
            archive.writestr(name, b"synthetic forbidden input")
    values["expected_hashes"][str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(ValueError):
        build(values)
    assert not values["destination"].exists()


def test_changed_input_during_compile_cannot_publish_approval(tmp_path, monkeypatch):
    from scripts.validation import host_observation_candidate as builder

    values, _, _ = inputs(tmp_path)
    original = builder.py_compile.compile

    def drift(*args, **kwargs):
        result = original(*args, **kwargs)
        values["primary_profile"].write_bytes(values["primary_profile"].read_bytes() + b"\n")
        return result

    monkeypatch.setattr(builder.py_compile, "compile", drift)
    with pytest.raises(ValueError):
        build(values)
    assert not (values["destination"] / "approval.json").exists()


def test_generated_synthetic_collector_publishes_refusal_before_closure(tmp_path):
    values, _, _ = inputs(tmp_path)
    manifest = json.loads(build(values).read_bytes())
    diagnostic = Path(manifest["diagnostic_output"])
    diagnostic.parent.mkdir()

    def no_closure(*args):
        raise AssertionError("Diagnostic must stop before closure or application admission")

    namespace = {
        "Path": Path, "json": json, "EntryProofError": RuntimeError,
        "_runtime_inputs": lambda entry: {"entry_frames": []},
        "_read_closure": no_closure,
    }
    collector = values["destination"] / "source" / COLLECTOR
    exec(compile(collector.read_bytes(), str(collector), "exec"), namespace)
    with pytest.raises(RuntimeError, match="^diagnostic_observation_only$"):
        namespace["_collect"](values["destination"] / "source" / ENTRY, diagnostic.parent)
    assert json.loads(diagnostic.read_bytes()) == {
        "qualification_passed": False, "runtime": {"entry_frames": []},
    }
