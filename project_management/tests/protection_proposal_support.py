"""Synthetic real PM/ORM/archive producers; no backup implementation or donor import."""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4

from django.db import connections

from project_management.app.api import ApiForProjectManagement, ProjectError, ScopeSelection
from project_management.app.api.capture_archive import CaptureArchiveService, ArchiveStorageConfig
from project_management.app.api import reports
from project_management.out.capture_archive import LocalArchiveRepositoryFactory
from project_management.tests.report_source_fixtures import ReportSourceScenario
from project_management.tests.report_draft_fixtures import FixedClock, draft_note
from project_management.tests.report_render_fixtures import daily_template
from project_management.tests.test_report_template_compilation import schema1_document


class SyntheticCatalog:
    def __init__(self, descriptor=None):
        self.descriptor = descriptor

    def resolve(self, actor, project_id, selection):
        if self.descriptor is None:
            raise ProjectError('SOURCE_UNAVAILABLE')
        return self.descriptor


class OwnedStoppedFixture:
    """Only the external ownership seam is synthetic; no fabricated PM history."""
    def __init__(self):
        self.valid = True
        self.on_check = lambda: None

    @contextmanager
    def acquire(self, actor, project_id, deadline_at):
        assert actor.subject == 'archive-owner'
        assert project_id
        assert deadline_at > datetime.now(UTC)
        self.check()
        yield self
        self.check()

    def check(self):
        from project_management.app.api.protection import ProtectionError

        self.on_check()
        if not self.valid:
            raise ProtectionError('PROTECTION_NOT_QUIESCENT')


def command():
    return str(uuid4())


def build_project(tmp_path):
    case = ReportSourceScenario()
    case.setUp()
    api = ApiForProjectManagement(SyntheticCatalog(case.stage.descriptor))
    case.project = api.create_project(case.actor, key='protection-alpha', name='Protection Alpha')
    case.stage = api.add_stage(
        case.actor, case.project.id, key='release', name='Release',
        selection=ScopeSelection('alpha-jira', 1),
    )
    root = tmp_path / 'source-archive'
    root.mkdir()
    config = ArchiveStorageConfig(root, 'Synthetic Protection', 'protection@example.test', case.limits())
    archive = CaptureArchiveService(api, LocalArchiveRepositoryFactory(), config)
    archive.initialize_stage(case.actor, case.project.id, case.stage.id)
    captured = case.capture_summary_source(archive)
    case.accept_summary(archive, captured.source_key)
    service = reports.ReportDraftService(
        archive, reports.ReportSourceReader(archive, case.contract),
        reports.ReportRenderer(), clock=FixedClock(),
    )
    publications, draft = [], None
    for index in (1, 2):
        draft = service.create(
            case.actor, case.project.id, case.stage.id, command_id=command(),
            selection=reports.ReportSelection(
                capture_id=captured.capture_id,
                baseline_publication_id=publications[-1].manifest.publication_id if publications else None,
            ), template=daily_template(),
        )
        draft = service.save(
            case.actor, case.project.id, case.stage.id, draft.draft_id,
            command_id=command(), expected_revision=draft.revision,
            edits=(draft_note(index),), template=daily_template(),
        )
        publications.append(service.finalize_and_commit(
            case.actor, case.project.id, case.stage.id, draft.draft_id,
            command_id=command(), expected_revision=draft.revision,
        ))
    templates = reports.ReportTemplateService()
    template = templates.create(
        case.actor, case.project.id, command_id=command(), name='Protected template',
        document=schema1_document(), fill_policy={'schema_version': 1, 'instructions': {}},
    )
    # A real unfinished capture must survive as evidence, never become resumed work.
    pending = replace(case.intent(), deadline_at=datetime.now(UTC) + timedelta(minutes=4))
    archive.prepare(case.actor, pending)
    archive.append_page(case.actor, pending, case.page(payload=b'{"unfinished":"retain me"}'))
    fixture = SimpleNamespace(
        case=case, api=api, archive=archive, reports=service, captured=captured,
        publications=publications, draft=draft, template=template, root=root,
        quiescence=OwnedStoppedFixture(), project_id=case.project.id, actor=case.actor,
    )
    fixture.expected = observe(fixture)
    fixture.original_bytes = payload_bytes(root)
    return fixture


