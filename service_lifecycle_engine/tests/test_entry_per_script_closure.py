"""Different direct scripts require different exact startup closures."""
from copy import deepcopy
import hashlib
import marshal

import pytest

from service_lifecycle_engine import EntryProofError
from service_lifecycle_engine.tests.test_entry_fact_collection import fixture, forbid_native


def two_entries(monkeypatch, tmp_path):
    subject, first, runtime, closure, save = fixture(monkeypatch, tmp_path)
    second = tmp_path / "second.py"
    second.write_bytes(b"second = 2\n")
    code = compile(second.read_bytes(), str(second), "exec")
    closure["artifacts"][str(second)] = {
        "sha256": hashlib.sha256(second.read_bytes()).hexdigest(), "kind": "entry"}
    closure["entry_phases"][str(second)] = [{
        "code_sha256": hashlib.sha256(marshal.dumps(code, 2)).hexdigest(),
        "offsets": [0, 4], "phase": "entry-prelude"}]
    closure["resolutions"][str(second)] = deepcopy(closure["resolutions"][str(first)])
    closure["resolutions"][str(second)]["modules"]["sys"] = {
        "loader": "builtin", "origin": "built-in", "locations": [],
        "cached": None, "code_sha256": None}
    save()
    return subject, first, second, code, runtime, closure, save


@pytest.mark.parametrize("which", ["first", "second"])
def test_each_direct_script_uses_its_own_exact_prelude(monkeypatch, tmp_path, which):
    subject, first, second, code, runtime, closure, save = two_entries(monkeypatch, tmp_path)
    entry = first
    if which == "second":
        entry = second
        runtime["entry_frames"] = [(str(second), code, 2)]
        runtime["original_argv"][2] = runtime["native_argv"][2] = str(second)
        runtime["modules"] = deepcopy(closure["resolutions"][str(second)]["modules"])
    facts = subject.read_current(entry, tmp_path)
    assert facts["entry_file"] == str(entry)
    assert facts["bootstrap_complete"] and facts["phase"] == "entry-prelude"


@pytest.mark.parametrize("fault", ["substitute", "extra-module", "missing-entry", "extra-entry"])
def test_cross_entry_or_partial_closure_cannot_admit(monkeypatch, tmp_path, fault):
    subject, first, second, code, runtime, closure, save = two_entries(monkeypatch, tmp_path)
    if fault == "substitute":
        closure["resolutions"][str(first)] = deepcopy(closure["resolutions"][str(second)])
    elif fault == "extra-module":
        runtime["modules"] = deepcopy(closure["resolutions"][str(second)]["modules"])
    elif fault == "missing-entry":
        del closure["resolutions"][str(first)]
    else:
        closure["resolutions"][str(tmp_path / "unbound.py")] = deepcopy(
            closure["resolutions"][str(first)])
    save()
    with pytest.raises(EntryProofError):
        subject.read_current(first, tmp_path)
