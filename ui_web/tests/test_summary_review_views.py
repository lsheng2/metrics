from types import SimpleNamespace
from unittest.mock import patch

from django.template.loader import render_to_string
from django.test import Client, override_settings
from django.urls import reverse
import pytest

from project_management.app.api import ProjectActor
from project_management.app.domain.capture_values import decode_json
from project_management.tests.report_source_fixtures import ReportSourceScenario
from ui_web.tests.project_fixtures import ProjectRouteTestSupport, basic_header


pytestmark = pytest.mark.django_db
AUTH = {'HTTP_AUTHORIZATION': basic_header('alice', 'wonder')}


def review_url(scenario, summary_id):
    return reverse('ui_web:summary_review', kwargs={
        'project_id': scenario.project.id, 'stage_id': scenario.stage.id, 'summary_id': summary_id,
    })


@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='')
def test_review_get_is_private_owner_bound_read_only_and_requires_csrf_for_adoption():
    from ui_web.views.summary_review import SummaryReviewView
    from project_management.tests.test_report_source_reader import TestReportSourceReader

    scenario = TestReportSourceReader()
    scenario.setUp()
    scenario.actor = ProjectActor('basic:alice')
    archive, repository, _, paths = scenario.memory_reader_with_capture(return_paths=True)
    archive.project_api.owner_subject = scenario.actor.subject
    summary = decode_json(repository.files[paths['accepted']])['payload']['summary']
    url = review_url(scenario, summary['summary_id'])
    before = dict(repository.files)
    client = Client(enforce_csrf_checks=True)
    with patch.object(SummaryReviewView, 'archive_factory', staticmethod(lambda: archive)):
        assert client.get(url).status_code == 401
        assert client.get(url, HTTP_AUTHORIZATION=basic_header('bob', 'builder')).status_code == 404
        assert archive.repository_factory.opens == 0
        response = client.get(url, **AUTH)
        assert response.status_code == 200
        body = response.content.decode()
        assert 'Not human reviewed' in body
        assert 'The supplied evidence does not confirm that the rerun passed.' in body
        assert 'comment:203' in body
        assert 'Explicitly named owner' in body
        assert 'no-store' in response['Cache-Control']
        assert client.post(url, {'expected_revision': 1}, **AUTH).status_code == 403
        assert client.get(url + '?adopt=true', **AUTH).status_code == 400
    assert repository.files == before


def test_language_switch_preserves_the_review_page():
    from ui_web.project_language_returns import project_get_return_url

    scenario = ReportSourceScenario()
    scenario.setUp()
    url = review_url(scenario, '74000000-0000-4000-8000-000000000123')
    assert project_get_return_url(url) == url


@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='')
def test_native_review_post_binds_exact_form_and_replays_without_writes():
    from ui_web.views.summary_review import SummaryReviewView

    scenario = ReportSourceScenario()
    scenario.setUp()
    scenario.actor = ProjectActor('basic:alice')
    with scenario.archive_service() as (root, archive):
        archive.project_api.owner_subject = scenario.actor.subject
        source = scenario.capture_summary_source(archive)
        _, summary = scenario.accept_summary(archive, source.source_key)
        url = review_url(scenario, summary.summary_id)
        args = scenario.actor, scenario.project.id, scenario.stage.id, summary.summary_id
        review = archive.read_analysis_review(*args)
        before = scenario.archive_head(root)
        client = Client(enforce_csrf_checks=True)
        with patch.object(SummaryReviewView, 'archive_factory', staticmethod(lambda: archive)):
            assert client.get(url, **AUTH).status_code == 200
            payload = {
                'csrfmiddlewaretoken': client.cookies['csrftoken'].value,
                'expected_revision': review.revision,
                'expected_content_sha256': review.candidate_sha256,
            }
            assert client.post(url, dict(payload, actor='basic:bob'), **AUTH).status_code == 400
            assert client.post(url, dict(payload, expected_revision=[1, 1]), **AUTH).status_code == 400
            assert client.post(url, dict(payload, expected_content_sha256='0' * 64), **AUTH).status_code == 409
            assert scenario.archive_head(root) == before
            response = client.post(url, payload, **AUTH)
            assert response.status_code == 302
            adopted_head = scenario.archive_head(root)
            assert archive.read_analysis_trust(*args) == 'human_adopted'
            body = client.get(url, **AUTH).content.decode()
            assert 'Human adopted' in body
            assert 'Adopt this exact candidate' not in body
            assert client.post(url, payload, **AUTH).status_code == 302
            assert scenario.archive_head(root) == adopted_head


def test_run_item_links_to_optional_review_without_adopting_during_status_render():
    scenario = ReportSourceScenario()
    scenario.setUp()
    summary_id = '74000000-0000-4000-8000-000000000123'
    operation = SimpleNamespace(
        operation_id='74000000-0000-4000-8000-000000000124', state='draft_ready',
        command_id='74000000-0000-4000-8000-000000000125', capture_id='74000000-0000-4000-8000-000000000126',
        created_at=scenario.stage.created_at, deadline_at=scenario.stage.created_at,
        revision=1, cancel_requested=False, error_code=None,
        item_results=(SimpleNamespace(
            source_key_hash='a' * 64, state='accepted', attempt_id=None,
            accepted_summary_id=summary_id, error_code=None,
        ),),
    )
    html = render_to_string('projects/reports/run_status_fragment.html', {
        'detail': SimpleNamespace(project=scenario.project), 'stage': scenario.stage,
        'operation': operation, 'links': SimpleNamespace(produced_revision_url=None),
    })
    assert f'href="{review_url(scenario, summary_id)}"' in html
    assert 'Review AI summary' in html
    assert '<form' not in html
