"""Pure Win32-IO guards for the live diagnostic; never create or inspect processes."""
from dataclasses import replace
import hashlib
import json
from threading import RLock
from types import SimpleNamespace

import pytest


class Kernel:
    def __init__(self, world):
        self.world = world
        self.opened = {}
        self.close_attempts = []

    def OpenProcess(self, access, inherit, pid):
        assert access == 0x101000 and not inherit
        assert pid in (101, 102, 103)
        if pid == self.world.open_failure:
            raise OSError(5, "synthetic query denial")
        handle = pid + 1000
        self.opened[handle] = pid
        return handle

    def GetProcessId(self, handle):
        pid = self.opened[handle]
        return pid + 1 if pid == self.world.wrong_pid else pid

    def IsProcessInJob(self, handle, job, result):
        assert job == 900
        pid = self.opened[handle]
        result._obj.value = pid != self.world.foreign_pid and not (
            self.world.queries > 1 and pid == self.world.late_foreign_pid)
        return 1

    def WaitForSingleObject(self, handle, timeout):
        assert timeout == 0
        pid = self.opened[handle]
        if pid == self.world.interrupted_pid:
            raise KeyboardInterrupt("synthetic interruption")
        dead = pid == self.world.dead_pid
        dead |= self.world.queries > 1 and pid == self.world.late_dead_pid
        return 0 if dead else 258

    def GetExitCodeProcess(self, handle, result):
        result._obj.value = 259
        return 1

    def GetProcessTimes(self, handle, created, exited, kernel, user):
        pid = self.opened[handle]
        created._obj.value = pid * 100 + (
            self.world.queries > 1 and pid == self.world.changed_birth_pid)
        return 1

    def QueryFullProcessImageNameW(self, handle, flags, buffer, length):
        assert flags == 0
        pid = self.opened[handle]
        self.world.image_reads.append(pid)
        buffer.value = str(self.world.images[pid])
        length._obj.value = len(buffer.value)
        return 1

    def CloseHandle(self, handle):
        assert handle != 900
        self.close_attempts.append(handle)
        if self.opened[handle] == self.world.close_failure:
            raise OSError(6, "synthetic release failure")
        del self.opened[handle]
        if self.world.expire_on_release:
            self.world.now = 120.0
        return 1


@pytest.fixture
def world(monkeypatch, tmp_path):
    from ai_host.tests import host_member_identity as subject
    from service_lifecycle_engine import _host_observer, _windows_job_snapshot as query

    state = SimpleNamespace(
        now=100.0, queries=0, replacement=None, image_reads=[],
        open_failure=None, wrong_pid=None, foreign_pid=None, dead_pid=None,
        late_dead_pid=None, late_foreign_pid=None, changed_birth_pid=None, close_failure=None,
        interrupted_pid=None, mutate_image=False, expire_after=False,
        expire_on_release=False,
        output=tmp_path / "identity.json", subject=subject, images={},
    )
    for pid in (101, 102, 103):
        path = tmp_path / f"image-{pid}.exe"
        path.write_bytes(b"synthetic-helper" if pid == 103 else b"synthetic-actor")
        state.images[pid] = path
    state.kernel = Kernel(state)

    def page(handle, capacity):
        assert handle == 900 and capacity >= 3
        state.queries += 1
        if state.queries > 1:
            if state.mutate_image:
                state.images[103].write_bytes(b"changed image")
            if state.expire_after:
                state.now = 120.0
        members = state.replacement if state.queries > 1 and state.replacement else (101, 102, 103)
        return len(members), len(members), members

    monkeypatch.setattr(query, "_query_page", page)
    monkeypatch.setattr(query, "_query_active_count", lambda handle: 3)
    monkeypatch.setattr(query, "_monotonic", lambda: state.now)
    monkeypatch.setattr(_host_observer, "_monotonic", lambda: state.now)
    monkeypatch.setattr(subject, "_monotonic", lambda: state.now, raising=False)
    monkeypatch.setattr(subject, "_kernel", lambda: state.kernel, raising=False)
    scope = object.__new__(_host_observer.HostObservationScope)
    scope._native = SimpleNamespace(query=SimpleNamespace(value=900))
    scope._self_pid, scope._scope_id, scope._coverage_start = 101, "original-host", 10.0
    scope._closed = scope._released = False
    scope._lock = RLock()
    state.scope = scope
    state.before = scope.snapshot(deadline=120.0, phase="observe")
    return state


def capture(world, *, before=None, deadline=120.0):
    return world.subject.capture_host_members(
        world.scope, world.before if before is None else before,
        deadline=deadline, output=world.output,
    )


def receipt(world):
    assert world.output.is_file(), "diagnostic must retain its observation"
    return json.loads(world.output.read_text(encoding="utf-8"))


