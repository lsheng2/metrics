"""Cheap real scope lifecycle/connection tests; no source/provider/runtime fallback."""
from datetime import UTC, datetime
from pathlib import Path
import shutil

from django.db import connections
import pytest

from project_management.tests.test_protection_capsule_owner import minimal_service
from project_management.tests.protection_read_scope_support import restore_fixture
from project_management.tests.protection_family_proposal_support import catalog_connection


pytestmark = pytest.mark.django_db(transaction=True)


def ready(tmp_path):
    from project_management.services.protection import ProtectionService
    assert callable(getattr(ProtectionService, 'open_restored_catalog', None)), 'live read scope missing'
    fixture, _ = minimal_service(tmp_path)
    service, restored = restore_fixture(fixture, tmp_path)
    return fixture, service, restored


def test_scope_uses_actual_main_identity_not_settings_name(tmp_path):
    from project_management.app.api import ProjectError
    from project_management.out.history_import import HistoryImportRepository

    fixture, service, restored = ready(tmp_path)
    clone = tmp_path / 'unapproved.sqlite3'
    shutil.copyfile(restored.catalog_path, clone)
    repository = HistoryImportRepository()
    with service.open_restored_catalog(fixture.actor, fixture.project_id,
                                       restore_command_id=restored.command_id):
        with repository.authority(fixture.actor, fixture.project_id):
            pass
        with catalog_connection(clone, readonly=True):
            connections['default'].ensure_connection()
            connections['default'].settings_dict['NAME'] = restored.catalog_path.as_uri() + '?mode=ro'
            with pytest.raises(ProjectError) as denied:
                with repository.authority(fixture.actor, fixture.project_id):
                    pytest.fail('The settings label laundered a different actual SQLite file')
            assert denied.value.code == 'IMPORT_SOURCE_UNAUTHORIZED'
        with repository.authority(fixture.actor, fixture.project_id):
            pass
    with catalog_connection(restored.catalog_path, readonly=True):
        with pytest.raises(ProjectError) as denied:
            with repository.authority(fixture.actor, fixture.project_id):
                pytest.fail('Exited scope remained authority')
        assert denied.value.code == 'IMPORT_SOURCE_UNAUTHORIZED'


def test_nested_scope_borrows_budget_and_exception_restores_outer(tmp_path, monkeypatch):
    from project_management.storage.protection_read_scope import require_scope
    from project_management.storage import protection_capsule
    from project_management.tests.protection_proposal_support import payload_bytes

    fixture, service, restored = ready(tmp_path)
    original = payload_bytes(fixture.root.parent / 'api-control')
    clock = [protection_capsule.monotonic()]
    monkeypatch.setattr(protection_capsule, 'monotonic', lambda: clock[0])
    with service.open_restored_catalog(fixture.actor, fixture.project_id,
                                       restore_command_id=restored.command_id):
        frame = require_scope(fixture.actor, fixture.project_id, restored.archive_root)
        before = frame.budget.remaining()
        clock[0] += 3
        with pytest.raises(RuntimeError, match='inner'):
            with service.open_restored_catalog(fixture.actor, fixture.project_id,
                                               restore_command_id=restored.command_id):
                inner = require_scope(fixture.actor, fixture.project_id, restored.archive_root)
                assert inner is frame and inner.budget.remaining() <= before - 2
                raise RuntimeError('inner')
        assert require_scope(fixture.actor, fixture.project_id, restored.archive_root) is frame
        with pytest.raises(OSError):
            restored.catalog_path.rename(tmp_path / 'moved.sqlite3')
        with pytest.raises(OSError):
            restored.archive_root.rename(tmp_path / 'moved-archive')
    assert payload_bytes(fixture.root.parent / 'api-control') == original


def test_scope_deadline_and_changed_owner_deny_without_mutating_outcomes(tmp_path, monkeypatch):
    import json
    from project_management.app.api.protection import ProtectionError
    from project_management.out.history_import import HistoryImportRepository
    from project_management.app.api import ProjectError
    from project_management.storage import protection_capsule
    from project_management.storage.protection_read_scope import require_scope

    fixture, service, restored = ready(tmp_path)
    owner_path = fixture.root.parent / 'api-control' / 'owner.json'
    original = owner_path.read_bytes()
    clock = [protection_capsule.monotonic()]
    monkeypatch.setattr(protection_capsule, 'monotonic', lambda: clock[0])
    with pytest.raises(ProtectionError) as expired:
        with service.open_restored_catalog(fixture.actor, fixture.project_id,
                                           restore_command_id=restored.command_id):
            frame = require_scope(fixture.actor, fixture.project_id, restored.archive_root)
            owner_path.write_text(json.dumps({**json.loads(original), 'os_owner_sid': 'foreign'}))
            try:
                with pytest.raises(ProjectError) as changed:
                    with HistoryImportRepository().authority(fixture.actor, fixture.project_id):
                        pytest.fail('Changed CONTROL ownership remained authority')
                assert changed.value.code == 'IMPORT_SOURCE_UNAUTHORIZED'
            finally:
                owner_path.write_bytes(original)
            clock[0] += frame.budget.limits.timeout_seconds + 1
            with pytest.raises(ProjectError) as denied:
                with HistoryImportRepository().authority(fixture.actor, fixture.project_id):
                    pytest.fail('Expired read budget remained authority')
            assert denied.value.code == 'IMPORT_SOURCE_UNAUTHORIZED'
    assert expired.value.code == 'PROTECTION_DEADLINE_EXCEEDED'
    assert service.status(fixture.actor, fixture.project_id, command_id=restored.command_id) == restored


def test_replaced_catalog_cannot_be_readopted_by_matching_hash(tmp_path):
    from project_management.app.api.protection import ProtectionError

    fixture, service, restored = ready(tmp_path)
    clone = tmp_path / 'identical.sqlite3'
    shutil.copyfile(restored.catalog_path, clone)
    restored.catalog_path.rename(tmp_path / 'original.sqlite3')
    clone.rename(restored.catalog_path)
    with pytest.raises(ProtectionError) as denied:
        with service.open_restored_catalog(fixture.actor, fixture.project_id,
                                           restore_command_id=restored.command_id):
            pytest.fail('Native identity was reconstructed from equivalent bytes')
    assert denied.value.code == 'PROTECTION_TARGET_CHANGED'


def test_nested_reader_cannot_refund_exhausted_output_budget(tmp_path):
    from project_management.app.api.protection import ProtectionError
    from project_management.storage.protection_read_scope import require_scope
    from project_management.tests.protection_read_scope_support import readers_without_authority

    fixture, service, restored = ready(tmp_path)
    _, archive = readers_without_authority(fixture, restored.archive_root)
    with service.open_restored_catalog(fixture.actor, fixture.project_id,
                                       restore_command_id=restored.command_id):
        frame = require_scope(fixture.actor, fixture.project_id, restored.archive_root)
        archive.list_captures(fixture.actor, fixture.project_id, fixture.case.stage.id)
        assert frame.budget.bytes > 0 and frame.budget.files > 0
        frame.budget.bytes = frame.budget.limits.max_bytes
        with service.open_restored_catalog(fixture.actor, fixture.project_id,
                                           restore_command_id=restored.command_id):
            with pytest.raises(ProtectionError) as denied:
                archive.list_captures(fixture.actor, fixture.project_id, fixture.case.stage.id)
            assert denied.value.code == 'PROTECTION_LIMIT_EXCEEDED'
