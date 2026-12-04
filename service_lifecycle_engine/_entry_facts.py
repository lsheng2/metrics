"""Validate a deployment-issued startup closure against current raw observations."""
import hashlib
import json
from pathlib import Path
import re

from ._entry_runtime import runtime_inputs as _runtime_inputs
from ._entry_runtime import isolation_flags as _isolation_flags
from ._entry_runtime import _code_digest
from ._owned_values import EntryProofError


def _require(condition, code="entry_bootstrap_unknown"):
    if not condition:
        raise EntryProofError(code)


def _same(actual, expected):
    _require(actual == expected, "entry_profile_mismatch")


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _hash(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def _canonical(value):
    return (isinstance(value, str) and Path(value).is_absolute()
            and str(Path(value).resolve()) == value)


def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        _require(key not in value)
        value[key] = item
    return value


def _read_closure(directory):
    closure = json.loads((directory / "windows-startup-closure-v1.json").read_bytes(),
                         object_pairs_hook=_unique_object)
    _require(isinstance(closure, dict) and set(closure) == {
        "schema_version", "profile_sha256", "purpose", "issuer",
        "approval_reference", "artifacts", "resolutions", "entry_phases"})
    _require(type(closure["schema_version"]) is int and closure["schema_version"] == 1)
    _require(closure["purpose"] in ("production", "qualification"))
    _require(all(isinstance(closure[key], str) and closure[key].strip()
                 for key in ("issuer", "approval_reference")))
    _require(_hash(closure["profile_sha256"]))
    _same(_digest((directory / "windows-isolated-serve-v1.json").read_bytes()),
          closure["profile_sha256"])
    resolutions, phases = closure["resolutions"], closure["entry_phases"]
    _require(isinstance(resolutions, dict) and bool(resolutions) and isinstance(phases, dict)
             and set(resolutions) == set(phases))
    _require(all(_canonical(path) and isinstance(value, dict)
                 for path, value in resolutions.items()))
    artifacts = closure["artifacts"]
    _require(isinstance(artifacts, dict) and bool(artifacts))
    for path, record in artifacts.items():
        _require(_canonical(path) and isinstance(record, dict)
                 and set(record) == {"sha256", "kind"} and _hash(record["sha256"]))
        _require(record["kind"] in (
            "executable", "process-image", "python-dll", "venv", "pth",
            "source", "pyc", "native", "entry"))
        _same(_digest(Path(path).read_bytes()), record["sha256"])
    return closure


def _bound(artifacts, path, kinds):
    _require(_canonical(path) and path in artifacts)
    _require(artifacts[path]["kind"] in kinds)
    return artifacts[path]["sha256"]


def _phase(entry, runtime, closure):
    phases = closure["entry_phases"]
    _require(isinstance(phases, dict) and str(entry) in phases)
    for path, sites in phases.items():
        _require(_canonical(path) and isinstance(sites, list) and bool(sites))
        _bound(closure["artifacts"], path, ("entry",))
        for site in sites:
            _require(isinstance(site, dict)
                     and set(site) == {"code_sha256", "offsets", "phase"})
            _require(_hash(site["code_sha256"])
                     and site["phase"] in ("entry-prelude", "application"))
            offsets = site["offsets"]
            _require(isinstance(offsets, list) and len(offsets) == 2
                     and all(type(value) is int for value in offsets)
                     and 0 <= offsets[0] <= offsets[1])
    frames = runtime["entry_frames"]
    _require(bool(frames), "entry_not_direct")
    path, code, offset = frames[0]
    _require(path == str(entry) and code.co_filename == str(entry), "entry_not_direct")
    digest = _code_digest(code)
    matches = [site["phase"] for site in phases[str(entry)]
               if site["code_sha256"] == digest
               and site["offsets"][0] <= offset <= site["offsets"][1]]
    _require(len(matches) == 1)
    return matches[0]


def _direct(entry, runtime):
    frames = runtime["entry_frames"]
    _require(bool(frames), "entry_not_direct")
    original_path, original_code, _ = frames[-1]
    _require(Path(original_path).is_absolute()
             and original_code.co_filename == original_path, "entry_not_direct")
    original_entry = Path(original_path).resolve()
    _require(original_entry == entry, "entry_not_direct")
    _require(all(Path(path).is_absolute() and Path(path).resolve() == original_entry
                 and code.co_filename == path for path, code, _ in frames), "entry_not_direct")
    original, native = runtime["original_argv"], runtime["native_argv"]
    # Minimal supported spelling: an explicit isolated direct script, no -m/-c,
    # alternate interpreter flags or argv-derived replacement of the entry frame.
    _require(isinstance(original, list) and isinstance(native, list)
             and len(original) >= 3 and original[1] == "-I"
             and len(native) == len(original), "entry_not_direct")
    _require(native[1:] == original[1:], "entry_not_direct")
    # Relative argv is only an additional consistency check, never an origin
    # anchor: cwd changes cannot replace the original entry frame checked above.
    _require(all(Path(argv[0]).resolve() == Path(runtime["executable"])
                 and Path(argv[2]).resolve() == original_entry for argv in (original, native)),
             "entry_not_direct")
    return original_entry


def _module_closure(runtime, resolution, artifacts, phase):
    expected, observed = resolution["modules"], runtime["modules"]
    _require(isinstance(expected, dict) and isinstance(observed, dict))
    supported = ("builtin", "frozen", "namespace", "source", "pyc", "extension")
    for name, binding in expected.items():
        _require(isinstance(name, str) and isinstance(binding, dict)
                 and set(binding) == {"loader", "origin", "locations", "cached", "code_sha256"}
                 and binding["loader"] in supported)
        loader = binding["loader"]
        _require(isinstance(binding["locations"], list)
                 and all(_canonical(path) for path in binding["locations"]))
        if loader in ("source", "pyc", "extension"):
            _bound(artifacts, binding["origin"],
                   {"source": ("source",), "pyc": ("pyc",), "extension": ("native",)}[loader])
        else:
            _require(binding["origin"] == {"builtin": "built-in", "frozen": "frozen",
                                           "namespace": None}[loader])
        if binding["cached"] is not None:
            _require(loader == "source")
            _bound(artifacts, binding["cached"], ("pyc",))
        if loader in ("source", "pyc", "frozen"):
            _require(_hash(binding["code_sha256"]))
        else:
            _require(binding["code_sha256"] is None)
        _require(name in observed and observed[name].get("loader") in supported)
        _same(observed[name], binding)
    if phase != "application":
        _require(set(observed) == set(expected))
    # Extra application imports refute freshness; they are not new bootstrap inputs.


def _collect(entry, directory):
    closure = _read_closure(directory)
    _require(all(value is True for value in _isolation_flags().values()), "entry_not_isolated")
    _require(str(entry) in closure["resolutions"])
    resolution, artifacts = closure["resolutions"][str(entry)], closure["artifacts"]
    fixed = ("sys_path", "meta_path", "path_hooks", "pth_files",
             "customization_files", "native_images", "dll_directories")
    _require(isinstance(resolution, dict) and set(resolution) == {
        *fixed, "modules", "application_modules", "bootstrap_files"})
    for key in fixed:
        _require(isinstance(resolution[key], list)
                 and all(isinstance(value, str) for value in resolution[key]))
    _require(isinstance(resolution["application_modules"], list)
             and all(isinstance(name, str) and name for name in resolution["application_modules"]))
    runtime = _runtime_inputs(entry)
    _require(all(runtime["flags"].get(key) is True for key in (
        "isolated", "ignore_environment", "no_user_site", "safe_path")), "entry_not_isolated")
    _require(not runtime["customization_files"]
             and not any(name in runtime["modules"] for name in ("sitecustomize", "usercustomize")))
    original_entry = _direct(entry, runtime)
    _require(runtime["executable"] == runtime["process_image"], "entry_profile_mismatch")
    phase = _phase(entry, runtime, closure)
    if any(name in runtime["modules"] for name in resolution["application_modules"]):
        phase = "application"
    for key in fixed:
        if key == "native_images":
            # Enumeration order is not DLL search order. Never collapse duplicates.
            observed, expected = runtime[key], resolution[key]
            _require(isinstance(observed, list)
                     and all(_canonical(path) for path in observed))
            _require(len(observed) == len(set(observed))
                     and len(expected) == len(set(expected)))
            if phase == "application":
                _require(set(expected) <= set(observed), "entry_profile_mismatch")
            else:
                _same(set(observed), set(expected))
        else:
            _same(runtime[key], resolution[key])
    _module_closure(runtime, resolution, artifacts, phase)
    executable = _bound(artifacts, runtime["executable"], ("executable",))
    _bound(artifacts, runtime["process_image"], ("process-image", "executable"))
    _bound(artifacts, runtime["python_dll"], ("python-dll",))
    _require(runtime["process_image"] in runtime["native_images"]
             and runtime["python_dll"] in runtime["native_images"])
    for path in resolution["native_images"]:
        _bound(artifacts, path, ("native", "python-dll", "process-image", "executable"))
    for path in runtime["pth_files"]:
        _bound(artifacts, path, ("pth",))
    bootstrap = resolution["bootstrap_files"]
    _require(isinstance(bootstrap, dict)
             and bootstrap.get("pyvenv.cfg") == runtime["venv_config"])
    _require(runtime["prefix"] == str(Path(runtime["venv_config"]).parent)
             and runtime["base_prefix"] == str(Path(runtime["process_image"]).parent),
             "entry_profile_mismatch")
    _require(set(runtime["pth_files"]) <= set(bootstrap.values()))
    bootstrap_hashes = {
        key: _bound(artifacts, path, ("venv", "pth", "source", "pyc"))
        for key, path in bootstrap.items()}
    return {
        "platform": runtime["platform"], "python_version": runtime["python_version"],
        "executable_sha256": executable, **runtime["flags"],
        "bootstrap_files": bootstrap_hashes, "bootstrap_complete": True,
        "customization_modules": [name for name in ("sitecustomize", "usercustomize")
                                  if name in runtime["modules"]],
        "entry_file": str(entry), "entry_sha256": _bound(artifacts, str(entry), ("entry",)),
        "original_entry_file": str(original_entry), "invocation": "direct-file", "phase": phase,
    }


def read_current(entry_file, directory):
    try:
        return _collect(entry_file, directory)
    except EntryProofError:
        raise
    except Exception as cause:
        raise EntryProofError("entry_bootstrap_unknown") from cause
