"""Code identity must not depend on unrelated owners of immutable constants."""
import ctypes
import subprocess

import pytest

from service_lifecycle_engine import EntryProofError
from service_lifecycle_engine import _entry_facts as facts
from service_lifecycle_engine import _entry_runtime as runtime


@pytest.fixture(autouse=True)
def no_native(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Code identity tests cannot invoke native IO")
    monkeypatch.setattr(ctypes, "WinDLL", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)


def test_digest_preserves_identity_when_constant_references_change(tmp_path):
    code = compile("value = 'reviewed constant with spaces'\n",
                   str(tmp_path / "entry.py"), "exec")
    expected = runtime._code_digest(code)
    retained = list(code.co_consts)
    assert runtime._code_digest(code) == expected
    assert retained == list(code.co_consts)


def test_entry_phase_accepts_unchanged_code_despite_retained_constants(tmp_path):
    entry = tmp_path / "entry.py"
    code = compile("value = 'reviewed constant with spaces'\n", str(entry), "exec")
    closure = {
        "artifacts": {str(entry): {"kind": "entry", "sha256": "0" * 64}},
        "entry_phases": {str(entry): [{
            "code_sha256": runtime._code_digest(code),
            "offsets": [0, len(code.co_code) - 1],
            "phase": "entry-prelude",
        }]},
    }
    retained = list(code.co_consts)
    assert facts._phase(entry, {"entry_frames": [(str(entry), code, 0)]}, closure) == "entry-prelude"
    changed = compile("value = 'different constant with spaces'\n", str(entry), "exec")
    with pytest.raises(EntryProofError):
        facts._phase(entry, {"entry_frames": [(str(entry), changed, 0)]}, closure)
    assert retained == list(code.co_consts)
