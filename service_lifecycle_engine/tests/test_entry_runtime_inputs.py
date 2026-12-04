"""Loader provenance uses local bytes and raw module objects, not business doubles."""
import hashlib
import ctypes
import importlib.machinery as machinery
import importlib.util
from importlib import import_module
import marshal
from pathlib import Path
from types import ModuleType
from types import SimpleNamespace

import pytest


@pytest.fixture(autouse=True)
def forbid_native(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Runtime input tests must not invoke the Windows kernel")
    monkeypatch.setattr(ctypes, "WinDLL", forbidden)


def test_source_and_validated_cache_are_both_bound(tmp_path):
    subject = import_module("service_lifecycle_engine._entry_runtime")
    path = tmp_path / "bootstrap.py"
    path.write_bytes(b"value = 42\n")
    spec = importlib.util.spec_from_file_location("bootstrap", path)
    module = importlib.util.module_from_spec(spec)
    binding = subject._module_binding(module)
    assert binding["loader"] == "source"
    assert binding["origin"] == str(path)
    assert binding["code_sha256"] == hashlib.sha256(
        marshal.dumps(compile(path.read_bytes(), str(path), "exec"), 2)).hexdigest()
    assert binding["cached"] is None
    cache = tmp_path / "bootstrap.pyc"
    code = compile(path.read_bytes(), str(path), "exec")
    cache.write_bytes(importlib.util.MAGIC_NUMBER + (3).to_bytes(4, "little")
                      + importlib.util.source_hash(path.read_bytes()) + marshal.dumps(code))
    module.__cached__ = str(cache)
    assert subject._module_binding(module)["cached"] == str(cache)
    cache.write_bytes(cache.read_bytes()[:16] + marshal.dumps(compile("other=3", str(path), "exec")))
    with pytest.raises(ValueError):
        subject._module_binding(module)


def test_namespace_loader_never_requires_file(tmp_path):
    subject = import_module("service_lifecycle_engine._entry_runtime")
    module = ModuleType("native_namespace")
    loader = machinery.NamespaceLoader("native_namespace", [str(tmp_path)], machinery.PathFinder)
    spec = machinery.ModuleSpec("native_namespace", loader, is_package=True)
    spec.submodule_search_locations = [str(tmp_path)]
    module.__spec__, module.__loader__, module.__path__ = spec, loader, [str(tmp_path)]
    result = subject._module_binding(module)
    assert result == {"loader": "namespace", "origin": None, "cached": None,
                      "locations": [str(tmp_path)], "code_sha256": None}


def test_unknown_loader_is_not_invoked(tmp_path):
    subject = import_module("service_lifecycle_engine._entry_runtime")

    class Unknown:
        def get_code(self, name):
            raise AssertionError("Must not invoke an untrusted loader")

    module = ModuleType("custom")
    module.__spec__ = machinery.ModuleSpec("custom", Unknown())
    with pytest.raises(ValueError):
        subject._module_binding(module)


def test_frozen_provenance_binds_actual_code():
    subject = import_module("service_lifecycle_engine._entry_runtime")
    module = import_module("os")
    binding = subject._module_binding(module)
    assert binding["loader"] == "frozen"
    assert len(binding["code_sha256"]) == 64


def test_native_commandline_frees_owned_argv(monkeypatch):
    subject = import_module("service_lifecycle_engine._entry_native")
    events = []

    class Raw:
        def GetCommandLineW(self):
            return "synthetic"

        def CommandLineToArgvW(self, command, count):
            count._obj.value = 2
            return ["python.exe", "-I"]

        def LocalFree(self, pointer):
            events.append("free")
            return None

    monkeypatch.setattr(subject, "_libraries", lambda: (Raw(), Raw()))
    assert subject.command_line() == ["python.exe", "-I"]
    assert events == ["free"]


def test_commandline_interrupt_survives_independent_release_failure(monkeypatch):
    subject = import_module("service_lifecycle_engine._entry_native")
    interrupt = KeyboardInterrupt()
    releases = []

    class Pointer:
        def __getitem__(self, index):
            raise interrupt

    class Raw:
        def GetCommandLineW(self):
            return "synthetic"

        def CommandLineToArgvW(self, command, count):
            count._obj.value = 2
            return Pointer()

        def LocalFree(self, pointer):
            releases.append(pointer)
            raise PermissionError("release denied")

    monkeypatch.setattr(subject, "_libraries", lambda: (Raw(), Raw()))
    with pytest.raises(KeyboardInterrupt) as caught:
        subject.command_line()
    assert caught.value is interrupt and len(releases) == 1


def test_loader_identity_drift_is_not_source_provenance(tmp_path):
    subject = import_module("service_lifecycle_engine._entry_runtime")
    path = tmp_path / "boot.py"
    path.write_bytes(b"x=1\n")
    module = importlib.util.module_from_spec(importlib.util.spec_from_file_location("boot", path))
    module.__loader__ = object()
    with pytest.raises(ValueError):
        subject._module_binding(module)


def test_raw_runtime_collects_actual_frames_paths_and_namespace_input(monkeypatch, tmp_path):
    subject = import_module("service_lifecycle_engine._entry_runtime")
    entry = tmp_path / "entry.py"
    entry.write_bytes(b"value = 1\n")
    site_dir = tmp_path / "site-packages"
    site_dir.mkdir()
    pth = site_dir / "pywin32.pth"
    pth.write_text("import pywin32_bootstrap\n", encoding="utf-8")
    native_dir = site_dir / "native"
    native_dir.mkdir()
    module = ModuleType("pywin32_system32")
    loader = machinery.NamespaceLoader(module.__name__, [str(native_dir)], machinery.PathFinder)
    module.__spec__ = machinery.ModuleSpec(module.__name__, loader, is_package=True)
    module.__spec__.submodule_search_locations = [str(native_dir)]
    module.__loader__, module.__path__ = loader, [str(native_dir)]
    code = compile(entry.read_bytes(), str(entry), "exec")
    frame = SimpleNamespace(f_globals={"__name__": "__main__"}, f_code=code, f_lasti=2, f_back=None)
    executable, base, dll = (str(tmp_path / name) for name in ("venv.exe", "base.exe", "python.dll"))
    system = SimpleNamespace(
        modules={"__main__": ModuleType("__main__"), module.__name__: module},
        _getframe=lambda: frame, path=[str(site_dir)], executable=executable,
        prefix=str(tmp_path), base_prefix=str(tmp_path / "base"),
        platform="win32", version_info=(3, 13, 10),
        flags=SimpleNamespace(isolated=1, ignore_environment=1, no_user_site=1, safe_path=True),
        orig_argv=[executable, "-I", str(entry)], meta_path=[machinery.PathFinder],
        path_hooks=[])
    monkeypatch.setattr(subject, "sys", system)
    monkeypatch.setattr(subject.site, "getsitepackages", lambda: [str(site_dir)])
    monkeypatch.setattr(subject.native, "images", lambda: (base, dll, [base, dll]))
    monkeypatch.setattr(subject.native, "command_line", lambda: system.orig_argv[:])
    facts = subject.runtime_inputs(entry)
    assert facts["entry_frames"] == [(str(entry), code, 2)]
    assert facts["prefix"] == str(tmp_path)
    assert facts["base_prefix"] == str(tmp_path / "base")
    assert facts["executable"] == executable and facts["process_image"] == base
    assert facts["pth_files"] == [str(pth)]
    assert facts["dll_directories"] == [str(native_dir)]
    assert facts["modules"][module.__name__]["origin"] is None
    assert facts["flags"] == dict.fromkeys(
        ("isolated", "ignore_environment", "no_user_site", "safe_path"), True)


def test_native_image_reads_only_current_process_not_argv_zero(monkeypatch, tmp_path):
    subject = import_module("service_lifecycle_engine._entry_native")
    base, dll = (str(tmp_path / name) for name in ("base.exe", "python313.dll"))

    class Raw:
        def GetCurrentProcess(self):
            return -1

        def K32EnumProcessModules(self, process, handles, size, needed):
            assert process == -1
            handles[0], handles[1] = 10, 20
            needed._obj.value = 2 * ctypes.sizeof(ctypes.c_void_p)
            return 1

        def GetModuleFileNameW(self, handle, buffer, size):
            buffer.value = dll if handle == 20 else base
            return len(buffer.value)

    monkeypatch.setattr(subject, "_libraries", lambda: (Raw(), object()))
    monkeypatch.setattr(subject, "sys", SimpleNamespace(dllhandle=20))
    assert subject.images() == (base, dll, [base, dll])


def test_native_image_partial_result_is_unknown_not_partial_success(monkeypatch):
    subject = import_module("service_lifecycle_engine._entry_native")

    class Raw:
        def GetCurrentProcess(self):
            return -1

        def K32EnumProcessModules(self, process, handles, size, needed):
            needed._obj.value = size + 1
            return 1

    monkeypatch.setattr(subject, "_libraries", lambda: (Raw(), object()))
    with pytest.raises(ValueError):
        subject.images()


def test_code_digest_is_independent_of_reference_ownership():
    subject = import_module("service_lifecycle_engine._entry_runtime")
    code = compile("value=1\n", "synthetic.py", "exec")
    before = subject._code_digest(code)
    alias = [code, code]
    after = subject._code_digest(marshal.loads(marshal.dumps(alias[0])))
    assert before == after
