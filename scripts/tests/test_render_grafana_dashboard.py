"""The Grafana render CLI generates a dashboard from a render config and validates it."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "render_grafana_dashboard.py"
RENDER_CONFIG = ROOT / "ops" / "grafana" / "render_configs" / "ip_quality_dashboard.json"
ALLOWLIST = ROOT / "openspec" / "docs" / "current-baseline" / "grafana-approved-data-surfaces.json"


def test_cli_writes_a_dashboard_that_passes_the_grafana_validator(tmp_path):
    output = tmp_path / "ip_quality_dashboard.generated.json"

    done = subprocess.run(
        [sys.executable, "-I", str(SCRIPT), "--render-config", str(RENDER_CONFIG), "--allowlist", str(ALLOWLIST),
         "--output", str(output)],
        cwd=tmp_path, capture_output=True, encoding="utf-8", check=False,
    )

    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stdout.strip() == f"PASS generated Grafana dashboard: {output}"
    assert json.loads(output.read_text(encoding="utf-8"))["uid"] == "ip-quality-dashboard"
