from importlib import import_module
from pathlib import Path
import tempfile

import pytest


@pytest.mark.parametrize("module_name,class_name,method", [
    ("test_report_history_core_review_regressions", "TestReportHistoryCoreReviewSeed",
     "test_should_prepare_initial_seed_without_baseline_and_refuse_standalone_baseline"),
    ("test_report_history_validator_fix2", "TestPreparedSeedValidationFix2",
     "test_should_reject_existing_seed_with_context_meeting_mismatch_or_unknown_keys"),
], ids=["history-core", "history-validator"])
def test_history_fixture_keeps_scratch_outside_code(tmp_path, monkeypatch, module_name, class_name, method):
    case_type = getattr(import_module(f"project_management.tests.{module_name}"), class_name)
    case = case_type(method)
    checkout = tmp_path / "code"
    old_scratch = checkout / "tmp_ui_validation"
    old_scratch.mkdir(parents=True)
    owned_temp = tmp_path / "owned-temp"
    owned_temp.mkdir()
    monkeypatch.chdir(checkout)
    monkeypatch.setattr(tempfile, "tempdir", str(owned_temp))
    try:
        case.setUp()
        assert Path(case.temporary.name).parent == owned_temp
        assert not tuple(old_scratch.iterdir())
    finally:
        case.doCleanups()
