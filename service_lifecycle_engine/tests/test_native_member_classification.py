"""Verify the native oracle's identity policy without native calls or children."""
import hashlib
import json
from threading import RLock
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("case", [
    "no-helpers", "two-helpers", "one-pair", "one-pair-excess",
    "direct-no-helper", "direct-one-helper", "direct-excess",
    "direct-image-conflict", "partial-overlap",
    "missing-actor", "excess-helpers", "unknown",
    "foreign-image", "changed-image", "outside-job", "reused-pid", "exited",
    "changed-members", "deadline", "open-failure", "close-failure", "close-deadline",
])
def test_classified_membership_requires_exact_images_and_live_same_job_handles(
        monkeypatch, tmp_path, case):
    from service_lifecycle_engine.tests import native_member_classification as subject

    images, descriptor = {}, {}
    for role in ("creator", "actor", "helper", "foreign"):
        path = tmp_path / (role + ".exe")
        path.write_bytes(role.encode())
        images[role] = path
        if role != "foreign":
            descriptor[role] = {
                "path": str(path),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
    if case.startswith("direct-") and case != "direct-image-conflict" or case == "partial-overlap":
        descriptor["actor"] = dict(descriptor["creator"])
    descriptor_path = tmp_path / "descriptor.json"
    descriptor_path.write_text(json.dumps(descriptor), encoding="utf-8")
    monkeypatch.setattr(subject, "DESCRIPTOR", descriptor_path)
    if case == "changed-image":
        images["helper"].write_bytes(b"changed")
    clock = SimpleNamespace(now=0.)
    monkeypatch.setattr(subject, "monotonic", lambda: clock.now)
    members = (10, 11, 20, 21) if case == "no-helpers" else (10, 11, 20, 21, 30, 31)
    creators, actors = {10, 20}, {11, 21}
    if case in {"one-pair", "one-pair-excess"}:
        creators, actors = {20}, {21}
        members = (20, 21, 30) if case == "one-pair" else (20, 21, 30, 31)
    if case.startswith("direct-"):
        creators, actors = {20}, {20}
        members = (20,) if case == "direct-no-helper" else (20, 30)
        if case == "direct-excess":
            members += (31,)
    if case == "partial-overlap":
        creators, actors, members = {10, 20}, {10, 21}, (10, 20, 21, 30)
    if case == "missing-actor":
        members = (10, 20, 21, 30, 31)
    if case == "excess-helpers":
        members += (32,)

    def snapshot(pids):
        return SimpleNamespace(
            complete=case != "unknown", errors=(), member_pids=pids,
            state="complete-nonempty", role="workload", scope_id="owned",
        )

    class Scope:
        _lock = RLock()
        _scope_id = "owned"
        _native = SimpleNamespace(handle=99)

        def _check(self):
            pass

        def snapshot(self, *, deadline, phase):
            assert deadline == 20. and phase == "observe"
            return snapshot(members[:-1] if case == "changed-members" else members)

    class Kernel:
        def __init__(self):
            self.opened, self.closed = [], []

        def OpenProcess(self, access, inherit, pid):
            assert access == 0x1000 and inherit is False
            if case == "open-failure" and pid == 30:
                raise OSError("read access denied")
            self.opened.append(pid + 1000)
            return pid + 1000

        def GetProcessId(self, handle):
            return 999 if case == "reused-pid" and handle == 1030 else handle - 1000

        def IsProcessInJob(self, handle, job, result):
            assert job == 99
            result._obj.value = int(not (case == "outside-job" and handle == 1030))
            return 1

        def QueryFullProcessImageNameW(self, handle, flags, buffer, length):
            assert flags == 0
            pid = handle - 1000
            role = "creator" if pid in (10, 20) else "actor" if pid in (11, 21) else "helper"
            if case == "foreign-image" and pid == 30:
                role = "foreign"
            buffer.value = str(images[role])
            length._obj.value = len(buffer.value)
            if case == "deadline" and pid == 30:
                clock.now = 21.
            return 1

        def GetProcessTimes(self, handle, creation, exit_time, kernel, user):
            creation._obj.value = handle + 123
            return 1

        def GetExitCodeProcess(self, handle, code):
            code._obj.value = 0 if case == "exited" and handle == 1030 else 259
            return 1

        def CloseHandle(self, handle):
            self.closed.append(handle)
            if case == "close-deadline":
                clock.now = 21.
            if case == "close-failure" and handle == 1030:
                raise OSError("query handle close failed")
            return 1

    kernel = Kernel()
    monkeypatch.setattr(subject, "_kernel", lambda: kernel)

    def verify():
        return subject.assert_members(
            Scope(), snapshot(members), creators=creators, actors=actors, deadline=20.)

    if case in {"no-helpers", "two-helpers", "one-pair", "direct-no-helper", "direct-one-helper"}:
        verify()
        assert len(kernel.opened) == len(members)
    else:
        with pytest.raises((AssertionError, OSError, TimeoutError)):
            verify()
    assert kernel.closed == list(reversed(kernel.opened))
