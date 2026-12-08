"""Synthetic inputs and real owner composition for the unapproved LISTS-C oracle."""

from copy import deepcopy
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from django.apps import apps
import pytest

from bug_metrics.app.api.provider_connections import ProviderConnectionResolver
from bug_metrics.app.api.provider_profile_registry import ProjectProviderProfileRegistry
from bug_metrics.models import BugTrendScopeProviderBinding, JiraScopeConfig
from project_management.app.api import ApiForProjectManagement, ProjectActor, ProjectError, ScopeSelection
from project_management.models import Project, ProjectAuditEvent, ProjectStage
from project_management.out.dashboard_scope_catalog import DashboardScopeCatalog
from project_management.tests.spreadsheet_fixtures import workbook_bytes
from provider_sync.app.api.access_contracts import CaptureLimits, ProviderRequestContext
from provider_sync.app.api.list_identity import ProviderListIdentityResolver
from provider_sync.out.capture_reader import BoundCaptureReader
from provider_sync.tests.capture_gateway_fixtures import FixtureHttpAdapter, issue


def uid():
    return str(uuid4())


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode('utf-8')


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob('*') if p.is_file()}


def rows():
    return {
        model._meta.label: list(model.objects.order_by(model._meta.pk.name).values())
        for model in apps.get_app_config('project_management').get_models()
    }


class ExternalTouched(RuntimeError):
    pass


