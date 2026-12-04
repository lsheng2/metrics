"""Test-only self-console evidence; never detach an existing association."""
import argparse
import ctypes as C
import json
import math
import os
from os import getpid
from pathlib import Path
from time import monotonic


def _kernel():
    kernel = C.WinDLL("kernel32", use_last_error=True)
    signatures = {
        "GetConsoleProcessList": ([C.POINTER(C.c_uint32), C.c_uint32], C.c_uint32),
        "GetConsoleWindow": ([], C.c_void_p),
        "GetStdHandle": ([C.c_uint32], C.c_void_p),
        "GetFileType": ([C.c_void_p], C.c_uint32),
        "GetConsoleMode": ([C.c_void_p, C.POINTER(C.c_uint32)], C.c_int),
        "AllocConsole": ([], C.c_int),
        "FreeConsole": ([], C.c_int),
    }
    for name, (arguments, result) in signatures.items():
        function = getattr(kernel, name)
        function.argtypes, function.restype = arguments, result
    return kernel


def _before(deadline):
    if type(deadline) not in (int, float) or not math.isfinite(deadline):
        raise ValueError("Finite original deadline required")
    if monotonic() >= deadline:
        raise TimeoutError("Self-console diagnostic deadline expired")


def _call(function, *arguments):
    C.set_last_error(0)
    result = function(*arguments)
    return result, C.get_last_error()


def _sample(kernel, deadline):
    _before(deadline)
    values = (C.c_uint32 * 1024)()
    count, error = _call(kernel.GetConsoleProcessList, values, len(values))
    complete = 0 < count <= len(values)
    processes = {"count": count, "pids": list(values[:count]) if complete else [],
                 "complete": complete, "last_error": error}
    _before(deadline)
    window, window_error = _call(kernel.GetConsoleWindow)
    stdio = []
    for key in (-10, -11, -12):
        _before(deadline)
        handle, handle_error = _call(kernel.GetStdHandle, key)
        kind, kind_error = _call(kernel.GetFileType, handle)
        mode = C.c_uint32()
        succeeded, mode_error = _call(kernel.GetConsoleMode, handle, C.byref(mode))
        stdio.append({
            "key": key, "handle": handle, "handle_last_error": handle_error,
            "file_type": kind, "file_type_last_error": kind_error,
            "mode": {"succeeded": bool(succeeded), "value": mode.value if succeeded else None,
                     "last_error": mode_error},
        })
    _before(deadline)
    return {"processes": processes, "window": window or 0,
            "window_last_error": window_error, "stdio": stdio}


def _publish(path, record):
    pending = path.with_name(path.name + ".pending")
    with pending.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.rename(pending, path)


def collect(kernel, *, deadline, output):
    output = Path(output)
    if os.path.lexists(output) or os.path.lexists(output.with_name(output.name + ".pending")):
        raise FileExistsError("Console evidence already exists")
    valid_time = type(deadline) in (int, float) and math.isfinite(deadline)
    record = {
        "schema_version": 1, "qualification_passed": False, "pid": getpid(),
        "deadline": deadline if valid_time else None, "started_at": monotonic(),
        "finished_at": None, "complete": False, "before": None, "allocation": None,
        "after": None, "released": None, "errors": [],
    }
    failures, allocated, phase = [], False, "before"

    def failed(error, where):
        failures.append(error)
        record["errors"].append({"phase": where, "type": type(error).__name__,
                                 "winerror": getattr(error, "winerror", None)})

    try:
        record["before"] = _sample(kernel, deadline)
        _before(deadline)
        phase = "allocate"
        succeeded, error = _call(kernel.AllocConsole)
        allocated = bool(succeeded)
        record["allocation"] = {"succeeded": allocated, "last_error": error}
        phase = "after"
        record["after"] = _sample(kernel, deadline)
    except BaseException as error:
        failed(error, phase)
    finally:
        # A failed allocation grants no authority to detach an existing console.
        if allocated:
            try:
                record["released"] = False
                succeeded, error = _call(kernel.FreeConsole)
                if not succeeded:
                    raise C.WinError(error)
                record["released"] = True
            except BaseException as error:
                failed(error, "release")
        try:
            _before(deadline)
        except BaseException as error:
            if not failures:
                failed(error, "finish")
    record["finished_at"], record["complete"] = monotonic(), not failures
    try:
        _publish(output, record)
    except BaseException as error:
        failed(error, "publish")
    if len(failures) > 1:
        raise BaseExceptionGroup("Console diagnostic failed", failures)
    if failures:
        raise failures[0]
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deadline", type=float, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    collect(_kernel(), deadline=args.deadline, output=args.output)


if __name__ == "__main__":
    main()
