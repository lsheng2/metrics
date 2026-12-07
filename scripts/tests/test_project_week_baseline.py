from unittest.mock import Mock

import pytest

from scripts.validation.project_week_ui import WeekUi


@pytest.mark.parametrize(('baseline', 'pending_count', 'rejected'), (
    (('', '', ''), 1, False),
    (('publication-1', '', ''), 1, True),
    (('', 'manifest-hash', ''), 1, True),
    (('', '', 'commit-1'), 1, True),
    (('', '', ''), 0, True),
    (('', '', ''), 2, True),
))
def test_initial_pending_guard_checks_binding_and_exact_draft_link(baseline, pending_count, rejected):
    page = Mock()
    form = Mock()
    names = ('baseline_publication_id', 'baseline_manifest_hash', 'baseline_commit')
    fields = {
        f'[name="{name}"]': Mock(input_value=Mock(return_value=value))
        for name, value in zip(names, baseline)
    }
    form.locator.side_effect = fields.__getitem__
    page.locator.side_effect = {
        '[data-report-daily-prepare-form]': form,
        '[data-report-daily-baseline] a[href="/projects/project-1/stages/stage-1/reports/drafts/draft-1/"]':
            Mock(count=Mock(return_value=pending_count)),
    }.__getitem__
    manifest = {
        'catalog': {'project_id': 'project-1', 'stage_id': 'stage-1'},
        'routes': {'project_stage_reports': '/projects/project-1/stages/stage-1/reports/'},
    }
    ui = WeekUi(page, 'http://127.0.0.1:10900', manifest, '.')
    if rejected:
        with pytest.raises(AssertionError, match='baseline|pending'):
            ui.require_initial_pending('draft-1')
    else:
        ui.require_initial_pending('draft-1')
