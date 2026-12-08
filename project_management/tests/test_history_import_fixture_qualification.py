"""Real target regression; no private donor archive or proposal-manifest dependency."""

import pytest

from project_management.tests.history_import_proposal_support import target, prepare, unchanged


@pytest.mark.django_db
def test_shared_target_fixture_has_real_current_capture_and_no_import(target):
    s = prepare(target, current_summary=True)
    assert s.before[1].intent.capture_id == s.current.capture_id
    assert len(s.before[2].items) == 1
    assert s.before[1].membership.items[0].stable_id == '101'
    assert s.before[4].trust_level == 'system_validated'
    unchanged(s)
