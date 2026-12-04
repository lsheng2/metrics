"""Classified equality and actual final-snapshot witness, with native IO doubled."""
from dataclasses import asdict
import hashlib
import json
import pytest

from ai_host.tests.test_host_member_identity import world


@pytest.fixture
def classified(world, monkeypatch):
    from ai_host.tests import host_member_classification as subject

    world.images[102] = world.images[101]
    actor = {"path": str(world.images[101]),
             "sha256": hashlib.sha256(b"synthetic-actor").hexdigest()}
    helper = {"path": str(world.images[103]),
              "sha256": hashlib.sha256(b"synthetic-helper").hexdigest()}
    world.descriptor = {"creator": actor.copy(), "actor": actor.copy(), "helper": helper}
    world.classifier = subject
    monkeypatch.setattr(subject, "_read_descriptor", lambda: world.descriptor, raising=False)
    return world


def admit(value, *, creation=102, actor=102, snapshot=None, output=None):
    return value.classifier.assert_host_members(
        value.scope, value.before if snapshot is None else snapshot,
        child_creation_pid=creation, child_actor_pid=actor,
        deadline=120.0, output=value.output if output is None else output,
    )


def test_real_collector_admits_exact_pinned_helper_without_filtering_members(classified):
    proof = admit(classified)
    assert proof["complete"] is True and proof["qualification_passed"] is False
    assert proof["before"]["member_pids"] == (101, 102, 103)
    assert proof["before"]["state"] == "complete-nonempty"
    assert set(classified.kernel.close_attempts) == {1101, 1102, 1103}
    assert classified.scope.snapshot(deadline=120.0, phase="observe").member_pids == (101, 102, 103)


@pytest.mark.parametrize("fault", ["helper-path", "helper-hash", "actor-hash", "missing-role",
                                  "self-collision", "mismatched-collapsed-role"])
def test_unknown_images_missing_roles_and_invalid_collisions_refuse(classified, fault, tmp_path):
    creation = actor = 102
    if fault == "helper-path":
        wrong = tmp_path / "conhost.exe.lookalike"
        wrong.write_bytes(b"synthetic-helper")
        classified.images[103] = wrong
    elif fault == "helper-hash":
        classified.images[103].write_bytes(b"other helper")
    elif fault == "actor-hash":
        classified.images[101].write_bytes(b"other actor")
    elif fault == "missing-role":
        actor = 104
    elif fault == "self-collision":
        creation = 101
    else:
        classified.descriptor["creator"]["sha256"] = "0" * 64
    with pytest.raises((AssertionError, ValueError)):
        admit(classified, creation=creation, actor=actor)
    assert not classified.kernel.opened


def test_two_fully_pinned_helpers_are_still_refused(classified, monkeypatch):
    from service_lifecycle_engine import _windows_job_snapshot as query

    classified.images[104] = classified.images[103]

    def open_member(access, inherit, pid):
        assert access == 0x101000 and not inherit and pid in (101, 102, 103, 104)
        classified.kernel.opened[pid + 1000] = pid
        return pid + 1000

    monkeypatch.setattr(classified.kernel, "OpenProcess", open_member)
    monkeypatch.setattr(query, "_query_page", lambda *args: (4, 4, (101, 102, 103, 104)))
    monkeypatch.setattr(query, "_query_active_count", lambda *args: 4)
    before = classified.scope.snapshot(deadline=120.0, phase="observe")
    with pytest.raises(AssertionError):
        admit(classified, snapshot=before)
    assert set(classified.kernel.close_attempts) == {1101, 1102, 1103, 1104}


