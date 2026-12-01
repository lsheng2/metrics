"""Publish complete immutable files without replacement or extra hardlinks."""

import ctypes
import errno
import os
import sys


def publish_immutable(source, target):
    if os.name == 'nt':
        os.rename(source, target)
        return
    if sys.platform.startswith('linux'):
        _publish_linux(source, target)
        return
    raise OSError(errno.ENOTSUP, 'Atomic no-replace publication is unavailable')


def _publish_linux(source, target):
    library = ctypes.CDLL(None, use_errno=True)
    try:
        rename = library.renameat2
    except AttributeError:
        raise OSError(errno.ENOTSUP, 'Atomic no-replace publication is unavailable') from None
    rename.argtypes = [
        ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint,
    ]
    rename.restype = ctypes.c_int
    # AT_FDCWD and RENAME_NOREPLACE preserve create-only publication on Linux.
    if rename(-100, os.fsencode(source), -100, os.fsencode(target), 1) != 0:
        code = ctypes.get_errno() or errno.EIO
        raise OSError(code, os.strerror(code), os.fspath(target))
