"""Offline construction of diagnostic-only direct-host inputs."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import py_compile
import stat
import zipfile

from scripts.validation.frozen_source_inputs import (
    require_qualification_interpreter,
    verify_source_tree,
)


ENTRY = "ai_host/tests/serve_test_entry.py"
COLLECTOR = "service_lifecycle_engine/_entry_facts.py"
PRIMARY = "ops/entry/windows-isolated-serve-v1.json"
CLOSURE = "ops/entry/windows-startup-closure-v1.json"


def _digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _save(path, value):
    with path.open("x", encoding="utf-8") as output:
        json.dump(value, output, indent=2, allow_nan=False)


def _instrument(source, output):
    newline = b"\r\n" if b"\r\n" in source else b"\n"
    marker = b"def _collect(entry, directory):" + newline
    if source.count(marker) != 1:
        raise ValueError("Exactly one original collector seam is required")
    hook = f"""    try:
        observed = _runtime_inputs(entry)
        observed["entry_frames"] = [
            {{"path": path, "co_filename": code.co_filename, "co_qualname": code.co_qualname,
              "code_sha256": _code_digest(code), "offset": offset}}
            for path, code, offset in observed["entry_frames"]
        ]
        with Path({str(output)!r}).open("x", encoding="utf-8") as diagnostic:
            json.dump({{"qualification_passed": False, "runtime": observed}}, diagnostic,
                      indent=2, allow_nan=False)
    except Exception as cause:
        raise EntryProofError("diagnostic_publication_failed") from cause
    raise EntryProofError("diagnostic_observation_only")
"""
    return source.replace(marker, marker + hook.encode().replace(b"\n", newline))


def prepare_candidate(
    *, archive, destination, primary_profile, actor_python, wrapper_python, expected_hashes,
):
    require_qualification_interpreter(wrapper_python)
    destination = Path(destination)
    if (not destination.is_absolute() or destination.resolve() != destination
            or destination.exists() or destination.is_symlink()):
        raise ValueError("Diagnostic construction requires a new canonical destination")
    inputs = tuple(map(Path, (archive, primary_profile, actor_python, wrapper_python)))
    for path in inputs:
        if (not path.is_absolute() or not path.is_file()
                or expected_hashes.get(str(path)) != _digest(path)):
            raise ValueError("Construction input is absent or changed")
    primary_bytes = Path(primary_profile).read_bytes()
    primary = json.loads(primary_bytes)
    entries = primary.get("entry_files")
    if (not isinstance(entries, dict) or not entries
            or any(Path(name).name.casefold() == Path(ENTRY).name.casefold() for name in entries)):
        raise ValueError("Diagnostic must not admit the unqualified entry")
    source = destination / "source"
    output = destination / "run-once"
    with zipfile.ZipFile(archive) as saved:
        names = set()
        for member in saved.infolist():
            path = PurePosixPath(member.filename)
            parts = {part.casefold() for part in path.parts}
            folded = member.filename.rstrip("/").casefold()
            if (path.is_absolute() or ".." in path.parts or "\\" in member.filename
                    or any(":" in part or part.endswith((".", " ")) for part in path.parts)
                    or ".env" in parts or "__pycache__" in parts
                    or path.suffix.casefold() == ".pyc" or folded in names
                    or stat.S_ISLNK(member.external_attr >> 16)):
                raise ValueError("Unsafe or precompiled source archive member")
            names.add(folded)
        if (ENTRY.casefold() not in names or COLLECTOR.casefold() not in names
                or PRIMARY.casefold() in names or CLOSURE.casefold() in names):
            raise ValueError("Archive entry/collector/profile boundary differs")
        original_entry = saved.read(ENTRY)
        instrumented = _instrument(saved.read(COLLECTOR), output / "diagnostic.json")
        destination.mkdir()
        saved.extractall(source)
    (source / COLLECTOR).write_bytes(instrumented)
    (source / PRIMARY).parent.mkdir(parents=True, exist_ok=True)
    (source / PRIMARY).write_bytes(primary_bytes)
    if (source / ENTRY).read_bytes() != original_entry:
        raise ValueError("Diagnostic entry bytes changed")
    modules = sorted(source.rglob("*.py"))
    for module in modules:
        py_compile.compile(
            str(module), doraise=True, optimize=0,
            invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH,
        )
    bindings = {str(path): expected_hashes[str(path)] for path in inputs}
    bindings[str(Path(__file__).resolve())] = _digest(__file__)
    files = [path for path in source.rglob("*") if path.is_file()]
    for path in files:
        bindings[str(path)] = _digest(path)
        path.chmod(stat.S_IREAD)
    count = verify_source_tree(source, bindings)
    if any(_digest(path) != bindings[str(path)] for path in inputs):
        raise ValueError("Construction input changed before publication")
    manifest = {
        "schema_version": 1,
        "purpose": "host-observation-inputs-only",
        "source_root": str(source),
        "argv": [
            str(actor_python), "-I", str(source / ENTRY),
            str(output / "temp"), "0", str(output / "stop.flag"),
        ],
        "wrapper_python": str(wrapper_python),
        "console_role": "allocator",
        "diagnostic_output": str(output / "diagnostic.json"),
        "qualification_passed": False,
        "source_files": count,
        "prebound_cache_files": len(list(source.rglob("*.pyc"))),
        "bindings": bindings,
        "limit": "Construction only; no profile issuance, native admission or dispatch authorization",
    }
    manifest_path = destination / "input-manifest.json"
    _save(manifest_path, manifest)
    _save(destination / "approval.json", {
        "approved": False, "manifest_sha256": _digest(manifest_path),
        "scope": manifest["purpose"], "native_dispatch_authorized": False,
    })
    manifest_path.chmod(stat.S_IREAD)
    return manifest_path
