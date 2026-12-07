"""One-shot current-process observation, not bootstrap certification."""
import os
from pathlib import Path
from threading import RLock

from . import _host_job
from ._owned_values import EntryProofError

_admission_state = "new"
_admission_lock = RLock()


def _enter_host_observer(entry_file):
    return _host_job.enter()


def enter(entry_file):
    global _admission_state
    if not isinstance(entry_file, Path) or not entry_file.is_absolute() or "\0" in str(entry_file):
        raise EntryProofError("entry_not_direct")
    if os.name != "nt":
        raise EntryProofError("unsupported_platform")
    with _admission_lock:
        if _admission_state != "new":
            raise EntryProofError("entry_not_fresh")
        _admission_state = "attempted"
        try:
            observer = _enter_host_observer(entry_file.resolve())
        except Exception as cause:
            raise EntryProofError("entry_observation_failed") from cause
        _admission_state = "admitted"
        return observer
