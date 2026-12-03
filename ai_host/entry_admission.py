"""Application access to the original library-admitted host observer."""
from dataclasses import dataclass
from pathlib import Path
import sys
from threading import RLock

from service_lifecycle_engine import EntryProofError, HostObservationScope


class EntryAdmissionError(RuntimeError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


@dataclass(slots=True)
class _AdmittedEntry:
    entry_file: Path
    observer: HostObservationScope | None = None


_admitted_entry: _AdmittedEntry | None = None
_admission_lock = RLock()


def prepare_console_entry(entry_file: Path) -> HostObservationScope:
    """CLI setup after the direct entry has installed exit capture."""
    try:
        observer = admit_current_entry(entry_file)
    except EntryAdmissionError as exc:
        print(f"Host entry refused: {exc.code}", file=sys.stderr)
        raise SystemExit(3) from exc
    from service_lifecycle_engine import ScopeStateError, enable_console_interrupts
    try:
        enable_console_interrupts()
    except (OSError, ScopeStateError) as exc:
        print("Host entry refused: console_interrupt_restore_failed", file=sys.stderr)
        raise SystemExit(3) from exc
    return observer


def get_admitted_observer() -> HostObservationScope | None:
    with _admission_lock:
        return None if _admitted_entry is None else _admitted_entry.observer


def admit_current_entry(entry_file: Path) -> HostObservationScope:
    global _admitted_entry
    path = Path(entry_file).resolve()
    with _admission_lock:
        if _admitted_entry is not None:
            if _admitted_entry.entry_file != path:
                raise EntryAdmissionError("entry_identity_changed")
            if _admitted_entry.observer is None:
                raise EntryAdmissionError("entry_observation_failed")
            return _admitted_entry.observer
        record = _AdmittedEntry(path)
        try:
            observer = HostObservationScope.enter(path)
        except EntryProofError as error:
            cause = error.__cause__ if error.__cause__ is not None else error
            raise EntryAdmissionError(error.code) from cause
        record.observer = observer
        _admitted_entry = record
        return observer
