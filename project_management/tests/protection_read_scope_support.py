"""Owned source-loss setup and real readers; none of these helpers grants custody."""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import sqlite3
from time import monotonic
from types import SimpleNamespace

from django.db import connections
import pytest

from project_management.tests.protection_family_proposal_support import FixtureStopped
from project_management.tests.protection_proposal_support import approve, backed_up, command, limits, planned_service


def require_read_scope():
    from project_management.services.protection import ProtectionService

    method = getattr(ProtectionService, 'open_restored_catalog', None)
    if method is None:
        pytest.xfail('Inactive retained-read scope proposal: open_restored_catalog is not implemented')
    assert callable(method)


@contextmanager
def owned_source_catalog(tmp_path):
    """Copy only the isolated pytest memory catalog, then run genuine producers on a file."""
    source = connections['default']
    name = str(source.settings_dict['NAME'])
    assert name == ':memory:' or name.startswith('file:memorydb_')
    assert not source.in_atomic_block
    path = tmp_path / 'read-scope-source.sqlite3'
    assert not path.exists()
    source.ensure_connection()
    deadline = monotonic() + 5

    def bounded_copy(*_):
        if monotonic() >= deadline:
            raise TimeoutError('Synthetic catalog setup exceeded five seconds')

    destination = sqlite3.connect(path, timeout=5)
    try:
        source.connection.backup(destination, pages=64, progress=bounded_copy)
    finally:
        destination.close()
    from django.db.backends.sqlite3.base import DatabaseWrapper

    settings = deepcopy(source.settings_dict)
    settings['NAME'] = str(path)
    settings['OPTIONS'].pop('uri', None)
    isolated = DatabaseWrapper(settings, alias='default')
    connections['default'] = isolated
    try:
        yield path
    finally:
        isolated.close()
        connections['default'] = source


@contextmanager
def missing_source_catalog(path):
    source = connections['default']
    assert Path(source.settings_dict['NAME']).resolve() == path.resolve()
    assert not source.in_atomic_block
    source.close()
    parked = path.parent / 'unavailable-read-scope-source'
    parked.mkdir()
    members = [p for p in (path, Path(str(path) + '-wal'), Path(str(path) + '-shm')) if p.exists()]
    assert path in members
    for member in members:
        member.rename(parked / member.name)
    path.mkdir()  # A source fallback cannot recreate an empty DB at the original path.
    try:
        yield
    finally:
        source.close()
        assert path.is_dir() and not tuple(path.iterdir())
        path.rmdir()
        for member in members:
            (parked / member.name).rename(member)


def readers_without_authority(fixture, archive_root):
    """Construct genuine consumers only; intentionally does not open/register any scope."""
    from bug_metrics.app.api.provider_profile_registry import ProjectProviderProfileRegistry
    from project_management.app.api import ApiForProjectManagement, reports
    from project_management.app.api.factories import build_capture_archive_service
    from project_management.out.dashboard_scope_catalog import DashboardScopeCatalog

    empty = ProjectProviderProfileRegistry.from_records([])
    api = ApiForProjectManagement(DashboardScopeCatalog(registry_loader=lambda: empty))
    archive = build_capture_archive_service(project_api=api, config=replace(fixture.archive.config, root=archive_root))
    return api, archive


def restore_fixture(fixture, tmp_path):
    protection = planned_service(fixture)
    _, backup = backed_up(protection, fixture, tmp_path)
    approved = approve(protection, fixture, tmp_path / 'restore', 'restore', backup_command_id=backup.command_id)
    restored = protection.restore(
        fixture.actor, fixture.project_id, command_id=command(), receipt=backup, approval=approved, limits=limits(),
    )
    return protection, restored


def imported_fixture(tmp_path, monkeypatch):
    from project_management.app.api import history_import
    from project_management.tests.provider_list_capture_proposal_support import CaptureScenario
    from project_management.tests.history_import_proposal_support import prepare, service, preview, apply, assert_item

    scenario = CaptureScenario(tmp_path, monkeypatch)
    scenario.stage = scenario.approve(ids=('101',))
    scenario.pipeline_value = scenario.pipeline()
    prepare(scenario)
    importer = service(history_import, scenario)
    plan = preview(history_import, scenario, importer)
    imported = apply(scenario, importer, plan)
    item = assert_item(importer, scenario, imported)
    fixture = SimpleNamespace(
        actor=scenario.actor, project_id=scenario.project.id, api=scenario.api,
        archive=scenario.pipeline_value.archive, root=scenario.archive_root, quiescence=FixtureStopped(),
    )
    protection, restored = restore_fixture(fixture, tmp_path)
    return fixture, scenario, imported, item, protection, restored
