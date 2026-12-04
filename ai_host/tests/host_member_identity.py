"""One-shot, test-only identity evidence; no observation or control at import."""
import ctypes as C
from dataclasses import asdict
import hashlib
import json
import math
import os
from pathlib import Path
from time import monotonic as _monotonic

from service_lifecycle_engine._owned_cleanup import raise_failures
from service_lifecycle_engine.tests.native_member_classification import (
    _checked, _kernel as _query_kernel,
)


def _kernel():
    kernel = _query_kernel()
    kernel.WaitForSingleObject.argtypes = (C.c_void_p, C.c_uint32)
    kernel.WaitForSingleObject.restype = C.c_uint32
    return kernel


def _before(deadline):
    if type(deadline) not in (int, float) or not math.isfinite(deadline):
        raise ValueError("A finite original diagnostic deadline is required")
    if _monotonic() >= deadline:
        raise TimeoutError("Host identity diagnostic deadline expired")


def _validate_snapshot(observer, snapshot, deadline):
    _before(deadline)
    members = snapshot.member_pids
    if (observer._closed or observer._released or not observer._native.query.value
            or snapshot.complete is not True or snapshot.errors
            or snapshot.role != "host" or snapshot.scope_id != observer._scope_id
            or snapshot.self_pid != observer._self_pid
            or snapshot.coverage_start != observer._coverage_start
            or snapshot.self_pid not in members
            or len(members) != len(set(members))
            or any(type(pid) is not int or pid <= 0 for pid in members)
            or not snapshot.coverage_start <= snapshot.observed_from <= snapshot.observed_through < deadline):
        raise ValueError("Incomplete, foreign or invalid original host observation")
    expected = "complete-nonempty" if len(members) > 1 else "complete-empty"
    if snapshot.state != expected:
        raise ValueError("Host membership and observation state disagree")


def _live(kernel, handle, pid, job, deadline):
    _before(deadline)
    if _checked(kernel.GetProcessId(handle)) != pid:
        raise ValueError("Retained member PID differs")
    member = C.c_int()
    _checked(kernel.IsProcessInJob(handle, job, C.byref(member)))
    if not member.value:
        raise ValueError("Retained process is not in the original host Job")
    # A process may exit with status 259; only a nonsignaled handle proves liveness.
    wait = kernel.WaitForSingleObject(handle, 0)
    if wait == 0xFFFFFFFF:
        raise C.WinError(C.get_last_error())
    if wait != 258:
        raise ValueError("Retained process is exited or its wait result is unknown")
    _before(deadline)


def _identity(kernel, handle, pid, job, deadline):
    _live(kernel, handle, pid, job, deadline)
    times = [C.c_uint64() for _ in range(4)]
    _checked(kernel.GetProcessTimes(handle, *(C.byref(value) for value in times)))
    if times[0].value <= 0:
        raise ValueError("Missing retained process creation time")
    length = C.c_uint32(32768)
    image = C.create_unicode_buffer(length.value)
    _checked(kernel.QueryFullProcessImageNameW(handle, 0, image, C.byref(length)))
    path = Path(image.value)
    if not path.is_absolute() or not 0 < length.value < 32768:
        raise ValueError("Invalid retained process image path")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while True:
            _before(deadline)
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    _live(kernel, handle, pid, job, deadline)
    return {"pid": pid, "creation_filetime": times[0].value,
            "image_path": image.value, "image_sha256": digest.hexdigest()}


def _write_record(output, record):
    temporary = output.with_name(output.name + ".pending")
    with temporary.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    # The actual diagnostic is Windows-only: rename refuses an existing target.
    os.rename(temporary, output)


def capture_host_members(observer, before, *, deadline, output):
    output = Path(output)
    if output.exists() or output.with_name(output.name + ".pending").exists():
        raise FileExistsError("Diagnostic evidence already exists")
    record = {
        "schema_version": 1, "qualification_passed": False, "complete": False,
        "deadline": deadline if type(deadline) in (int, float) and math.isfinite(deadline) else None,
        "started_at": _monotonic(), "finished_at": None,
        "before": asdict(before), "after": None, "members": [], "errors": [],
    }
    failures = []

    def failed(error, phase, pid=None):
        failures.append(error)
        record["errors"].append({
            "phase": phase, "pid": pid, "type": type(error).__name__,
            "errno": getattr(error, "errno", None), "winerror": getattr(error, "winerror", None),
        })

    holders, kernel, phase, pid = [], None, "authority", None
    with observer._lock:
        try:
            _validate_snapshot(observer, before, deadline)
            # Reserve all handle holders and receipt slots before native acquisition.
            holders = [C.c_void_p() for _ in before.member_pids]
            record["members"] = [
                {"pid": member, "initial": None, "recheck": None, "released": False}
                for member in before.member_pids
            ]
            kernel, job, phase = _kernel(), observer._native.query.value, "identity"
            for holder, row in zip(holders, record["members"]):
                pid = row["pid"]
                _before(deadline)
                holder.value = kernel.OpenProcess(0x101000, False, pid)
                _checked(holder.value)
                row["initial"] = _identity(kernel, holder.value, pid, job, deadline)
            phase, pid = "snapshot", None
            after = observer.snapshot(deadline=deadline, phase="observe")
            record["after"] = asdict(after)
            _validate_snapshot(observer, after, deadline)
            if (after.scope_id != before.scope_id or after.coverage_start != before.coverage_start
                    or set(after.member_pids) != set(before.member_pids)):
                raise ValueError("Original host Job observation changed during identity capture")
            phase = "recheck"
            for holder, row in zip(holders, record["members"]):
                pid = row["pid"]
                row["recheck"] = _identity(kernel, holder.value, pid, job, deadline)
                if row["recheck"] != row["initial"]:
                    raise ValueError("Retained member identity or image bytes changed")
        except BaseException as error:
            failed(error, phase, pid)
        finally:
            for holder, row in zip(holders, record["members"]):
                if holder.value:
                    try:
                        _checked(kernel.CloseHandle(holder.value))
                    except BaseException as error:
                        failed(error, "release", row["pid"])
                    else:
                        row["released"] = True
                        holder.value = None
            if kernel is not None:
                try:
                    _before(deadline)
                except BaseException as error:
                    failed(error, "release-deadline")
    record["finished_at"], record["complete"] = _monotonic(), not failures
    try:
        _write_record(output, record)
    except BaseException as error:
        failed(error, "publish")
    raise_failures("Host identity diagnostic failed", failures)
    return record
