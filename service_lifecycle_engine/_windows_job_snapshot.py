"""Normalize Job observations without granting authority from member identifiers."""

import ctypes
from dataclasses import dataclass
from functools import cache
import math
import os
import struct
from time import monotonic as _monotonic
from typing import Literal


@dataclass(frozen=True, slots=True)
class JobObservation:
    state: Literal["unknown", "complete-empty", "complete-nonempty"]
    member_pids: tuple[int, ...]
    errors: tuple[str, ...]
    complete: bool


def decode_member_page(
    data: bytes, *, capacity: int, pointer_size: int, succeeded: bool, winerror: int
) -> tuple[int, int, tuple[int, ...]]:
    if not succeeded:
        if winerror == 234:
            raise BufferError("Job member buffer is incomplete")
        raise OSError(winerror, "Job member query failed", None, winerror)
    if type(capacity) is not int or capacity < 1:
        raise ValueError("Job member capacity must be positive")
    if type(pointer_size) is not int or pointer_size not in (4, 8):
        raise ValueError("Unsupported Job member pointer width")
    if len(data) < 8:
        raise ValueError("Job member header is incomplete")
    assigned, returned = struct.unpack_from("<II", data)
    if returned > capacity or returned > assigned:
        raise ValueError("Job member counts exceed their bounds")
    if len(data) < 8 + returned * pointer_size:
        raise ValueError("Job member payload is incomplete")
    pointer_format = "I" if pointer_size == 4 else "Q"
    members = struct.unpack_from(f"<{returned}{pointer_format}", data, 8)
    if any(pid == 0 for pid in members) or len(set(members)) != returned:
        raise ValueError("Job member identifiers must be positive and unique")
    return assigned, returned, members


@cache
def _query_function():
    if os.name != "nt":
        raise OSError("Windows Job observation is unsupported on this platform")
    function = ctypes.WinDLL("kernel32.dll", use_last_error=True).QueryInformationJobObject
    function.argtypes = (
        ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p,
        ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32),
    )
    function.restype = ctypes.c_int
    return function


def _query_information(handle: int, information_class: int, buffer) -> tuple[bool, int, int]:
    if type(handle) is not int or handle <= 0:
        raise ValueError("A retained Job handle is required; ambient queries are forbidden")
    written = ctypes.c_uint32()
    succeeded = _query_function()(
        handle, information_class, buffer, ctypes.sizeof(buffer), ctypes.byref(written)
    )
    error = ctypes.get_last_error()
    return bool(succeeded), error, written.value


def _query_page(handle, capacity: int) -> tuple[int, int, tuple[int, ...]]:
    pointer_size = ctypes.sizeof(ctypes.c_void_p)
    buffer = ctypes.create_string_buffer(8 + capacity * pointer_size)
    succeeded, error, written = _query_information(handle, 3, buffer)
    if succeeded and not 8 <= written <= ctypes.sizeof(buffer):
        raise ValueError("Job member query returned an invalid initialized length")
    return decode_member_page(
        buffer.raw[:written] if succeeded else b"",
        capacity=capacity, pointer_size=pointer_size, succeeded=succeeded, winerror=error,
    )


def _query_active_count(handle) -> int:
    buffer = ctypes.create_string_buffer(48)
    succeeded, error, written = _query_information(handle, 1, buffer)
    if not succeeded:
        raise OSError(error, "Job accounting query failed", None, error)
    if written != ctypes.sizeof(buffer):
        raise ValueError("Job accounting query returned an invalid initialized length")
    # Four LARGE_INTEGERs precede page faults, total, active and terminated DWORDs.
    return struct.unpack_from("<I", buffer.raw, 40)[0]


def _error_code(phase: str, error: OSError | ValueError) -> str:
    native = getattr(error, "winerror", None)
    if native is None:
        native = getattr(error, "errno", None)
    return f"{phase}:{type(error).__name__}:{native}"


def read_job_snapshot(
    handle, *, role: str, self_pid: int | None, deadline: float,
) -> JobObservation:
    members: tuple[int, ...] = ()

    def unknown(reason: str) -> JobObservation:
        errors = (reason,)
        if _monotonic() >= deadline and reason != "deadline":
            errors += ("deadline",)
        return JobObservation("unknown", members, errors, False)

    if not math.isfinite(deadline):
        return unknown("invalid-deadline")
    if role not in ("workload", "host"):
        return unknown("invalid-role")
    if role == "host" and (type(self_pid) is not int or self_pid <= 0):
        return unknown("invalid-self")

    capacity = 64
    reason = "unstable-members"
    for _ in range(3):
        if _monotonic() >= deadline:
            return unknown("deadline")
        try:
            assigned, returned, current = _query_page(handle, capacity)
        except BufferError:
            capacity *= 2
            reason = "member-buffer-incomplete"
            continue
        except (OSError, ValueError) as error:
            return unknown(_error_code("members", error))
        if _monotonic() >= deadline:
            return unknown("deadline")
        if (
            type(assigned) is not int or type(returned) is not int
            or returned < 0 or assigned < returned or returned > capacity
            or returned != len(current) or len(set(current)) != returned
            or any(type(pid) is not int or pid <= 0 for pid in current)
        ):
            return unknown("invalid-members")
        members = tuple(current)
        if assigned != returned:
            capacity *= 2
            reason = "member-list-incomplete"
            continue
        if _monotonic() >= deadline:
            return unknown("deadline")
        try:
            active = _query_active_count(handle)
        except (OSError, ValueError) as error:
            return unknown(_error_code("accounting", error))
        if _monotonic() >= deadline:
            return unknown("deadline")
        if type(active) is not int or active < 0:
            return unknown("invalid-active-count")
        if active != returned:
            reason = "membership-accounting-mismatch"
            continue
        if role == "host" and self_pid not in members:
            return unknown("self-missing")
        nonempty = any(pid != self_pid for pid in members) if role == "host" else bool(members)
        state: Literal["complete-empty", "complete-nonempty"]
        state = "complete-nonempty" if nonempty else "complete-empty"
        return JobObservation(state, members, (), True)
    return unknown(reason)
