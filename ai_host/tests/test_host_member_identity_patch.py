"""Exercise the copied entry; assertion preservation is behavior, not a text check."""
from pathlib import Path
from types import SimpleNamespace
import json
import os
from dataclasses import asdict

import pytest


ENTRY = Path(__file__).with_name("owned_host_entry_proposal.py")


@pytest.mark.parametrize("extra", [False, True])
def test_copy_observes_identity_before_unchanged_membership_verdict(tmp_path, monkeypatch, extra):
    from ai_host.tests import host_member_identity as identity
    from ai_host.tests import host_member_classification, host_member_test_evidence
    from ai_host.tests.host_member_identity_patch import instrument_n5_entry
    from service_lifecycle_engine import ProcessScopeSnapshot

    source = ENTRY.read_text(encoding="utf-8")
    namespace = {"__name__": "diagnostic_copy", "__file__": str(ENTRY)}
    exec(compile(instrument_n5_entry(source), str(ENTRY), "exec"), namespace)
    pid = os.getpid()
    before = ProcessScopeSnapshot(
        "complete-nonempty", (pid, 701, 702, 703) if extra else (pid, 701, 702),
        (), True, "host", "original-host", pid, 1.0, 2.0, 3.0, "observe",
    )
    events = []

    def capture(observer, observed, *, deadline, output):
        assert observed is before and deadline == 20.0
        assert output in {tmp_path / "inner-member-identity.json", tmp_path / "before-close-members.json"}
        assert (tmp_path / "before-close-observation").is_file()
        assert not (tmp_path / "before-close").exists()
        if output.name == "inner-member-identity.json":
            events.append("identity")
        return host_member_test_evidence.record(asdict(observed), creation=701, actor=702, deadline=deadline)

    monkeypatch.setattr(identity, "capture_host_members", capture)
    monkeypatch.setattr(host_member_classification, "_read_descriptor", host_member_test_evidence.descriptor)
    namespace["spawn_child"] = lambda *args: SimpleNamespace(pid=701)
    namespace["respond"] = lambda *args: events.append("respond")
    observer = SimpleNamespace(
        snapshot=lambda **kwargs: before, close=lambda: events.append("close"))
    (tmp_path / "child-ready").write_text(json.dumps({"pid": 702}), encoding="utf-8")
    (tmp_path / "close-observer").write_text("{}", encoding="utf-8")
    if extra:
        with pytest.raises(AssertionError):
            namespace["observer_close"](observer, tmp_path, 25.0)
        assert events == ["identity"]
        assert not (tmp_path / "before-close").exists()
    else:
        namespace["observer_close"](observer, tmp_path, 25.0)
        assert events == ["identity", "close", "respond"]
        assert (tmp_path / "observer-closed").is_file()
    assert ENTRY.read_text(encoding="utf-8") == source


@pytest.mark.parametrize("case", ["missing-function", "missing-marker", "duplicate", "already-instrumented"])
def test_ambiguous_or_repeated_copy_instrumentation_is_refused(case):
    from ai_host.tests.host_member_identity_patch import instrument_n5_entry

    source = ENTRY.read_text(encoding="utf-8")
    if case == "missing-function":
        source = "def another_function():\n    pass\n"
    elif case == "missing-marker":
        source = source.replace('"before-close-observation"', '"different-marker"')
    elif case == "duplicate":
        source += "\ndef observer_close():\n    pass\n"
    else:
        source = instrument_n5_entry(source)
    with pytest.raises(ValueError):
        instrument_n5_entry(source)
