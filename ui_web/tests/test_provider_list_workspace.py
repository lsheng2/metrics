"""Owned source facts must survive real HTTP bound-error rendering."""
from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from django.test import Client, RequestFactory, override_settings
from django.urls import reverse

from project_management.app.api import provider_lists
from project_management.app.api.reports import ReportError
from project_management.tests.provider_list_approval_proposal_support import Scenario, uid
from ui_web.facades import project_runs, report_daily
from ui_web.tests.project_fixtures import basic_header
from ui_web.report_daily_responses import daily_request_data


pytestmark = pytest.mark.django_db(transaction=True)
FACTS = ('source_capture_supported', 'refresh_supported', 'ai_supported')


@contextmanager
def workspace_case(root, monkeypatch, *, dynamic=False):
    scenario = Scenario(provider_lists, root, monkeypatch)
    stage = scenario.dynamic() if dynamic else scenario.confirm(scenario.preview())
    report = scenario.report_services(stage)
    monkeypatch.setattr(project_runs, 'get_project_runtime', lambda: SimpleNamespace(run_service=report.run))
    monkeypatch.setattr(report_daily, 'get_report_preparation_service', lambda: report.preparation)
    with override_settings(
        METRICS_BASIC_AUTH_USERS={'oracle': 'synthetic-only', 'foreign': 'synthetic-other'},
        METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='oracle',
        METRICS_PROJECT_ARCHIVE_ROOT=str(scenario.archive_root),
        METRICS_PROJECT_ARCHIVE_AUTHOR_NAME='Synthetic Oracle',
        METRICS_PROJECT_ARCHIVE_AUTHOR_EMAIL='oracle@example.test',
    ):
        client = Client(enforce_csrf_checks=True)
        ids = dict(project_id=scenario.project.id, stage_id=stage.id)
        headers = {'HTTP_AUTHORIZATION': basic_header('oracle', 'synthetic-only')}
        response = client.get(reverse('ui_web:project_stage_reports', kwargs=ids), **headers)
        assert response.status_code == 200
        headers['HTTP_X_CSRFTOKEN'] = client.cookies['csrftoken'].value
        data = dict(
            command_id=uid(), series_id=report.series.series_id, meeting_date='2026-11-02',
            template_choice=f'user|{report.template.template_id}|{report.template.revision}|{report.template.revision_hash}',
            expected_series_policy_hash=report.series.revision_hash,
            source_mode='refresh', analysis_mode='changed_items',
        )
        yield SimpleNamespace(scenario=scenario, stage=stage, report=report, client=client,
                              ids=ids, headers=headers, response=response, data=data)


def bound_error(case):
    url = reverse('ui_web:report_preparation_create', kwargs=case.ids)
    before = case.scenario.inventory()
    response = case.client.post(url, {**case.data, 'meeting_date': 'not-a-date'}, **case.headers)
    assert response.status_code == 400
    assert response.context['daily_error_code'] == 'REPORT_INVALID'
    assert 'meeting_date' in response.context['daily_prepare_form'].errors
    assert case.scenario.inventory() == before
    assert case.report.external.calls == []
    return response


def test_supported_bound_error_preserves_owned_facts_and_csrf(tmp_path, monkeypatch):
    with workspace_case(tmp_path, monkeypatch) as case:
        (tmp_path / 'workspace-frozen.html').write_bytes(case.response.content)
        response = bound_error(case)
        (tmp_path / 'workspace-bound-error.html').write_bytes(response.content)
        assert tuple(response.context[name] for name in FACTS) == (True, True, True)
        assert response.context['daily_runtime_ready'] is True
        assert response.context['daily_prepare_form']['source_mode'].value() == 'refresh'
        assert response.context['daily_prepare_form']['analysis_mode'].value() == 'changed_items'
        body = response.content.decode()
        assert 'data-refresh-supported="true"' in body
        assert 'data-ai-supported="true"' in body
        url = reverse('ui_web:report_preparation_create', kwargs=case.ids)
        assert case.client.post(url, case.data, HTTP_AUTHORIZATION=case.headers['HTTP_AUTHORIZATION']).status_code == 403
        assert case.client.post(url, case.data, **{
            **case.headers, 'HTTP_AUTHORIZATION': basic_header('foreign', 'synthetic-other'),
        }).status_code == 404
        case.client.cookies['django_language'] = 'zh-hans'
        translated = case.client.get(reverse('ui_web:project_stage_reports', kwargs=case.ids), **case.headers)
        assert translated.status_code == 200
        assert tuple(translated.context[name] for name in FACTS) == (True, True, True)
        assert '此数据源暂不支持采集和 AI' not in translated.content.decode()
        (tmp_path / 'workspace-frozen-zh.html').write_bytes(translated.content)


def test_dynamic_workspace_keeps_capabilities_independent_of_runtime(tmp_path, monkeypatch):
    with workspace_case(tmp_path, monkeypatch, dynamic=True) as case:
        (tmp_path / 'workspace-dynamic.html').write_bytes(case.response.content)
        assert tuple(case.response.context[name] for name in FACTS) == (True, True, True)
        monkeypatch.setattr(report_daily, 'get_report_preparation_service', lambda: None)
        response = case.client.get(reverse('ui_web:project_stage_reports', kwargs=case.ids), **case.headers)
        assert response.status_code == 200
        assert response.context['daily_runtime_ready'] is False
        assert tuple(response.context[name] for name in FACTS) == (True, True, True)


@pytest.mark.parametrize('json_body', [False, True])
def test_daily_request_limit_survives_csrf_form_parsing(json_body):
    data = {'template_choice': 'x' * 65537}
    request = (RequestFactory().post('/', data, content_type='application/json') if json_body
               else RequestFactory().post('/', data))
    if not json_body:
        assert request.POST['template_choice'] == data['template_choice']
    with pytest.raises(ReportError) as caught:
        daily_request_data(request)
    assert caught.value.code == 'REPORT_LIMIT'
