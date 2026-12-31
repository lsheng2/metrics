"""User-visible selection reaches real operation admission without granting extra fields."""
from pathlib import Path
from tempfile import TemporaryDirectory
import uuid

from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.template.loader import render_to_string

from project_management.app.api import ProjectActor
from project_management.app.domain.run_request_values import request_payload
from project_management.tests.project_run_fixtures import ManualRunEnvironment
from project_management.tests.test_project_fragment_entry_binding import selected_request
from ui_web.facades.project_reports import ProjectReportFacade
from ui_web.facades.project_runs import ProjectRunFacade
from ui_web.tests.project_fixtures import ProjectRouteTestSupport
from ui_web.views.project_reports import ProjectStageReportView
from ui_web.views.project_run_views import ProjectRunSubmitView, ProjectRunStatusView


@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='')
class TestProjectFragmentEntryViews(ProjectRouteTestSupport, TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.env = ManualRunEnvironment(Path(temporary.name) / 'archive')
        self.env.actor = ProjectActor('basic:alice')
        self.env.project_api.owner_subject = self.env.actor.subject
        self.env.archive.project_api.owner_subject = self.env.actor.subject
        run = ProjectRunFacade(self.env.project_api, self.env.run_service, runtime_ready=True)
        reports = ProjectReportFacade(self.env.project_api, self.env.draft_service, self.env.archive)
        self.patch_view_factory(lambda: run, ProjectRunSubmitView, ProjectRunStatusView)
        self.patch_view_factory(lambda: reports, ProjectStageReportView)
        identifiers = {'project_id': self.env.project.id, 'stage_id': self.env.stage.id}
        self.submit_url = reverse('ui_web:project_run_submit', kwargs=identifiers)
        self.page_url = reverse('ui_web:project_stage_reports', kwargs=identifiers)

    def payload(self, *, selected=True):
        value = {
            'command_id': str(uuid.uuid4()),
            'expected_stage_hash': self.env.stage.definition_hash,
            'template_id': 'daily-standup', 'template_version': '1',
            'timezone': 'Asia/Shanghai',
        }
        if selected:
            value['analysis_recipe'] = 'summary_fragments_v1'
        return value

    def test_explicit_visible_selection_is_frozen_in_the_admitted_operation(self):
        page = self.client.get(self.page_url, **self.auth())
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'name="analysis_recipe"')
        self.assertContains(page, 'value="summary_fragments_v1"')
        self.assertContains(page, 'No automatic fallback')
        payload = self.payload()
        response = self.client.post(self.submit_url, payload, **self.auth())
        self.assertEqual(response.status_code, 302)
        operation_id = response['Location'].rstrip('/').rsplit('/', 1)[-1]
        request, _, binding, _, _ = self.env.run_service.operation_request(
            self.env.actor, self.env.project.id, self.env.stage.id, operation_id,
        )
        self.assertEqual(request_payload(request)['recipe'], 'summary_fragments_v1')
        self.assertEqual(request_payload(request)['budget'], {'max_starts': 17, 'max_total_tokens': None})
        self.assertEqual(binding.fragment.profile_id, 'metrics.project_summary_fragment')
        self.assertEqual(binding.merge.profile_id, 'metrics.project_summary_merge')
        replay = self.client.post(self.submit_url, payload, **self.auth())
        self.assertEqual(replay['Location'], response['Location'])
        self.assertEqual(self.env.provider.open_count, 0)
        self.assertEqual(self.env.http.calls, [])

    def test_status_discloses_the_selected_recipe_and_bounded_continuation(self):
        operation = self.env.run_service.submit(
            self.env.actor, self.env.project.id, self.env.stage.id, selected_request(self.env),
        )
        url = reverse('ui_web:project_run_status', kwargs={
            'project_id': self.env.project.id, 'stage_id': self.env.stage.id,
            'operation_id': operation.operation_id,
        })
        response = self.client.get(url, **self.auth())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Bounded fragments (large input)')
        self.assertContains(response, 'Recovery may continue planned fragments within the original deadline and budget.')
        self.assertEqual(self.env.http.calls, [])

    def test_fragment_recovery_result_does_not_claim_that_no_child_can_start(self):
        context = {
            'recovery_attempt_id': str(uuid.uuid4()),
            'recovery_step': {'state': 'running', 'accepted': None, 'error_code': None},
        }
        ordinary = render_to_string('projects/reports/run_recovery_result.html', context)
        fragmented = render_to_string('projects/reports/run_recovery_result.html',
                                      {**context, 'fragment_mode': True})
        self.assertIn('Recovery does not start another task.', ordinary)
        self.assertNotIn('Recovery does not start another task.', fragmented)
        self.assertIn('Recovery may continue planned fragments within the original deadline and budget.', fragmented)

    def test_default_and_rejections_do_not_silently_select_or_widen_a_recipe(self):
        default = self.client.post(self.submit_url, self.payload(selected=False), **self.auth())
        self.assertEqual(default.status_code, 302)
        operation_id = default['Location'].rstrip('/').rsplit('/', 1)[-1]
        request, _, binding, _, _ = self.env.run_service.operation_request(
            self.env.actor, self.env.project.id, self.env.stage.id, operation_id,
        )
        self.assertEqual(set(request_payload(request)), {'command_id', 'expected_stage_hash', 'template', 'timezone'})
        self.assertEqual(binding.profile_id, 'metrics.project_summary')
        bad = self.payload()
        bad['analysis_recipe'] = 'unsupported_recipe'
        self.assertEqual(self.client.post(self.submit_url, bad, **self.auth()).status_code, 400)
        injected = {**self.payload(), 'profile_id': 'caller-controlled-profile'}
        self.assertEqual(self.client.post(self.submit_url, injected, **self.auth()).status_code, 400)
        csrf = Client(enforce_csrf_checks=True).post(self.submit_url, self.payload(), **self.auth())
        self.assertEqual(csrf.status_code, 403)
        foreign = self.client.post(self.submit_url, self.payload(), **self.auth('bob'))
        self.assertEqual(foreign.status_code, 404)
        self.assertEqual(len(self.env.run_service.list(self.env.actor, self.env.project.id, self.env.stage.id)), 1)
        self.assertEqual(self.env.provider.open_count, 0)
        self.assertEqual(self.env.http.calls, [])
