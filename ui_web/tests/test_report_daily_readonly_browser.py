"""RA67 supplementary proof: service-clock passage and mounted reads are inert."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, get_ident
from urllib.parse import quote, urlencode
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from django.apps import apps
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.db import connections
from django.db.backends.base.base import BaseDatabaseWrapper
from django.test import override_settings
from django.urls import reverse

from project_management.app.api import reports
from project_management.app.api.ai_profiles import load_task_profile
from project_management.app.api.summary_analysis import SummaryAnalysisService
from project_management.app.domain.capture_values import content_hash, decode_json
from project_management.app.domain.task_runs import TaskPrincipal
from project_management.tests.daily_restart_process_support import ClockMeta
from project_management.tests.history_persistence_fixtures import git_head, history_fixture, ref_for
from project_management.tests.project_run_data import default_item
from project_management.tests.project_run_fixtures import FixedRunClock, ProjectRunPort
from project_management.tests.report_draft_fixtures import draft_command
from project_management.tests.test_daily_reprepare_backend import refresh_manual_service
from project_management.services.task_contracts import SummaryTaskContract
from ui_web.tests.browser_launch_policy import route_owned_origin
from ui_web.tests.project_fixtures import ProjectRouteTestSupport
from ui_web.tests.report_authoring_browser_support import BrowserPage
from ui_web.tests.test_report_daily_ui_browser import close_worker_connections_after_execute
from ui_web.tests.test_report_daily_ui_views import patch_default_facade, prepared_runtime


@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='', WHITENOISE_AUTOREFRESH=True)
class TestReportDailyReadonlyBrowser(StaticLiveServerTestCase):
    def setUp(self):
        temporary = TemporaryDirectory(prefix='daily-readonly-')
        self.addCleanup(temporary.cleanup)
        self.monkeypatch = pytest.MonkeyPatch()
        self.addCleanup(self.monkeypatch.undo)
        self.fixture = fixture = history_fixture(Path(temporary.name), actor_subject='basic:alice')
        self.args = fixture.actor, fixture.project.id, fixture.stage.id
        self.clock = clock = FixedRunClock(datetime(2026, 11, 6, 15, 59, 30, tzinfo=UTC))

        class ServiceDateTime(datetime, metaclass=ClockMeta):
            @classmethod
            def now(cls, tz=None):
                return clock().replace(tzinfo=None) if tz is None else clock().astimezone(tz)

        # These existing archive owners lack constructor clock injection. No global
        # datetime, browser clock, Django clock, OS clock or scheduler is replaced.
        for module in ('services.capture_admission', 'services.capture_archive',
                       'services.summary_journal', 'storage.staging'):
            self.monkeypatch.setattr(f'project_management.{module}.datetime', ServiceDateTime)
        for service in (fixture.template_service, fixture.continuity, fixture.draft_service):
            service.clock = clock
        fixture.series = fixture.continuity.save_series_policy(
            *self.args, command_id=draft_command(9670), series_id=fixture.series.series_id,
            expected_revision=fixture.series.revision, expected_revision_hash=fixture.series.revision_hash,
            name=fixture.series.name,
            calendar=reports.ReportingCalendar('iso8601', 1, 'Asia/Shanghai', 'iso8601', {}),
            template_selection=fixture.template_selection,
        )
        _, self.runs = refresh_manual_service(fixture, (default_item(),))
        contract = SummaryTaskContract(load_task_profile('metrics.project_summary'))
        self.port = ProjectRunPort(contract)
        self.runs.analysis_service = SummaryAnalysisService(fixture.archive, contract, self.port, clock=clock)
        self.runs.task_profile = contract.profile
        self.runs.principal_resolver = lambda actor, *_: TaskPrincipal(
            subject=actor.subject, runtime_subject=actor.subject, display_name=actor.subject, anonymous=False,
        )
        self.runs.clock = self.runs.capture_service.clock = clock
        self.provider = self.runs.capture_service.provider_access
        self.runtime = prepared_runtime(self.runs)
        close_worker_connections_after_execute(self.runtime.worker)
        execute = self.runtime.worker.execute
        self.worker_done = Event()
        self.worker_results = []

        def execute_and_signal(*args):
            try:
                result = execute(*args)
                self.worker_results.append(result)
                return result
            finally:
                self.worker_done.set()

        self.runtime.worker.execute = execute_and_signal
        facade = patch_default_facade(self.monkeypatch, fixture, self.runtime)
        facade.__enter__()
        self.addCleanup(facade.__exit__, None, None, None)
        self.addCleanup(self.stop_runtime)
        self.runtime.start()
        self.preparations = self.runtime.worker.daily_preparation_service
        self.evidence = Path(os.environ.get('AUTHORING_UI_EVIDENCE_ROOT', temporary.name)) / (
            f'daily-readonly-{uuid4()}.json'
        )
        self.catalog_owner_thread = get_ident()
        self.catalog_database_name = connections['default'].settings_dict['NAME']
        self.assertFalse(connections['default'].in_atomic_block)
        self.assertTrue(connections['default'].get_autocommit())
        self.catalog_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='daily-readonly-orm')
        self.addCleanup(self.catalog_executor.shutdown, wait=True)

    def stop_runtime(self):
        self.runtime.request_stop()
        result = self.runtime.wait_stopped(5)
        self.assertTrue(result.stopped, result)
        self.assertFalse(result.unresolved, result)

    def url(self, name, **extra):
        return self.live_server_url + reverse('ui_web:' + name, kwargs={
            'project_id': self.fixture.project.id, 'stage_id': self.fixture.stage.id, **extra,
        })

    def prepare(self, day, command, *, baseline=None, capture_id=None):
        fixture = self.fixture
        return self.preparations.prepare(
            *self.args, command_id=draft_command(command), series_id=fixture.series.series_id,
            meeting_date=day, expected_series_policy_hash=fixture.series.revision_hash,
            expected_baseline_ref=baseline, template_selection=fixture.template_selection,
            source_mode='refresh' if capture_id is None else 'saved_capture',
            capture_id=capture_id, analysis_mode='changed_items' if capture_id is None else 'manual_only',
            acknowledge_gap_draft_ids=(),
        )

    def publish(self, draft_id, command):
        service = self.fixture.draft_service
        draft = service.get(*self.args, draft_id)
        return service.finalize_and_commit(
            *self.args, draft_id, command_id=draft_command(command), expected_revision=draft.revision,
        )

    def read_catalog(self):
        return {
            model._meta.label: json.loads(json.dumps(
                list(model.objects.order_by('pk').values()), default=str, sort_keys=True,
            ))
            for model in apps.get_app_config('project_management').get_models()
        }

    def read_catalog_in_owned_thread(self):
        self.assertNotEqual(self.catalog_owner_thread, get_ident())
        try:
            connection = connections['default']
            self.assertEqual(self.catalog_database_name, connection.settings_dict['NAME'])
            self.assertTrue(connection.get_autocommit())
            self.assertFalse(connection.in_atomic_block)
            return self.read_catalog()
        finally:
            # Match the nearby worker cleanup: SQLite ignores normal close() for
            # in-memory DBs. Close only this observer thread's own connections.
            for connection in connections.all(initialized_only=True):
                BaseDatabaseWrapper.close(connection)
                self.assertIsNone(connection.connection)

    def snapshot(self):
        fixture = self.fixture
        stage = fixture.archive_root / 'projects' / fixture.project.id / 'stages' / fixture.stage.id

        def files(root):
            return {path.relative_to(root).as_posix(): sha256(path.read_bytes()).hexdigest()
                    for path in sorted(root.rglob('*')) if path.is_file() and '.git' not in path.parts}

        # Named durable namespaces, including pending files, not a total file count.
        archive = stage / 'archive'
        namespaces = {path.name: files(path) for path in sorted(archive.iterdir())
                      if path.is_dir() and path.name != '.git'}
        runtime = stage / 'runtime'
        preparations = {
            path.parent.name: decode_json(path.read_bytes())
            for path in sorted((runtime / 'report-preparations').glob('*/intent.json'))
        }
        operation = self.runs.get(*self.args, self.operation.operation_id)
        attempt = fixture.archive.read_analysis_attempt(*self.args, operation.item_results[0].attempt_id)
        capture = fixture.archive.read_capture(*self.args, operation.capture_id)
        drafts = {
            path.parent.name: decode_json(path.read_bytes())
            for path in sorted((runtime / 'report-drafts').glob('*/current.json'))
        }
        publications = {
            path.parent.name: sha256(path.read_bytes()).hexdigest()
            for path in sorted((archive / 'report_publications').glob('*/manifest.json'))
        }
        # The isolated ORM catalog also catches unexpected template-use/series writes.
        catalog = self.catalog_executor.submit(self.read_catalog_in_owned_thread).result()
        return {
            'head': git_head(fixture.archive_root, fixture.project.id, fixture.stage.id),
            'archive_namespaces': namespaces, 'runtime_files': files(runtime), 'catalog': catalog,
            'preparations': preparations,
            'captures': sorted(path.name for path in (archive / 'captures').iterdir() if path.is_dir()),
            'drafts': drafts, 'publications': publications,
            'binding': {
                'operation': content_hash(operation),
                'request': content_hash(self.runs.operation_request(*self.args, operation.operation_id)),
                'task_request': content_hash(attempt.request), 'run_key': attempt.request.client_run_key,
                'deadline': attempt.request.deadline_at.isoformat(),
                'capture': content_hash(capture), 'cutoff': capture.finalized_at,
                'meetings': {key: value['meeting_key'] for key, value in preparations.items()},
            },
            'provider_opens': self.provider.open_count,
            'task_spi_calls': content_hash(self.port.calls),
            'task_spi_requests': list(self.port.requests),
            'worker_operations': [item.operation_id for item in self.worker_results],
        }

    def test_midnight_and_weekend_readonly_navigation_preserve_original_work(self):
        # Positive setup uses the installed, started runtime and real worker, not a
        # disabled notifier. Only provider/task SPI data is synthetic.
        first = self.prepare('2026-11-06', 9671)
        self.assertTrue(self.worker_done.wait(90), 'The admitted real worker did not finish')
        self.assertEqual(1, len(self.worker_results))
        self.operation = self.runs.get(*self.args, first.operation_id)
        self.assertEqual('draft_ready', self.operation.state)
        self.assertEqual('accepted', self.operation.item_results[0].state)
        self.assertEqual(1, self.provider.open_count)
        self.assertEqual(1, sum(call[0] == 'start' for call in self.port.calls))
        first_publication = self.publish(self.operation.draft_id, 9672)
        self.clock.advance(7 * 86400)
        second = self.prepare(
            '2026-11-13', 9673, baseline=ref_for(first_publication), capture_id=self.operation.capture_id,
        )
        second_publication = self.publish(second.draft_id, 9674)
        publications = (first_publication, second_publication)
        self.assertNotEqual(first_publication.manifest.period_key, second_publication.manifest.period_key)
        before = self.snapshot()
        # Both independently owned connections must see all committed setup rows
        # before the browser starts; an empty/private observer DB cannot pass.
        self.assertEqual(self.read_catalog(), before['catalog'])
        self.assertEqual(2, len(before['preparations']))
        self.assertEqual(2, len(before['drafts']))
        self.assertEqual(2, len(before['publications']))
        self.assertEqual([self.operation.capture_id], before['captures'])
        self.assertTrue(before['archive_namespaces']['analysis_attempts'])
        self.assertEqual({'2026-11-06', '2026-11-13'}, {
            intent['meeting_date'] for intent in before['preparations'].values()
        })
        self.assertEqual('2026-11-06T15:59:30.000Z', self.operation.created_at)
        self.assertEqual('2026-11-06T16:09:30+00:00', before['binding']['deadline'])
        observations, requests = [], []

        def unchanged(phase):
            self.assertIs(self.runs.notifier, self.runtime.notifier)
            self.assertTrue(self.preparations.runtime_options()['refresh'])
            self.assertTrue(self.preparations.runtime_options()['analysis'])
            current = self.snapshot()
            observations.append({'phase': phase, 'clock': self.clock().isoformat(),
                                 'snapshot': current, 'http_requests': list(requests)})
            self.assertEqual(before, current, phase)

        def observe(page):
            route_owned_origin(page, self.live_server_url)
            page.on('request', lambda request: requests.append((request.method, request.url)))

        try:
            # Separate no-action observation: no GET, replay, worker execution or
            # prepare/save/finalize is used to make this clock transition visible.
            self.assertEqual('2026-11-13', self.clock().astimezone(ZoneInfo('Asia/Shanghai')).date().isoformat())
            self.clock.advance(60)
            self.assertEqual('2026-11-14', self.clock().astimezone(ZoneInfo('Asia/Shanghai')).date().isoformat())
            unchanged('midnight-without-http')
            self.assertEqual([], requests)
            with BrowserPage(self.url('project_stage_reports'), ready_selector='[data-report-weekly-form]',
                             before_goto=observe) as page:
                unchanged('saturday-stage-get')
                for publication in reversed(publications):
                    week = publication.manifest.period_key
                    page.locator('[data-report-weekly-form] [name="period_key"]').select_option(week)
                    self.assertEqual(week, page.locator(
                        '[data-report-weekly-form] [name="period_key"]').input_value())
                    unchanged('week-selection-' + week)
                    url = self.url('report_period', period_key=quote(week, safe='')) + '?' + urlencode({
                        'publication_id': publication.manifest.publication_id,
                    })
                    self.assertEqual(200, page.goto(url, wait_until='domcontentloaded').status)
                    page.wait_for_selector('[data-period-matrix]')
                    self.assertIn('read only', page.locator('[role="note"]').inner_text())
                    self.assertEqual(0, page.locator('[data-report-editor], [contenteditable="true"]').count())
                    self.assertIn(publication.manifest.publication_id, page.locator('.report-publication-list').inner_text())
                    unchanged('period-get-' + week)
                    self.assertEqual(200, page.reload(wait_until='domcontentloaded').status)
                    unchanged('period-refresh-' + week)
                    self.assertEqual(200, page.goto(self.url('project_stage_reports'),
                                                   wait_until='domcontentloaded').status)
                request_count = len(requests)
                self.clock.advance(86400)
                self.assertEqual('2026-11-15', self.clock().astimezone(ZoneInfo('Asia/Shanghai')).date().isoformat())
                unchanged('sunday-midnight-without-navigation')
                self.assertEqual(request_count, len(requests))
                self.assertEqual(200, page.reload(wait_until='domcontentloaded').status)
                unchanged('sunday-refresh')
            unchanged('browser-closed')
            self.assertTrue(requests)
            self.assertEqual({'GET'}, {method for method, _ in requests})
            service = self.fixture.draft_service
            self.assertEqual(set(before['drafts']), {item.draft_id for item in service.list_drafts(*self.args).items})
            self.assertEqual(set(before['publications']), {
                item.manifest.publication_id for item in service.list_publications(*self.args).items
            })
            self.assertEqual(before['captures'], [
                item.capture_id for item in self.fixture.archive.list_captures(*self.args).items
            ])
            for draft_id, day in ((self.operation.draft_id, '2026-11-06'), (second.draft_id, '2026-11-13')):
                retained = service.get(*self.args, draft_id)
                self.assertEqual(day, retained.authoring_context['meeting']['local_date'])
                self.assertEqual(before['drafts'][draft_id]['revision_hash'], retained.revision_hash)
        finally:
            self.evidence.write_text(json.dumps({
                'before': before, 'observations': observations, 'requests': requests,
                'clock_scope': 'Injected service clocks only; no browser/OS scheduler qualification',
                'model_scope': 'ProjectRunPort synthetic task SPI; no actual LLM qualification',
            }, indent=2, default=str), encoding='utf-8')
