"""Opt-in released-dev12 ordinary entry witness under retained Job ownership."""
import os
from pathlib import Path

import pytest


def test_ordinary_serve_stops_cleanly():
    candidate = os.environ.get("F1_CANDIDATE_SHA")
    output = os.environ.get("F1_ARTIFACT_ROOT")
    if not candidate or not output:
        pytest.skip("Explicit committed candidate and owned artifact root are required")
    from scripts.validation.ordinary_serve_witness import run_witness

    result = run_witness(candidate, Path(output))
    assert result["passed"] and result["exit_code"] == 0
    assert result["forced_cleanup"] is False