@pytest.mark.parametrize("fault", [
    "scope", "members", "phase", "released", "deadline", "duplicate", "nonfinite", "schema-bool",
])
def test_final_readback_requires_the_actual_final_snapshot_and_complete_proof(
        classified, tmp_path, fault):
    observed = classified.scope.snapshot(deadline=120.0, phase="final")
    path = tmp_path / "final-members.json"
    classified.subject.capture_host_members(
        classified.scope, observed, deadline=120.0, output=path)
    scope = json.loads(json.dumps(asdict(observed)))
    proof = json.loads(path.read_text())
    if fault == "scope":
        scope["scope_id"] = "unrelated-scope"
    elif fault == "members":
        scope["member_pids"] = [101, 102]
    elif fault == "phase":
        scope["phase"] = "observe"
    elif fault == "released":
        proof["members"][0]["released"] = False
    elif fault == "deadline":
        proof["finished_at"] = 120.0
    elif fault == "nonfinite":
        proof["deadline"] = float("nan")
    elif fault == "schema-bool":
        proof["schema_version"] = True
    else:
        proof["members"].append(proof["members"][0].copy())
    path.write_text(json.dumps(proof))
    with pytest.raises((AssertionError, ValueError)):
        classified.classifier.require_final_membership(
            tmp_path, scope, child_creation_pid=102, child_actor_pid=102, deadline=120.0)


def test_final_readback_never_reopens_processes(classified, tmp_path, monkeypatch):
    observed = classified.scope.snapshot(deadline=120.0, phase="final")
    classified.subject.capture_host_members(
        classified.scope, observed, deadline=120.0, output=tmp_path / "final-members.json")

    def forbidden(*args):
        raise AssertionError("Final readback cannot query a process after host exit")

    monkeypatch.setattr(classified.subject, "_kernel", forbidden)
    result = classified.classifier.require_final_membership(
        tmp_path, json.loads(json.dumps(asdict(observed))),
        child_creation_pid=102, child_actor_pid=102, deadline=120.0)
    assert result["before"]["phase"] == "final"


def test_witness_returns_original_object_and_preserves_deadline_without_recursion(
        classified, tmp_path, monkeypatch):
    kind = type(classified.scope)
    original = kind.snapshot
    seen = []

    def watched(scope, *, deadline, phase):
        result = original(scope, deadline=deadline, phase=phase)
        seen.append((scope, deadline, phase, result))
        return result

    monkeypatch.setattr(kind, "snapshot", watched)
    (tmp_path / "finalizer-return").write_text(
        json.dumps({"child_creation_pid": 102, "child_pid": 102, "nonce": "test-nonce"}))
    with classified.classifier.final_membership_witness(classified.scope, tmp_path):
        result = classified.scope.snapshot(deadline=117.0, phase="final")
    assert kind.snapshot is watched
    assert [call[2] for call in seen] == ["final", "observe"]
    assert all(call[1] == 117.0 for call in seen)
    assert result is seen[0][3]
    proof = json.loads((tmp_path / "final-members.json").read_text())
    assert proof["before"] == json.loads(json.dumps(asdict(result)))


@pytest.mark.parametrize("case", ["phase", "instance", "body-error"])
def test_witness_is_scoped_and_restores_after_body_error(classified, tmp_path, case):
    kind = type(classified.scope)
    original = kind.snapshot
    other = object.__new__(kind)
    for name in kind.__slots__:
        setattr(other, name, getattr(classified.scope, name))
    context = classified.classifier.final_membership_witness(classified.scope, tmp_path)
    if case == "body-error":
        with pytest.raises(RuntimeError):
            with context:
                raise RuntimeError("synthetic body failure")
    else:
        with context:
            (other if case == "instance" else classified.scope).snapshot(
                deadline=120.0, phase="final" if case == "instance" else "pre-cleanup")
    assert kind.snapshot is original
    assert not (tmp_path / "final-members.json").exists()


def test_witness_failure_cannot_certify_exit_three_and_still_restores(
        classified, tmp_path):
    original = type(classified.scope).snapshot
    (tmp_path / "finalizer-return").write_text(
        json.dumps({"child_creation_pid": 102, "child_pid": 102, "nonce": "test-nonce"}))
    classified.images[103].write_bytes(b"unrecognized helper")
    with pytest.raises(AssertionError):
        with classified.classifier.final_membership_witness(classified.scope, tmp_path):
            classified.scope.snapshot(deadline=120.0, phase="final")
    assert type(classified.scope).snapshot is original
    assert not classified.kernel.opened
