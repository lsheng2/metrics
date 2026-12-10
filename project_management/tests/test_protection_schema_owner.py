"""Fail closed on declaration drift even before a changed model is migrated."""
from types import SimpleNamespace

from django.apps import apps
from django.db import connections
import pytest

from project_management.tests.test_protection_capsule_owner import minimal_service


pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.parametrize('drift', ['model', 'field'])
def test_unmigrated_concrete_schema_drift_refuses_export(tmp_path, monkeypatch, drift):
    from project_management.app.api.protection import ProtectionError
    from project_management.storage.protection_catalog import export_catalog
    from project_management.models import Project

    fixture, _ = minimal_service(tmp_path)
    if drift == 'model':
        app = apps.get_app_config('project_management')
        original = tuple(app.get_models())
        unknown = SimpleNamespace(__name__='UnreviewedConcreteModel', _meta=SimpleNamespace(proxy=False))
        monkeypatch.setattr(app, 'get_models', lambda **kwargs: (*original, unknown))
    else:
        monkeypatch.setattr(Project._meta, 'local_fields',
                            [*Project._meta.local_fields, SimpleNamespace(column='unreviewed_column')])
    with pytest.raises(ProtectionError) as denied:
        export_catalog(connections['default'], fixture.actor, fixture.project_id)
    assert denied.value.code == 'PROTECTION_SCHEMA_CHANGED'


def test_catalog_allocation_quota_restores_original_sqlite_limit(tmp_path):
    import sqlite3
    from project_management.app.api.protection import ProtectionError
    from project_management.storage.protection_catalog import export_catalog

    fixture, _ = minimal_service(tmp_path)
    connection = connections['default']
    previous = connection.connection.getlimit(sqlite3.SQLITE_LIMIT_LENGTH)
    with pytest.raises(ProtectionError) as denied:
        export_catalog(connection, fixture.actor, fixture.project_id, max_bytes=4096)
    assert denied.value.code == 'PROTECTION_LIMIT_EXCEEDED'
    assert connection.connection.getlimit(sqlite3.SQLITE_LIMIT_LENGTH) == previous


def test_unknown_trigger_refuses_before_project_no_change_update(tmp_path):
    from datetime import UTC, datetime, timedelta
    from project_management.app.api.protection import ProtectionError
    from project_management.storage.protection_snapshot import hold_snapshot

    fixture, _ = minimal_service(tmp_path)
    connection = connections['default']
    with connection.cursor() as cursor:
        cursor.execute("CREATE TRIGGER pm_unreviewed BEFORE UPDATE ON project_management_project "
                       "BEGIN SELECT RAISE(ABORT, 'unreviewed trigger executed'); END")
    try:
        with pytest.raises(ProtectionError) as denied:
            with hold_snapshot(fixture.api, fixture.archive, fixture.actor, fixture.project_id,
                               deadline_at=datetime.now(UTC) + timedelta(seconds=10)):
                pytest.fail('Unknown schema admitted a source write fence')
        assert denied.value.code == 'PROTECTION_SCHEMA_CHANGED'
    finally:
        with connection.cursor() as cursor:
            cursor.execute('DROP TRIGGER pm_unreviewed')