def test_records_every_member_and_rechecks_identity_without_granting_control(world):
    capture(world)
    data = receipt(world)
    assert data["complete"] is True and data["qualification_passed"] is False
    assert data["errors"] == []
    assert data["before"]["member_pids"] == data["after"]["member_pids"] == [101, 102, 103]
    assert data["before"]["scope_id"] == data["after"]["scope_id"] == "original-host"
    assert [row["pid"] for row in data["members"]] == [101, 102, 103]
    extra = data["members"][2]
    assert extra["initial"] == extra["recheck"] == {
        "pid": 103, "creation_filetime": 10300,
        "image_path": str(world.images[103]),
        "image_sha256": hashlib.sha256(b"synthetic-helper").hexdigest(),
    }
    assert all(row["released"] is True for row in data["members"])
    assert not world.kernel.opened and len(world.kernel.close_attempts) == 3
    assert not world.scope._closed and world.scope._native.query.value == 900


@pytest.mark.parametrize("case", [
    "unknown", "errors", "foreign-scope", "missing-self", "duplicates",
    "coverage", "workload", "state", "closed", "expired", "nonfinite",
])
def test_invalid_authority_never_acquires_member_handles(world, case):
    changes = {
        "unknown": {"complete": False, "state": "unknown"},
        "errors": {"errors": ("synthetic-query-error",)},
        "foreign-scope": {"scope_id": "another-scope"},
        "missing-self": {"member_pids": (102, 103)},
        "duplicates": {"member_pids": (101, 102, 102)},
        "coverage": {"coverage_start": 11.0},
        "workload": {"role": "workload", "self_pid": None},
        "state": {"state": "complete-empty"},
    }
    if case == "closed":
        world.scope._closed = True
    if case == "expired":
        world.now = 120.0
    with pytest.raises(ExceptionGroup):
        capture(world, before=replace(world.before, **changes.get(case, {})),
                deadline=float("nan") if case == "nonfinite" else 120.0)
    assert receipt(world)["complete"] is False
    assert receipt(world)["errors"]
    assert world.kernel.opened == {} and world.kernel.close_attempts == []


@pytest.mark.parametrize("field", ["wrong_pid", "foreign_pid", "dead_pid"])
def test_wrong_identity_or_exited_259_cannot_be_reported_as_live(world, field):
    setattr(world, field, 102)
    with pytest.raises(ExceptionGroup):
        capture(world)
    data = receipt(world)
    assert data["complete"] is False and data["errors"]
    assert 102 not in world.image_reads
    assert world.kernel.opened == {}


@pytest.mark.parametrize("fault", ["replacement", "death", "membership", "birth", "image", "deadline"])
def test_second_observation_must_remain_same_live_identity(world, fault):
    if fault == "replacement":
        world.replacement = (101, 102, 104)
    elif fault == "death":
        world.late_dead_pid = 102
    elif fault == "membership":
        world.late_foreign_pid = 102
    elif fault == "birth":
        world.changed_birth_pid = 102
    elif fault == "image":
        world.mutate_image = True
    else:
        world.expire_after = True
    with pytest.raises(ExceptionGroup):
        capture(world)
    data = receipt(world)
    assert data["complete"] is False and data["after"] is not None
    assert data["errors"] and not world.kernel.opened
    assert len(world.kernel.close_attempts) == 3


def test_release_failure_is_retained_and_does_not_skip_other_releases(world):
    world.close_failure = 102
    with pytest.raises(ExceptionGroup):
        capture(world)
    data = receipt(world)
    assert data["complete"] is False
    assert [error["phase"] for error in data["errors"]] == ["release"]
    assert {row["pid"]: row["released"] for row in data["members"]} == {
        101: True, 102: False, 103: True,
    }
    assert set(world.kernel.close_attempts) == {1101, 1102, 1103}


def test_finishing_release_after_deadline_does_not_certify_capture(world):
    world.expire_on_release = True
    with pytest.raises(ExceptionGroup):
        capture(world)
    assert receipt(world)["complete"] is False
    assert not world.kernel.opened


def test_primary_query_failure_and_release_failure_are_both_preserved(world):
    world.open_failure, world.close_failure = 102, 101
    with pytest.raises(ExceptionGroup) as caught:
        capture(world)
    data = receipt(world)
    assert [error["phase"] for error in data["errors"]] == ["identity", "release"]
    assert [error.errno for error in caught.value.exceptions] == [5, 6]
    assert world.kernel.close_attempts == [1101]


def test_interruption_still_releases_owned_queries_and_persists_partial_receipt(world):
    world.interrupted_pid = 102
    with pytest.raises(KeyboardInterrupt):
        capture(world)
    assert receipt(world)["complete"] is False
    assert receipt(world)["errors"][0]["type"] == "KeyboardInterrupt"
    assert not world.kernel.opened


def test_publication_failure_does_not_replace_primary_query_failure(world, monkeypatch):
    world.open_failure = 102

    def denied(*args):
        raise OSError(28, "synthetic receipt failure")

    monkeypatch.setattr(world.subject, "_write_record", denied, raising=False)
    with pytest.raises(ExceptionGroup) as caught:
        capture(world)
    assert [error.errno for error in caught.value.exceptions] == [5, 28]
    assert not world.kernel.opened


def test_existing_evidence_is_not_replaced_or_used_to_acquire_handles(world):
    world.output.write_bytes(b"original evidence")
    with pytest.raises(FileExistsError):
        capture(world)
    assert world.output.read_bytes() == b"original evidence"
    assert world.kernel.opened == {} and world.kernel.close_attempts == []
