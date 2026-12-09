"""Additional inactive boundary counterexamples; fixture helper is shared, unchanged."""
from dataclasses import replace
import os

import pytest

from project_management.tests.protection_proposal_support import (
    approve, backed_up, build_project, command, limits, payload_bytes, planned_service,
)


pytestmark = pytest.mark.django_db(transaction=True)
pending = pytest.mark.xfail(reason='PROTECTION-P inactive proposal; API not implemented', raises=ImportError)


@pending
def test_p2_backup_refuses_hardlinked_source_members(tmp_path):
    from project_management.app.api.protection import ProtectionError

    fixture = build_project(tmp_path)
    path = next(path for path in fixture.root.rglob('*') if path.is_file() and '/objects/' in path.as_posix())
    alias = tmp_path / 'independent-name'
    os.link(path, alias)
    service = planned_service(fixture)
    approval = approve(service, fixture, tmp_path / 'backup', 'backup')
    with pytest.raises(ProtectionError):
        service.backup(fixture.actor, fixture.project_id, command_id=command(), approval=approval, limits=limits())
    assert alias.read_bytes() == path.read_bytes()


@pending
@pytest.mark.parametrize('state', ['copied', 'unknown', 'partial', 'failed'])
def test_p3_unproven_receipt_never_authorizes_restore(tmp_path, state):
    from project_management.app.api.protection import ProtectionError

    fixture = build_project(tmp_path)
    service = planned_service(fixture)
    _, receipt = backed_up(service, fixture, tmp_path)
    receipt = replace(receipt, state=state)
    approval = approve(service, fixture, tmp_path / 'restore', 'restore', backup_command_id=receipt.command_id)
    with pytest.raises(ProtectionError):
        service.restore(fixture.actor, fixture.project_id, command_id=command(), receipt=receipt,
                        approval=approval, limits=limits())
    assert payload_bytes(fixture.root) == fixture.original_bytes


@pending
def test_p2_preview_is_nonmutating(tmp_path):
    from project_management.app.api.protection import ProtectionError  # noqa: F401

    fixture = build_project(tmp_path)
    service = planned_service(fixture)
    target = tmp_path / 'backup-preview'
    result = service.preview_target(fixture.actor, fixture.project_id, path=target, purpose='backup')
    expected = service.preview_target(fixture.actor, fixture.project_id, path=target, purpose='backup')
    assert result == expected
    assert not target.exists()
    assert payload_bytes(fixture.root) == fixture.original_bytes
