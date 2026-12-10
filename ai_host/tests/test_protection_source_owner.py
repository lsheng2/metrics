"""Non-starting source admission, using only owned paths and external SDK doubles."""
from datetime import UTC, datetime, timedelta
import subprocess

import pytest
from django.test import override_settings


def test_stale_source_commit_refuses_before_composition(tmp_path):
    from ai_host.protection import build_default_protection_service
    from project_management.app.api.protection import ProtectionError

    with override_settings(
        METRICS_PROJECT_PROTECTION_ENABLED=True,
        METRICS_PROJECT_PROTECTION_CONTROL_ROOT=str(tmp_path / 'control'),
        METRICS_PROJECT_PROTECTION_SOURCE_COMMIT='0' * 40,
    ):
        with pytest.raises(ProtectionError) as denied:
            build_default_protection_service(mode='source')
    assert denied.value.code == 'PROTECTION_SOURCE_CHANGED'
    assert not (tmp_path / 'control').exists()


def test_current_receiver_capability_conflicts_and_preserves_binding(tmp_path):
    from ai_host.protection import StoppedProtectionSource
    from ai_host.tests.protection_cli_proposal_support import stopped_owner
    from ai_host.receiver_binding import ReceiverBindingError, guarded_runtime
    from ai_host.package import METRICS_APP
    from project_management.app.api import ProjectActor

    root = tmp_path / 'state'
    selected, sdk, boundary = stopped_owner(root)
    marker = root / 'receiver-binding.json'
    original = marker.read_bytes()
    source = StoppedProtectionSource(root)
    with source.acquire(ProjectActor('local_operator'), '70000000-0000-4000-8000-000000000001',
                        datetime.now(UTC) + timedelta(seconds=10)):
        with pytest.raises(ReceiverBindingError) as busy:
            with guarded_runtime(None, selected, (METRICS_APP,), start_timeout=1, runtime_factory=sdk):
                pytest.fail('Runtime restarted during protection')
        assert busy.value.code == 'RECEIVER_BINDING_BUSY'
    assert marker.read_bytes() == original and len(boundary.calls) == 1


def test_dirty_receiver_is_not_stopped_proof(tmp_path):
    from ai_host.protection import StoppedProtectionSource
    from ai_host.tests.test_receiver_binding_amendment import RuntimeBoundary, host
    from ai_host.receiver_binding import guarded_runtime
    from ai_host.package import METRICS_APP
    from project_management.app.api import ProjectActor
    from project_management.app.api.protection import ProtectionError

    root = tmp_path / 'state'
    with guarded_runtime(None, host(root), (METRICS_APP,), start_timeout=1,
                         runtime_factory=RuntimeBoundary()):
        pass
    before = (root / 'receiver-binding.json').read_bytes()
    with pytest.raises(ProtectionError) as denied:
        with StoppedProtectionSource(root).acquire(
            ProjectActor('local_operator'), '70000000-0000-4000-8000-000000000001',
            datetime.now(UTC) + timedelta(seconds=10),
        ):
            pytest.fail('Ordinary stopped dirty state admitted')
    assert denied.value.code == 'PROTECTION_NOT_QUIESCENT'
    assert (root / 'receiver-binding.json').read_bytes() == before


@pytest.mark.django_db(transaction=True)
def test_default_cli_owned_backup_verify_status_preserves_receiver_generation(tmp_path):
    import json
    from ai_host.tests.protection_cli_proposal_support import (
        local_project, stopped_owner, configured, approved, cli,
    )
    from project_management.tests.protection_proposal_support import command

    fixture = local_project(tmp_path)
    stopped_owner(tmp_path / 'host-state' / 'ai-base')
    binding = json.loads((tmp_path / 'host-state' / 'ai-base' / 'receiver-binding.json').read_bytes())
    key = command()
    with configured(fixture, tmp_path):
        target = approved(fixture.project_id, tmp_path / 'backup', 'backup')
        copied = cli(fixture.project_id, 'backup', '--command-id', key,
                     '--approval-hash', target['approval_hash'], '--max-bytes', '67108864',
                     '--max-files', '10000', '--timeout-seconds', '240')
        verified = cli(fixture.project_id, 'verify', '--backup-command', key)
        assert verified['state'] == 'verified'
        assert verified['deadline_at'] == copied['deadline_at']
        assert cli(fixture.project_id, 'status', '--command-id', key) == verified
        from project_management.tests.protection_proposal_support import payload_bytes
        before = payload_bytes(tmp_path / 'backup')
        retained = cli(fixture.project_id, 'retention-preview', '--backup-command', key)
        assert retained['delete_allowed'] is False and retained['candidates'] == [] and retained['blockers']
        assert payload_bytes(tmp_path / 'backup') == before
    request = json.loads((tmp_path / 'owner-control' / 'commands' / key / 'request.json').read_bytes())
    assert request['source']['receiver_binding'] == binding
    assert json.loads((tmp_path / 'host-state' / 'ai-base' / 'receiver-binding.json').read_bytes()) == binding
