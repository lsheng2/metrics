"""Narrow read-only self-process observations; no process discovery or opening."""
import ctypes as C
from dataclasses import dataclass
from functools import cache
import os
from pathlib import Path
import sys

from ._owned_cleanup import raise_failures


@dataclass(slots=True)
class _ArgvAllocation:
    kernel: object
    pointer: object = None

    def close(self):
        if self.pointer is not None:
            if self.kernel.LocalFree(self.pointer):
                raise C.WinError(C.get_last_error())
            self.pointer = None


@cache
def _libraries():
    if os.name != "nt":
        raise OSError("Windows entry observations required")
    kernel = C.WinDLL("kernel32.dll", use_last_error=True)
    shell = C.WinDLL("shell32.dll", use_last_error=True)
    signatures = {
        "GetCommandLineW": (C.c_wchar_p, []),
        "LocalFree": (C.c_void_p, [C.c_void_p]),
        "GetCurrentProcess": (C.c_void_p, []),
        "GetModuleFileNameW": (C.c_uint32, [C.c_void_p, C.c_wchar_p, C.c_uint32]),
        "K32EnumProcessModules": (
            C.c_int, [C.c_void_p, C.c_void_p, C.c_uint32, C.POINTER(C.c_uint32)]),
    }
    for name, (result, args) in signatures.items():
        function = getattr(kernel, name)
        function.restype, function.argtypes = result, args
    shell.CommandLineToArgvW.restype = C.POINTER(C.c_wchar_p)
    shell.CommandLineToArgvW.argtypes = [C.c_wchar_p, C.POINTER(C.c_int)]
    return kernel, shell


def command_line():
    kernel, shell = _libraries()
    count = C.c_int()
    allocation = _ArgvAllocation(kernel)
    try:
        allocation.pointer = shell.CommandLineToArgvW(kernel.GetCommandLineW(), C.byref(count))
        if not allocation.pointer:
            allocation.pointer = None
            raise C.WinError(C.get_last_error())
        if not 1 <= count.value <= 32768:
            raise ValueError("Invalid command-line argument count")
        result = [allocation.pointer[index] for index in range(count.value)]
    except BaseException as cause:
        cause._entry_argv = allocation
        try:
            allocation.close()
        except BaseException as cleanup:
            raise_failures("Command-line observation release failed", [cause, cleanup])
        raise
    try:
        allocation.close()
    except BaseException as cause:
        cause._entry_argv = allocation
        raise
    return result


def _module_path(kernel, handle):
    buffer = C.create_unicode_buffer(32768)
    length = kernel.GetModuleFileNameW(handle, buffer, len(buffer))
    if not 0 < length < len(buffer):
        raise OSError("Incomplete current-process image path")
    return str(Path(buffer.value).resolve())


def images():
    kernel, _ = _libraries()
    # A fixed bounded self-only read; growth/partial information refuses.
    handles = (C.c_void_p * 2048)()
    needed = C.c_uint32()
    if not kernel.K32EnumProcessModules(
            kernel.GetCurrentProcess(), handles, C.sizeof(handles), C.byref(needed)):
        raise C.WinError(C.get_last_error())
    if needed.value > C.sizeof(handles) or needed.value % C.sizeof(C.c_void_p):
        raise ValueError("Incomplete native module list")
    paths = [_module_path(kernel, handles[index])
             for index in range(needed.value // C.sizeof(C.c_void_p))]
    if not paths or len(set(paths)) != len(paths):
        raise ValueError("Invalid native module list")
    dll_handle = getattr(sys, "dllhandle", None)
    if not dll_handle:
        raise ValueError("Python DLL handle unavailable")
    return _module_path(kernel, None), _module_path(kernel, dll_handle), paths
