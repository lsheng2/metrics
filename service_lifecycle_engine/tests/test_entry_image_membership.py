"""Loaded-image membership is not a loader-search-order contract."""
import pytest

from service_lifecycle_engine import EntryProofError
from service_lifecycle_engine.tests.test_entry_fact_collection import fixture, forbid_native


@pytest.mark.parametrize("application", [False, True])
def test_bound_native_images_may_be_enumerated_in_a_different_order(
        monkeypatch, tmp_path, application):
    subject, entry, runtime, closure, save = fixture(monkeypatch, tmp_path)
    runtime["native_images"].reverse()
    if application:
        closure["entry_phases"][str(entry)][0]["phase"] = "application"
        runtime["native_images"].insert(0, str(tmp_path / "application.dll"))
        save()
    result = subject.read_current(entry, tmp_path)
    assert result["bootstrap_complete"] is True
    assert result["phase"] == ("application" if application else "entry-prelude")


@pytest.mark.parametrize("fault", ["missing", "duplicate", "unbound-prelude"])
def test_image_membership_still_refuses_incomplete_or_ambiguous_input(
        monkeypatch, tmp_path, fault):
    subject, entry, runtime, closure, save = fixture(monkeypatch, tmp_path)
    if fault == "missing":
        runtime["native_images"].pop()
    elif fault == "duplicate":
        runtime["native_images"].append(runtime["native_images"][0])
    else:
        runtime["native_images"].append(str(tmp_path / "unbound.dll"))
    with pytest.raises(EntryProofError):
        subject.read_current(entry, tmp_path)
