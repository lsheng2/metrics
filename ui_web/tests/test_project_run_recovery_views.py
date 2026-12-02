from pathlib import Path
from tempfile import TemporaryDirectory
import importlib
import uuid

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from project_management.app.api import ProjectActor
from project_management.app.api.project_runs import RunPolicy
from project_management.tests.project_run_fixtures import ManualRunEnvironment
from project_management.tests.test_summary_recovery_proposal import DelayedResultPort, worker_with_controlled_wait
from ui_web.facades.project_runs import ProjectRunFacade
from ui_web.tests.project_fixtures import ProjectRouteTestSupport


@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='')
class TestProjectRunRecoveryViews(ProjectRouteTestSupport, TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.environment = ManualRunEnvironment(Path(temporary.name) / 'archive', policy=RunPolicy(timeout_seconds=600))
        env = self.environment
        env.actor = ProjectActor('basic:alice')
        env.project_api.owner_subject = env.actor.subject
        env.archive.project_api.owner_subject = env.actor.subject
        self.port = DelayedResultPort(env.contract, env.clock, succeeds_after=None)
        self.port.force_unknown = True
        self.port.force_error = 'runtime_call_timeout'
        env.install_summary_service(self.port)
        self.args = env.actor, env.project.id, env.stage.id
        operation = env.run_service.submit(*self.args, env.request())
        worker, _ = worker_with_controlled_wait(env, operation)
        self.operation = worker.execute(*self.args, operation.operation_id)
        self.attempt = env.archive.read_analysis_attempt(*self.args, self.operation.item_results[0].attempt_id)
        env.clock.advance(601)
        self.port.calls.clear()
        views = importlib.import_module('ui_web.views.project_run_views')
        self.facade = ProjectRunFacade(env.project_api, env.run_service, runtime_ready=True)
        self.patch_view_factory(lambda: self.facade, views.ProjectRunStatusView, views.ProjectRunRecoverAttemptView)
        self.kwargs = dict(project_id=env.project.id, stage_id=env.stage.id, operation_id=self.operation.operation_id)
        self.url = reverse('ui_web:project_run_recover_attempt', kwargs={
            **self.kwargs, 'attempt_id': self.attempt.attempt_id,
        })
        self.payload = {'expected_revision': str(self.operation.revision)}

    def test_owner_can_observe_unknown_without_new_dispatch_or_history_rewrite(self):
        client = Client(enforce_csrf_checks=True)
        page = client.get(reverse('ui_web:project_run_status', kwargs=self.kwargs), **self.auth())
        self.assertContains(page, self.url)
        self.assertContains(page, 'Recover AI outcome')
        self.assertContains(page, f'<input type="hidden" name="expected_revision" value="{self.operation.revision}">')
        self.assertEqual([], self.port.calls)

        response = client.post(self.url, {
            **self.payload, 'csrfmiddlewaretoken': client.cookies['csrftoken'].value,
        }, **self.auth())

        self.assertContains(response, 'The execution outcome is still unknown.')
        self.assertContains(response, 'The original run history and deadline are unchanged.')
        self.assertEqual('private, no-store', response['Cache-Control'])
        self.assertEqual(['lookup'], [call[0] for call in self.port.calls])
        self.assertEqual(self.operation, self.environment.run_service.get(*self.args, self.operation.operation_id))
        self.assertEqual(self.attempt, self.environment.archive.read_analysis_attempt(*self.args, self.attempt.attempt_id))

    def test_available_result_links_to_review_without_reopening_run(self):
        self.environment.clock.advance(-601)
        self.port.snapshots[self.attempt.request.client_run_key] = self.port.snapshot(
            self.attempt.request, status='succeeded',
        )

        response = self.client.post(self.url, self.payload, **self.auth())

        self.assertContains(response, 'Review AI summary')
        summary = response.context['recovery_step'].accepted
        review_url = reverse('ui_web:summary_review', kwargs={
            'project_id': self.kwargs['project_id'], 'stage_id': self.kwargs['stage_id'],
            'summary_id': summary.summary_id,
        })
        self.assertContains(response, review_url)
        self.assertEqual(['lookup', 'result'], [call[0] for call in self.port.calls])
        self.assertEqual(self.operation, self.environment.run_service.get(*self.args, self.operation.operation_id))

    def test_read_only_runtime_hides_and_refuses_recovery(self):
        self.facade.runtime_ready = False
        page = self.client.get(reverse('ui_web:project_run_status', kwargs=self.kwargs), **self.auth())
        self.assertNotContains(page, self.url)
        self.assertEqual(503, self.client.post(self.url, self.payload, **self.auth()).status_code)
        self.assertEqual([], self.port.calls)
        self.assertEqual(self.attempt, self.environment.archive.read_analysis_attempt(*self.args, self.attempt.attempt_id))

    def test_recovery_requires_post_csrf_owner_revision_and_exact_fields(self):
        self.assertEqual(405, self.client.get(self.url, **self.auth()).status_code)
        self.assertEqual(403, Client(enforce_csrf_checks=True).post(self.url, self.payload, **self.auth()).status_code)
        for username, payload, expected in (
            ('bob', self.payload, 404),
            ('alice', {'expected_revision': self.operation.revision + 1}, 409),
            ('alice', {**self.payload, 'deadline': '2099-01-01'}, 400),
            ('alice', {'expected_revision': ['1', '2']}, 400),
        ):
            self.assertEqual(expected, self.client.post(self.url, payload, **self.auth(username)).status_code)
        foreign_attempt = reverse('ui_web:project_run_recover_attempt', kwargs={
            **self.kwargs, 'attempt_id': str(uuid.uuid4()),
        })
        self.assertEqual(404, self.client.post(foreign_attempt, self.payload, **self.auth()).status_code)
        self.assertEqual([], self.port.calls)

    def test_late_execution_is_settled_but_not_presented_as_accepted_content(self):
        self.port.snapshots[self.attempt.request.client_run_key] = self.port.snapshot(
            self.attempt.request, status='succeeded',
        )

        response = self.client.post(self.url, self.payload, **self.auth())

        self.assertContains(response, 'The original deadline has expired. No summary was accepted.')
        self.assertNotContains(response, 'Review AI summary')
        observations = self.environment.archive.read_analysis_observations(*self.args, self.attempt.attempt_id)
        self.assertEqual('succeeded', observations[-1]['snapshot']['status'])
        self.assertEqual(['lookup'], [call[0] for call in self.port.calls])
        self.assertEqual(self.operation, self.environment.run_service.get(*self.args, self.operation.operation_id))
