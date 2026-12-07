import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from unittest.mock import patch

from django.test import override_settings

from project_management.app.api import reports as report_api
from project_management.app.domain.report_authoring_fragments import plain_text_fragment, rich_text_fragment_plain_text
from project_management.services.report_assist_receipts import ReportAssistReceiptVerifier
from project_management.services.report_completion import ReportCompletionService
from project_management.services.report_reference_receipts import ReferenceReceiptVerifier
from project_management.storage.report_reference_admission import CompletionAdmissionStore
from project_management.tests.history_persistence_fixtures import (
    git_head, history_fixture, prepare_daily, publication_file_bytes, ref_for,
)
from project_management.tests.report_draft_fixtures import draft_command
from project_management.tests.test_report_assist_service import make_assist_environment
from ui_web.tests.project_fixtures import ProjectRouteTestSupport
from ui_web.tests.report_authoring_browser_support import (
    BrowserReferenceReader, fetch_local_route_response, fulfill_route_response,
)
from ui_web.tests.report_history_ui_support import ReportHistoryUiBrowserSupport
from ui_web.tests.test_report_template_browser import project_page
from ui_web.views.report_assists import ReportAssistView


@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='', WHITENOISE_AUTOREFRESH=True)
class TestReportAssistContinuityBrowser(ReportHistoryUiBrowserSupport):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        fixture = self.fixture = history_fixture(Path(self.temporary.name), actor_subject='basic:alice')
        self.archive, self.actor = fixture.archive, fixture.actor
        self.project, self.stage = fixture.project, fixture.stage
        self.source, self.service = fixture.source_reader, fixture.draft_service
        self.template_service = fixture.template_service
        self.continuity_service = fixture.continuity
        self.facade = self._report_facade = None
        self.recovery = report_api.ReportRecoveryService(self.service)
        self._patch_report_facades()
        self._patch_b2_facades()

    def test_shouldCarryEditedAiReferenceThroughNextDayAndNewWeek(self):
        fixture = self.fixture
        evidence = Path('.tmp/dashboard-assist-20261106') / f'browser-{uuid4()}'
        evidence.mkdir(parents=True)
        reader = BrowserReferenceReader()
        verifier = ReferenceReceiptVerifier('synthetic-joined-week-reference')
        self.service.reference_verifier = verifier
        self.completion = ReportCompletionService(
            self.service, self.source, reader, verifier,
            CompletionAdmissionStore(self.archive.config.root),
        )
        self.enterContext(patch.multiple(
            fixture.archive, create=True, actor=self.actor, project=self.project, stage=self.stage,
        ))

        def prepare(index, day, baseline):
            daily = prepare_daily(fixture, index, day, baseline)
            return self.service.create_authored(
                self.actor, self.project.id, self.stage.id,
                command_id=daily.command_id, selection=daily.selection,
                template=fixture.template_selection, preparation_id=daily.preparation_id,
            )

        def finalize(page):
            page.locator('[data-report-finalize-confirm]').check()
            with page.expect_response(lambda response: response.url.endswith('/finalize/')
                                      and response.request.method == 'POST') as response:
                page.locator('[data-report-finalize-button]').click(no_wait_after=True)
            self.assertEqual(302, response.value.status, response.value.headers)
            page.wait_for_url('**/publications/*/')
            return self.service.get_publication(
                self.actor, self.project.id, self.stage.id, page.url.rstrip('/').rsplit('/', 1)[-1],
            )

        draft = prepare(1, '2026-11-02', None)
        env = make_assist_environment(Path(self.temporary.name), draft_service=self.service, draft=draft)
        self.service.assist_verifier = ReportAssistReceiptVerifier(env.service.contract)
        note_id = draft.authoring_context['current_observations'][0]['note_id']
        key = draft.snapshot.rows[0].identity.display_key
        href = 'https://tracker.example.test/jira/browse/' + key
        human_text = 'Human correction: validation pending. Follow '
        with patch.object(ReportAssistView, 'service_factory', staticmethod(lambda: env.service)):
            with project_page(self.editor_url(draft.draft_id)) as page:
                region = TestReportAssistBrowser.daily_region(self, page, note_id)
                TestReportAssistBrowser.generate_candidate(self, page, region)
                page.locator('[data-report-assist-apply]').click()
                self.assertIn('Review the validation result.', region.inner_text())
                editor = region.locator('.ProseMirror')
                editor.fill(human_text)
                editor.press('Control+End')
                with page.expect_response('**/completions/') as response:
                    page.keyboard.type('#' + key)
                self.assertEqual(200, response.value.status, response.value.text())
                page.locator('.report-completion-option').nth(2).wait_for()
                editor.press('ArrowDown')
                editor.press('ArrowDown')
                editor.press('Enter')
                region.locator(f'a[href="{href}"]').wait_for()
                editor.press('Control+A')
                page.locator('[data-report-command="foreground"][data-color="#aa0000"]').click()
                with page.expect_navigation(wait_until='domcontentloaded'):
                    with page.expect_response('**/save/') as saved_response:
                        page.locator('[data-report-save-button]').click()
                    self.assertEqual(200, saved_response.value.status, saved_response.value.text())
                page.wait_for_function("document.querySelector('[data-report-editor]')?.dataset.revision === '2'")
                page.reload(wait_until='domcontentloaded')
                region = TestReportAssistBrowser.daily_region(self, page, note_id)
                self.assertIn(human_text, region.inner_text())
                self.assertNotIn('Review the validation result.', region.inner_text())
                self.assertEqual('rgb(170, 0, 0)', region.locator(f'a[href="{href}"] [style*="color"]').first.evaluate(
                    '(node) => getComputedStyle(node).color',
                ))
                page.screenshot(path=str(evidence / 'monday-saved.png'), full_page=True)
                publication = first_publication = finalize(page)

        saved = self.service.get(self.actor, self.project.id, self.stage.id, draft.draft_id)
        original_note = next(note for note in saved.authoring_context['notes'] if note['note_id'] == note_id)
        links = [node for block in original_note['body_fragment']['blocks']
                 for node in block['content'] if node['type'] == 'link']
        self.assertEqual(1, len(links))
        self.assertTrue(links[0]['reference_id'])
        self.assertEqual(href, links[0]['href'])
        self.assertEqual('#aa0000', links[0]['content'][0]['foreground'])
        original_files = publication_file_bytes(fixture, first_publication)
        records = []
        for index, day in ((2, '2026-11-03'), (3, '2026-11-09')):
            fixture.source_reader.source_commit = git_head(fixture.archive_root, self.project.id, self.stage.id)
            following = prepare(index, day, ref_for(publication))
            retained = next(note for note in following.authoring_context['notes'] if note['note_id'] == note_id)
            self.assertEqual(original_note, retained)
            if day == '2026-11-09':
                self.assertIn(note_id, following.authoring_context['weekly_seed']['note_refs'])
                self.assertEqual('2026-11-02', retained['meeting']['local_date'])
            with project_page(self.editor_url(following.draft_id)) as page:
                matrix = page.locator('[data-continuity-matrix]')
                self.assertIn(human_text, matrix.inner_text())
                self.assertNotIn('Review the validation result.', matrix.inner_text())
                self.assertEqual('rgb(170, 0, 0)', matrix.locator(f'a[href="{href}"] [style*="color"]').first.evaluate(
                    '(node) => getComputedStyle(node).color',
                ))
                page.screenshot(path=str(evidence / f'{day}-inherited.png'), full_page=True)
                publication = finalize(page)
            records.append({'date': day, 'draft_id': following.draft_id,
                            'publication_id': publication.manifest.publication_id,
                            'note_hash': retained['body_hash']})
        self.assertEqual(original_files, publication_file_bytes(fixture, first_publication))
        current_publication_root = (
            fixture.archive_root / 'projects' / self.project.id / 'stages' / self.stage.id
            / 'archive' / 'report_publications' / first_publication.manifest.publication_id
        )
        self.assertEqual(original_files, {name: (current_publication_root / name).read_bytes() for name in original_files})
        self.assertEqual(1, len(reader.calls))
        self.assertEqual(1, len([item for item in env.requests if item[0] == 'start']))
        (evidence / 'result.json').write_text(json.dumps({
            'mode': 'synthetic-task-and-reference-spi-real-git',
            'note_hash': original_note['body_hash'], 'reference_id': links[0]['reference_id'],
            'inherited': records, 'task_starts': 1, 'reference_lookups': 1,
            'original_publication_unchanged_at_head': True,
            'preparation_boundary': 'service API; editing/reopen/finalize are mounted browser actions',
        }, indent=2), encoding='utf-8')

    def test_shouldRetainHumanReplacementOfAiAcrossThreeDaysWithRealGit(self):
        fixture = self.fixture
        evidence = Path('.tmp/dashboard-assist-20261106') / f'browser-{uuid4()}'
        evidence.mkdir(parents=True)

        def prepare(index, day, baseline):
            daily = prepare_daily(fixture, index, day, baseline)
            return self.service.create_authored(
                self.actor, self.project.id, self.stage.id,
                command_id=daily.command_id, selection=daily.selection,
                template=fixture.template_selection, preparation_id=daily.preparation_id,
            )

        draft = prepare(1, '2026-11-02', None)
        # The task SPI fixture needs scope metadata, not a replacement archive implementation.
        self.enterContext(patch.multiple(
            fixture.archive, create=True, actor=self.actor, project=self.project, stage=self.stage,
        ))
        env = make_assist_environment(Path(self.temporary.name), draft_service=self.service, draft=draft)
        self.service.assist_verifier = ReportAssistReceiptVerifier(env.service.contract)
        note_id = draft.authoring_context['current_observations'][0]['note_id']
        replacement = 'Human correction: verification remains pending.'
        with patch.object(ReportAssistView, 'service_factory', staticmethod(lambda: env.service)):
            with project_page(self.editor_url(draft.draft_id)) as page:
                region = TestReportAssistBrowser.daily_region(self, page, note_id)
                TestReportAssistBrowser.generate_candidate(self, page, region)
                page.locator('[data-report-assist-apply]').click()
                self.assertIn('Review the validation result.', region.inner_text())
                page.screenshot(path=str(evidence / 'ai-applied.png'), full_page=True)
                editor = region.locator('.ProseMirror')
                editor.fill(replacement)
                editor.press('Control+A')
                page.locator('[data-report-command="foreground"][data-color="#aa0000"]').click()
                with page.expect_navigation(wait_until='domcontentloaded'):
                    with page.expect_response('**/save/') as response:
                        page.locator('[data-report-save-button]').click()
                    self.assertEqual(200, response.value.status, response.value.text())
                page.wait_for_function("document.querySelector('[data-report-editor]')?.dataset.revision === '2'")
                page.reload(wait_until='domcontentloaded')
                region = TestReportAssistBrowser.daily_region(self, page, note_id)
                self.assertIn(replacement, region.inner_text())
                self.assertNotIn('Review the validation result.', region.inner_text())
                self.assertEqual('rgb(170, 0, 0)', region.locator('[style*="color"]').first.evaluate(
                    '(node) => getComputedStyle(node).color',
                ))
                page.screenshot(path=str(evidence / 'human-reopened.png'), full_page=True)
                page.locator('[data-report-finalize-confirm]').check()
                with page.expect_response(lambda response: response.url.endswith('/finalize/')
                                          and response.request.method == 'POST') as final:
                    page.locator('[data-report-finalize-button]').click(no_wait_after=True)
                self.assertEqual(302, final.value.status, final.value.headers)
                page.wait_for_url('**/publications/*/')
                publication_id = page.url.rstrip('/').rsplit('/', 1)[-1]

        original = self.service.get(self.actor, self.project.id, self.stage.id, draft.draft_id)
        note = next(item for item in original.authoring_context['notes'] if item['note_id'] == note_id)
        self.assertEqual(replacement, rich_text_fragment_plain_text(note['body_fragment']))
        self.assertEqual('#aa0000', note['body_fragment']['blocks'][0]['content'][0]['foreground'])
        edit = next(item for item in original.authored_edits if item.target.get('note_id') == note_id)
        self.assertEqual('human', edit.origin)
        self.assertIsNone(edit.source_ai_result_ref)
        first_publication = self.service.get_publication(
            self.actor, self.project.id, self.stage.id, publication_id,
        )
        original_files = publication_file_bytes(fixture, first_publication)
        baseline = ref_for(first_publication)
        inherited = []
        for index, day in ((2, '2026-11-03'), (3, '2026-11-04')):
            fixture.source_reader.source_commit = git_head(fixture.archive_root, self.project.id, self.stage.id)
            following = prepare(index, day, baseline)
            retained = next(item for item in following.authoring_context['notes'] if item['note_id'] == note_id)
            self.assertEqual(note, retained)
            with project_page(self.editor_url(following.draft_id)) as page:
                matrix = page.locator('[data-continuity-matrix]')
                self.assertIn(replacement, matrix.inner_text())
                self.assertNotIn('Review the validation result.', matrix.inner_text())
                page.screenshot(path=str(evidence / f'day-{index}-inherited.png'), full_page=True)
            published = self.service.finalize_and_commit(
                self.actor, self.project.id, self.stage.id, following.draft_id,
                command_id=draft_command(8900 + index), expected_revision=following.revision,
            )
            baseline = ref_for(published)
            inherited.append({'date': day, 'draft_id': following.draft_id, 'note_hash': retained['body_hash']})
        self.assertEqual(original_files, publication_file_bytes(fixture, first_publication))
        self.assertEqual(1, len([item for item in env.requests if item[0] == 'start']))
        (evidence / 'result.json').write_text(json.dumps({
            'mode': 'synthetic-task-spi-real-git',
            'first_publication_id': publication_id,
            'original_note_hash': note['body_hash'],
            'inherited': inherited,
            'original_publication_unchanged': True,
            'task_starts': 1,
        }, indent=2), encoding='utf-8')