def observe(fixture):
    case, archive, service = fixture.case, fixture.archive, fixture.reports
    detail = fixture.api.get_project(case.actor, case.project.id)
    captured = archive.read_capture(case.actor, case.project.id, case.stage.id, fixture.captured.capture_id)
    material = case.read_report_source(archive, fixture.captured.capture_id)
    draft = service.get(case.actor, case.project.id, case.stage.id, fixture.draft.draft_id)
    template = reports.ReportTemplateService().get(
        case.actor, case.project.id, str(fixture.template.template_id), revision=fixture.template.revision,
    )
    publications = archive.list_report_publications(case.actor, case.project.id, case.stage.id)
    artifacts = {
        item.manifest.publication_id: service.read_artifact(
            case.actor, case.project.id, case.stage.id, item.manifest.publication_id, 'plain_text',
        ) for item in publications
    }
    return {
        'project': asdict(detail.project),
        'stages': tuple(stage.id for stage in detail.stages),
        'capture': asdict(captured),
        'accepted': tuple((row.what, asdict(row.summary_ref)) for row in material.rows),
        'draft_revision': (draft.revision, draft.revision_hash),
        'template': asdict(template),
        'publications': tuple(sorted((item.manifest.publication_id, item.commit_id) for item in publications)),
        'artifact_bytes': artifacts,
    }


def payload_bytes(root):
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob('*') if path.is_file()
        and not path.name.endswith('.lock')
        and path.relative_to(root).as_posix() != 'archive-root.json'
        and not path.as_posix().endswith('/.git/config')
    }


@contextmanager
def restored_readers(fixture, restored):
    """Real readers on a distinct read-only SQLite connection, never the source DB."""
    from django.db.backends.sqlite3.base import DatabaseWrapper
    from bug_metrics.app.api.provider_profile_registry import ProjectProviderProfileRegistry
    from project_management.app.api.factories import build_capture_archive_service
    from project_management.out.dashboard_scope_catalog import DashboardScopeCatalog

    previous = connections['default']
    settings = deepcopy(previous.settings_dict)
    settings['NAME'] = restored.catalog_path.as_uri() + '?mode=ro'
    settings['OPTIONS'] = {'uri': True}
    isolated = DatabaseWrapper(settings, alias='default')
    connections['default'] = isolated
    try:
        api = ApiForProjectManagement(DashboardScopeCatalog(
            registry_loader=lambda: ProjectProviderProfileRegistry.from_records([]),
        ))
        archive = build_capture_archive_service(
            project_api=api, config=replace(fixture.archive.config, root=restored.archive_root),
        )
        service = reports.ReportDraftService(
            archive, reports.ReportSourceReader(archive, fixture.case.contract), reports.ReportRenderer(),
        )
        yield SimpleNamespace(**{**vars(fixture), 'api': api, 'archive': archive, 'reports': service})
    finally:
        isolated.close()
        connections['default'] = previous


def planned_service(fixture):
    from project_management.app.api.protection import ProtectionIdentity, build_protection_service

    return build_protection_service(
        project_api=fixture.api, archive=fixture.archive, quiescence=fixture.quiescence,
        control_root=fixture.root.parent / 'api-control', owner_subject=fixture.actor.subject,
        identity=ProtectionIdentity(
            source_commit='df13084d6b87f6c23adef4b0f185c26ac0a8e2db',
            runtime_version='0.1.1.dev12',
            profiles_sha256=sha256(b'synthetic-only-exact-profile-catalogue').hexdigest(),
        ),
    )


def limits(**overrides):
    from project_management.app.api.protection import ProtectionLimits

    return ProtectionLimits(**{
        'max_bytes': 64 * 1024**2, 'max_files': 10000, 'timeout_seconds': 240, **overrides,
    })


def approve(service, fixture, path, purpose, *, backup_command_id=None):
    preview = service.preview_target(
        fixture.actor, fixture.project_id, path=path, purpose=purpose,
        backup_command_id=backup_command_id,
    )
    return service.approve_target(
        fixture.actor, fixture.project_id, preview=preview, expected_hash=preview.preview_hash,
    )


def backed_up(service, fixture, tmp_path):
    approval = approve(service, fixture, tmp_path / 'backup', 'backup')
    receipt = service.backup(
        fixture.actor, fixture.project_id, command_id=command(), approval=approval, limits=limits(),
    )
    verified = service.verify(fixture.actor, fixture.project_id, receipt=receipt)
    assert verified.state == 'verified'
    return approval, verified
