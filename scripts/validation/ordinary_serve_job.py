"""Validation-local self containment; the handle lives until harness process exit."""
import ctypes as C
import os
import struct


class BasicLimits(C.Structure):
    _fields_ = [
        ("user", C.c_int64), ("job_user", C.c_int64), ("flags", C.c_uint32),
        ("minimum", C.c_size_t), ("maximum", C.c_size_t), ("active", C.c_uint32),
        ("affinity", C.c_size_t), ("priority", C.c_uint32), ("scheduling", C.c_uint32),
    ]


class ExtendedLimits(C.Structure):
    _fields_ = [
        ("basic", BasicLimits), ("io", C.c_uint64 * 6),
        ("process_memory", C.c_size_t), ("job_memory", C.c_size_t),
        ("peak_process", C.c_size_t), ("peak_job", C.c_size_t),
    ]


def kernel():
    if os.name != "nt":
        raise OSError("F1 witness requires Windows")
    dll = C.WinDLL("kernel32", use_last_error=True)
    signatures = {
        "CreateJobObjectW": (C.c_void_p, [C.c_void_p, C.c_wchar_p]),
        "SetHandleInformation": (C.c_int, [C.c_void_p, C.c_uint32, C.c_uint32]),
        "SetInformationJobObject": (C.c_int, [C.c_void_p, C.c_int, C.c_void_p, C.c_uint32]),
        "AssignProcessToJobObject": (C.c_int, [C.c_void_p, C.c_void_p]),
        "GetCurrentProcess": (C.c_void_p, []),
        "QueryInformationJobObject": (
            C.c_int, [C.c_void_p, C.c_int, C.c_void_p, C.c_uint32, C.c_void_p]),
        "CloseHandle": (C.c_int, [C.c_void_p]),
    }
    for name, (result, args) in signatures.items():
        function = getattr(dll, name)
        function.restype, function.argtypes = result, args
    return dll


def checked(value):
    if not value:
        raise C.WinError(C.get_last_error())
    return value


class SelfJob:
    def __init__(self):
        self.kernel = kernel()
        self.handle = checked(self.kernel.CreateJobObjectW(None, None))
        try:
            checked(self.kernel.SetHandleInformation(self.handle, 1, 0))
            limits = ExtendedLimits()
            limits.basic.flags = 0x2000
            checked(self.kernel.SetInformationJobObject(
                self.handle, 9, C.byref(limits), C.sizeof(limits)))
            checked(self.kernel.AssignProcessToJobObject(
                self.handle, self.kernel.GetCurrentProcess()))
        except BaseException:
            self.kernel.CloseHandle(self.handle)
            raise

    def members(self):
        capacity = 32
        buffer = C.create_string_buffer(8 + capacity * C.sizeof(C.c_size_t))
        checked(self.kernel.QueryInformationJobObject(
            self.handle, 3, buffer, len(buffer), None))
        assigned, returned = struct.unpack_from("<II", buffer.raw)
        if assigned != returned or returned > capacity:
            raise ValueError("Incomplete self-Job member observation")
        width = "Q" if C.sizeof(C.c_size_t) == 8 else "I"
        return list(struct.unpack_from("<" + width * returned, buffer.raw, 8))
