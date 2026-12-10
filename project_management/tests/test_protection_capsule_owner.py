"""First real ORM/archive capsule, without restoring or granting current authority."""
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from hashlib import sha256
import json
import sqlite3

import pytest


pytestmark = pytest.mark.django_db(transaction=True)


def minimal_service(tmp_path):
    from types import SimpleNamespace
    from project_management.tests.report_source_fixtures import ReportSourceScenario
    from project_management.tests.protection_proposal_support import OwnedStoppedFixture, planned_service, SyntheticCatalog
    from project_management.app.api import ApiForProjectManagement, ScopeSelection
    from project_management.app.api.capture_archive import CaptureArchiveService, ArchiveStorageConfig
    from project_management.out.capture_archive import LocalArchiveRepositoryFactory

    case = ReportSourceScenario()
    case.setUp()
    api = ApiForProjectManagement(SyntheticCatalog(case.stage.descriptor))
    case.project = api.create_project(case.actor, key='minimal', name='Minimal')
    case.stage = api.add_stage(case.actor, case.project.id, key='stage', name='Stage',
                              selection=ScopeSelection('alpha-jira', 1))
    root = tmp_path / 'source-archive'
    root.mkdir()
    archive = CaptureArchiveService(
        api, LocalArchiveRepositoryFactory(),
        ArchiveStorageConfig(root, 'Synthetic Protection', 'protection@example.test', case.limits()),
    )
    archive.initialize_stage(case.actor, case.project.id, case.stage.id)
    fixture = SimpleNamespace(case=case, api=api, archive=archive, root=root,
                              actor=case.actor, project_id=case.project.id, quiescence=OwnedStoppedFixture())
    return fixture, planned_service(fixture)


@pytest.mark.parametrize('extra', ['file', 'directory'])
def test_minimal_real_capsule_replay_binds_budget_and_unknown_members_refuse(tmp_path, extra):
    from project_management.tests.protection_proposal_support import approve, command, limits
    from project_management.app.api.protection import ProtectionError

    fixture, service = minimal_service(tmp_path)
    approval = approve(service, fixture, tmp_path / 'backup', 'backup')
    key = command()
    copied = service.backup(fixture.actor, fixture.project_id, command_id=key, approval=approval, limits=limits())
    verified = service.verify(fixture.actor, fixture.project_id, receipt=copied)
    hooks = (verified.capsule_path / 'archive' / 'projects' / fixture.project_id
             / 'stages' / fixture.case.stage.id / 'runtime' / 'empty-hooks')
    assert hooks.is_dir() and not list(hooks.iterdir())
    fixture.quiescence.valid = False
    assert service.backup(fixture.actor, fixture.project_id, command_id=key,
                          approval=approval, limits=limits()) == verified
    with pytest.raises(ProtectionError) as conflict:
        service.backup(fixture.actor, fixture.project_id, command_id=key,
                       approval=approval, limits=limits(max_files=20))
    assert conflict.value.code == 'PROTECTION_COMMAND_CONFLICT'
    if extra == 'file':
        (verified.capsule_path / 'not-in-manifest.txt').write_bytes(b'unqualified content')
    else:
        (verified.capsule_path / 'not-in-manifest').mkdir()
    with pytest.raises(ProtectionError):
        service.verify(fixture.actor, fixture.project_id, receipt=verified)


@pytest.mark.parametrize('corruption', ['unknown-schema', 'foreign-project'])
def test_catalog_verification_denies_semantically_invalid_catalog(tmp_path, corruption):
    from django.db import connections
    from project_management.storage.protection_catalog import export_catalog, verify_catalog
    from project_management.app.api.protection import ProtectionError

    fixture, _ = minimal_service(tmp_path)
    original, _ = export_catalog(connections['default'], fixture.actor, fixture.project_id)
    connection = sqlite3.connect(':memory:')
    try:
        connection.deserialize(original)
        if corruption == 'unknown-schema':
            connection.execute('ALTER TABLE project_management_project ADD COLUMN unreviewed TEXT')
        else:
            connection.execute('UPDATE project_management_projectstage SET project_id=?', ('0' * 32,))
        connection.commit()
        with pytest.raises(ProtectionError):
            verify_catalog(connection.serialize(), fixture.actor.subject, fixture.project_id)
    finally:
        connection.close()