@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='', WHITENOISE_AUTOREFRESH=True)
class TestReportAssistBrowser(ReportHistoryUiBrowserSupport):
    def test_shouldApplyDailyCandidateThenSaveItsProvenanceThroughMountedEditor(self):
        draft = self.prepared_continuity_draft()
        env = make_assist_environment(Path(self.temporary.name), draft_service=self.service, draft=draft)
        self.service.assist_verifier = ReportAssistReceiptVerifier(env.service.contract)
        evidence = Path('.tmp/dashboard-assist-20261106') / f'browser-{uuid4()}'
        evidence.mkdir(parents=True)
        note_id = draft.authoring_context['current_observations'][0]['note_id']
        with patch.object(ReportAssistView, 'service_factory', staticmethod(lambda: env.service)):
            with project_page(self.editor_url(draft.draft_id)) as page:
                region = page.locator(f'[data-continuity-current-note-id="{note_id}"] [data-report-wysiwyg-region]')
                region.locator('[data-report-editor-surface]').click()
                region.locator('.ProseMirror').wait_for()
                page.locator('[data-report-assist-open]').click()
                page.locator('[data-report-assist-instruction]').fill('Summarize the current next action.')
                with page.expect_response(lambda response: response.url.endswith('/assists/')
                                          and response.request.method == 'POST') as pending:
                    page.locator('[data-report-assist-generate]').click()
                response = pending.value
                (evidence / 'submit.json').write_text(json.dumps({
                    'status': response.status, 'body': response.json(),
                }, indent=2), encoding='utf-8')
                self.assertEqual(200, response.status, response.text())
                page.locator('[data-report-assist-apply]').wait_for()
                self.assert_dialog_fits(page)
                page.screenshot(path=str(evidence / 'candidate.png'), full_page=True)
                page.set_viewport_size({'width': 390, 'height': 844})
                self.assert_dialog_fits(page)
                page.screenshot(path=str(evidence / 'candidate-phone.png'), full_page=True)
                page.set_viewport_size({'width': 1440, 'height': 1000})
                page.locator('[data-report-assist-apply]').click()
                self.assertIn('Review the validation result.', region.inner_text())
                self.assertEqual('true', page.locator('[data-report-editor]').get_attribute('data-report-authoring-dirty'))
                unsaved = self.service.get(self.actor, self.project.id, self.stage.id, draft.draft_id)
                self.assertEqual(draft.revision, unsaved.revision)
                with page.expect_navigation(wait_until='domcontentloaded'):
                    with page.expect_response('**/save/') as saved_response:
                        page.locator('[data-report-save-button]').click()
                    self.assertEqual(200, saved_response.value.status, saved_response.value.text())
                page.wait_for_function("document.querySelector('[data-report-editor]')?.dataset.revision === '2'")
                region = page.locator(f'[data-continuity-current-note-id="{note_id}"]')
                region.scroll_into_view_if_needed()
                page.screenshot(path=str(evidence / 'saved.png'), full_page=True)
        saved = self.service.get(self.actor, self.project.id, self.stage.id, draft.draft_id)
        edit = next(edit for edit in saved.authored_edits if edit.target == {'scope': 'daily_note', 'note_id': note_id})
        note = next(note for note in saved.authoring_context['notes'] if note['note_id'] == note_id)
        self.assertEqual('ai_assisted', edit.origin)
        self.assertEqual(edit.source_ai_result_ref, note['provenance']['ai_result_ref'])
        self.assertEqual('ai_assisted', note['provenance']['origin'])
        self.assertEqual(1, len([item for item in env.requests if item[0] == 'start']))

    def test_shouldRejectCandidateAfterNewHumanText(self):
        self.reject_stale_candidate('text')

    def test_shouldRejectCandidateAfterPaintOnlyChange(self):
        self.reject_stale_candidate('paint')

    def reject_stale_candidate(self, mutation):
        draft, env, note_id = self.assist_case()
        with patch.object(ReportAssistView, 'service_factory', staticmethod(lambda: env.service)):
            with project_page(self.editor_url(draft.draft_id)) as page:
                region = self.daily_region(page, note_id)
                self.generate_candidate(page, region)
                region.locator('.ProseMirror').focus()
                page.keyboard.press('Control+End')
                if mutation == 'text':
                    page.keyboard.type(' Human follow-up.')
                else:
                    page.keyboard.press('Control+A')
                    page.locator('[data-report-command="foreground"][data-color="#0055aa"]').click()
                self.assertTrue(page.locator('[data-report-assist-apply]').is_disabled())
                self.assertIn('target changed', page.locator('[data-report-assist-status]').inner_text())
                page.locator('[data-report-assist-cancel]').click()
                page.locator('[data-report-assist-dialog]').wait_for(state='hidden')
                self.assertNotIn('Review the validation result.', region.inner_text())
                self.assertEqual('true', page.locator('[data-report-editor]').get_attribute('data-report-authoring-dirty'))
        original = self.service.get(self.actor, self.project.id, self.stage.id, draft.draft_id)
        self.assertEqual(1, original.revision)
        self.assertEqual(1, len([item for item in env.requests if item[0] == 'start']))

    def test_shouldUndoApplyAndSaveLaterHumanPaintWithoutForgedAiAttribution(self):
        draft, env, note_id = self.assist_case()
        with patch.object(ReportAssistView, 'service_factory', staticmethod(lambda: env.service)):
            with project_page(self.editor_url(draft.draft_id)) as page:
                region = self.daily_region(page, note_id)
                before = region.locator('[data-report-editor-surface]').inner_text()
                self.generate_candidate(page, region)
                page.locator('[data-report-assist-apply]').click()
                page.locator('[data-report-command="undo"]').click()
                self.assertEqual(before, region.locator('.ProseMirror').inner_text())
                page.locator('[data-report-command="redo"]').click()
                self.assertIn('Review the validation result.', region.inner_text())
                region.locator('.ProseMirror').focus()
                page.keyboard.press('Control+A')
                page.locator('[data-report-command="foreground"][data-color="#0055aa"]').click()
                with page.expect_response('**/save/') as saved_response:
                    page.locator('[data-report-save-button]').click()
                self.assertEqual(200, saved_response.value.status, saved_response.value.text())
        saved = self.service.get(self.actor, self.project.id, self.stage.id, draft.draft_id)
        edit = next(item for item in saved.authored_edits if item.target == {'scope': 'daily_note', 'note_id': note_id})
        self.assertEqual('human', edit.origin)
        self.assertIsNone(edit.source_ai_result_ref)
        self.assertEqual('#0055aa', edit.fragment['blocks'][0]['content'][0]['foreground'])

    def test_shouldKeepManualEditingAvailableWhenAiIsUnavailableInChinese(self):
        draft, env, note_id = self.assist_case()
        env.service.task_run_port = None
        with patch.object(ReportAssistView, 'service_factory', staticmethod(lambda: env.service)):
            with project_page(self.editor_url(draft.draft_id), language='zh-hans') as page:
                region = self.daily_region(page, note_id)
                region.locator('[data-report-editor-surface]').click()
                region.locator('.ProseMirror').wait_for()
                page.locator('[data-report-assist-open]').click()
                page.wait_for_function("document.querySelector('[data-report-assist-status]').textContent.includes('手工编辑')")
                self.assertTrue(page.locator('[data-report-assist-generate]').is_disabled())
                self.assert_dialog_fits(page)
                page.locator('[data-report-assist-close]').click()
                region.locator('.ProseMirror').click()
                page.keyboard.press('Control+A')
                page.keyboard.type('Manual note with AI unavailable.')
                with page.expect_navigation(wait_until='domcontentloaded'):
                    with page.expect_response('**/save/') as saved_response:
                        page.locator('[data-report-save-button]').click()
                    self.assertEqual(200, saved_response.value.status, saved_response.value.text())
        saved = self.service.get(self.actor, self.project.id, self.stage.id, draft.draft_id)
        edit = next(item for item in saved.authored_edits if item.target == {'scope': 'daily_note', 'note_id': note_id})
        self.assertEqual('Manual note with AI unavailable.', rich_text_fragment_plain_text(edit.fragment))
        self.assertEqual([], env.requests)

    def test_shouldSaveAiAcceptanceEvenWhenCandidateMatchesExistingText(self):
        draft, env, note_id = self.assist_case()
        original = next(item for item in draft.authoring_context['notes'] if item['note_id'] == note_id)
        draft = self.service.save_authored(
            self.actor, self.project.id, self.stage.id, draft.draft_id,
            command_id=str(uuid4()), expected_revision=1, expected_revision_hash=draft.revision_hash,
            edits=(report_api.AuthoredEditRequest(
                str(uuid4()), 'note', {'scope': 'daily_note', 'note_id': note_id},
                plain_text_fragment('Review the validation result.'), original['body_hash'],
            ),),
        )
        with patch.object(ReportAssistView, 'service_factory', staticmethod(lambda: env.service)):
            with project_page(self.editor_url(draft.draft_id)) as page:
                self.generate_candidate(page, self.daily_region(page, note_id))
                page.locator('[data-report-assist-apply]').click()
                self.assertEqual('true', page.locator('[data-report-editor]').get_attribute('data-report-authoring-dirty'))
                with page.expect_response('**/save/') as response:
                    page.locator('[data-report-save-button]').click()
                self.assertEqual(200, response.value.status, response.value.text())
        saved = self.service.get(self.actor, self.project.id, self.stage.id, draft.draft_id)
        edit = next(item for item in saved.authored_edits if item.target == {'scope': 'daily_note', 'note_id': note_id})
        self.assertEqual('ai_assisted', edit.origin)

    def test_shouldReopenStoredCandidateWithoutAnotherGeneration(self):
        draft, env, note_id = self.assist_case()
        with patch.object(ReportAssistView, 'service_factory', staticmethod(lambda: env.service)):
            with project_page(self.editor_url(draft.draft_id)) as page:
                region = self.daily_region(page, note_id)
                self.generate_candidate(page, region)
                page.locator('[data-report-assist-close]').click()
                page.reload(wait_until='domcontentloaded')
                region.locator('[data-report-editor-surface]').click()
                region.locator('.ProseMirror').wait_for()
                page.locator('[data-report-assist-open]').click()
                page.locator('[data-report-assist-apply]').wait_for()
                page.locator('[data-report-assist-apply]').click()
                self.assertIn('Review the validation result.', region.inner_text())
        self.assertEqual(1, len([item for item in env.requests if item[0] == 'start']))

    def test_shouldRetireAcceptedReceiptAndAdvanceNoteHashesWhileNewerLocalEditsRemain(self):
        draft, env, note_id = self.assist_case()
        held = {}

        def hold_save(route):
            held['response'] = fetch_local_route_response(route)
            held['route'] = route

        with patch.object(ReportAssistView, 'service_factory', staticmethod(lambda: env.service)):
            with project_page(self.editor_url(draft.draft_id)) as page:
                self.generate_candidate(page, self.daily_region(page, note_id))
                page.locator('[data-report-assist-apply]').click()
                page.route('**/save/', hold_save)
                page.locator('[data-report-save-button]').click()
                page.wait_for_function("document.querySelector('[data-report-editor]').dataset.reportAuthoringSaving === 'true'")
                other_id = draft.authoring_context['current_observations'][1]['note_id']
                other = self.daily_region(page, other_id)
                other.locator('[data-report-editor-surface]').click()
                other.locator('.ProseMirror').wait_for()
                other.locator('.ProseMirror').click()
                page.keyboard.press('Control+A')
                page.keyboard.type('Newer human note while AI acceptance saves.')
                self.assertIn('Newer human note while AI acceptance saves.', other.inner_text())
                self.assertEqual(200, held['response'].status, held['response'].body)
                fulfill_route_response(held['route'], held['response'])
                page.unroute('**/save/')
                page.wait_for_function("document.querySelector('[data-report-editor]').dataset.revision === '2'")
                with page.expect_response('**/save/') as response:
                    page.locator('[data-report-save-button]').click()
                self.assertEqual(200, response.value.status, response.value.text())
        saved = self.service.get(self.actor, self.project.id, self.stage.id, draft.draft_id)
        ai_edit = next(item for item in saved.authored_edits if item.target == {'scope': 'daily_note', 'note_id': note_id})
        human_edit = next(item for item in saved.authored_edits if item.target == {'scope': 'daily_note', 'note_id': other_id})
        self.assertEqual(3, saved.revision)
        self.assertEqual('ai_assisted', ai_edit.origin)
        self.assertEqual('Newer human note while AI acceptance saves.', rich_text_fragment_plain_text(human_edit.fragment))

    def assist_case(self):
        draft = self.prepared_continuity_draft()
        env = make_assist_environment(Path(self.temporary.name), draft_service=self.service, draft=draft)
        self.service.assist_verifier = ReportAssistReceiptVerifier(env.service.contract)
        return draft, env, draft.authoring_context['current_observations'][0]['note_id']

    def daily_region(self, page, note_id):
        page.set_default_timeout(10000)
        return page.locator(f'[data-continuity-current-note-id="{note_id}"] [data-report-wysiwyg-region]')

    def generate_candidate(self, page, region):
        region.locator('[data-report-editor-surface]').click()
        region.locator('.ProseMirror').wait_for()
        page.locator('[data-report-assist-open]').click()
        page.locator('[data-report-assist-instruction]').fill('Summarize the current next action.')
        with page.expect_response(lambda response: response.url.endswith('/assists/')
                                  and response.request.method == 'POST') as pending:
            page.locator('[data-report-assist-generate]').click()
        self.assertEqual(200, pending.value.status, pending.value.text())
        page.locator('[data-report-assist-apply]').wait_for()

    def assert_dialog_fits(self, page):
        bounds = page.locator('[data-report-assist-dialog]').evaluate("""element => {
            const rect = element.getBoundingClientRect();
            const button = element.querySelector('[data-report-assist-cancel]');
            const action = button.getBoundingClientRect();
            const preview = element.querySelector('[data-report-assist-preview] p');
            const luminance = color => color.match(/\\d+/g).slice(0, 3)
                .map(value => Number(value) / 255)
                .map(value => value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4)
                .reduce((sum, value, index) => sum + value * [0.2126, 0.7152, 0.0722][index], 0);
            const foreground = preview ? luminance(getComputedStyle(preview).color) : null;
            const background = luminance(getComputedStyle(
                preview ? preview.closest('[data-report-assist-preview]') : element).backgroundColor);
            const revision = document.querySelector('[data-report-editor] > .page-header code').getBoundingClientRect();
            return {left: rect.left, right: rect.right, top: rect.top, bottom: rect.bottom,
                    width: innerWidth, height: innerHeight, scroll: element.scrollWidth,
                    client: element.clientWidth, revisionRight: revision.right,
                    contrast: foreground === null ? null : (Math.max(foreground, background) + 0.05)
                        / (Math.min(foreground, background) + 0.05),
                    actionVisible: button.contains(document.elementFromPoint(
                        action.left + action.width / 2, action.top + action.height / 2))};
        }""")
        self.assertGreaterEqual(bounds['left'], 0, bounds)
        self.assertGreaterEqual(bounds['top'], 0, bounds)
        self.assertLessEqual(bounds['right'], bounds['width'], bounds)
        self.assertLessEqual(bounds['bottom'], bounds['height'], bounds)
        self.assertLessEqual(bounds['scroll'], bounds['client'], bounds)
        self.assertLessEqual(bounds['revisionRight'], bounds['width'], bounds)
        self.assertTrue(bounds['actionVisible'], bounds)
        if bounds['contrast'] is not None:
            self.assertGreaterEqual(bounds['contrast'], 4.5, bounds)
