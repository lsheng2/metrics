"""Synthetic SPI and process actor; production storage/recovery remain unmodified."""
from contextlib import ExitStack
from datetime import UTC, datetime
import ctypes
import json
import os
from pathlib import Path
import socket
import sys
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo


ROOT = Path(__file__).resolve().parents[2]
BEFORE = '2026-11-02T15:59:30+00:00'
AFTER = '2026-11-02T16:00:30+00:00'


def require_job():
    """Query only this process's pseudo-handle; never discover or control a PID."""
    assert os.name == 'nt', 'This proof requires the Windows owned-Job lane'
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.IsProcessInJob.argtypes = (
        ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int),
    )
    kernel.IsProcessInJob.restype = ctypes.c_int
    inside = ctypes.c_int()
    assert kernel.IsProcessInJob(kernel.GetCurrentProcess(), None, ctypes.byref(inside))
    assert inside.value, 'Launch through run_owned_job; no uncontained process proof'
    return True


class ClockMeta(type):
    def __instancecheck__(cls, value):
        return isinstance(value, datetime)


class BusinessDateTime(datetime, metaclass=ClockMeta):
    instant = datetime.fromisoformat(BEFORE)

    @classmethod
    def now(cls, tz=None):
        value = cls.instant
        return value.replace(tzinfo=None) if tz is None else value.astimezone(tz)


class SyntheticProcessBoundary(BaseException):
    """The task accepted dispatch, but the submitting process lost its reply."""


def write_json(path, value):
    from project_management.app.domain.capture_values import canonical_bytes
    with path.open('xb') as stream:
        stream.write(canonical_bytes(value))


def build_services(root, phase):
    from project_management.app.api import reports as reports
    from project_management.app.api.ai_profiles import load_task_profile
    from project_management.app.api.project_runs import ProjectRunService, ProjectRunWorker
    from project_management.app.api.summary_analysis import SummaryAnalysisService
    from project_management.app.domain.capture_values import canonical_bytes, decode_json
    from project_management.app.domain.captures import ArchiveStorageConfig
    from project_management.app.domain.contracts import (
        ProjectActor, ProjectSummary, ScopeDescriptor, ScopeSelection, StageSummary,
    )
    from project_management.app.domain.task_runs import TaskPrincipal
    from project_management.models import Project, ProjectStage
    from project_management.out.capture_archive import LocalArchiveRepositoryFactory
    from project_management.services.capture import ProjectCaptureService
    from project_management.services.capture_archive import CaptureArchiveService
    from project_management.services.report_sources import ReportSourceReader
    from project_management.services.task_contracts import SummaryTaskContract
    from project_management.tests.capture_archive_fixtures import ProjectApiStub
    from project_management.tests.history_persistence_fixtures import (
        archive_limits, calendar, continuity_document,
    )
    from project_management.tests.project_run_data import default_item
    from project_management.tests.project_run_fixtures import ProjectRunPort, ProviderAccessDouble
    from project_management.tests.report_draft_fixtures import draft_command

    def log(method, request=None):
        row = {'phase': phase, 'method': method}
        if request is not None:
            row['request'] = request
        with (root / 'spi.jsonl').open('ab') as stream:
            stream.write(canonical_bytes(row) + b'\n')

    class Provider(ProviderAccessDouble):
        def open_capture(self, context, **kwargs):
            log('capture')
            assert phase == 'before', 'Recovery must not repeat provider capture'
            return super().open_capture(context, **kwargs)

    class TaskPort(ProjectRunPort):
        def start(self, principal, request, *, timeout=None):
            log('start', request)
            # Exclusive external receipt makes a second dispatch fail, not disappear.
            write_json(root / 'synthetic-task.json', {
                'request': request, 'run_id': 'ra68-original-run',
            })
            assert phase == 'before'
            raise SyntheticProcessBoundary()

        def lookup(self, principal, request, *, timeout=None):
            log('lookup', request)
            original = decode_json((root / 'synthetic-task.json').read_bytes())
            assert decode_json(canonical_bytes(request)) == original['request']
            return self.snapshot(request, status='succeeded', run_id=original['run_id'])

        def result(self, principal, request, run_id, *, timeout=None):
            log('result', request)
            original = decode_json((root / 'synthetic-task.json').read_bytes())
            assert decode_json(canonical_bytes(request)) == original['request']
            assert run_id == original['run_id']
            return self.run_result(request, run_id)

    clock = lambda: BusinessDateTime.now(UTC)
    actor = ProjectActor('archive-owner')
    project = ProjectSummary(draft_command(6801), 'alpha', 'Alpha', False, datetime.fromisoformat(BEFORE))
    descriptor = ScopeDescriptor(
        'jira', 'alpha-jira', 'https://tracker.example.test/jira', 'scope:1',
        'jql', 'project = ALPHA', 'query-version-1',
    )
    stage = StageSummary(
        draft_command(6802), 'release-1', 'Release 1', ScopeSelection('alpha-jira', 1),
        descriptor, descriptor.definition_hash(), datetime.fromisoformat(BEFORE), 'current',
    )
    project_api = ProjectApiStub(project, stage)
    archive_root = root / 'archive'
    archive = CaptureArchiveService(
        project_api, LocalArchiveRepositoryFactory(),
        ArchiveStorageConfig(archive_root, 'Archive Test', 'archive@example.test', archive_limits()),
    )
    contract = SummaryTaskContract(load_task_profile('metrics.project_summary'))
    sources = ReportSourceReader(archive, contract)
    templates = reports.ReportTemplateService(clock=clock)
    continuity = reports.ReportContinuityService(archive, sources, template_service=templates, clock=clock)
    drafts = reports.ReportDraftService(
        archive, sources, reports.ReportRenderer(), template_service=templates, clock=clock,
    )
    if phase == 'before':
        archive_root.mkdir()
        archive.initialize_stage(actor, project.id, stage.id)
        Project.objects.create(id=project.id, owner_subject=actor.subject, key=project.key, name=project.name)
        ProjectStage.objects.create(
            id=stage.id, project_id=project.id, key=stage.key, name=stage.name,
            selection_json={'profile_id': 'alpha-jira', 'revision': 1},
            descriptor_json={'provider_id': 'jira'}, definition_hash=stage.definition_hash,
        )
        template = templates.create(
            actor, project.id, command_id=draft_command(6803), name='Daily matrix',
            document=continuity_document(),
            fill_policy={'schema_version': 2, 'instructions': {}, 'daily_note_instructions': None},
        )
        selection = reports.UserTemplateSelection(str(template.template_id), template.revision, template.revision_hash)
        series = continuity.create_series(
            actor, project.id, stage.id, command_id=draft_command(6804), name='Daily PM',
            calendar=calendar(), template_selection=selection,
        )
        write_json(root / 'series.json', {'series_id': series.series_id})
    else:
        series_id = decode_json((root / 'series.json').read_bytes())['series_id']
        series = continuity.get_series_policy(
            actor, project.id, stage.id, series_id=series_id, revision=1,
        )
    provider = Provider(stage, (default_item(),))
    runs = ProjectRunService(
        project_api, archive, ProjectCaptureService(project_api, provider, archive, clock=clock),
        SummaryAnalysisService(archive, contract, TaskPort(contract), clock=clock),
        drafts, lambda actor, *_: TaskPrincipal(
            subject=actor.subject, runtime_subject=actor.subject,
            display_name=actor.subject, anonymous=False,
        ),
        task_profile=contract.profile, clock=clock, notifier=lambda *args: None,
    )
    preparations = reports.ReportPreparationService(continuity, drafts, templates, run_service=runs)
    return SimpleNamespace(
        actor=actor, project=project, stage=stage, archive=archive, runs=runs,
        drafts=drafts, preparations=preparations,
        worker=ProjectRunWorker(runs, daily_preparation_service=preparations),
        request={
            'command_id': draft_command(6805), 'series_id': series.series_id,
            'meeting_date': '2026-11-02', 'expected_series_policy_hash': series.revision_hash,
            'expected_baseline_ref': None, 'template_selection': series.default_template_selection,
            'source_mode': 'refresh', 'capture_id': None, 'analysis_mode': 'changed_items',
            'acknowledge_gap_draft_ids': (),
        },
        runtime=archive_root / 'projects' / project.id / 'stages' / stage.id / 'runtime',
    )


