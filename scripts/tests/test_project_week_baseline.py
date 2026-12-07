from contextlib import contextmanager
import json
from types import SimpleNamespace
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


@pytest.mark.parametrize('status', (200, 400))
def test_save_waits_for_document_navigation_without_masking_rejected_response(tmp_path, status):
    page = Mock()
    state = {'armed': False, 'navigated': False}
    payload = {'revision': 2} if status == 200 else {'error_code': 'REPORT_ARTIFACT_INVALID'}
    response = SimpleNamespace(status=status, url='http://127.0.0.1:10900/save/',
                               headers={'content-type': 'application/json'}, json=lambda: payload)

    @contextmanager
    def pending_response(*args, **kwargs):
        yield SimpleNamespace(value=response)

    @contextmanager
    def pending_navigation(*args, **kwargs):
        state['armed'] = True
        yield
        state['navigated'] = True

    def click(**kwargs):
        assert state['armed'], 'Save must observe navigation before dispatch, including same-URL reloads'

    def read_revision(*args, **kwargs):
        assert state['navigated'], 'The early revision update is not completed Save navigation'

    page.expect_response.side_effect = pending_response
    page.expect_navigation.side_effect = pending_navigation
    page.locator.return_value.click.side_effect = click
    page.wait_for_function.side_effect = read_revision
    manifest = {
        'catalog': {'project_id': 'project-1', 'stage_id': 'stage-1'},
        'routes': {'project_stage_reports': '/projects/project-1/stages/stage-1/reports/'},
    }
    ui = WeekUi(page, 'http://127.0.0.1:10900', manifest, tmp_path)
    if status == 400:
        with pytest.raises(AssertionError, match='HTTP 400, expected 200'):
            ui.save('draft-1', 'save')
        assert not state['navigated']
    else:
        assert ui.save('draft-1', 'save') == payload
        assert state['navigated']
    assert json.loads((tmp_path / 'save.json').read_text(encoding='utf-8'))['status'] == status
