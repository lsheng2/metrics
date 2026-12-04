"""External WorkloadScope identity oracle; query handles never grant process control."""
from contextlib import ExitStack
import ctypes as C
import hashlib
import json
import math
import os
from pathlib import Path
from time import monotonic

DESCRIPTOR = Path(__file__).with_name("windows_runtime_helpers.json")


def _kernel():
    dll = C.WinDLL("kernel32.dll", use_last_error=True)
    signatures = {
        "OpenProcess": (C.c_void_p, [C.c_uint32, C.c_int, C.c_uint32]),
        "CloseHandle": (C.c_int, [C.c_void_p]),
        "GetProcessId": (C.c_uint32, [C.c_void_p]),
        "IsProcessInJob": (C.c_int, [C.c_void_p, C.c_void_p, C.POINTER(C.c_int)]),
        "QueryFullProcessImageNameW": (
            C.c_int, [C.c_void_p, C.c_uint32, C.c_void_p, C.POINTER(C.c_uint32)]),
        "GetProcessTimes": (
            C.c_int, [C.c_void_p, *([C.POINTER(C.c_uint64)] * 4)]),
        "GetExitCodeProcess": (C.c_int, [C.c_void_p, C.POINTER(C.c_uint32)]),
    }
    for name, (result, arguments) in signatures.items():
        function = getattr(dll, name)
        function.restype, function.argtypes = result, arguments
    return dll


def _checked(value):
    if not value:
        raise C.WinError(C.get_last_error())
    return value


def _before(deadline):
    if monotonic() >= deadline:
        raise TimeoutError("Classified membership exceeded its original deadline")


def _live_member(kernel, handle, pid, job):
    assert kernel.GetProcessId(handle) == pid
    member, code = C.c_int(), C.c_uint32()
    _checked(kernel.IsProcessInJob(handle, job, C.byref(member)))
    assert member.value
    _checked(kernel.GetExitCodeProcess(handle, C.byref(code)))
    assert code.value == 259


def _image(kernel, handle, expected):
    length = C.c_uint32(32768)
    path = C.create_unicode_buffer(length.value)
    _checked(kernel.QueryFullProcessImageNameW(handle, 0, path, C.byref(length)))
    assert os.path.normcase(path.value) == os.path.normcase(expected["path"])
    with Path(path.value).open("rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == expected["sha256"]
    times = [C.c_uint64() for _ in range(4)]
    _checked(kernel.GetProcessTimes(handle, *(C.byref(value) for value in times)))
    assert times[0].value > 0


def _close(kernel, handle):
    _checked(kernel.CloseHandle(handle))


def assert_members(scope, observed, *, creators, actors, deadline):
    assert type(deadline) in (int, float) and math.isfinite(deadline)
    _before(deadline)
    assert creators and actors and len(creators) == len(actors)
    assert not creators & actors or creators == actors
    expected = creators | actors
    assert observed.complete and not observed.errors and observed.role == "workload"
    assert observed.state == "complete-nonempty"
    assert observed.scope_id == scope._scope_id
    members = set(observed.member_pids)
    assert len(members) == len(observed.member_pids)
    assert expected <= members
    assert len(members - expected) <= len(creators)
    descriptor = json.loads(DESCRIPTOR.read_text(encoding="utf-8"))
    assert set(descriptor) == {"creator", "actor", "helper"}
    if creators == actors:
        assert descriptor["creator"] == descriptor["actor"]
    kernel = _kernel()
    with scope._lock, ExitStack() as cleanup:
        scope._check()
        job = scope._native.handle
        retained = []
        for pid in observed.member_pids:
            _before(deadline)
            handle = _checked(kernel.OpenProcess(0x1000, False, pid))
            cleanup.callback(_close, kernel, handle)
            retained.append((pid, handle))
            _live_member(kernel, handle, pid, job)
            role = "creator" if pid in creators else "actor" if pid in actors else "helper"
            _image(kernel, handle, descriptor[role])
        _before(deadline)
        final = scope.snapshot(deadline=deadline, phase="observe")
        assert final.complete and not final.errors and final.role == "workload"
        assert final.scope_id == observed.scope_id and set(final.member_pids) == members
        for pid, handle in retained:
            _before(deadline)
            _live_member(kernel, handle, pid, job)
        _before(deadline)
    _before(deadline)
