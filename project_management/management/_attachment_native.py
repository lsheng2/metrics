"""Windows attachment leaf capability: one creation handle, no path reopen or unlink."""

import ctypes
from ctypes import wintypes
import errno
import os


class _StandardInfo(ctypes.Structure):
    _fields_ = [
        ('allocation_size', ctypes.c_longlong), ('end_of_file', ctypes.c_longlong),
        ('links', wintypes.DWORD), ('delete_pending', ctypes.c_ubyte), ('directory', ctypes.c_ubyte),
    ]


class _RenameInfo(ctypes.Structure):
    _fields_ = [
        ('replace_if_exists', wintypes.DWORD), ('root_directory', wintypes.HANDLE),
        ('name_length', wintypes.DWORD), ('name', wintypes.WCHAR * 1),
    ]


def _kernel():
    if os.name != 'nt':
        raise OSError(errno.ENOTSUP, 'Native attachment output is unavailable')
    api = ctypes.WinDLL('kernel32', use_last_error=True)
    api.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    api.CreateFileW.restype = wintypes.HANDLE
    api.WriteFile.argtypes = [
        wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p,
    ]
    api.WriteFile.restype = wintypes.BOOL
    api.FlushFileBuffers.argtypes, api.FlushFileBuffers.restype = [wintypes.HANDLE], wintypes.BOOL
    api.SetFileInformationByHandle.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
    ]
    api.SetFileInformationByHandle.restype = wintypes.BOOL
    api.GetFileInformationByHandleEx.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
    ]
    api.GetFileInformationByHandleEx.restype = wintypes.BOOL
    api.CloseHandle.argtypes, api.CloseHandle.restype = [wintypes.HANDLE], wintypes.BOOL
    return api


class NativeLeaf:
    __slots__ = ('_api', '_handle')

    def __init__(self, path):
        self._api, self._handle = _kernel(), None
        # GENERIC_WRITE | DELETE | FILE_READ_ATTRIBUTES; share READ only; CREATE_NEW.
        handle = self._api.CreateFileW(str(path), 0x40010080, 1, None, 1, 0x00200080, None)
        if handle == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        self._handle = handle
        try:
            self._validate()
        except BaseException:
            try:
                self.discard()
            finally:
                self.close()
            raise

    def _require_open(self):
        if self._handle is None:
            raise OSError(errno.EBADF, 'Attachment output handle is closed')
        return self._handle

    def _validate(self):
        info = _StandardInfo()
        if not self._api.GetFileInformationByHandleEx(
            self._require_open(), 1, ctypes.byref(info), ctypes.sizeof(info),
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        if info.directory or info.delete_pending or info.links != 1:
            raise OSError(errno.EINVAL, 'Attachment output is not a new regular leaf')

    def write(self, data):
        value = ctypes.create_string_buffer(bytes(data))
        written = wintypes.DWORD()
        if not self._api.WriteFile(self._require_open(), value, len(data), ctypes.byref(written), None):
            raise ctypes.WinError(ctypes.get_last_error())
        if written.value <= 0 or written.value > len(data):
            raise OSError(errno.EIO, 'Incomplete attachment output')
        return written.value

    def flush(self):
        if not self._api.FlushFileBuffers(self._require_open()):
            raise ctypes.WinError(ctypes.get_last_error())

    def publish(self, target):
        name = str(target).encode('utf-16-le')
        offset = _RenameInfo.name.offset
        buffer = ctypes.create_string_buffer(offset + len(name) + 2)
        info = ctypes.cast(buffer, ctypes.POINTER(_RenameInfo)).contents
        info.replace_if_exists, info.root_directory, info.name_length = 0, None, len(name)
        ctypes.memmove(ctypes.addressof(buffer) + offset, name, len(name))
        self._set_information(3, buffer)

    def _set_information(self, kind, value):
        if not self._api.SetFileInformationByHandle(
            self._require_open(), kind, ctypes.byref(value), ctypes.sizeof(value),
        ):
            raise ctypes.WinError(ctypes.get_last_error())

    def discard(self):
        # FILE_DISPOSITION_INFO applies to this held object even after its rename.
        self._set_information(4, ctypes.c_ubyte(1))

    def close(self):
        if self._handle is not None:
            if not self._api.CloseHandle(self._handle):
                raise ctypes.WinError(ctypes.get_last_error())
            self._handle = None
