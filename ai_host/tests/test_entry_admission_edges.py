"""Application ownership must be reservable before irreversible admission."""
import pytest

from ai_host.tests.entry_admission_support import ENTRY, wire_admission


def test_cache_allocation_failure_precedes_native_admission(monkeypatch):
    harness = wire_admission(monkeypatch)

    def exhausted(*args, **kwargs):
        raise MemoryError("synthetic cache allocation failure")

    monkeypatch.setattr(harness.subject, "_AdmittedEntry", exhausted)
    with pytest.raises(MemoryError):
        harness.subject.admit_current_entry(ENTRY)
    assert harness.events == []
    assert harness.subject._admitted_entry is None
