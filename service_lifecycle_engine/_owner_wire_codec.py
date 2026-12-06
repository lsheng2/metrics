"""Bounded owner-protocol framing over deadline-aware raw byte streams."""
from ._owner_policy_values import finite


class OwnerProtocolError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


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