@pytest.mark.parametrize('relative', [
    'archive/captures/70000000-0000-4000-8000-000000000001/unreviewed.json',
    'runtime/pending/70000000-0000-4000-8000-000000000001/unreviewed.json',
])
def test_unknown_content_under_known_family_is_not_verified(tmp_path, relative):
    from project_management.tests.protection_proposal_support import approve, command, limits
    from project_management.app.api.protection import ProtectionError

    fixture, service = minimal_service(tmp_path)
    stage = fixture.root / 'projects' / fixture.project_id / 'stages' / fixture.case.stage.id
    unexpected = stage / relative
    unexpected.parent.mkdir(parents=True, exist_ok=True)
    unexpected.write_bytes(b'{"unreviewed":"synthetic"}')
    approval = approve(service, fixture, tmp_path / 'backup', 'backup')
    with pytest.raises(ProtectionError) as denied:
        service.backup(fixture.actor, fixture.project_id, command_id=command(), approval=approval, limits=limits())
    assert denied.value.code == 'PROTECTION_ARCHIVE_INVALID'

def test_catalog_preserves_raw_storage_and_excludes_sibling(tmp_path):
    from django.db import connections
    from project_management.app.api import ApiForProjectManagement, ProjectActor
    from project_management.tests.protection_proposal_support import SyntheticCatalog
    from project_management.storage.protection_catalog import export_catalog, verify_catalog
    from project_management.app.api.protection import ProtectionError
    from project_management.models import Project

    api, actor = ApiForProjectManagement(SyntheticCatalog()), ProjectActor('local_operator')
    project = api.create_project(actor, key='catalog', name='Protected')
    sibling = api.create_project(actor, key='sibling', name='Must not copy')
    connection = connections['default']
    data, metadata = export_catalog(connection, actor, project.id)
    assert set(metadata['row_counts']) == {
        'Project', 'ProjectStage', 'ProjectAuditEvent', 'ReportTemplate',
        'ReportTemplateRevisionRecord', 'ReportTemplateCommand', 'ReportTemplateUsage',
        'ReportTemplateUse', 'ReportSeries', 'ReportSeriesPolicyRevisionRecord',
        'ReportSeriesCommand', 'ReportMeetingChange', 'ProjectFrozenList',
        'ProjectInputGrant', 'ProjectInputGrantRevision', 'SummaryUse', 'SummaryUseRevision',
        'ProjectHistoryImportPlan', 'ProjectHistoryImportCommand',
    }
    catalog = sqlite3.connect(':memory:')
    try:
        catalog.deserialize(data)
        assert catalog.execute('SELECT name FROM project_management_project').fetchall() == [('Protected',)]
        assert not catalog.execute(
            "SELECT name FROM sqlite_master WHERE name LIKE 'auth_%' OR name LIKE 'ai_host_%'"
        ).fetchall()
    finally:
        catalog.close()
    assert verify_catalog(data, actor.subject, project.id) == metadata
    with pytest.raises(ProtectionError):
        verify_catalog(data, actor.subject, sibling.id)


def test_real_producers_backup_verify_status_and_independent_offline_verify(tmp_path):
    from project_management.services.protection import ProtectionService
    from project_management.tests.protection_proposal_support import (
        approve, build_project, command, limits, planned_service,
    )
    from project_management.app.api.protection import build_protection_service
    from project_management.storage.protection_catalog import verify_catalog

    fixture = build_project(tmp_path)
    service = planned_service(fixture)
    approval = approve(service, fixture, tmp_path / 'backup', 'backup')
    backup = service.backup(fixture.actor, fixture.project_id, command_id=command(),
                            approval=approval, limits=limits())
    result = service.verify(fixture.actor, fixture.project_id, receipt=backup)
    assert result.state == 'verified'
    assert service.status(fixture.actor, fixture.project_id, command_id=result.command_id) == result
    catalog = verify_catalog((result.capsule_path / 'catalog.sqlite3').read_bytes(),
                             fixture.actor.subject, fixture.project_id)
    assert catalog['row_counts']['Project'] == 1
    assert catalog['row_counts']['ReportTemplateRevisionRecord'] >= 1
    assert catalog['row_counts']['ProjectStage'] == 1
    manifest = json.loads((result.capsule_path / 'manifest.json').read_bytes())
    saved = {row['path']: row for row in manifest['files']}
    for path, original in fixture.original_bytes.items():
        assert saved['archive/' + path]['sha256'] == sha256(original).hexdigest()
        assert (result.capsule_path / 'archive' / path).read_bytes() == original
    offline = build_protection_service(
        project_api=None, archive=None, identity=None, quiescence=None,
        control_root=fixture.root.parent / 'api-control', owner_subject=fixture.actor.subject,
    )
    assert offline.verify(fixture.actor, fixture.project_id, receipt=result) == result
