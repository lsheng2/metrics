"""Mounted selector/status proof; this does not claim a live provider/model run."""
import os
from pathlib import Path

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import override_settings

from project_management.out.capture_archive import LocalArchiveRepositoryFactory
from ui_web.facades.project_runs import ProjectRunFacade
from ui_web.views.project_run_views import ProjectRunCancelView
from ui_web.tests.project_fixtures import ProjectRouteTestSupport
from ui_web.tests.test_project_fragment_entry_views import TestProjectFragmentEntryViews as EntryViewSupport
from ui_web.tests.test_report_template_browser import project_page


@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='', WHITENOISE_AUTOREFRESH=True)
class TestProjectFragmentEntryBrowser(ProjectRouteTestSupport, StaticLiveServerTestCase):
    def setUp(self):
        EntryViewSupport.setUp(self)
        self.env.archive.repository_factory = LocalArchiveRepositoryFactory()
        run = ProjectRunFacade(self.env.project_api, self.env.run_service, runtime_ready=True)
        self.patch_view_factory(lambda: run, ProjectRunCancelView)

    def check_viewport(self, width):
        output = Path(os.environ['AUTHORING_UI_EVIDENCE_ROOT']) / 'fragment-entry-screens'
        output.mkdir(exist_ok=True)
        for language, label in (('en', 'Bounded fragments (large input)'), ('zh-hans', '有界分片（大输入）')):
            with project_page(self.live_server_url + self.page_url, language=language) as page:
                page.set_default_timeout(10000)
                page.set_viewport_size({'width': width, 'height': 900})
                errors = []
                page.on('pageerror', lambda error: errors.append(str(error)))
                card = page.locator('section[aria-labelledby="report-run-title"]')
                choice = card.locator('select[name="analysis_recipe"]')
                choice.select_option('summary_fragments_v1')
                self.assertEqual(choice.input_value(), 'summary_fragments_v1')
                self.assertIn(label, choice.inner_text())
                for theme in ('light', 'dark'):
                    page.evaluate("theme => document.documentElement.setAttribute('data-theme', theme)", theme)
                    geometry = card.evaluate("""element => {
                        const select = element.querySelector('[name="analysis_recipe"]');
                        const card = element.getBoundingClientRect();
                        const control = select.getBoundingClientRect();
                        return {overflow: element.scrollWidth > element.clientWidth,
                                withinCard: control.left >= card.left && control.right <= card.right,
                                selected: select.value};
                    }""")
                    self.assertFalse(geometry['overflow'], geometry)
                    self.assertTrue(geometry['withinCard'], geometry)
                    self.assertEqual(geometry['selected'], 'summary_fragments_v1')
                    page.screenshot(path=str(output / f'{width}-{language}-{theme}-choice.png'), full_page=True)
                with page.expect_response(lambda response: response.request.method == 'POST'
                                          and response.url.endswith(self.submit_url)) as submitted:
                    with page.expect_navigation():
                        card.locator('button[type="submit"]').click()
                if submitted.value.status != 302:
                    (output / f'{width}-{language}-submit-error.html').write_text(
                        submitted.value.text(), encoding='utf-8')
                self.assertEqual(submitted.value.status, 302, 'Run submission did not redirect to its stored operation.')
                status = page.locator('#project-run-status-fragment')
                status.wait_for()
                self.assertIn(label, status.inner_text())
                operation_id = status.get_attribute('data-operation-id')
                request, _, binding, _, _ = self.env.run_service.operation_request(
                    self.env.actor, self.env.project.id, self.env.stage.id, operation_id,
                )
                self.assertEqual(request.recipe, 'summary_fragments_v1')
                self.assertEqual(binding.fragment.profile_id, 'metrics.project_summary_fragment')
                self.assertEqual(binding.merge.profile_id, 'metrics.project_summary_merge')
                page.screenshot(path=str(output / f'{width}-{language}-status.png'), full_page=True)
                with page.expect_navigation():
                    status.locator('form[action$="/cancel/"] button').click()
                canceled = self.env.run_service.get(
                    self.env.actor, self.env.project.id, self.env.stage.id, operation_id,
                )
                self.assertEqual(canceled.state, 'canceled')
                self.assertEqual(errors, [])
        self.assertEqual(self.env.provider.open_count, 0)
        self.assertEqual(self.env.http.calls, [])

    def test_desktop_selection_and_status_preserve_the_explicit_recipe(self):
        self.check_viewport(1440)

    def test_phone_selection_and_status_preserve_the_explicit_recipe(self):
        self.check_viewport(390)
