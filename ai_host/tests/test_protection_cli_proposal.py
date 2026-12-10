"""Mandatory Q1/Q2 owner qualifiers, inactive; never substitute a ProtectionService."""
from datetime import UTC, datetime, timedelta
from pathlib import Path

from django.core.management import CommandError
from django.db import OperationalError, connections
import pytest


pytestmark = pytest.mark.django_db(transaction=True)
pending = pytest.mark.xfail(reason='PROTECTION Q1/Q2 production composition not implemented', raises=ImportError)
BOUNDS = ('--max-bytes', '67108864', '--max-files', '10000', '--timeout-seconds', '240')


def test_q1_retained_receiver_and_database_before_archive_fence(tmp_path):
    from ai_host.protection import build_default_protection_service
    from project_management.storage.protection_snapshot import hold_snapshot
    from ai_host.package import METRICS_APP
    from ai_host.receiver_binding import ReceiverBindingError, guarded_runtime
    from project_management.app.api.supplemental_inputs import SupplementalInputService
    from project_management.app.api.capture_archive import ArchiveError
    from project_management.app.api import ProjectError
    from ai_host.tests.protection_cli_proposal_support import configured, local_project, stopped_owner
    from project_management.tests.protection_family_proposal_support import catalog_connection

    fixture = local_project(tmp_path)
    selected, sdk, boundary = stopped_owner(tmp_path / 'host-state' / 'ai-base')
    marker = selected.config.state_dir / 'receiver-binding.json'
    original = marker.read_bytes()
    with configured(fixture, tmp_path):
        service = build_default_protection_service(mode='source')
        deadline = datetime.now(UTC) + timedelta(seconds=240)
        with service.quiescence.acquire(fixture.actor, fixture.project_id, deadline):
            with pytest.raises(ReceiverBindingError) as blocked:
                with guarded_runtime(None, selected, (METRICS_APP,), start_timeout=1, runtime_factory=sdk):
                    pytest.fail('Protection allowed a local/ordinary runtime restart')
            assert blocked.value.code == 'RECEIVER_BINDING_BUSY'
            assert len(boundary.calls) == 1
            source_db = Path(connections['default'].settings_dict['NAME']).resolve()
            authority = SupplementalInputService(fixture.api, fixture.archive)
            with hold_snapshot(fixture.api, fixture.archive, fixture.actor, fixture.project_id, deadline_at=deadline):
                with catalog_connection(source_db, readonly=False):
                    with connections['default'].cursor() as cursor:
                        cursor.execute('PRAGMA busy_timeout=0')
                    with pytest.raises((OperationalError, ProjectError)):
                        with authority._authority_boundary(fixture.actor, fixture.project_id):
                            pytest.fail('Independent G/H Project writer was not fenced')
                    with pytest.raises(ArchiveError) as occupied:
                        fixture.archive.prepare(fixture.actor, fixture.case.intent())
                    assert occupied.value.code == 'ARCHIVE_BUSY'
        # Actual owner entry and no-change write work again after reverse-order release.
        with authority._authority_boundary(fixture.actor, fixture.project_id):
            pass
    assert marker.read_bytes() == original


