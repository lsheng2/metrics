"""Real file-backed, repacked ordinary source loss; no runtime initialization."""
from pathlib import Path

import pytest


pytestmark = pytest.mark.django_db(transaction=True)


def test_offline_packed_restore_reads_business_after_catalog_and_archive_loss(tmp_path, monkeypatch):
    from ai_host.protection import build_default_protection_service
    from ai_host.tests.protection_cli_proposal_support import configured, local_project, source_lost, stopped_owner
    from project_management.tests.test_protection_restore_owner import repack
    from project_management.tests.protection_proposal_support import (
        approve, backed_up, command, limits, observe, payload_bytes, restored_readers,
    )
    from django.db.backends.sqlite3.base import DatabaseWrapper
    from bug_metrics.app.api.provider_profile_registry import ProjectProviderProfileRegistry
    from project_management.app.api.protection import ProtectionError

    fixture = local_project(tmp_path)
    repack(fixture)
    originals = payload_bytes(fixture.root)
    assert any('/objects/pack/' in path and path.endswith('.pack') for path in originals)
    stopped_owner(tmp_path / 'host-state' / 'ai-base')
    with configured(fixture, tmp_path):
        source = build_default_protection_service(mode='source')
        _, backup = backed_up(source, fixture, tmp_path)
        with source_lost(fixture, tmp_path) as source_db:
            original_connect = DatabaseWrapper.get_new_connection
            source_attempts = []

            def connect(database, params):
                if str(database.settings_dict['NAME']) == str(source_db):
                    source_attempts.append('database')
                    raise AssertionError('Offline path opened the missing source database')
                return original_connect(database, params)

            def no_profile():
                source_attempts.append('profile')
                raise AssertionError('Offline path loaded live profiles')

            with monkeypatch.context() as patched:
                patched.setattr(DatabaseWrapper, 'get_new_connection', connect)
                patched.setattr(ProjectProviderProfileRegistry, 'load_default', staticmethod(no_profile))
                offline = build_default_protection_service(mode='offline')
                assert offline.verify(fixture.actor, fixture.project_id, receipt=backup) == backup
                approved = approve(offline, fixture, tmp_path / 'restore', 'restore', backup_command_id=backup.command_id)
                restored = offline.restore(fixture.actor, fixture.project_id, command_id=command(), receipt=backup,
                                           approval=approved, limits=limits())
                assert restored.state == 'verified_inactive' and restored.activation_performed is False
                assert offline.status(fixture.actor, fixture.project_id, command_id=restored.command_id) == restored
                assert offline.status(fixture.actor, fixture.project_id, command_id=backup.command_id) == backup
                with restored_readers(fixture, restored, protection_service=offline) as readers:
                    assert observe(readers) == fixture.expected
                    assert readers.api.get_project(fixture.actor, fixture.project_id).stages[0].source_status == 'unavailable'
                assert payload_bytes(restored.archive_root) == originals
                assert not source_attempts
                control = tmp_path / 'owner-control'
                control.rename(tmp_path / 'retained-owner-control')
                with pytest.raises(ProtectionError) as unavailable:
                    offline.status(fixture.actor, fixture.project_id, command_id=restored.command_id)
                assert unavailable.value.code == 'PROTECTION_OWNER_UNAVAILABLE'
                assert not control.exists()
