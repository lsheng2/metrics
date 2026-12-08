"""Execute the shipped controller on real rendered HTTP responses, without live providers."""
from contextlib import contextmanager
import os
from pathlib import Path
from urllib.parse import urlparse

import pytest
from django.test import Client, override_settings
from django.urls import reverse
from playwright.sync_api import sync_playwright

from ui_web.tests.test_provider_list_workspace import bound_error, workspace_case
from ui_web.tests.project_fixtures import ProjectRouteTestSupport
from ui_web.tests.test_report_daily_ui_views import (
    auth, choice, daily_fixture, patch_default_facade, preparation_payload, prepare_url,
)
from ui_web.facades.project_reports import default_report_facade
from project_management.tests.provider_list_approval_proposal_support import uid


pytestmark = pytest.mark.django_db(transaction=True)
CHROME = Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe')
SCRIPT = Path(__file__).resolve().parents[1] / 'static/js/report_daily.js'


@contextmanager
def rendered_page(root, html):
    """Keep actual HTML/controller bytes; intercept other assets, not business services."""
    environment = dict(os.environ)
    home = root / 'browser-home'
    environment.update(HOME=str(home), USERPROFILE=str(home))
    for key, folder in (('APPDATA', 'Roaming'), ('LOCALAPPDATA', 'Local')):
        directory = home / 'AppData' / folder
        directory.mkdir(parents=True)
        environment[key] = str(directory)
    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            str(root / 'chrome-profile'), executable_path=str(CHROME), headless=True,
            env=environment,
        )
        try:
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))

            def route(request):
                path = urlparse(request.request.url).path
                if path == '/case':
                    request.fulfill(status=200, content_type='text/html', body=html)
                elif path.endswith('/js/report_daily.js'):
                    request.fulfill(status=200, content_type='application/javascript', body=SCRIPT.read_bytes())
                else:
                    request.fulfill(status=200, body='')

            page.route('**/*', route)
            page.goto('http://127.0.0.1/case', wait_until='load')
            yield page
            assert errors == []
        finally:
            context.close()


def assert_unsupported(form):
    assert form.locator('[name="source_mode"]').input_value() == 'refresh'
    assert form.locator('[name="analysis_mode"]').input_value() == 'changed_items'
    assert form.locator('option[value="refresh"]').is_disabled()
    assert form.locator('option[value="changed_items"]').is_disabled()
    assert form.locator('button[type="submit"]').is_disabled()


def test_bound_error_cannot_reenable_unsupported_selection_on_load_or_swap(tmp_path, monkeypatch):
    with workspace_case(tmp_path, monkeypatch) as case:
        response = bound_error(case)
        html = response.content.decode()
    (tmp_path / 'bound-error.html').write_text(html, encoding='utf-8')
    with rendered_page(tmp_path, html) as page:
        form = page.locator('[data-report-daily-prepare-form]')
        assert_unsupported(form)
        page.evaluate("""() => {
            const form = document.querySelector('[data-report-daily-prepare-form]');
            const replacement = form.cloneNode(true);
            delete replacement.dataset.dailyControlsReady;
            replacement.querySelectorAll('option, button').forEach(node => node.disabled = false);
            form.replaceWith(replacement);
            document.body.dispatchEvent(new CustomEvent('htmx:afterSwap', {bubbles: true}));
        }""")
        assert_unsupported(page.locator('[data-report-daily-prepare-form]'))
        page.screenshot(path=str(tmp_path / 'bound-error-controls.png'), full_page=True)


def test_dynamic_refresh_and_analysis_remain_enabled(tmp_path, monkeypatch):
    with workspace_case(tmp_path, monkeypatch, dynamic=True) as case:
        html = case.response.content.decode()
    with rendered_page(tmp_path, html) as page:
        form = page.locator('[data-report-daily-prepare-form]')
        form.locator('[name="source_mode"]').select_option('refresh')
        assert not form.locator('option[value="refresh"]').is_disabled()
        assert not form.locator('option[value="changed_items"]').is_disabled()
        series = page.locator('form[action$="/series/"] button[type="submit"]')
        assert series.count() == 1 and not series.is_disabled()


@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='')
def test_dynamic_reprepare_keeps_bound_choices_and_local_manual_path(daily_fixture, tmp_path, monkeypatch):
    fixture = daily_fixture
    with patch_default_facade(monkeypatch, fixture):
        client = Client()
        assert client.post(prepare_url(fixture), preparation_payload(fixture), **auth()).status_code == 302
        details = default_report_facade().preparation_service.for_meeting(
            fixture.actor, fixture.project.id, fixture.stage.id,
            series_id=fixture.series.series_id, meeting_date='2026-11-02',
        )
        ids = dict(project_id=fixture.project.id, stage_id=fixture.stage.id,
                   preparation_id=details.result.preparation_id)
        route = reverse('ui_web:report_preparation_reprepare', kwargs=ids)
        response = client.post(route, {
            'command_id': uid(), 'preparation_id': uid(),
            'expected_draft_revision': details.result.draft_revision,
            'expected_draft_revision_hash': details.draft_revision_hash,
            'template_choice': choice(fixture.template_selection),
            'source_mode': 'refresh', 'capture_id': fixture.retained_capture_id,
            'analysis_mode': 'changed_items',
        }, **auth())
        assert response.status_code == 400
        assert response.context['refresh_supported'] is True
        assert response.context['ai_supported'] is True
        assert response.context['daily_runtime_ready'] is False
        html = response.content.decode()
        (tmp_path / 'workspace-reprepare.html').write_bytes(response.content)
    with rendered_page(tmp_path, html) as page:
        form = page.locator('[data-report-reprepare-form]')
        assert form.locator('[name="source_mode"]').input_value() == 'refresh'
        assert form.locator('[name="analysis_mode"]').input_value() == 'changed_items'
        assert not form.locator('option[value="refresh"]').is_disabled()
        assert not form.locator('option[value="changed_items"]').is_disabled()
        assert not form.locator('button[type="submit"]').is_disabled()
        form.locator('[name="source_mode"]').select_option('saved_capture')
        assert form.locator('[name="analysis_mode"]').input_value() == 'manual_only'
        assert not form.locator('[name="capture_id"]').is_disabled()
