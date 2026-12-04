"""Frozen packet policy around the creator-owned execution boundary; no native IO."""
import hashlib
import json
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, ElementTree

import pytest
from scripts.compute_done import junit_key


def wired(monkeypatch, tmp_path):
    from scripts.validation import owned_qualification_packet as subject

    source = tmp_path / "source"
    source.mkdir()
    python = tmp_path / "python.exe"
    python.write_bytes(b"synthetic-interpreter")
    paths = [
        "scripts/validation/owned_qualification_packet.py",
        "scripts/validation/owned_qualification_job.py",
        "scripts/validation/owned_interpreter_links.py",
        "scripts/validation/run_report_authoring_tests.py", "scripts/compute_done.py",
        "service_lifecycle_engine/__init__.py", "ai_host/runtime_artifact.json",
        "ops/entry/windows-isolated-serve-v1.json", "ops/entry/windows-startup-closure-v1.json",
        "ai_host/tests/test_synthetic.py", "service_lifecycle_engine/tests/test_synthetic.py",
    ]
    for name in paths:
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"synthetic-frozen-input")
    bindings = {str(path): hashlib.sha256(path.read_bytes()).hexdigest()
                for path in [python, *(source / name for name in paths)]}
    jobs = []
    for label in ["N1", "N2", "N3", "N4", "N5", "N6", "host", "nonhost"]:
        owner = "ai_host" if label in {"N5", "N6", "host"} else "service_lifecycle_engine"
        jobs.append({"id": label, "nodes": [f"{owner}/tests/test_synthetic.py::test_{label}"],
                     "seconds": 600 if label == "host" else 2700 if label == "nonhost" else 20})
    manifest = tmp_path / "inputs.json"
    data = {
        "schema_version": 2, "source_root": str(source), "python": str(python),
        "interpreter_links": {},
        "output_root": str(tmp_path / "packet"),
        "bindings": bindings, "jobs": jobs, "prior_seconds": 97.158,
        "system_environment": {"SYSTEMROOT": r"C:\Windows", "PATH": "synthetic-reviewed-path"},
    }
    manifest.write_text(json.dumps(data))
    output = tmp_path / "packet"
    calls, state = [], {"now": 100.}

    def run(spec, *, artifacts, deadline):
        calls.append((spec, deadline))
        assert spec.stdio.stdin == "null"
        assert spec.stdio.stdout == artifacts / "stdout.log"
        assert spec.stdio.stderr == artifacts / "stderr.log"
        assert spec.argv[1] == "-I" and "-s" in spec.argv and "-x" in spec.argv
        state["now"] += 2.
        if state.get("error"):
            raise state["error"]
        if state.get("change_input"):
            python.write_bytes(b"changed-during-execution")
        suite = Element("testsuite")
        for node in jobs[len(calls) - 1]["nodes"]:
            classname, name = junit_key(node).split("::")
            case = SubElement(suite, "testcase", classname=classname, name=name)
            if state.get("skip"):
                SubElement(case, "skipped")
        ElementTree(suite).write(artifacts / "junit.xml")
        if artifacts.name == "host":
            (artifacts / "stdout.log").write_text(
                '{"event":"owned_control_session_ready","actor_pid":123}\n')
        return {"passed": True}

    monkeypatch.setattr(subject, "ROOT", source)
    monkeypatch.setattr(subject, "monotonic", lambda: state["now"])
    monkeypatch.setattr(subject, "run_owned_job", run)
    return subject, manifest, output, calls, state, data


def test_packet_advances_once_and_charges_existing_budget(monkeypatch, tmp_path):
    subject, manifest, output, calls, _, _ = wired(monkeypatch, tmp_path)
    first = subject.run_next(manifest, output)
    second = subject.run_next(manifest, output)
    assert (first["id"], second["id"]) == ("N1", "N2")
    assert calls[0][1] == 120. and calls[1][1] == 122.
    state = json.loads((output / "state.json").read_text())
    assert state["consumed_seconds"] == pytest.approx(101.158)
    assert state["next_index"] == 2 and not state["failed"]


@pytest.mark.parametrize("fault", ["child", "skip", "input-change"])
def test_failure_is_sticky_and_no_successor_can_dispatch(monkeypatch, tmp_path, fault):
    subject, manifest, output, calls, state, _ = wired(monkeypatch, tmp_path)
    if fault == "child":
        state["error"] = RuntimeError("synthetic-owned-job-failure")
    else:
        state["skip" if fault == "skip" else "change_input"] = True
    with pytest.raises((RuntimeError, ValueError, AssertionError)):
        subject.run_next(manifest, output)
    with pytest.raises((RuntimeError, ValueError, AssertionError)):
        subject.run_next(manifest, output)
    assert len(calls) == 1
    recorded = json.loads((output / "state.json").read_text())
    assert recorded["failed"] and recorded["consumed_seconds"] == pytest.approx(99.158)


def test_changed_manifest_cannot_reset_an_existing_packet(monkeypatch, tmp_path):
    subject, manifest, output, calls, _, data = wired(monkeypatch, tmp_path)
    subject.run_next(manifest, output)
    data["prior_seconds"] = 0
    manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        subject.run_next(manifest, output)
    assert len(calls) == 1


def test_inflight_crash_marker_never_becomes_a_retry(monkeypatch, tmp_path):
    subject, manifest, output, calls, _, _ = wired(monkeypatch, tmp_path)
    subject.run_next(manifest, output)
    state_file = output / "state.json"
    state = json.loads(state_file.read_text())
    state["inflight"] = "N2"
    state_file.write_text(json.dumps(state))
    with pytest.raises(RuntimeError):
        subject.run_next(manifest, output)
    assert len(calls) == 1


def test_exhausted_cumulative_budget_refuses_before_creation(monkeypatch, tmp_path):
    subject, manifest, output, calls, _, data = wired(monkeypatch, tmp_path)
    data["prior_seconds"] = 3596.
    manifest.write_text(json.dumps(data))
    with pytest.raises(TimeoutError):
        subject.run_next(manifest, output)
    assert not calls


def test_exact_eight_jobs_finish_without_allowing_a_ninth_run(monkeypatch, tmp_path):
    subject, manifest, output, calls, _, _ = wired(monkeypatch, tmp_path)
    for index in range(8):
        assert subject.run_next(manifest, output)["passed"]
    with pytest.raises(RuntimeError):
        subject.run_next(manifest, output)
    assert len(calls) == 8


def test_receipt_write_failure_blocks_all_later_dispatch(monkeypatch, tmp_path):
    subject, manifest, output, calls, _, _ = wired(monkeypatch, tmp_path)
    original = subject.save

    def fail_receipt(path, data):
        if path.name == "qualification.json":
            raise OSError("synthetic-receipt-failure")
        return original(path, data)

    monkeypatch.setattr(subject, "save", fail_receipt)
    with pytest.raises(OSError):
        subject.run_next(manifest, output)
    state = json.loads((output / "state.json").read_text())
    assert state["failed"] and state["next_index"] == 0
    with pytest.raises(RuntimeError):
        subject.run_next(manifest, output)
    assert len(calls) == 1


def test_frozen_packet_cannot_be_rebound_to_another_output_root(monkeypatch, tmp_path):
    subject, manifest, _, calls, _, _ = wired(monkeypatch, tmp_path)
    with pytest.raises(ValueError):
        subject.run_next(manifest, tmp_path / "other-packet")
    assert not calls
