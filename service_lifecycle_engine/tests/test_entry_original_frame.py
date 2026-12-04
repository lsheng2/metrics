"""Actual nested Python frames, synthetic closure/files and raw native IO doubles."""
import ctypes
import hashlib
import json
import marshal
import subprocess
import sys
from types import CodeType, SimpleNamespace

import pytest

from service_lifecycle_engine import EntryProofError, HostObservationScope
from service_lifecycle_engine import _entry_runtime as raw
from service_lifecycle_engine import _host_entry as verifier
from service_lifecycle_engine.tests.test_entry_fact_collection import fixture


@pytest.fixture(autouse=True)
def no_native_work(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("This original-entry test cannot invoke native IO or children")
    monkeypatch.setattr(ctypes, "WinDLL", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)


def exercise(monkeypatch, tmp_path, *, foreign_original, script_argument):
    """Execute A -> chdir(B) -> B, or directly B, inside the existing pytest process."""
    original_dir, target_dir = tmp_path / "A", tmp_path / "B"
    original_dir.mkdir()
    target_dir.mkdir()
    facts, target, inputs, closure, save = fixture(monkeypatch, target_dir)
    source = "def main():\n    capture()\nmain()\n"
    target.write_text(source, encoding="utf-8")
    target_code = compile(source, str(target), "exec")
    main_code = next(code for code in target_code.co_consts if isinstance(code, CodeType))
    source_hash = hashlib.sha256(target.read_bytes()).hexdigest()
    closure["artifacts"][str(target)]["sha256"] = source_hash
    closure["entry_phases"][str(target)] = [{
        "code_sha256": hashlib.sha256(marshal.dumps(main_code, 2)).hexdigest(),
        "offsets": [0, len(main_code.co_code) - 1], "phase": "entry-prelude",
    }]
    original = original_dir / "entry.py" if foreign_original else target
    if foreign_original:
        original.write_text("move()\nexec(inner_code, inner_globals)\n", encoding="utf-8")
    argv = [inputs["executable"], "-I",
            str(original) if script_argument == "absolute" else script_argument, "serve"]
    system = SimpleNamespace(
        modules={}, _getframe=sys._getframe, path=[str(target_dir)],
        executable=inputs["executable"], prefix=str(target_dir),
        base_prefix=inputs["base_prefix"], platform="win32",
        version_info=(3, 13, 10), flags=SimpleNamespace(**inputs["flags"]),
        orig_argv=argv, meta_path=[], path_hooks=[])
    monkeypatch.setattr(raw, "sys", system)
    monkeypatch.setattr(raw.site, "getsitepackages", lambda: [])
    monkeypatch.setattr(raw.native, "images", lambda: (
        inputs["process_image"], inputs["python_dll"], inputs["native_images"]))
    monkeypatch.setattr(raw.native, "command_line", lambda: argv[:])
    monkeypatch.setattr(facts, "_runtime_inputs", raw.runtime_inputs)
    closure["resolutions"][str(target)].update(meta_path=[], path_hooks=[])
    profile = {
        "schema_version": 1, "profile_id": "windows-isolated-serve-v1",
        "platform": "win32", "python_version": [3, 13, 10],
        "executable_sha256": closure["artifacts"][inputs["executable"]]["sha256"],
        "bootstrap_files": {"pyvenv.cfg": closure["artifacts"][inputs["venv_config"]]["sha256"]},
        "entry_files": {str(target): source_hash},
    }
    primary = target_dir / "windows-isolated-serve-v1.json"
    primary.write_text(json.dumps(profile), encoding="utf-8")
    closure["profile_sha256"] = hashlib.sha256(primary.read_bytes()).hexdigest()
    save()
    monkeypatch.setattr(verifier, "_policy_directory", lambda: target_dir)
    monkeypatch.setattr(verifier, "_admission_state", "new")
    native_attempts = []
    observer = object()

    def admit(path):
        native_attempts.append(path)
        return observer

    monkeypatch.setattr(verifier, "_enter_host_observer", admit)
    outcome = {"native_attempts": native_attempts, "error": None}

    def capture():
        outcome["frames"] = [frame[0] for frame in raw.runtime_inputs(target)["entry_frames"]]
        try:
            outcome["observer"] = HostObservationScope.enter(target)
        except EntryProofError as error:
            outcome["error"] = error.code
        outcome["admission_state"] = verifier._admission_state

    target_globals = {"__name__": "__main__", "capture": capture}
    monkeypatch.chdir(original.parent)
    # The pytest driver is not the simulated process entry. Only its global label
    # is temporarily hidden; the A/B frames and sys._getframe walk remain real.
    with monkeypatch.context() as context:
        context.setitem(vars(sys.modules["__main__"]), "__name__", "_pure_test_driver")
        if foreign_original:
            exec(compile(original.read_bytes(), str(original), "exec"), {
                "__name__": "__main__", "move": lambda: monkeypatch.chdir(target_dir),
                "inner_code": target_code, "inner_globals": target_globals,
            })
        else:
            exec(target_code, target_globals)
    return outcome, original, target, observer


@pytest.mark.parametrize("script_argument", ["entry.py", "absolute"])
def test_foreign_original_entry_cannot_be_rebound_by_chdir_and_exec(
        monkeypatch, tmp_path, script_argument):
    outcome, original, target, observer = exercise(
        monkeypatch, tmp_path, foreign_original=True, script_argument=script_argument)
    assert outcome["error"] == "entry_not_direct", outcome
    assert outcome["native_attempts"] == []
    assert outcome["admission_state"] == "new"


def test_raw_observation_retains_foreign_outer_main_frame(monkeypatch, tmp_path):
    outcome, original, target, observer = exercise(
        monkeypatch, tmp_path, foreign_original=True, script_argument="entry.py")
    assert outcome["frames"] == [str(target), str(target), str(original)]


@pytest.mark.parametrize("script_argument", [
    "entry.py", "./entry.py", "../B/entry.py", "absolute",
])
def test_direct_entry_preserves_legal_same_script_frames(monkeypatch, tmp_path, script_argument):
    outcome, original, target, observer = exercise(
        monkeypatch, tmp_path, foreign_original=False, script_argument=script_argument)
    assert outcome["error"] is None, outcome
    assert outcome["observer"] is observer
    assert outcome["native_attempts"] == [target]
    assert outcome["frames"] == [str(target), str(target)]
