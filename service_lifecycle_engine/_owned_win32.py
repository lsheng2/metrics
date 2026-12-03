"""Lazy, typed Win32 ABI and owned transient-resource bookkeeping."""
import ctypes as C
from functools import cache
import os

D = C.c_uint32
H = C.c_void_p
P = C.c_void_p
W = C.c_wchar_p
B = C.c_int
S = C.c_size_t


class SECURITY_ATTRIBUTES(C.Structure):
    _fields_ = [("nLength", D), ("lpSecurityDescriptor", P), ("bInheritHandle", B)]


class STARTUPINFO(C.Structure):
    _fields_ = [
        ("cb", D), ("lpReserved", W), ("lpDesktop", W), ("lpTitle", W),
        ("dwX", D), ("dwY", D), ("dwXSize", D), ("dwYSize", D),
        ("dwXCountChars", D), ("dwYCountChars", D), ("dwFillAttribute", D),
        ("dwFlags", D), ("wShowWindow", C.c_uint16), ("cbReserved2", C.c_uint16),
        ("lpReserved2", P), ("hStdInput", H), ("hStdOutput", H), ("hStdError", H),
    ]


class STARTUPINFOEX(C.Structure):
    _fields_ = [("StartupInfo", STARTUPINFO), ("lpAttributeList", P)]


class PROCESS_INFORMATION(C.Structure):
    _fields_ = [("hProcess", H), ("hThread", H), ("dwProcessId", D), ("dwThreadId", D)]


class BASIC_LIMITS(C.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", C.c_int64), ("PerJobUserTimeLimit", C.c_int64),
        ("LimitFlags", D), ("MinimumWorkingSetSize", S), ("MaximumWorkingSetSize", S),
        ("ActiveProcessLimit", D), ("Affinity", S), ("PriorityClass", D),
        ("SchedulingClass", D),
    ]


class IO_COUNTERS(C.Structure):
    _fields_ = [(name, C.c_uint64) for name in (
        "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
        "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]


class JOB_LIMITS(C.Structure):
    _fields_ = [
        ("BasicLimitInformation", BASIC_LIMITS), ("IoInfo", IO_COUNTERS),
        ("ProcessMemoryLimit", S), ("JobMemoryLimit", S),
        ("PeakProcessMemoryUsed", S), ("PeakJobMemoryUsed", S),
    ]


@cache
def _kernel():
    if os.name != "nt":
        raise OSError("windows-job-v1 is unsupported on this platform")
    dll = C.WinDLL("kernel32.dll", use_last_error=True)
    signatures = {
        "CreateJobObjectW": (H, [P, W]),
        "SetInformationJobObject": (B, [H, C.c_int, P, D]),
        "SetHandleInformation": (B, [H, D, D]),
        "CloseHandle": (B, [H]),
        "GetCurrentProcess": (H, []),
        "GetStdHandle": (H, [D]),
        "DuplicateHandle": (B, [H, H, H, C.POINTER(H), D, B, D]),
        "CreateFileW": (H, [W, D, D, P, D, D, H]),
        "InitializeProcThreadAttributeList": (B, [P, D, D, C.POINTER(S)]),
        "UpdateProcThreadAttribute": (B, [P, D, S, P, S, P, P]),
        "DeleteProcThreadAttributeList": (None, [P]),
        "CreateProcessW": (B, [W, W, P, P, B, D, P, W, P, P]),
        "WaitForSingleObject": (D, [H, D]),
        "GetExitCodeProcess": (B, [H, C.POINTER(D)]),
        "TerminateJobObject": (B, [H, D]),
    }
    for name, (result, arguments) in signatures.items():
        function = getattr(dll, name)
        function.restype, function.argtypes = result, arguments
    return dll


def error():
    return C.WinError(C.get_last_error())


def checked(ok):
    if not ok:
        raise error()


def close_handle(handle):
    checked(_kernel().CloseHandle(handle))


class Resources:
    """Keep failed releases reachable; release every independent resource."""
    def __init__(self):
        self.handles = []
        self.attributes = []

    def add(self, handle):
        self.handles.append(handle)
        return handle

    def close(self):
        errors = []
        for buffer in self.attributes[:]:
            try:
                _kernel().DeleteProcThreadAttributeList(buffer)
            except Exception as failure:
                errors.append(failure)
            else:
                self.attributes.remove(buffer)
        for handle in self.handles[:]:
            if handle is None:
                self.handles.remove(handle)
                continue
            try:
                close_handle(handle)
            except Exception as failure:
                errors.append(failure)
            else:
                self.handles.remove(handle)
        return errors
