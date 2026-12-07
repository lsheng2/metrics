"""Console preparation only for explicitly owned native test entries."""
import sys

from ai_host.entry_admission import prepare_host_entry
from service_lifecycle_engine import ScopeStateError, enable_console_interrupts


def prepare_qualification_entry(entry_file):
    observer = prepare_host_entry(entry_file)
    try:
        enable_console_interrupts()
    except (OSError, ScopeStateError) as error:
        print("Host entry refused: console_interrupt_restore_failed", file=sys.stderr)
        raise SystemExit(3) from error
    return observer
