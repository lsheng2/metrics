"""Detach only the owned pytest actor itself before private-console acquisition."""
import ctypes as C


def detach_current_console():
    kernel = C.WinDLL("kernel32", use_last_error=True)
    query = kernel.GetConsoleProcessList
    query.argtypes = [C.POINTER(C.c_uint32), C.c_uint32]
    query.restype = C.c_uint32
    members = (C.c_uint32 * 1)()
    C.set_last_error(0)
    count = query(members, 1)
    if count == 0:
        error = C.get_last_error()
        if error == 6:
            return
        raise OSError(f"Current console observation failed (winerror={error})")
    free = kernel.FreeConsole
    free.argtypes, free.restype = [], C.c_int
    if not free():
        raise C.WinError(C.get_last_error())
