"""Pending native-buffer normalization; exercises bytes, not the operating system."""
from importlib import import_module
import struct

import pytest


pending = pytest.mark.xfail(reason='OWN-02/12 Job member-buffer decoder is not implemented')


def decode(data, *, capacity, pointer_size=8, succeeded=True, winerror=0):
    subject = import_module('service_lifecycle_engine._windows_job_snapshot')
    return subject.decode_member_page(
        data, capacity=capacity, pointer_size=pointer_size,
        succeeded=succeeded, winerror=winerror,
    )


@pending
@pytest.mark.parametrize('pointer_size,pid_format', [(4, 'I'), (8, 'Q')])
def test_pointer_sized_members_are_decoded_without_truncation(pointer_size, pid_format):
    data = struct.pack('<II' + pid_format * 2, 2, 2, 101, 102)
    assert decode(data, capacity=2, pointer_size=pointer_size) == (2, 2, (101, 102))


@pending
def test_successful_short_list_remains_partial():
    data = struct.pack('<IIQ', 3, 1, 101)
    assert decode(data, capacity=1) == (3, 1, (101,))


@pending
def test_more_data_never_decodes_zero_filled_buffer_as_empty():
    with pytest.raises(BufferError):
        decode(bytes(24), capacity=2, succeeded=False, winerror=234)


@pending
def test_other_native_failure_is_not_a_resize_or_empty_result():
    with pytest.raises(OSError) as error:
        decode(bytes(24), capacity=2, succeeded=False, winerror=5)
    assert not isinstance(error.value, BufferError)


@pending
@pytest.mark.parametrize('data,capacity', [
    (b'', 1),
    (struct.pack('<II', 1, 1), 1),
    (struct.pack('<IIQ', 2, 2, 101), 2),
    (struct.pack('<IIQQ', 2, 2, 101, 102), 1),
    (struct.pack('<IIQ', 0, 1, 101), 1),
    (struct.pack('<IIQ', 1, 1, 0), 1),
    (struct.pack('<IIQQ', 2, 2, 101, 101), 2),
], ids=["missing-header", "missing-member", "truncated-members", "capacity-overrun",
        "listed-exceeds-assigned", "zero-pid", "duplicate-pid"])
def test_invalid_headers_and_member_bounds_are_refused(data, capacity):
    with pytest.raises(ValueError):
        decode(data, capacity=capacity)


@pending
def test_empty_success_requires_a_valid_header_not_just_a_zero_return_code():
    assert decode(struct.pack('<IIQ', 0, 0, 0), capacity=1) == (0, 0, ())
