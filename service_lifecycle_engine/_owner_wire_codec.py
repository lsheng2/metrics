"""Bounded owner-protocol framing over deadline-aware raw byte streams."""
from collections.abc import Mapping
import json

from ._owner_policy_values import finite


class OwnerProtocolError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def encode_owner_json(value):
    if not isinstance(value, Mapping):
        raise OwnerProtocolError("invalid_frame")
    try:
        return json.dumps(dict(value), sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, UnicodeError, RecursionError) as error:
        raise OwnerProtocolError("invalid_frame") from error


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise OwnerProtocolError("invalid_frame")
        result[key] = value
    return result


def _reject_constant(value):
    raise OwnerProtocolError("invalid_frame")


def decode_owner_json(body):
    if type(body) is not bytes:
        raise OwnerProtocolError("invalid_frame")
    try:
        value = json.loads(body.decode("utf-8"), object_pairs_hook=_unique_object,
                           parse_constant=_reject_constant)
        if type(value) is not dict or encode_owner_json(value) != body:
            raise OwnerProtocolError("invalid_frame")
        return value
    except (TypeError, ValueError, UnicodeError, RecursionError) as error:
        raise OwnerProtocolError("invalid_frame") from error


class OwnerFrameCodec:
    max_frame_bytes = 65536

    def encode(self, body):
        if type(body) is not bytes:
            raise OwnerProtocolError("invalid_frame")
        if len(body) > self.max_frame_bytes:
            raise OwnerProtocolError("frame_too_large")
        return len(body).to_bytes(4, "big") + body

    @staticmethod
    def _read_exact(connection, count, deadline):
        chunks = []
        remaining = count
        while remaining:
            chunk = connection.read_bytes(remaining, deadline=deadline)
            if type(chunk) is not bytes or len(chunk) > remaining:
                raise OwnerProtocolError("invalid_frame")
            if not chunk:
                raise OwnerProtocolError("frame_truncated")
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks)

    def read_frame(self, connection, *, deadline):
        if not finite(deadline):
            raise ValueError("Transport deadline must be finite")
        prefix = self._read_exact(connection, 4, deadline)
        count = int.from_bytes(prefix, "big")
        if count > self.max_frame_bytes:
            raise OwnerProtocolError("frame_too_large")
        return self._read_exact(connection, count, deadline)

    def write_frame(self, connection, body, *, deadline):
        if not finite(deadline):
            raise ValueError("Transport deadline must be finite")
        connection.write_bytes(self.encode(body), deadline=deadline)
