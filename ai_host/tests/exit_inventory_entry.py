"""Direct, qualification-only payload for the existing inventory subprocess tests."""
from pathlib import Path
import sys


def main():
    entry = Path(__file__).resolve()
    sys.path.insert(0, str(entry.parents[2]))
    from ai_host import exit_inventory
    exit_inventory.install_exit_capture()
    from ai_host.entry_admission import EntryAdmissionError, admit_current_entry
    try:
        admit_current_entry(entry)
    except EntryAdmissionError as error:
        print(f"Host entry refused: {error.code}", file=sys.stderr)
        raise SystemExit(3) from error

    mode, payload_name = sys.argv[-2:]
    if mode not in {"inventory", "command-exit"}:
        raise ValueError("Unsupported inventory probe mode")
    payload = Path(payload_name)
    source = payload.read_text(encoding="utf-8")
    del sys.argv[-2:]
    from ai_host._producer_fence import begin_command, bind_exit_deadline, current_exit_deadline
    from ai_host.lifecycle import StopOutcome
    from ai_host.serve_control import StopBudget

    fence = begin_command()
    budget = None
    original_inspect = exit_inventory.collect_exit_inventory

    def inspect():
        nonlocal budget
        if mode == "inventory" and budget is None:
            budget = StopBudget()
            bind_exit_deadline(lambda: budget.watchdog_deadline)
        current_exit_deadline()
        # These probes start no application producers. Any unexpected registered
        # producer remains unconfirmed; actual threads/children are still inspected.
        fence.resources_stopped(StopOutcome(0, None, None, None, ()))
        return original_inspect()

    def collect():
        inventory = inspect()
        inventory.cleanup_callbacks()
        inventory.cleanup_finalizers()
        return inventory.report, inventory.errors

    exit_inventory.collect_exit_inventory = inspect
    try:
        exec(compile(source, str(payload), "exec", dont_inherit=True), {
            "__name__": "__main__", "__file__": str(payload),
            "sys": sys, "collect_exit_inventory": collect,
        })
    finally:
        exit_inventory.collect_exit_inventory = original_inspect
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
