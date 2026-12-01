#!/usr/bin/env python3
"""Generate a Grafana dashboard from a Metrics render config and validate the result."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bug_metrics.app.domain.grafana.render_config import validate_generated_dashboard, write_generated_dashboard


def main() -> None:
    parser = argparse.ArgumentParser(description='Generate a Grafana dashboard from a Metrics render config.')
    parser.add_argument('--render-config', required=True)
    parser.add_argument('--allowlist', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    output_path = Path(args.output)
    write_generated_dashboard(Path(args.render_config), Path(args.allowlist), output_path)
    findings = validate_generated_dashboard(output_path, Path(args.allowlist))
    for finding in findings:
        print(f'FAIL {finding.path}: {finding.message}')
    if findings:
        raise SystemExit(1)
    print(f'PASS generated Grafana dashboard: {output_path}')


if __name__ == '__main__':
    main()
