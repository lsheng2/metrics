#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys
from pathlib import Path


def main():
    """Run administrative tasks."""
    entry_file = Path(__file__).resolve()
    sys.path.insert(0, str(entry_file.parent))
    if len(sys.argv) > 1 and sys.argv[1] == 'serve':
        from ai_host.exit_inventory import install_exit_capture
        install_exit_capture()
        from ai_host.entry_admission import EntryAdmissionError, admit_current_entry
        try:
            admit_current_entry(entry_file)
        except EntryAdmissionError as exc:
            print(f"Host entry refused: {exc.code}", file=sys.stderr)
            raise SystemExit(3) from exc
        from service_lifecycle_engine import ScopeStateError, enable_console_interrupts
        try:
            enable_console_interrupts()
        except (OSError, ScopeStateError) as exc:
            print("Host entry refused: console_interrupt_restore_failed", file=sys.stderr)
            raise SystemExit(3) from exc
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "metrics.settings.production")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
