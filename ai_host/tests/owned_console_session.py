"""One session for the actual pytest actor; acquisition failure is never retried."""
from contextlib import contextmanager
import json
import os
from time import monotonic

from service_lifecycle_engine import ControlSession


@contextmanager
def owned_console_session(artifacts):
    session = None
    closed = False
    failures = []
    actor_pid = os.getpid()
    try:
        session = ControlSession.open(profile="windows-private-console-v1")
        acquired = {"event": "owned_control_session_ready", "actor_pid": actor_pid}
        with (artifacts / "acquired.json").open("x", encoding="utf-8") as output:
            json.dump(acquired, output)
        print("\n" + json.dumps(acquired), flush=True)
        yield session
    except BaseException as error:
        failures.append(error)
    finally:
        deadline = monotonic() + 3
        if session is not None:
            try:
                session.close(deadline=deadline)
                closed = True
            except BaseException as error:
                failures.append(error)
        if monotonic() >= deadline:
            failures.append(TimeoutError("Console session close deadline expired"))
    try:
        with (artifacts / "closed.json").open("x", encoding="utf-8") as output:
            json.dump({
                "actor_pid": actor_pid, "acquired": session is not None,
                "closed": closed, "completed": not failures,
                "errors": [type(error).__name__ for error in failures],
            }, output, indent=2)
    except BaseException as error:
        failures.append(error)
    if len(failures) > 1:
        raise BaseExceptionGroup("Console session and cleanup failed", failures)
    if failures:
        raise failures[0]
