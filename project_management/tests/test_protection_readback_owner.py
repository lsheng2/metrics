"""Ordinary historical readback must not pretend the source is currently available."""
from dataclasses import replace

import pytest

from project_management.tests.test_protection_capsule_owner import minimal_service


pytestmark = pytest.mark.django_db(transaction=True)


def test_readonly_ordinary_material_read_keeps_live_source_admission_closed(tmp_path):
    from django.db import connections
    from project_management.storage.protection_catalog import export_catalog
    from project_management.tests.protection_family_proposal_support import catalog_connection
    from project_management.app.api import ApiForProjectManagement, reports
    from project_management.app.api.factories import build_capture_archive_service
    from project_management.out.dashboard_scope_catalog import DashboardScopeCatalog
    from bug_metrics.app.api.provider_profile_registry import ProjectProviderProfileRegistry
    from project_management.tests.protection_read_scope_support import restore_fixture, readers_without_authority

    fixture, _ = minimal_service(tmp_path)
    captured = fixture.case.capture_summary_source(fixture.archive)
    fixture.case.accept_summary(fixture.archive, captured.source_key)
    data, _ = export_catalog(connections['default'], fixture.actor, fixture.project_id)
    catalog = tmp_path / 'readonly.sqlite3'
    catalog.write_bytes(data)
    with catalog_connection(catalog, readonly=True):
        api = ApiForProjectManagement(DashboardScopeCatalog(
            registry_loader=lambda: ProjectProviderProfileRegistry.from_records([])))
        archive = build_capture_archive_service(project_api=api, config=fixture.archive.config)
        detail = api.get_project(fixture.actor, fixture.project_id)
        assert detail.stages[0].source_status == 'unavailable'
        selection = reports.ReportSelection(capture_id=captured.capture_id)
        with pytest.raises(reports.ReportSourceError) as bare:
            archive.read_report_material(
                fixture.actor, fixture.project_id, fixture.case.stage.id, selection, contract=fixture.case.contract)
        assert bare.value.code == 'REPORT_SOURCE_CHANGED'
    protection, restored = restore_fixture(fixture, tmp_path)
    api, archive = readers_without_authority(fixture, restored.archive_root)
    with protection.open_restored_catalog(fixture.actor, fixture.project_id, restore_command_id=restored.command_id):
        material = archive.read_report_material(
            fixture.actor, fixture.project_id, fixture.case.stage.id, selection, contract=fixture.case.contract)
        assert material.rows[0].what == 'Intermittent failure during validation.'
        with pytest.raises(reports.ReportError) as live:
            reports.ReportSourceReader(archive, fixture.case.contract).read(
                fixture.actor, fixture.project_id, fixture.case.stage.id, selection)
        assert live.value.code == 'REPORT_SOURCE_CHANGED'


def test_history_read_owner_is_a_readonly_snapshot_not_a_write_capability(tmp_path):
    from django.db import connections, OperationalError
    from project_management.storage.protection_catalog import export_catalog
    from project_management.tests.protection_family_proposal_support import catalog_connection
    from project_management.app.api import ProjectActor, ProjectError
    from project_management.out.history_import import HistoryImportRepository
    from project_management.tests.protection_read_scope_support import restore_fixture

    fixture, _ = minimal_service(tmp_path)
    data, _ = export_catalog(connections['default'], fixture.actor, fixture.project_id)
    catalog = tmp_path / 'readonly.sqlite3'
    catalog.write_bytes(data)
    repository = HistoryImportRepository()
    with catalog_connection(catalog, readonly=True):
        with pytest.raises(ProjectError) as bare:
            with repository.authority(fixture.actor, fixture.project_id):
                pytest.fail('Readonly mode granted historical authority')
        assert bare.value.code == 'IMPORT_SOURCE_UNAUTHORIZED'
    protection, restored = restore_fixture(fixture, tmp_path)
    with protection.open_restored_catalog(fixture.actor, fixture.project_id, restore_command_id=restored.command_id):
        with repository.authority(fixture.actor, fixture.project_id):
            assert repository.revision(fixture.actor, fixture.project_id) >= 0
        with pytest.raises(ProjectError):
            with repository.authority(ProjectActor('foreign'), fixture.project_id):
                pytest.fail('Foreign historical owner admitted')
        with pytest.raises(OperationalError):
            with repository.authority(fixture.actor, fixture.project_id, revision=0):
                pytest.fail('Readonly historical context became a write capability')