class ExternalBoundary:
    """Only for task/principal/notification/reference SPIs, never an owner service."""

    def __init__(self):
        self.calls = []

    def __call__(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        raise ExternalTouched('Unexpected external dispatch')

    def __getattr__(self, name):
        return self


class Scenario:
    def __init__(self, proposed, root, monkeypatch):
        self.proposed = proposed
        self.root = root
        assert not root.resolve().is_relative_to(Path(__file__).resolve().parents[2])
        root.mkdir(exist_ok=True)
        self.archive_root = root / 'archive'
        self.archive_root.mkdir()
        self.actor = ProjectActor('local_operator')
        self.now = datetime.now(UTC)
        self.loads, self.credentials = [], []
        self.registry_hook = None
        self.records = [{
            'profile_id': 'alpha-jira', 'provider_id': 'jira', 'enabled': True,
            'connection_settings': {
                'base_url': 'https://tracker.example.test/jira', 'auth_mode': 'server_pat',
                'credentials': {'token': 'synthetic-only-token'},
            },
        }, {
            'profile_id': 'beta-hsd', 'provider_id': 'hsdes', 'enabled': True,
            'connection_settings': {
                'base_url': 'https://hsdes.example.test/rest', 'auth_mode': 'kerberos',
            },
            'source_population': {'source_query_ref': 'query-2', 'source_query_hash': 'hash-2'},
        }]
        monkeypatch.setattr(ProjectProviderProfileRegistry, 'load_default', staticmethod(self.registry))
        self.catalog = DashboardScopeCatalog(registry_loader=self.registry)
        self.api = ApiForProjectManagement(self.catalog)
        self.project = self.api.create_project(self.actor, key='approval', name='Approval')
        self.other = self.api.create_project(self.actor, key='other', name='Other')
        self.scope = JiraScopeConfig.objects.create(name='Synthetic', jql='project = ALPHA', enabled=True)
        BugTrendScopeProviderBinding.objects.create(
            scope=self.scope, profile_id='alpha-jira', provider_id='jira', status='explicit',
        )
        self.principal = 'principal-1'
        self.response_padding = ''
        self.issues = [issue('101'), issue('102')]
        self.transport = FixtureHttpAdapter(self.respond)
        self.resolver = ProviderListIdentityResolver(
            self.api, self.registry, self.connection, reader_factory=self.reader, clock=lambda: self.now,
        )
        self.service = self.new_service()
        self.reader_api = proposed.build_frozen_list_reader()
        self.model = apps.get_model('project_management', 'ProjectFrozenList')
        self.selection = proposed.WorkbookSelection('Scope', 'B', 2)
        self.path = root / 'selection.xlsx'
        self.path.write_bytes(workbook_bytes([['label', 'id'], ['first', '101'], ['second', '102']]))

    def registry(self):
        if self.registry_hook:
            self.registry_hook()
        return ProjectProviderProfileRegistry.from_records(deepcopy(self.records))

    def connection(self, registry):
        reads = self.credentials

        class CountingConnection(ProviderConnectionResolver):
            def resolve_profile(inner, profile_id, **kwargs):
                reads.append(profile_id)
                return super().resolve_profile(profile_id, **kwargs)

        return CountingConnection(SimpleNamespace(), registry)

    def reader(self, *, info, session):
        session.mount('https://', self.transport)
        session.mount('http://', self.transport)
        return BoundCaptureReader(info=info, session=session)

    def respond(self, path, params):
        if path.endswith('/myself'):
            return 200, {'key': self.principal, 'synthetic_observation': self.response_padding}
        token = path.rsplit('/', 1)[-1]
        found = next((row for row in self.issues if token in (row['id'], row['key'])), None)
        if found and '/issue/' in path:
            return 200, {'id': found['id'], 'key': found['key'],
                         'fields': {'updated': found['fields']['updated']}}
        return 404, {'errorMessages': ['Synthetic missing identity']}

    def new_service(self):
        return self.proposed.build_project_list_input_service(
            registry_loader=self.registry, resolver_factory=self.connection, identity_resolver=self.resolver,
        )

    def load(self):
        self.loads.append(self.path.name)
        return self.path.read_bytes()

    def context(self, **changes):
        values = dict(actor=self.actor, project_id=self.project.id, request_id=uid(),
                      deadline_at=self.now + timedelta(minutes=5), limits=CaptureLimits())
        values.update(changes)
        return ProviderRequestContext(**values)

    def preview(self, **changes):
        args = dict(selection=self.selection)
        args.update(changes)
        return self.service.preview_spreadsheet_list(
            self.actor, self.project.id, 'alpha-jira', self.load, **args,
        )

    def command(self, preview, **changes):
        args = dict(key='release', name='Release', profile_id='alpha-jira', load_bytes=self.load,
                    selection=self.selection, expected_source_sha256=preview.inspection.source_sha256,
                    expected_approval_hash=preview.approval_hash)
        args.update(changes)
        return args

    def confirm(self, preview, **changes):
        return self.service.confirm_spreadsheet_stage(
            self.actor, self.project.id, **self.command(preview, **changes),
        )

    def inventory(self):
        return rows(), files(self.archive_root)

    def refused(self, code, call, error=ProjectError, *, no_external=True):
        before = self.inventory()
        external = len(self.credentials), len(self.transport.requests)
        with pytest.raises(error) as caught:
            call()
        assert caught.value.code == code
        assert self.inventory() == before
        if no_external:
            assert (len(self.credentials), len(self.transport.requests)) == external

    def population(self, stage):
        return self.reader_api.read_population(self.actor, self.project.id, stage.selection.frozen_list_id)

    def dynamic(self, key='dynamic', profile='alpha-jira'):
        return self.api.add_stage(
            self.actor, self.project.id, key=key, name=key,
            selection=ScopeSelection(profile, self.scope.id if profile == 'alpha-jira' else None),
        )

    def report_services(self, stage):
        from project_management.app.api import reports
        from project_management.app.api.ai_profiles import load_task_contract
        from project_management.app.api.capture_archive import ArchiveStorageConfig, CaptureArchiveService
        from project_management.app.api.project_runs import ProjectRunService
        from project_management.app.api.summary_analysis import SummaryAnalysisService
        from project_management.app.api.report_factories import build_report_service
        from project_management.out.capture_archive import LocalArchiveRepositoryFactory
        from project_management.tests.history_persistence_fixtures import archive_limits, continuity_document

        external = ExternalBoundary()
        archive = CaptureArchiveService(
            self.api, LocalArchiveRepositoryFactory(),
            ArchiveStorageConfig(self.archive_root, 'Synthetic Oracle', 'oracle@example.test', archive_limits()),
        )
        template_service = reports.ReportTemplateService()
        template = template_service.create(
            self.actor, self.project.id, command_id=uid(), name='Daily matrix',
            document=continuity_document(),
            fill_policy={'schema_version': 2, 'instructions': {}, 'daily_note_instructions': None},
        )
        selection = reports.UserTemplateSelection(str(template.template_id), template.revision, template.revision_hash)
        draft = build_report_service(project_api=self.api, archive=archive, template_service=template_service)
        continuity = reports.ReportContinuityService(archive, draft.source_reader, template_service=template_service)
        series = continuity.create_series(
            self.actor, self.project.id, stage.id, command_id=uid(), name='Daily',
            calendar=reports.ReportingCalendar('iso8601', 1, 'UTC', 'iso8601', {}),
            template_selection=selection,
        )
        from provider_sync.app.api.access import ProviderAccessService
        from provider_sync.out.jira_capture import JiraCaptureAdapter
        from project_management.services.capture import ProjectCaptureService

        access = ProviderAccessService(
            self.api, self.connection(self.registry()), {'jira': JiraCaptureAdapter()}, archive,
            reader_factory=self.reader, profile_registry=self.registry(),
        )
        capture = ProjectCaptureService(self.api, access, archive)
        summary_contract = load_task_contract('metrics.project_summary')
        analysis = SummaryAnalysisService(archive, summary_contract, external)
        run = ProjectRunService(
            self.api, archive, capture, analysis, draft, external,
            task_profile=summary_contract, notifier=external,
        )
        preparation = reports.ReportPreparationService(
            continuity, draft, template_service, run_service=run,
        )
        return SimpleNamespace(
            archive=archive, templates=template_service, template=selection, draft=draft,
            continuity=continuity, series=series, access=access, capture=capture,
            run=run, preparation=preparation, external=external,
            summary_contract=summary_contract,
            assist_contract=load_task_contract('metrics.report_authoring'),
        )


def preparation_args(report):
    return dict(command_id=uid(), series_id=report.series.series_id, meeting_date='2026-11-02',
                expected_series_policy_hash=report.series.revision_hash, expected_baseline_ref=None,
                template_selection=report.template, source_mode='refresh', capture_id=None,
                analysis_mode='manual_only', acknowledge_gap_draft_ids=())


def source_calls(scenario, stage, report):
    """Valid-shaped requests at real public services; no invented completed capture."""
    from project_management.app.api import reports
    from project_management.app.api.capture_archive import (
        ArchiveError, CaptureIntent, CaptureSourceIdentity, MembershipInput, PartCoverage,
        RawPageInput, SourceChainKey, SourceResolutionInput, WorkItemIdentity,
        SnapshotInput, CaptureCoverage,
    )
    from project_management.app.api.project_runs import RunError, RunRequest
    from project_management.app.api.summary_analysis import AnalysisError, SummaryAnalysisService
    from project_management.app.domain.report_completion import CompletionRequest
    from project_management.app.domain.task_runs import TaskPrincipal
    from project_management.services.report_assists import ReportAssistService
    from project_management.services.report_completion import ReportCompletionService
    from project_management.services.report_reference_receipts import ReferenceReceiptVerifier
    from project_management.storage.report_reference_admission import CompletionAdmissionStore
    from provider_sync.app.api.access_contracts import AccessContext, AccessError

    actor, project_id, stage_id = scenario.actor, scenario.project.id, stage.id
    args = (actor, project_id, stage_id)
    endpoint = scenario.population(stage).metadata.profile.endpoint_id
    context = AccessContext(actor, project_id, stage_id, uid(), uid(),
                            datetime.now(UTC) + timedelta(minutes=5), CaptureLimits())
    source = CaptureSourceIdentity('jira', endpoint, stage.descriptor.endpoint,
                                   'principal-1', 'synthetic-revision', stage.definition_hash)
    intent = CaptureIntent(project_id, stage_id, context.capture_id, context.request_id,
                           source, 'a' * 64, ('facts', 'comments', 'history'), context.deadline_at)
    identity = WorkItemIdentity('jira', endpoint, '101', 'ALPHA-101')
    coverage = PartCoverage('complete', None, 1, 1, None)
    membership = MembershipInput((identity,), coverage, ())
    page = RawPageInput('synthetic-page', identity, 'application/json', b'{}', 'b' * 64)
    snapshot = SnapshotInput(identity, {}, {}, {}, {}, {},
                             CaptureCoverage(*(coverage for _ in range(5))), (), True)
    resolution = SourceResolutionInput(stage.definition_hash, 'jira', endpoint, 'principal-1',
                                       stage.descriptor.query, (), 'frozen-list-v1:provider-list-parser-v1')
    run_request = RunRequest(uid(), stage.definition_hash, reports.TemplateSelection('daily-standup', '1', {}), 'UTC')
    reprepare = dict(command_id=uid(), preparation_id=uid(), expected_operation_revision=1,
                     expected_draft_revision=None, expected_draft_revision_hash=None,
                     expected_baseline_ref=None, template_selection=report.template,
                     source_mode='refresh', capture_id=None, analysis_mode='manual_only')
    principal = TaskPrincipal(
        subject=actor.subject, runtime_subject='synthetic-runtime',
        display_name='Synthetic', anonymous=False,
    )
    analysis = SummaryAnalysisService(report.archive, report.summary_contract, report.external)
    key = SourceChainKey('jira', endpoint, '101', 'principal-1', stage.definition_hash)
    assist = ReportAssistService(
        report.draft, report.assist_contract, task_run_port=report.external, principal_resolver=report.external,
    )
    completion = ReportCompletionService(
        report.draft, report.draft.source_reader, report.external,
        ReferenceReceiptVerifier('synthetic-oracle-secret'),
        CompletionAdmissionStore(scenario.archive_root),
    )
    completion_request = CompletionRequest(uid(), '#ALPHA-101', 1, 'a' * 64, 'b' * 64,
                                           {'scope': 'report'}, 'epoch-1', 1)
    calls = [
        ('capture-open', AccessError, 'CAPABILITY_UNAVAILABLE', lambda: report.access.open_capture(context, online=True)),
        ('capture', AccessError, 'CAPABILITY_UNAVAILABLE', lambda: report.capture.capture(context)),
        ('run-submit', RunError, 'RUN_UNAVAILABLE', lambda: report.run.submit(*args, run_request)),
        ('run-resume', RunError, 'RUN_UNAVAILABLE', lambda: report.run.resume(*args, uid(), expected_revision=1)),
        ('prepare', reports.ReportError, 'REPORT_SOURCE_UNSUPPORTED',
         lambda: report.preparation.prepare(*args, **preparation_args(report))),
        ('reprepare', reports.ReportError, 'REPORT_SOURCE_UNSUPPORTED',
         lambda: report.preparation.reprepare(*args, **reprepare)),
        ('bind', ArchiveError, 'ARCHIVE_SOURCE_UNSUPPORTED',
         lambda: report.archive.bind_source_resolution(*args, resolution)),
        ('prepare-source', ArchiveError, 'ARCHIVE_SOURCE_UNSUPPORTED', lambda: report.archive.prepare(actor, intent)),
        ('page', ArchiveError, 'ARCHIVE_SOURCE_UNSUPPORTED', lambda: report.archive.append_page(actor, intent, page)),
        ('snapshot', ArchiveError, 'ARCHIVE_SOURCE_UNSUPPORTED',
         lambda: report.archive.append_snapshot(actor, intent, snapshot)),
        ('finalize', ArchiveError, 'ARCHIVE_SOURCE_UNSUPPORTED',
         lambda: report.archive.finalize(actor, intent, membership, complete=True)),
        ('partial', ArchiveError, 'ARCHIVE_SOURCE_UNSUPPORTED',
         lambda: report.archive.finalize_partial(*args, context.capture_id, failure_code='SYNTHETIC', membership=membership)),
        ('analysis-prepare', AnalysisError, 'ANALYSIS_SOURCE_UNSUPPORTED',
         lambda: analysis.prepare(*args, key, principal=principal, deadline_at=context.deadline_at)),
        ('analysis-advance', AnalysisError, 'ANALYSIS_SOURCE_UNSUPPORTED',
         lambda: analysis.advance(*args, uid(), principal=principal)),
        ('analysis-recover', AnalysisError, 'ANALYSIS_SOURCE_UNSUPPORTED',
         lambda: analysis.recover(*args, uid(), principal=principal)),
        ('assist-submit', reports.ReportError, 'REPORT_SOURCE_UNSUPPORTED',
         lambda: assist.submit(*args, uid(), command_id=uid(), expected_revision=1,
                               expected_revision_hash='a' * 64, target_ids=(), instruction='Summarize')),
    ]
    return calls, lambda: completion.suggest(*args, uid(), completion_request)


def check_workspace(s, stage, report, monkeypatch):
    from html.parser import HTMLParser
    from django.test import Client, override_settings
    from django.urls import reverse
    from project_management.models_report_series import ReportSeries
    from ui_web.facades import project_runs, report_daily
    from ui_web.tests.project_fixtures import basic_header

    class Controls(HTMLParser):
        def __init__(self):
            super().__init__()
            self.action, self.blocked, self.controls = '', [], []

        def handle_starttag(self, tag, attributes):
            attrs = dict(attributes)
            if tag == 'form':
                self.action = attrs.get('action', '')
            if tag in {'fieldset', 'select', 'optgroup'}:
                self.blocked.append((tag, 'disabled' in attrs))
            if tag in {'input', 'button', 'option'}:
                self.controls.append((tag, self.action, attrs,
                                      'disabled' in attrs or any(flag for _, flag in self.blocked)))

        def handle_endtag(self, tag):
            if self.blocked and self.blocked[-1][0] == tag:
                self.blocked.pop()
            if tag == 'form':
                self.action = ''

    # Runtime lookup is an external composition SPI; all facades/services remain real.
    monkeypatch.setattr(project_runs, 'get_project_runtime', lambda: SimpleNamespace(run_service=report.run))
    monkeypatch.setattr(report_daily, 'get_report_preparation_service', lambda: report.preparation)
    auth = {'HTTP_AUTHORIZATION': basic_header('oracle', 'synthetic-only')}
    ids = dict(project_id=s.project.id, stage_id=stage.id)
    stage_url = reverse('ui_web:project_stage_reports', kwargs=ids)
    run_url = reverse('ui_web:project_run_submit', kwargs=ids)
    series_url = reverse('ui_web:report_series_create', kwargs=ids)
    prepare_url = reverse('ui_web:report_preparation_create', kwargs=ids)
    with override_settings(
        METRICS_BASIC_AUTH_USERS={'oracle': 'synthetic-only', 'foreign': 'synthetic-other'},
        METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='oracle',
        METRICS_PROJECT_ARCHIVE_ROOT=str(s.archive_root),
        METRICS_PROJECT_ARCHIVE_AUTHOR_NAME='Synthetic Oracle',
        METRICS_PROJECT_ARCHIVE_AUTHOR_EMAIL='oracle@example.test',
    ):
        client = Client(enforce_csrf_checks=True)
        before = s.inventory()
        response = client.get(stage_url, **auth)
        assert response.status_code == 200
        assert s.inventory() == before
        context = response.context
        assert context['stage'].source_status == 'current'
        assert context['archive_stage_status'] == 'ready'
        assert tuple(context['captures']) == ()
        assert context['run']['runtime_ready'] is True
        assert (context['source_capture_supported'], context['refresh_supported'], context['ai_supported']) == (False, False, False)
        controls = Controls()
        controls.feed(response.content.decode())
        assert any(action == series_url and tag == 'button' and not disabled
                   for tag, action, attrs, disabled in controls.controls)
        assert not any(action == run_url and tag == 'button' and not disabled
                       for tag, action, attrs, disabled in controls.controls)
        assert not any(tag == 'option' and attrs.get('value') in {'refresh', 'changed_items'} and not disabled
                       for tag, action, attrs, disabled in controls.controls)
        csrf = client.cookies['csrftoken'].value
        headers = {**auth, 'HTTP_X_CSRFTOKEN': csrf}
        run_data = dict(command_id=uid(), expected_stage_hash=stage.definition_hash,
                        template_id='daily-standup', template_version='1', timezone='UTC')
        assert client.post(run_url, run_data, **headers).status_code == 503
        choice = f'user|{report.template.template_id}|{report.template.revision}|{report.template.revision_hash}'
        policy = report.continuity.list_series(s.actor, s.project.id, stage.id).items[0]
        data = dict(command_id=uid(), series_id=policy.series_id, meeting_date='2026-11-02',
                    template_choice=choice, expected_series_policy_hash=policy.revision_hash,
                    source_mode='refresh', analysis_mode='manual_only')
        assert client.post(prepare_url, data, **headers).status_code == 409
        assert s.inventory() == before
        assert client.get(stage_url, HTTP_AUTHORIZATION=basic_header('foreign', 'synthetic-other')).status_code == 404
        count = ReportSeries.objects.filter(stage_id=stage.id).count()
        create = dict(command_id=uid(), series_name='HTTP local series', calendar_choice='iso8601',
                      timezone='UTC', template_choice=choice)
        assert client.post(series_url, create, **headers).status_code == 302
        assert ReportSeries.objects.filter(stage_id=stage.id).count() == count + 1
        created = next(p for p in report.continuity.list_series(*(
            s.actor, s.project.id, stage.id)).items if p.name == 'HTTP local series')
        policy_url = reverse('ui_web:report_series_policy', kwargs={**ids, 'series_id': created.series_id})
        create.update(command_id=uid(), series_name='HTTP revised', expected_revision=created.revision,
                      expected_revision_hash=created.revision_hash)
        assert client.post(policy_url, create, **headers).status_code == 302
        revised = report.continuity.get_series_policy(
            s.actor, s.project.id, stage.id, series_id=created.series_id, revision=2)
        assert revised.name == 'HTTP revised'
        before = s.inventory()
        assert client.post(policy_url, create, **headers).status_code == 302
        assert s.inventory() == before
        dynamic = s.dynamic(key='http-control')
        dynamic_ids = {**ids, 'stage_id': dynamic.id}
        control = client.get(reverse('ui_web:project_stage_reports', kwargs=dynamic_ids), **auth)
        assert control.status_code == 200
        assert control.context['source_capture_supported'] is True
        assert control.context['archive_stage_status'] == 'absent'
        assert report.archive.stage_archive_status(s.actor, s.project.id, dynamic.id) == 'absent'
        dynamic_report = s.report_services(dynamic)
        notifications = []
        dynamic_report.run.notifier = lambda *args: notifications.append(args)
        queued = dynamic_report.preparation.prepare(
            s.actor, s.project.id, dynamic.id, **preparation_args(dynamic_report))
        assert queued.state == 'queued' and queued.operation_id
        operation = dynamic_report.run.get(s.actor, s.project.id, dynamic.id, queued.operation_id)
        assert operation.state == 'queued'
        assert len(notifications) == 1
        assert dynamic_report.archive.list_captures(s.actor, s.project.id, dynamic.id).items == ()
        assert dynamic_report.external.calls == []
