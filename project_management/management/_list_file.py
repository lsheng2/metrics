"""Bounded local file admission for the trusted list command."""

import ctypes
import os
from pathlib import Path, PureWindowsPath
import stat

from project_management.app.api import ProjectError


def _invalid():
    raise ProjectError('INVALID_SELECTION')


def _path(value):
    windows = PureWindowsPath(value)
    if (not value or '\x00' in value or value.startswith(('\\', '//'))
            or '..' in windows.parts or '..' in Path(value).parts
            or any(':' in part for part in windows.parts[1:])
            or (not windows.drive and ':' in value)
            or (windows.drive and not windows.root)):
        _invalid()
    path = Path(os.path.abspath(value))
    if os.name == 'nt':
        if os.path.isreserved(path):
            _invalid()
        drive_type = ctypes.windll.kernel32.GetDriveTypeW
        drive_type.argtypes = [ctypes.c_wchar_p]
        drive_type.restype = ctypes.c_uint
        if drive_type(path.anchor) not in (2, 3, 5, 6):
            _invalid()
    return path


def _identity(status):
    return status.st_dev, status.st_ino, status.st_mode


def _version(status):
    # Windows lstat still aliases ctime to creation, unlike fstat's change time.
    return (_identity(status), status.st_size, status.st_mtime_ns,
            getattr(status, 'st_birthtime_ns', status.st_ctime_ns))


def _observe(path):
    observations = []
    # Root first: never inspect a child through a known reparse ancestor.
    for component in (*reversed(path.parents), path):
        status = os.lstat(component)
        if (stat.S_ISLNK(status.st_mode)
                or getattr(status, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            _invalid()
        if component == path:
            if not stat.S_ISREG(status.st_mode):
                _invalid()
            observations.append(_version(status))
        else:
            if not stat.S_ISDIR(status.st_mode):
                _invalid()
            observations.append(_identity(status))
    return tuple(observations), status


def load_local_bytes(value, *, max_bytes):
    """Revalidate ancestry and opened identity before/after a bounded read."""
    try:
        path = _path(value)
        before, leaf = _observe(path)
        if leaf.st_size > max_bytes:
            _invalid()
        flags = os.O_RDONLY
        for flag in ('O_BINARY', 'O_NOFOLLOW', 'O_NONBLOCK', 'O_NOINHERIT'):
            flags |= getattr(os, flag, 0)
        fd = os.open(path, flags)
        try:
            opened = os.fstat(fd)
            if _version(opened) != _version(leaf) or _observe(path)[0] != before:
                _invalid()
            data = bytearray()
            while len(data) <= max_bytes:
                chunk = os.read(fd, min(65536, max_bytes + 1 - len(data)))
                if not chunk:
                    break
                data.extend(chunk)
            if (len(data) > max_bytes or len(data) != leaf.st_size
                    or _version(os.fstat(fd)) != _version(leaf)
                    or os.fstat(fd).st_ctime_ns != opened.st_ctime_ns
                    or _observe(path)[0] != before):
                _invalid()
            return bytes(data)
        finally:
            os.close(fd)
    except (OSError, ValueError, TypeError):
        raise ProjectError('INVALID_SELECTION') from None
