"""Real collector validation with synthetic filesystem and raw runtime observations."""
from copy import deepcopy
import ctypes
import hashlib
from importlib import import_module
import json
import marshal
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def forbid_native(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Collector tests must not invoke the Windows kernel")
    monkeypatch.setattr(ctypes, "WinDLL", forbidden)


def fixture(monkeypatch, tmp_path):
    subject = import_module("service_lifecycle_engine._entry_facts")
    entry = tmp_path / "entry.py"
    entry.write_text("value = 1\n", encoding="utf-8")
    code = compile(entry.read_bytes(), str(entry), "exec")
    base = tmp_path / "base"
    base.mkdir()
    executable = base / "python.exe"
    executable.write_bytes(b"synthetic executable")
    process_image = tmp_path / "base-python.exe"
    process_image.write_bytes(b"synthetic base interpreter, not the venv redirector")
    dll = tmp_path / "python313.dll"
    dll.write_bytes(b"synthetic DLL")
    config = tmp_path / "pyvenv.cfg"
    config.write_bytes(b"include-system-site-packages = false\n")
    primary = tmp_path / "windows-isolated-serve-v1.json"
    primary.write_bytes(b'{"synthetic":"profile bytes"}')
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    runtime = {
        "platform": "win32", "python_version": [3, 13, 10],
        "prefix": str(tmp_path), "base_prefix": str(base),
        "executable": str(executable), "process_image": str(executable), "python_dll": str(dll),
        "flags": dict.fromkeys(("isolated", "ignore_environment", "no_user_site", "safe_path"), True),
        "original_argv": [str(executable), "-I", str(entry), "serve"],
        "native_argv": [str(executable), "-I", str(entry), "serve"],
        "sys_path": [str(tmp_path)], "meta_path": ["trusted.finder"],
        "path_hooks": ["trusted.hook"], "modules": {},
        "pth_files": [], "customization_files": [],
        "native_images": [str(executable), str(dll)],
        "dll_directories": [], "venv_config": str(config),
        "entry_frames": [(str(entry), code, 2)],
    }
    closure = {
        "schema_version": 1, "profile_sha256": digest(primary),
        "purpose": "qualification", "issuer": "synthetic-owner",
        "approval_reference": "synthetic-review",
        "artifacts": {
            str(path): {"sha256": digest(path), "kind": kind}
            for path, kind in ((entry, "entry"), (executable, "executable"),
                               (process_image, "process-image"),
                               (dll, "python-dll"), (config, "venv"))
        },
        "resolutions": {str(entry): {
            key: deepcopy(runtime[key]) for key in (
                "sys_path", "meta_path", "path_hooks", "modules", "pth_files",
                "customization_files", "native_images", "dll_directories")
        }},
        "entry_phases": {str(entry): [{
            "code_sha256": hashlib.sha256(marshal.dumps(code, 2)).hexdigest(),
            "offsets": [0, 4], "phase": "entry-prelude",
        }]},
    }
    closure["resolutions"][str(entry)].update(
        application_modules=["framework", "host.state"],
        bootstrap_files={"pyvenv.cfg": str(config)})
    sidecar = tmp_path / "windows-startup-closure-v1.json"

    def save():
        sidecar.write_text(json.dumps(closure), encoding="utf-8")

    save()
    monkeypatch.setattr(subject, "_runtime_inputs", lambda path: deepcopy(runtime))
    return subject, entry, runtime, closure, save


def test_real_collector_accepts_bound_raw_inputs(monkeypatch, tmp_path):
    subject, entry, runtime, closure, save = fixture(monkeypatch, tmp_path)
    facts = subject.read_current(entry, tmp_path)
    assert facts["bootstrap_complete"] is True
    assert facts["phase"] == "entry-prelude"
    assert facts["invocation"] == "direct-file"
    assert facts["original_entry_file"] == str(entry)
    assert runtime["process_image"] == runtime["executable"]
    assert facts["bootstrap_files"] == {
        "pyvenv.cfg": closure["artifacts"][runtime["venv_config"]]["sha256"]}


@pytest.mark.parametrize("change,code", [
    ("missing-sidecar", "entry_bootstrap_unknown"),
    ("unlinked-profile", "entry_profile_mismatch"),
    ("unknown-loader", "entry_bootstrap_unknown"),
    ("new-path", "entry_profile_mismatch"),
    ("changed-artifact", "entry_profile_mismatch"),
    ("unknown-frame", "entry_bootstrap_unknown"),
    ("native-argv-drift", "entry_not_direct"),
    ("missing-python-dll", "entry_bootstrap_unknown"),
    ("empty-issuer", "entry_bootstrap_unknown"),
])
def test_partial_unbound_or_changed_evidence_refuses(monkeypatch, tmp_path, change, code):
    subject, entry, runtime, closure, save = fixture(monkeypatch, tmp_path)
    if change == "missing-sidecar":
        (tmp_path / "windows-startup-closure-v1.json").unlink()
    elif change == "unlinked-profile":
        closure["profile_sha256"] = "0" * 64
        save()
    elif change == "unknown-loader":
        runtime["modules"]["unbound"] = {"loader": "custom"}
    elif change == "new-path":
        runtime["sys_path"].insert(0, str(tmp_path / "injected"))
    elif change == "changed-artifact":
        Path(runtime["executable"]).write_bytes(b"changed")
    elif change == "unknown-frame":
        runtime["entry_frames"][0] = (str(entry), compile("other=2", str(entry), "exec"), 2)
    elif change == "native-argv-drift":
        runtime["native_argv"] = ["python.exe", "-c", "embedded"]
    elif change == "missing-python-dll":
        runtime["python_dll"] = None
    else:
        closure["issuer"] = ""
        save()
    api = import_module("service_lifecycle_engine")
    with pytest.raises(api.EntryProofError) as caught:
        subject.read_current(entry, tmp_path)
    assert caught.value.code == code


@pytest.mark.parametrize("late", ["module", "offset"])
def test_actual_late_phase_is_not_bootstrap_drift(monkeypatch, tmp_path, late):
    subject, entry, runtime, closure, save = fixture(monkeypatch, tmp_path)
    if late == "module":
        runtime["modules"]["framework"] = {"loader": "custom"}
    else:
        closure["entry_phases"][str(entry)][0]["phase"] = "application"
        save()
    assert subject.read_current(entry, tmp_path)["phase"] == "application"


def test_namespace_binding_uses_ordered_locations_without_fake_file(monkeypatch, tmp_path):
    subject, entry, runtime, closure, save = fixture(monkeypatch, tmp_path)
    namespace = {"loader": "namespace", "origin": None,
                 "locations": [str(tmp_path / "native")], "cached": None,
                 "code_sha256": None}
    runtime["modules"]["native_namespace"] = deepcopy(namespace)
    closure["resolutions"][str(entry)]["modules"]["native_namespace"] = deepcopy(namespace)
    save()
    assert subject.read_current(entry, tmp_path)["bootstrap_complete"] is True
    runtime["modules"]["native_namespace"]["locations"].append(str(tmp_path / "injected"))
    api = import_module("service_lifecycle_engine")
    with pytest.raises(api.EntryProofError) as caught:
        subject.read_current(entry, tmp_path)
    assert caught.value.code == "entry_profile_mismatch"


def test_customization_is_unknown_not_changed_resolution(monkeypatch, tmp_path):
    subject, entry, runtime, closure, save = fixture(monkeypatch, tmp_path)
    runtime["customization_files"] = [str(tmp_path / "sitecustomize.py")]
    api = import_module("service_lifecycle_engine")
    with pytest.raises(api.EntryProofError) as caught:
        subject.read_current(entry, tmp_path)
    assert caught.value.code == "entry_bootstrap_unknown"


def test_nonisolated_facts_precede_invocation_diagnostics(monkeypatch, tmp_path):
    subject, entry, runtime, closure, save = fixture(monkeypatch, tmp_path)
    runtime["flags"]["isolated"] = False
    runtime["original_argv"].remove("-I")
    runtime["native_argv"].remove("-I")
    api = import_module("service_lifecycle_engine")
    with pytest.raises(api.EntryProofError) as caught:
        subject.read_current(entry, tmp_path)
    assert caught.value.code == "entry_not_isolated"


def test_actual_nonisolated_flags_refuse_before_native_observation(monkeypatch, tmp_path):
    subject, entry, runtime, closure, save = fixture(monkeypatch, tmp_path)
    raw = import_module("service_lifecycle_engine._entry_runtime")
    from types import SimpleNamespace
    monkeypatch.setattr(raw, "sys", SimpleNamespace(flags=SimpleNamespace(
        isolated=0, ignore_environment=0, no_user_site=0, safe_path=False)))

    def forbidden(path):
        raise AssertionError("Nonisolated startup must refuse before raw native queries")

    monkeypatch.setattr(subject, "_runtime_inputs", forbidden)
    api = import_module("service_lifecycle_engine")
    with pytest.raises(api.EntryProofError) as caught:
        subject.read_current(entry, tmp_path)
    assert caught.value.code == "entry_not_isolated"
