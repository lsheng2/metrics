import hashlib
from pathlib import Path
import stat
import sys
from types import SimpleNamespace

import pytest

from scripts.validation.frozen_source_inputs import require_qualification_interpreter, verify_source_tree
from scripts.validation import frozen_source_inputs


def frozen_file(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    module = source / "entry.py"
    module.write_bytes(b"raise AssertionError('source must not execute during inspection')\n")
    module.chmod(stat.S_IREAD)
    return source, module, {str(module): hashlib.sha256(module.read_bytes()).hexdigest()}


def test_closed_source_is_hashed_without_executing_it(tmp_path):
    source, _, bindings = frozen_file(tmp_path)
    assert verify_source_tree(source, bindings) == 1


@pytest.mark.parametrize("change", ["bytecode", "extra-package", "changed", "writable", "missing"])
def test_unbound_or_modified_source_is_rejected(tmp_path, change):
    source, module, bindings = frozen_file(tmp_path)
    if change == "bytecode":
        cache = source / "__pycache__"
        cache.mkdir()
        (cache / "entry.cpython-315.pyc").write_bytes(b"unbound cache")
    elif change == "extra-package":
        (source / "unbound_namespace").mkdir()
    else:
        module.chmod(stat.S_IREAD | stat.S_IWRITE)
        if change == "changed":
            module.write_bytes(b"unapproved bytes")
            module.chmod(stat.S_IREAD)
        elif change == "missing":
            module.unlink()
    with pytest.raises(ValueError):
        verify_source_tree(source, bindings)


@pytest.mark.parametrize("change", [None, "version", "isolation", "bytecode", "optimization", "executable"])
def test_wrong_runtime_is_rejected_before_source_loading(tmp_path, monkeypatch, change):
    executable = Path(sys.executable)
    runtime = SimpleNamespace(version_info=(3, 13, 10), executable=sys.executable,
                              flags=SimpleNamespace(isolated=1, optimize=0), dont_write_bytecode=True)
    monkeypatch.setattr(frozen_source_inputs, "sys", runtime, raising=False)
    if change == "version":
        runtime.version_info = (3, 15, 0)
    elif change == "isolation":
        runtime.flags.isolated = 0
    elif change == "bytecode":
        runtime.dont_write_bytecode = False
    elif change == "optimization":
        runtime.flags.optimize = 1
    elif change == "executable":
        executable = tmp_path / "different-python.exe"
        executable.write_bytes(b"never executed")
    if change is None:
        require_qualification_interpreter(executable)
    else:
        with pytest.raises(ValueError):
            require_qualification_interpreter(executable)