def binding(fixture, preparation, operation):
    from project_management.app.domain.capture_values import content_hash, decode_json, sha256_bytes
    args = fixture.actor, fixture.project.id, fixture.stage.id
    assert len(operation.item_results) == 1
    attempt = fixture.archive.read_analysis_attempt(*args, operation.item_results[0].attempt_id)
    capture = fixture.archive.read_capture(*args, operation.capture_id)
    intent_bytes = (fixture.runtime / 'report-preparations' / preparation.preparation_id / 'intent.json').read_bytes()
    intent = decode_json(intent_bytes)
    assert attempt.dispatched
    assert attempt.request.deadline_at == datetime.fromisoformat(operation.deadline_at)
    assert operation.created_at == '2026-11-02T15:59:30.000Z'
    assert operation.deadline_at == '2026-11-02T16:09:30.000Z'
    assert capture.finalized_at == BEFORE
    return {
        'preparation_command': intent['command_id'], 'operation_command': operation.command_id,
        'operation_id': operation.operation_id, 'capture_id': operation.capture_id,
        'draft_id': intent['draft_id'], 'draft_command': intent['draft_command_id'],
        'preparation_id': preparation.preparation_id, 'meeting_date': intent['meeting_date'],
        'meeting_key': intent['meeting_key'], 'deadline': operation.deadline_at,
        'created_at': operation.created_at, 'cutoff': capture.finalized_at,
        'run_key': attempt.request.client_run_key, 'attempt_id': attempt.attempt_id,
        'task_request_hash': content_hash(attempt.request),
        'capture_hash': content_hash(capture), 'preparation_intent_hash': sha256_bytes(intent_bytes),
        'operation_request_hash': sha256_bytes(
            (fixture.runtime / 'operations' / operation.operation_id / 'request.json').read_bytes(),
        ),
    }


