"""Pending pure wire framing oracles; not Windows transport or authentication proof."""
import pytest

from service_lifecycle_engine.tests.test_owner_host_lifetime_proposal import reject_native_io


class Stream:
    def __init__(self, fragments=()):
        self.fragments = iter(fragments)
        self.reads = []
        self.writes = []

    def read_bytes(self, count, *, deadline):
        self.reads.append((count, deadline))
        value = next(self.fragments, b"")
        assert len(value) <= count
        return value

    def write_bytes(self, payload, *, deadline):
        self.writes.append((payload, deadline))


@pytest.mark.xfail(reason="OWNER-WIRE-1 pending exact CP1")
def test_partial_frames_preserve_body_and_original_deadline():
    from service_lifecycle_engine import OwnerFrameCodec

    stream = Stream((b"\0", b"\0\0\x0b", b'{"ok":', b"true}"))
    codec = OwnerFrameCodec()

    assert codec.read_frame(stream, deadline=15.0) == b'{"ok":true}'
    assert stream.reads == [(4, 15.0), (3, 15.0), (11, 15.0), (5, 15.0)]
    codec.write_frame(stream, b'{"ok":true}', deadline=15.0)
    assert stream.writes == [(b'\0\0\0\x0b{"ok":true}', 15.0)]


@pytest.mark.xfail(reason="OWNER-WIRE-1 pending exact CP1")
def test_oversized_prefix_refuses_before_reading_body():
    from service_lifecycle_engine import OwnerFrameCodec, OwnerProtocolError

    stream = Stream((b"\0\x01\0\x01",))
    with pytest.raises(OwnerProtocolError) as caught:
        OwnerFrameCodec().read_frame(stream, deadline=15.0)
    assert caught.value.code == "frame_too_large"
    assert stream.reads == [(4, 15.0)]


@pytest.mark.xfail(reason="OWNER-WIRE-1 pending exact CP1")
@pytest.mark.parametrize("fragments", [(b"\0\0",), (b"\0\0\0\x03", b"ab")])
def test_truncated_frame_refuses_instead_of_returning_partial_bytes(fragments):
    from service_lifecycle_engine import OwnerFrameCodec, OwnerProtocolError

    with pytest.raises(OwnerProtocolError) as caught:
        OwnerFrameCodec().read_frame(Stream(fragments), deadline=15.0)
    assert caught.value.code == "frame_truncated"


@pytest.mark.xfail(reason="OWNER-WIRE-1 pending exact CP1")
def test_frame_limit_is_utf8_byte_length_and_rejects_oversized_output():
    from service_lifecycle_engine import OwnerFrameCodec, OwnerProtocolError

    codec = OwnerFrameCodec()
    maximum = b"\xc3\xa9" * 32768
    assert codec.encode(maximum) == b"\0\x01\0\0" + maximum
    with pytest.raises(OwnerProtocolError) as caught:
        codec.encode(maximum + b"x")
    assert caught.value.code == "frame_too_large"


@pytest.mark.xfail(reason="OWNER-WIRE-2 pending exact CP1")
def test_owner_json_uses_one_canonical_utf8_representation():
    from service_lifecycle_engine import encode_owner_json, decode_owner_json

    expected = b'{"a":"\xc3\xa9","z":2}'
    assert encode_owner_json({"z": 2, "a": "\u00e9"}) == expected
    assert decode_owner_json(expected) == {"a": "\u00e9", "z": 2}


@pytest.mark.xfail(reason="OWNER-WIRE-2 pending exact CP1")
@pytest.mark.parametrize("body", [
    b'{"a":1,"a":2}',
    b'{"a":{"b":1,"b":2}}',
    b'{"a":NaN}',
    b'{"a":Infinity}',
    b'{"z":2, "a":1}',
    b"[]",
    b'{"a":"\xff"}',
], ids=["duplicate", "nested-duplicate", "nan", "infinity", "noncanonical", "array", "utf8"])
def test_ambiguous_or_noncanonical_json_is_rejected(body):
    from service_lifecycle_engine import decode_owner_json, OwnerProtocolError

    with pytest.raises(OwnerProtocolError) as caught:
        decode_owner_json(body)
    assert caught.value.code == "invalid_frame"