@pending
def test_q2_default_cli_backup_verify_restore_status_without_original_catalog_or_archive(tmp_path, monkeypatch):
    from ai_host.management.commands.project_protection import Command  # noqa: F401
    from project_management.app.api.protection import MetadataChange, RestoreReceipt
    from ai_host.protection import build_default_protection_service
    from ai_host.tests.protection_cli_proposal_support import (
        approved, assert_control_owner, cli, configured, local_project, source_lost, stopped_owner,
    )
    from project_management.tests.protection_proposal_support import command, observe, payload_bytes, restored_readers
    from project_management.tests.protection_family_proposal_support import assert_project_only_catalog
    from django.db.backends.sqlite3.base import DatabaseWrapper
    from bug_metrics.app.api.provider_profile_registry import ProjectProviderProfileRegistry

    fixture = local_project(tmp_path)
    stopped_owner(tmp_path / 'host-state' / 'ai-base')
    backup_id, restore_id = command(), command()
    with configured(fixture, tmp_path):
        target = approved(fixture.project_id, tmp_path / 'backup', 'backup')
        assert_control_owner(tmp_path / 'owner-control')
        backed = cli(fixture.project_id, 'backup', '--command-id', backup_id,
                     '--approval-hash', target['approval_hash'], *BOUNDS)
        verified = cli(fixture.project_id, 'verify', '--backup-command', backup_id)
        assert verified['state'] == 'verified' and verified['command_id'] == backed['command_id']
        assert verified['deadline_at'].endswith('Z')
        with source_lost(fixture, tmp_path) as source_db:
            source_attempts, profile_attempts = [], []
            original_connect = DatabaseWrapper.get_new_connection

            def observe_connections(database, params):
                if str(database.settings_dict['NAME']) == str(source_db):
                    source_attempts.append(True)
                    raise AssertionError('Offline path consulted source catalog')
                return original_connect(database, params)

            def unavailable_profile():
                profile_attempts.append(True)
                raise AssertionError('Offline composition consulted provider profiles')

            with monkeypatch.context() as patched:
                patched.setattr(DatabaseWrapper, 'get_new_connection', observe_connections)
                patched.setattr(ProjectProviderProfileRegistry, 'load_default', staticmethod(unavailable_profile))
                assert cli(fixture.project_id, 'verify', '--backup-command', backup_id) == verified
                target = approved(fixture.project_id, tmp_path / 'restore', 'restore', backup_command=backup_id)
                restored = cli(fixture.project_id, 'restore', '--command-id', restore_id,
                               '--backup-command', backup_id, '--approval-hash', target['approval_hash'], *BOUNDS)
                assert cli(fixture.project_id, 'status', '--command-id', restore_id) == restored
                assert cli(fixture.project_id, 'status', '--command-id', backup_id) == verified
            assert not source_attempts and not profile_attempts
            record = RestoreReceipt(**{
                **restored, 'root': Path(restored['root']), 'catalog_path': Path(restored['catalog_path']),
                'archive_root': Path(restored['archive_root']),
                'changed_metadata': tuple(MetadataChange(**row) for row in restored['changed_metadata']),
            })
            with restored_readers(
                fixture, record, protection_service=build_default_protection_service(mode='offline'),
            ) as readers:
                assert_project_only_catalog(fixture.project_id)
                assert observe(readers) == fixture.expected
            assert payload_bytes(record.archive_root) == fixture.original_bytes
            assert record.state == 'verified_inactive' and record.activation_performed is False
            control = tmp_path / 'owner-control'
            control.rename(tmp_path / 'preserved-owner-control')
            with pytest.raises(CommandError) as missing:
                cli(fixture.project_id, 'status', '--command-id', backup_id)
            assert 'PROTECTION_OWNER_UNAVAILABLE' in str(missing.value)
            assert not control.exists(), 'Offline status cannot fabricate authority from a loose target receipt'


def test_q2_default_disabled_refuses_before_source_or_target_io(tmp_path):
    from ai_host.management.commands.project_protection import Command  # noqa: F401
    from django.test import override_settings
    from ai_host.tests.protection_cli_proposal_support import cli

    with override_settings(METRICS_PROJECT_PROTECTION_ENABLED=False):
        with pytest.raises(CommandError) as denied:
            cli('70000000-0000-4000-8000-000000000001', 'preview',
                '--target', tmp_path / 'must-not-exist', '--purpose', 'backup')
    assert 'PROTECTION_DISABLED' in str(denied.value)
    assert not (tmp_path / 'must-not-exist').exists()


def test_q1_busy_database_is_rejected_before_any_archive_lock(tmp_path, monkeypatch):
    from project_management.storage.protection_snapshot import hold_snapshot
    from project_management.app.api.protection import ProtectionError
    from ai_host.tests.protection_cli_proposal_support import local_project
    import portalocker
    import sqlite3

    fixture = local_project(tmp_path)
    blocker = sqlite3.connect(connections['default'].settings_dict['NAME'], timeout=0)
    acquired = []
    original = portalocker.Lock.acquire

    def observe_acquire(lock, *args, **kwargs):
        acquired.append(True)
        return original(lock, *args, **kwargs)

    try:
        blocker.execute('BEGIN IMMEDIATE')
        with monkeypatch.context() as patched:
            patched.setattr(portalocker.Lock, 'acquire', observe_acquire)
            with pytest.raises(ProtectionError) as denied:
                with hold_snapshot(fixture.api, fixture.archive, fixture.actor, fixture.project_id,
                                   deadline_at=datetime.now(UTC) + timedelta(seconds=10)):
                    pytest.fail('Busy source database was admitted')
            assert denied.value.code == 'PROTECTION_BUSY'
        assert acquired == [], 'Archive-first order can deadlock an independent Project authority writer'
    finally:
        blocker.rollback()
        blocker.close()
