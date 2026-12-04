"""Exact inner-role oracle and transparent witness; never production filtering."""
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import re

from ai_host.tests import host_member_identity as identity
from service_lifecycle_engine.tests.native_member_classification import DESCRIPTOR


def _unique(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("Duplicate inner membership evidence field")
        value[key] = item
    return value


def _read(path):
    return json.loads(Path(path).read_bytes(), object_pairs_hook=_unique)


def _read_descriptor():
    value = _read(DESCRIPTOR)
    assert set(value) == {"creator", "actor", "helper"}
    for image in value.values():
        assert set(image) == {"path", "sha256"}
        assert type(image["path"]) is str and Path(image["path"]).is_absolute()
        assert type(image["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", image["sha256"])
    return value


def _role_images(self_pid, child_creation_pid, child_actor_pid, descriptor):
    assert all(type(pid) is int and pid > 0
               for pid in (self_pid, child_creation_pid, child_actor_pid))
    assert self_pid not in {child_creation_pid, child_actor_pid}
    if child_creation_pid == child_actor_pid:
        assert descriptor["creator"] == descriptor["actor"]
    return {self_pid: descriptor["actor"], child_creation_pid: descriptor["creator"],
            child_actor_pid: descriptor["actor"]}


def _validate_record(record, *, child_creation_pid, child_actor_pid, deadline):
    assert type(deadline) in (int, float) and math.isfinite(deadline)
    assert type(record["schema_version"]) is int and record["schema_version"] == 1
    assert record["complete"] is True
    assert record["qualification_passed"] is False and not record["errors"]
    before, after = record["before"], record["after"]
    times = [record[key] for key in ("deadline", "started_at", "finished_at")]
    times += [snapshot[key] for snapshot in (before, after)
              for key in ("coverage_start", "observed_from", "observed_through")]
    assert all(type(value) in (int, float) and math.isfinite(value) for value in times)
    for snapshot in (before, after):
        assert snapshot["complete"] is True and not snapshot["errors"]
        assert snapshot["role"] == "host" and snapshot["state"] == "complete-nonempty"
        assert snapshot["self_pid"] == before["self_pid"]
        assert snapshot["scope_id"] == before["scope_id"]
        assert snapshot["coverage_start"] == before["coverage_start"]
        assert snapshot["self_pid"] in snapshot["member_pids"]
        assert snapshot["coverage_start"] <= snapshot["observed_from"] <= snapshot["observed_through"]
    assert before["phase"] in {"observe", "final"} and after["phase"] == "observe"
    assert (before["observed_through"] <= record["started_at"]
            <= after["observed_from"] <= after["observed_through"]
            <= record["finished_at"] < min(deadline, record["deadline"]))
    descriptor = _read_descriptor()
    roles = _role_images(before["self_pid"], child_creation_pid, child_actor_pid, descriptor)
    seen, helpers = set(), set()
    for row in record["members"]:
        pid, initial = row["pid"], row["initial"]
        assert type(pid) is int and pid > 0 and pid not in seen
        seen.add(pid)
        assert row["released"] is True and initial == row["recheck"]
        assert set(initial) == {"pid", "creation_filetime", "image_path", "image_sha256"}
        assert initial["pid"] == pid
        assert type(initial["creation_filetime"]) is int and initial["creation_filetime"] > 0
        expected = roles.get(pid)
        if expected is None:
            helpers.add(pid)
            expected = descriptor["helper"]
        assert os.path.normcase(initial["image_path"]) == os.path.normcase(expected["path"])
        assert initial["image_sha256"] == expected["sha256"]
    assert len(helpers) <= 1
    # Every row must be one required role or the verified helper; presence alone is insufficient.
    assert seen == set(roles) | helpers
    for snapshot in (before, after):
        assert len(snapshot["member_pids"]) == len(seen)
        assert set(snapshot["member_pids"]) == seen
    return record


def assert_host_members(observer, snapshot, *, child_creation_pid, child_actor_pid, deadline, output):
    assert snapshot.complete is True and not snapshot.errors and snapshot.role == "host"
    _role_images(snapshot.self_pid, child_creation_pid, child_actor_pid, _read_descriptor())
    record = identity.capture_host_members(observer, snapshot, deadline=deadline, output=output)
    return _validate_record(record, child_creation_pid=child_creation_pid,
                            child_actor_pid=child_actor_pid, deadline=deadline)


@contextmanager
def final_membership_witness(observer, directory):
    kind, directory = type(observer), Path(directory)
    original = kind.snapshot

    def witnessed(scope, *, deadline, phase):
        observed = original(scope, deadline=deadline, phase=phase)
        if scope is observer and phase == "final":
            returned = _read(directory / "finalizer-return")
            assert_host_members(
                observer, observed, child_creation_pid=returned["child_creation_pid"],
                child_actor_pid=returned["child_pid"], deadline=deadline,
                output=directory / "final-members.json",
            )
        return observed

    kind.snapshot = witnessed
    try:
        yield
    finally:
        kind.snapshot = original


def require_final_membership(directory, final_scope, *, child_creation_pid, child_actor_pid, deadline):
    assert final_scope["phase"] == "final"
    record = _read(Path(directory) / "final-members.json")
    assert record["before"] == json.loads(json.dumps(final_scope, allow_nan=False))
    return _validate_record(record, child_creation_pid=child_creation_pid,
                            child_actor_pid=child_actor_pid, deadline=deadline)
