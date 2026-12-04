"""Host admission must not add its self Job beneath a venv redirector."""
from importlib import import_module

import pytest

from service_lifecycle_engine.tests.test_entry_fact_collection import fixture


@pytest.mark.parametrize("redirected", [False, True])
def test_host_factory_requires_direct_interpreter_image(monkeypatch, tmp_path, redirected):
    _, entry, runtime, closure, save = fixture(monkeypatch, tmp_path)
    if redirected:
        runtime["process_image"] = str(tmp_path / "base-python.exe")
        runtime["native_images"][0] = runtime["process_image"]
        closure["resolutions"][str(entry)]["native_images"] = runtime["native_images"][:]
    save()
    verifier = import_module("service_lifecycle_engine._host_entry")
    api = import_module("service_lifecycle_engine")
    monkeypatch.setattr(verifier, "_admission_state", "new")
    monkeypatch.setattr(verifier, "_policy_directory", lambda: tmp_path)
    monkeypatch.setattr(verifier, "_read_entry_profile", lambda path: {
        "schema_version": 1,
        "profile_id": "windows-isolated-serve-v1",
        "platform": "win32",
        "python_version": [3, 13, 10],
        "executable_sha256": closure["artifacts"][runtime["executable"]]["sha256"],
        "bootstrap_files": {
            "pyvenv.cfg": closure["artifacts"][runtime["venv_config"]]["sha256"]},
        "entry_files": {str(entry): closure["artifacts"][str(entry)]["sha256"]},
    })
    admitted = object()

    def native_enter(path):
        assert path == entry
        if redirected:
            raise AssertionError("Redirected host reached native self-Job admission")
        return admitted

    monkeypatch.setattr(verifier, "_enter_host_observer", native_enter)
    if redirected:
        with pytest.raises(api.EntryProofError) as caught:
            api.HostObservationScope.enter(entry)
        assert caught.value.code == "entry_profile_mismatch"
        assert verifier._admission_state == "new"
    else:
        assert api.HostObservationScope.enter(entry) is admitted


@pytest.mark.parametrize("field", ["prefix", "base_prefix"])
def test_direct_image_does_not_allow_different_environment_roots(monkeypatch, tmp_path, field):
    subject, entry, runtime, _, _ = fixture(monkeypatch, tmp_path)
    runtime[field] = str(tmp_path / "unapproved-environment")
    api = import_module("service_lifecycle_engine")
    with pytest.raises(api.EntryProofError) as caught:
        subject.read_current(entry, tmp_path)
    assert caught.value.code == "entry_profile_mismatch"
