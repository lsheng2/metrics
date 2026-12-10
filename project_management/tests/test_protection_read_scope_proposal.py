"""Inactive mandatory QR scope qualifiers; missing-method probe precedes real setup."""
import shutil

import pytest

from project_management.tests.protection_read_scope_support import (
    imported_fixture, readers_without_authority, require_read_scope, restore_fixture,
)
from project_management.tests.protection_proposal_support import build_project, command, payload_bytes, restored_readers
from project_management.tests.protection_family_proposal_support import catalog_connection


pytestmark = pytest.mark.django_db(transaction=True)


def test_qr1_arbitrary_ro_denies_and_scope_exit_revokes_borrowed_report_reader(tmp_path):
    require_read_scope()
    from project_management.app.api import reports

    fixture = build_project(tmp_path)
    protection, restored = restore_fixture(fixture, tmp_path)
    before = protection.status(fixture.actor, fixture.project_id, command_id=restored.command_id)
    control_before = payload_bytes(fixture.root.parent / 'api-control')
    _, archive = readers_without_authority(fixture, restored.archive_root)
    direct = reports.ReportSourceReader(archive, fixture.case.contract)
    selection = reports.ReportSelection(capture_id=fixture.captured.capture_id)

    def deny_without_scope():
        for read in (
            lambda: fixture.case.read_report_source(archive, fixture.captured.capture_id),
            lambda: direct.read_retained(fixture.actor, fixture.project_id, fixture.case.stage.id, selection),
        ):
            with pytest.raises(reports.ReportSourceError) as denied:
                read()
            assert denied.value.code == 'REPORT_SOURCE_CHANGED'

    with catalog_connection(restored.catalog_path, readonly=True):
        deny_without_scope()
    with restored_readers(fixture, restored, protection_service=protection) as live:
        source = fixture.case.read_report_source(live.archive, fixture.captured.capture_id)
        assert source.rows[0].what == fixture.expected['accepted'][0][0]
        assert tuple(row.summary_ref.summary_id for row in source.rows) == tuple(
            value[1]['summary_id'] for value in fixture.expected['accepted']
        )
        with pytest.raises(RuntimeError, match='owned nested interruption'):
            with protection.open_restored_catalog(
                fixture.actor, fixture.project_id, restore_command_id=restored.command_id,
            ) as inner:
                assert inner == restored
                raise RuntimeError('owned nested interruption')
        assert fixture.case.read_report_source(live.archive, fixture.captured.capture_id) == source
        archive = live.archive  # Borrow a genuine reader, not a reconstructed receipt capability.
        direct = live.reports.source_reader
    with catalog_connection(restored.catalog_path, readonly=True):
        deny_without_scope()
    with pytest.raises(RuntimeError, match='owned outer interruption'):
        with protection.open_restored_catalog(
            fixture.actor, fixture.project_id, restore_command_id=restored.command_id,
        ):
            assert fixture.case.read_report_source(archive, fixture.captured.capture_id) == source
            raise RuntimeError('owned outer interruption')
    with catalog_connection(restored.catalog_path, readonly=True):
        deny_without_scope()
    assert protection.status(fixture.actor, fixture.project_id, command_id=restored.command_id) == before
    assert payload_bytes(fixture.root.parent / 'api-control') == control_before


def test_qr2_scope_refuses_wrong_actor_project_catalog_and_archive(tmp_path):
    require_read_scope()
    from project_management.app.api import ProjectActor, reports
    from project_management.app.api.protection import ProtectionError

    fixture = build_project(tmp_path)
    protection, restored = restore_fixture(fixture, tmp_path)
    for actor, project_id in ((ProjectActor('foreign-owner'), fixture.project_id), (fixture.actor, command())):
        with pytest.raises(ProtectionError) as denied:
            with protection.open_restored_catalog(actor, project_id, restore_command_id=restored.command_id):
                pytest.fail('Foreign context acquired custody authority')
        assert denied.value.code == 'PROTECTION_NOT_AUTHORIZED'
    clone = tmp_path / 'identical-but-unapproved-catalog.sqlite3'
    shutil.copyfile(restored.catalog_path, clone)
    with restored_readers(fixture, restored, protection_service=protection) as live:
        expected = fixture.case.read_report_source(live.archive, fixture.captured.capture_id)
        with catalog_connection(clone, readonly=True):
            with pytest.raises(reports.ReportSourceError) as wrong_catalog:
                fixture.case.read_report_source(live.archive, fixture.captured.capture_id)
            assert wrong_catalog.value.code == 'REPORT_SOURCE_CHANGED'
        # The original source archive is independently valid; only its native identity differs.
        _, other_archive = readers_without_authority(fixture, fixture.root)
        with pytest.raises(reports.ReportSourceError) as wrong_archive:
            fixture.case.read_report_source(other_archive, fixture.captured.capture_id)
        assert wrong_archive.value.code == 'REPORT_SOURCE_CHANGED'
        assert fixture.case.read_report_source(live.archive, fixture.captured.capture_id) == expected


def test_qr3_F_historical_get_list_item_and_file_require_live_scope(tmp_path, monkeypatch):
    require_read_scope()
    from project_management.app.api import ProjectError, history_import
    from bug_metrics.app.api.provider_profile_registry import ProjectProviderProfileRegistry
    from project_management.tests.history_import_proposal_support import assert_item

    fixture, scenario, imported, item, protection, restored = imported_fixture(tmp_path, monkeypatch)
    scenario.donor.root.rename(tmp_path / 'unavailable-native-source')
    api, archive = readers_without_authority(fixture, restored.archive_root)
    owner = history_import.HistoryImportService(
        api, archive, source_bindings=(), profile_registry=ProjectProviderProfileRegistry.from_records([]),
    )
    args = fixture.actor, fixture.project_id, scenario.stage.id

    def denied_reads():
        for operation in (
            lambda: owner.get(*args, imported.import_id),
            lambda: owner.list(*args),
            lambda: owner.item(*args, imported.import_id, '101'),
            lambda: owner.read_file(*args, imported.import_id, item.files[0].file_id),
        ):
            with pytest.raises(ProjectError) as denied:
                operation()
            assert denied.value.code == 'IMPORT_SOURCE_UNAUTHORIZED'

    with catalog_connection(restored.catalog_path, readonly=True):
        denied_reads()
    with protection.open_restored_catalog(
        fixture.actor, fixture.project_id, restore_command_id=restored.command_id,
    ) as verified, catalog_connection(restored.catalog_path, readonly=True):
        assert verified == restored
        assert owner.get(*args, imported.import_id) == imported
        assert owner.list(*args).items == (imported,)
        assert assert_item(owner, scenario, imported) == item
    with catalog_connection(restored.catalog_path, readonly=True):
        denied_reads()