def run_phase(root, phase):
    from project_management.app.domain.capture_values import decode_json
    fixture = build_services(root, phase)
    args = fixture.actor, fixture.project.id, fixture.stage.id
    prepared = fixture.preparations.prepare(*args, **fixture.request)
    if phase == 'before':
        try:
            fixture.worker.execute(*args, prepared.operation_id)
        except SyntheticProcessBoundary:
            pass
        else:
            raise AssertionError('The real worker must reach the synthetic dispatch boundary')
        operation = fixture.runs.get(*args, prepared.operation_id)
        assert operation.state == 'analyzing' and operation.draft_id is None
        assert fixture.archive.read_analysis_observations(
            *args, operation.item_results[0].attempt_id,
        ) == ()
    else:
        before = decode_json((root / 'before.json').read_bytes())
        original = fixture.runs.get(*args, prepared.operation_id)
        assert binding(fixture, prepared, original) == before['binding']
        assert fixture.runs.reconcile_interrupted() == (prepared.operation_id,)
        interrupted = fixture.runs.get(*args, prepared.operation_id)
        assert interrupted.state == 'interrupted'
        resumed = fixture.runs.resume(*args, prepared.operation_id, expected_revision=interrupted.revision)
        assert resumed.state == 'queued'
        assert binding(fixture, prepared, resumed) == before['binding']
        operation = fixture.worker.execute(*args, prepared.operation_id)
        assert operation.state == 'draft_ready'
        assert operation.item_results[0].state == 'accepted'
        assert binding(fixture, prepared, operation) == before['binding']

    receipt = {
        'pid': os.getpid(), 'in_job': require_job(), 'store': str(root),
        'local_now': BusinessDateTime.now(ZoneInfo('Asia/Shanghai')).isoformat(),
        'binding': binding(fixture, prepared, operation), 'state': operation.state,
        'draft_count': len(tuple((fixture.runtime / 'report-drafts').glob('*'))),
    }
    if phase == 'after':
        draft = fixture.drafts.get(*args, operation.draft_id)
        replay = fixture.preparations.prepare(*args, **fixture.request)
        assert replay.operation_id == prepared.operation_id and replay.draft_id == draft.draft_id
        assert fixture.worker.execute(*args, replay.operation_id) == operation
        assert fixture.drafts.get(*args, draft.draft_id) == draft
        archive = fixture.runtime.parent / 'archive'
        receipt.update(
            draft_count=len(tuple((fixture.runtime / 'report-drafts').glob('*'))),
            capture_count=len(tuple((archive / 'captures').glob('*/manifest.json'))),
            attempt_count=len(tuple((archive / 'analysis_attempts').glob('*/intent.json'))),
            meeting_date=draft.authoring_context['meeting']['local_date'],
            report_date=draft.snapshot.report_date, source_as_of=draft.snapshot.source_as_of,
            replay_unchanged=True,
        )
    write_json(root / f'{phase}.json', receipt)
    print(json.dumps(receipt, indent=2))


def main():
    require_job()
    root, phase = Path(sys.argv[1]).resolve(), sys.argv[2]
    assert phase in {'before', 'after'}
    assert not any((parent / '.git').exists() for parent in (root, *root.parents))
    sys.path.insert(0, str(ROOT))
    from scripts.validation import run_report_authoring_tests as runner
    import django
    from django.conf import settings
    from django.core.management import call_command
    from django.db import connections

    settings_root = root / f'{phase}-settings'
    settings_root.mkdir()
    values = runner.test_settings(settings_root)
    values['DATABASES']['default']['NAME'] = str(root / 'catalog.sqlite3')
    BusinessDateTime.instant = datetime.fromisoformat(BEFORE if phase == 'before' else AFTER)
    with ExitStack() as stack:
        for owner, name, replacement in (
            (socket.socket, 'connect', runner.guarded_connect(socket.socket.connect, allow_loopback=False)),
            (socket.socket, 'connect_ex', runner.guarded_connect(socket.socket.connect_ex, allow_loopback=False)),
            (socket, 'getaddrinfo', runner.guarded_getaddrinfo(socket.getaddrinfo, allow_loopback=False)),
            (socket, 'create_connection', runner.guarded_create_connection(socket.create_connection, allow_loopback=False)),
        ):
            stack.enter_context(patch.object(owner, name, replacement))
        settings.configure(**values)
        django.setup()
        # Admission owns deadline validation after its extraction from capture_archive.
        for module in ('services.capture_admission', 'services.capture_archive',
                       'services.summary_journal', 'storage.staging'):
            stack.enter_context(patch(f'project_management.{module}.datetime', BusinessDateTime))
        try:
            if phase == 'before':
                call_command('migrate', interactive=False, verbosity=0)
            run_phase(root, phase)
        finally:
            connections.close_all()


if __name__ == '__main__':
    main()
