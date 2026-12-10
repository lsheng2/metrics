"""Real public raw consumers must not bypass or renew a held observation budget."""
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from project_management.app.api.protection import ProtectionError
from project_management.app.domain.captures import ArchiveError
from project_management.storage.protection_capsule import Budget
from project_management.tests.protection_proposal_support import approve, backed_up, command, limits
from project_management.tests.protection_read_scope_support import readers_without_authority
from project_management.tests.test_protection_capsule_owner import minimal_service


@pytest.mark.parametrize('kind', ['bytes', 'files', 'deadline'])
def test_reservation_refuses_before_read_without_refunding_prior_debits(kind):
    budget = Budget(limits(max_bytes=4, max_files=3 if kind == 'bytes' else 2),
                    datetime.now(UTC) + timedelta(seconds=60))
    budget.reserve_read(3)
    budget.reserve_read(0)
    if kind == 'bytes':
        size = 2
    elif kind == 'files':
        size = 0
    else:
        budget.end = 0
        size = 0
    with pytest.raises(ProtectionError) as denied:
        budget.reserve_read(size)
    assert denied.value.code == (
        'PROTECTION_DEADLINE_EXCEEDED' if kind == 'deadline' else 'PROTECTION_LIMIT_EXCEEDED')
    assert (budget.bytes, budget.files) == (3, 2)


@pytest.mark.django_db(transaction=True)
def test_public_raw_nested_scope_and_failed_reads_share_nonrefundable_budget(tmp_path, monkeypatch):
    from project_management.storage.objects import ObjectStore
    from project_management.storage.protection_native import NativeHandle
    from project_management.storage.protection_read_scope import require_scope, current_scope
    from project_management.storage.read_port import current_read_port

    fixture, service = minimal_service(tmp_path)
    case, archive = fixture.case, fixture.archive
    intent = case.intent()
    payload = b'{"body":"' + b'x' * (1024 * 1024 - 11) + b'"}'
    archive.prepare(fixture.actor, intent)
    page = archive.append_page(fixture.actor, intent, case.page(payload=payload))
    archive.append_snapshot(fixture.actor, intent, case.snapshot((page.page_id,)))
    archive.finalize(fixture.actor, intent, case.membership(page.page_id), complete=True)
    args = fixture.actor, fixture.project_id, case.stage.id, intent.capture_id, page.page_id
    assert archive.read_page(*args) == payload  # Ordinary mutable source needs no protection port.
    _, receipt = backed_up(service, fixture, tmp_path)
    approval = approve(service, fixture, tmp_path / 'restore', 'restore', backup_command_id=receipt.command_id)
    bound = limits(max_bytes=8 * 1024 * 1024)
    restored = service.restore(fixture.actor, fixture.project_id, command_id=command(),
                               receipt=receipt, approval=approval, limits=bound)
    _, reader = readers_without_authority(fixture, restored.archive_root)
    objects = restored.archive_root / 'projects' / fixture.project_id / 'stages' / case.stage.id / 'objects'
    native_read = NativeHandle.read

    def corrupt_owned_payload(handle, *args, **kwargs):
        data = native_read(handle, *args, **kwargs)
        return b'!' + data[1:] if handle.path == objects / 'sha256' / page.sha256 / 'payload' else data

    with service.open_restored_catalog(fixture.actor, fixture.project_id, restore_command_id=restored.command_id):
        frame = require_scope(fixture.actor, fixture.project_id, restored.archive_root)
        # Public metadata listing checks checkout files through the repository map.
        # Corrupt only one native read, not Git output or the retained source bytes.
        checkout = objects.parent / 'archive' / 'captures' / intent.capture_id / 'manifest.json'

        def corrupt_checkout(handle, *args, **kwargs):
            data = native_read(handle, *args, **kwargs)
            return b'!' + data[1:] if handle.path == checkout else data

        with monkeypatch.context() as fault:
            fault.setattr(NativeHandle, 'read', corrupt_checkout)
            with pytest.raises(ArchiveError) as invalid_checkout:
                reader.list_capture_metadata(fixture.actor, fixture.project_id, case.stage.id)
            assert invalid_checkout.value.code == 'ARCHIVE_RAW_PAGE_INTEGRITY_FAILED'
        assert reader.list_capture_metadata(
            fixture.actor, fixture.project_id, case.stage.id).items[0].receipt.capture_id == intent.capture_id
        before = frame.budget.bytes, frame.budget.files
        with pytest.raises(ArchiveError):
            ObjectStore(objects, bound.max_bytes).read(replace(page, size_bytes=1))
        assert (frame.budget.bytes, frame.budget.files) == before
        with monkeypatch.context() as fault:
            fault.setattr(NativeHandle, 'read', corrupt_owned_payload)
            for _ in range(2):
                with pytest.raises(ArchiveError) as invalid:
                    ObjectStore(objects, bound.max_bytes).read(page)
                assert invalid.value.code == 'ARCHIVE_RAW_PAGE_INTEGRITY_FAILED'
        assert (frame.budget.bytes, frame.budget.files) == (before[0] + 2 * len(payload), before[1] + 2)
        total = 0
        with pytest.raises(ProtectionError) as exhausted:
            for _ in range(9):
                with service.open_restored_catalog(
                    fixture.actor, fixture.project_id, restore_command_id=restored.command_id,
                ):
                    assert require_scope(fixture.actor, fixture.project_id) is frame
                    assert reader.read_page(*args) == payload
                    total += len(payload)
        assert exhausted.value.code == 'PROTECTION_LIMIT_EXCEEDED'
        assert 0 < total <= bound.max_bytes - 2 * len(payload)
        before = frame.budget.bytes, frame.budget.files
        with pytest.raises(ProtectionError) as retry:
            ObjectStore(objects, bound.max_bytes).read(page)
        assert retry.value.code == 'PROTECTION_LIMIT_EXCEEDED'
        assert (frame.budget.bytes, frame.budget.files) == before
        print(dict(returned=total, bytes=frame.budget.bytes, files=frame.budget.files, cap=bound.max_bytes))
    assert current_scope() is None and current_read_port() is None
    assert archive.read_page(*args) == payload
    # A fresh acquisition also proves the original CONTROL/native resources were released.
    assert service.status(fixture.actor, fixture.project_id, command_id=restored.command_id) == restored
