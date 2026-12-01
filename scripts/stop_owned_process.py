#!/usr/bin/env python3
"""Stop an owned process gracefully; the launcher's stop_command (service_lifecycle_engine.controlled_stop)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from service_lifecycle_engine.controlled_stop import main


if __name__ == "__main__":
    raise SystemExit(main())
