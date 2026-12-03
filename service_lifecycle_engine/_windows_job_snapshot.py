"""Normalize Job observations without granting authority from member identifiers."""

import struct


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
