"""Atomic Windows directory creation returning its original non-delete-sharing handle."""
import ctypes
from ctypes import wintypes


class _UnicodeString(ctypes.Structure):
    _fields_ = [('length', wintypes.USHORT), ('maximum_length', wintypes.USHORT),
                ('buffer', wintypes.LPWSTR)]


class _ObjectAttributes(ctypes.Structure):
    _fields_ = [
        ('length', wintypes.ULONG), ('root', wintypes.HANDLE),
        ('name', ctypes.POINTER(_UnicodeString)), ('attributes', wintypes.ULONG),
        ('security_descriptor', ctypes.c_void_p), ('security_qos', ctypes.c_void_p),
    ]


class _IoStatus(ctypes.Structure):
    _fields_ = [('status', ctypes.c_void_p), ('information', ctypes.c_size_t)]


def create_directory(parent, name, descriptor):
    """FILE_CREATE, relative to a retained parent: no check/create/reopen interval."""
    import pywintypes

    api = ctypes.WinDLL('ntdll')
    create = api.NtCreateFile
    create.argtypes = [
        ctypes.POINTER(wintypes.HANDLE), wintypes.ULONG, ctypes.POINTER(_ObjectAttributes),
        ctypes.POINTER(_IoStatus), ctypes.c_void_p, wintypes.ULONG, wintypes.ULONG,
        wintypes.ULONG, wintypes.ULONG, ctypes.c_void_p, wintypes.ULONG,
    ]
    create.restype = wintypes.LONG
    convert = api.RtlNtStatusToDosError
    convert.argtypes, convert.restype = [wintypes.LONG], wintypes.ULONG
    text = ctypes.create_unicode_buffer(name)
    value = _UnicodeString(len(name.encode('utf-16-le')), ctypes.sizeof(text),
                           ctypes.cast(text, wintypes.LPWSTR))
    security = ctypes.create_string_buffer(bytes(descriptor))
    attributes = _ObjectAttributes(
        ctypes.sizeof(_ObjectAttributes), int(parent), ctypes.pointer(value), 0x40,
        ctypes.cast(security, ctypes.c_void_p), None,
    )
    handle, status = wintypes.HANDLE(), _IoStatus()
    result = create(
        ctypes.byref(handle), 0x00120081, ctypes.byref(attributes), ctypes.byref(status),
        None, 0x10, 1, 2, 0x00200021, None, 0,
    )
    if result < 0:
        raise ctypes.WinError(convert(result))
    owned = pywintypes.HANDLE(handle.value)
    if status.information != 2:
        owned.Close()
        raise OSError('NtCreateFile did not confirm exclusive directory creation')
    return owned
