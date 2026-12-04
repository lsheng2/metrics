"""Actual interpreter/loader observations; unsupported provenance stays unknown."""
import hashlib
import importlib.machinery as machinery
import importlib.util
import marshal
from pathlib import Path
import site
import sys
from types import CodeType

from . import _entry_native as native


def _path(value):
    if not isinstance(value, str) or not value or not Path(value).is_absolute():
        raise ValueError("Resolution paths must be explicit and absolute")
    return str(Path(value).resolve())


def _code_digest(code):
    # Reference-aware marshal formats encode incidental owners of constants.
    return hashlib.sha256(marshal.dumps(code, 2)).hexdigest()


def _pyc_code(path, source=None):
    data = Path(path).read_bytes()
    if len(data) < 16 or data[:4] != importlib.util.MAGIC_NUMBER:
        raise ValueError("Unrecognized bytecode")
    flags = int.from_bytes(data[4:8], "little")
    if flags not in (0, 1, 3):
        raise ValueError("Unrecognized bytecode flags")
    if source is not None:
        raw = source.read_bytes()
        if flags & 1:
            if data[8:16] != importlib.util.source_hash(raw):
                raise ValueError("Bytecode source hash mismatch")
        else:
            stat = source.stat()
            if (int.from_bytes(data[8:12], "little") != int(stat.st_mtime) & 0xffffffff
                    or int.from_bytes(data[12:16], "little") != len(raw) & 0xffffffff):
                raise ValueError("Bytecode source stamp mismatch")
    code = marshal.loads(data[16:])
    if not isinstance(code, CodeType):
        raise ValueError("Bytecode does not contain a code unit")
    return code


def _module_binding(module):
    spec = getattr(module, "__spec__", None)
    if spec is None:
        raise ValueError("Module lacks loader provenance")
    loader = spec.loader
    if getattr(module, "__loader__", None) is not loader:
        raise ValueError("Module loader identity drift")
    binding = {"loader": None, "origin": spec.origin, "locations": [],
               "cached": None, "code_sha256": None}
    locations = getattr(module, "__path__", None)
    if locations is not None:
        binding["locations"] = [_path(path) for path in locations]
    if loader is machinery.BuiltinImporter:
        binding["loader"] = "builtin"
        if spec.origin != "built-in":
            raise ValueError("Invalid builtin origin")
    elif loader is machinery.FrozenImporter:
        binding["loader"] = "frozen"
        binding["code_sha256"] = _code_digest(loader.get_code(spec.name))
        if spec.origin != "frozen":
            raise ValueError("Invalid frozen origin")
    elif type(loader) is machinery.NamespaceLoader:
        if spec.origin is not None or getattr(module, "__file__", None) is not None:
            raise ValueError("Invalid namespace origin")
        if binding["locations"] != [_path(path) for path in spec.submodule_search_locations]:
            raise ValueError("Namespace resolution drift")
        binding["loader"] = "namespace"
    elif type(loader) in (machinery.SourceFileLoader, machinery.SourcelessFileLoader,
                          machinery.ExtensionFileLoader):
        origin = _path(spec.origin)
        if _path(getattr(module, "__file__", "")) != origin or _path(loader.path) != origin:
            raise ValueError("Loader origin drift")
        binding["origin"] = origin
        if type(loader) is machinery.SourceFileLoader:
            binding["loader"] = "source"
            source = Path(origin)
            code = compile(source.read_bytes(), origin, "exec", dont_inherit=True)
            cached = getattr(module, "__cached__", None)
            if cached and Path(cached).exists():
                cached = _path(cached)
                if _pyc_code(cached, source) != code:
                    raise ValueError("Cached code differs from bound source")
                binding["cached"] = cached
            binding["code_sha256"] = _code_digest(code)
        elif type(loader) is machinery.SourcelessFileLoader:
            binding["loader"] = "pyc"
            binding["code_sha256"] = _code_digest(_pyc_code(origin))
        else:
            binding["loader"] = "extension"
    else:
        raise ValueError("Unknown module loader")
    return binding


def _callable_name(value):
    if isinstance(value, type) or hasattr(value, "__qualname__"):
        return f"{value.__module__}.{value.__qualname__}"
    return f"{type(value).__module__}.{type(value).__qualname__}"


def isolation_flags():
    return {name: bool(getattr(sys.flags, name)) for name in (
        "isolated", "ignore_environment", "no_user_site", "safe_path")}


def runtime_inputs(entry_file):
    process_image, python_dll, native_images = native.images()
    native_argv = native.command_line()
    modules = {}
    # Snapshot only; never import application modules or invoke unknown loaders.
    for name, module in tuple(sys.modules.items()):
        if name == "__main__":
            continue
        try:
            modules[name] = _module_binding(module)
        except (OSError, ValueError, TypeError, AttributeError, EOFError):
            modules[name] = {"loader": "unknown"}
    frames = []
    frame = sys._getframe()
    try:
        while frame is not None:
            if frame.f_globals.get("__name__") == "__main__":
                # Preserve the original outer script, including foreign origins.
                # Filtering by the request would let nested exec conceal it.
                frames.append((frame.f_code.co_filename, frame.f_code, frame.f_lasti))
            frame = frame.f_back
    finally:
        del frame
    sites = [Path(path).resolve() for path in site.getsitepackages()]
    pth = sorted(str(path.resolve()) for directory in sites for path in directory.glob("*.pth"))
    customization = []
    for directory in [Path(path) for path in sys.path if path]:
        for name in ("sitecustomize", "usercustomize"):
            for suffix in (".py", ".pyc", ".pyd"):
                candidate = directory / (name + suffix)
                if candidate.exists():
                    customization.append(str(candidate.resolve()))
            if (directory / name).is_dir():
                customization.append(str((directory / name).resolve()))
    # This supported bootstrap's reviewed source adds its first existing namespace
    # directory. This is a bound loader input, not a retroactive AddDllDirectory log.
    directories = []
    namespace = modules.get("pywin32_system32")
    if namespace:
        if namespace.get("loader") != "namespace":
            raise ValueError("Native search namespace is not bound")
        for path in namespace["locations"]:
            if Path(path).is_dir():
                directories.append(path)
                break
    return {
        "platform": sys.platform, "python_version": list(sys.version_info[:3]),
        "prefix": _path(sys.prefix), "base_prefix": _path(sys.base_prefix),
        "executable": _path(sys.executable), "process_image": process_image,
        "python_dll": python_dll,
        "flags": isolation_flags(),
        "original_argv": list(sys.orig_argv), "native_argv": native_argv,
        "sys_path": [_path(path) for path in sys.path],
        "meta_path": [_callable_name(value) for value in sys.meta_path],
        "path_hooks": [_callable_name(value) for value in sys.path_hooks],
        "modules": modules, "pth_files": pth, "customization_files": sorted(set(customization)),
        "native_images": native_images, "dll_directories": directories,
        "venv_config": str((Path(sys.prefix) / "pyvenv.cfg").resolve()),
        "entry_frames": frames,
    }
