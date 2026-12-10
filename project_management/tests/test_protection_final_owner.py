"""Cheap real protected command faults; only owned native targets are modified."""
from dataclasses import replace
import json

import pytest

from project_management.tests.test_protection_capsule_owner import minimal_service
from project_management.tests.protection_proposal_support import approve, backed_up, command, limits, payload_bytes


pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.parametrize('field,value', [
    ('error_code', {'unexpected': 'not a code'}), ('deadline_at', True),
    ('capsule_path', 42), ('manifest_sha256', False),
])
def test_receipt_wire_rejects_noncanonical_types_with_typed_error(tmp_path, field, value):
    from project_management.app.api.protection import ProtectionError
    from project_management.storage.protection_wire import receipt_from

    wire = dict(command_id=command(), request_hash='a' * 64, state='copied',
                capsule_path=str(tmp_path), manifest_sha256='b' * 64,
                deadline_at='2026-12-10T01:02:03.000004Z', error_code=None)
    with pytest.raises(ProtectionError):
        receipt_from({**wire, field: value})


def test_retention_is_offline_nonmutating_and_never_grants_deletion(tmp_path):
    from project_management.app.api.protection import build_protection_service, ProtectionError

    fixture, service = minimal_service(tmp_path)
    _, verified = backed_up(service, fixture, tmp_path)
    offline = build_protection_service(
        project_api=None, archive=None, identity=None, quiescence=None,
        control_root=fixture.root.parent / 'api-control', owner_subject=fixture.actor.subject)
    before = payload_bytes(tmp_path / 'backup'), payload_bytes(fixture.root.parent / 'api-control')
    result = offline.retention_preview(fixture.actor, fixture.project_id, receipt=verified)
    assert result.delete_allowed is False and result.candidates == () and result.blockers
    assert before == (payload_bytes(tmp_path / 'backup'), payload_bytes(fixture.root.parent / 'api-control'))
    with pytest.raises(ProtectionError):
        offline.retention_preview(fixture.actor, fixture.project_id, receipt=replace(verified, command_id=command()))


@pytest.mark.parametrize('lose_failure_receipt', [False, True])
def test_actual_partial_write_never_recopies_or_refreshes_original_budget(tmp_path, monkeypatch, lose_failure_receipt):
    from project_management.app.api.protection import ProtectionError
    from project_management.storage.protection_native import NativeTree
    from project_management.storage.protection_control import HeldControl

    fixture, service = minimal_service(tmp_path)
    approval = approve(service, fixture, tmp_path / 'backup', 'backup')
    key = command()
    writes = []
    original_write, original_record = NativeTree.write, HeldControl.write

    def partial(tree, path, data):
        if path.endswith('/catalog.sqlite3'):
            assert (fixture.root.parent / 'api-control' / 'commands' / key / 'request.json').is_file()
            original_write(tree, path, data[:64])
            writes.append(path)
            raise OSError('synthetic owned partial write')
        return original_write(tree, path, data)

    def record(control, path, value):
        if lose_failure_receipt and path.endswith('/partial.json'):
            raise OSError('synthetic lost terminal outcome')
        return original_record(control, path, value)

    with monkeypatch.context() as patched:
        patched.setattr(NativeTree, 'write', partial)
        patched.setattr(HeldControl, 'write', record)
        with pytest.raises(ProtectionError):
            service.backup(fixture.actor, fixture.project_id, command_id=key, approval=approval, limits=limits())
    request_path = fixture.root.parent / 'api-control' / 'commands' / key / 'request.json'
    original_request = request_path.read_bytes()
    status = service.status(fixture.actor, fixture.project_id, command_id=key)
    assert status.state == ('unknown' if lose_failure_receipt else 'partial')
    assert service.backup(fixture.actor, fixture.project_id, command_id=key,
                          approval=approval, limits=limits()) == status
    assert len(writes) == 1 and request_path.read_bytes() == original_request
    assert status.deadline_at.isoformat().replace('+00:00', 'Z') == json.loads(original_request)['deadline_at']
    with pytest.raises(ProtectionError):
        service.verify(fixture.actor, fixture.project_id, receipt=status)


def test_lost_verified_return_resolves_only_original_control_outcome(tmp_path, monkeypatch):
    from project_management.storage.protection_control import HeldControl
    from project_management.app.api.protection import ProtectionError

    fixture, service = minimal_service(tmp_path)
    approval = approve(service, fixture, tmp_path / 'backup', 'backup')
    key = command()
    copied = service.backup(fixture.actor, fixture.project_id, command_id=key, approval=approval, limits=limits())
    original = HeldControl.write

    def lost(control, path, value):
        original(control, path, value)
        if path.endswith('/verified.json'):
            raise OSError('synthetic lost caller return after durable verified record')

    with monkeypatch.context() as patched:
        patched.setattr(HeldControl, 'write', lost)
        with pytest.raises(ProtectionError):
            service.verify(fixture.actor, fixture.project_id, receipt=copied)
    verified = service.status(fixture.actor, fixture.project_id, command_id=key)
    assert verified.state == 'verified' and verified.deadline_at == copied.deadline_at
    fixture.quiescence.valid = False
    assert service.backup(fixture.actor, fixture.project_id, command_id=key,
                          approval=approval, limits=limits()) == verified
    assert service.verify(fixture.actor, fixture.project_id, receipt=verified) == verified
