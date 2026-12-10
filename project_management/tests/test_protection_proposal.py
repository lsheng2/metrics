"""Inactive P oracles. Future imports stay inside tests; old acceptance is untouched."""
from dataclasses import replace
import json

import pytest

from project_management.app.api import ProjectActor
from project_management.tests.protection_proposal_support import (
    approve, backed_up, build_project, command, limits, observe, payload_bytes,
    planned_service, restored_readers,
)


pytestmark = pytest.mark.django_db(transaction=True)
pending = pytest.mark.xfail(reason='PROTECTION-P inactive proposal; API not implemented', raises=ImportError)


def test_existing_producers_have_real_readable_state(tmp_path):
    fixture = build_project(tmp_path)
    assert fixture.expected['project']['name'] == 'Protection Alpha'
    assert fixture.expected['accepted'][0][0] == 'Intermittent failure during validation.'
    assert len(fixture.expected['publications']) == 2
    assert len(fixture.expected['artifact_bytes']) == 2
    assert any(b'{"unfinished":"retain me"}' == raw for raw in fixture.original_bytes.values())
    assert fixture.expected == observe(fixture)


def test_p1_restore_uses_catalog_and_real_consumers_without_source(tmp_path):
    from project_management.app.api.protection import ProtectionError  # noqa: F401
    from project_management.tests.protection_read_scope_support import owned_source_catalog, missing_source_catalog

    with owned_source_catalog(tmp_path) as source_catalog:
        fixture = build_project(tmp_path)
        service = planned_service(fixture)
        _, receipt = backed_up(service, fixture, tmp_path)
        approval = approve(service, fixture, tmp_path / 'restore', 'restore', backup_command_id=receipt.command_id)
        restored = service.restore(
            fixture.actor, fixture.project_id, command_id=command(), receipt=receipt,
            approval=approval, limits=limits(),
        )
        assert restored.state == 'verified_inactive' and restored.activation_performed is False
        assert restored.catalog_path.is_file() and restored.catalog_path.stat().st_size > 0
        parked = tmp_path / 'unavailable-source'
        fixture.root.rename(parked)
        try:
            with missing_source_catalog(source_catalog):
                with restored_readers(fixture, restored, protection_service=service) as readers:
                    assert observe(readers) == fixture.expected
                    assert readers.api.get_project(fixture.actor, fixture.project_id).stages[0].source_status == 'unavailable'
                assert payload_bytes(restored.archive_root) == fixture.original_bytes
        finally:
            parked.rename(fixture.root)


@pending
@pytest.mark.parametrize('case', ['foreign', 'purpose', 'target-changed', 'nonempty', 'overlap', 'not-quiescent'])
def test_p2_authority_and_target_refusal_precede_copy(tmp_path, case):
    from project_management.app.api.protection import ProtectionError

    fixture = build_project(tmp_path)
    service = planned_service(fixture)
    target = tmp_path / 'backup'
    approval = approve(service, fixture, target, 'backup')
    actor = fixture.actor
    if case == 'foreign':
        actor = ProjectActor('foreign-owner')
    elif case == 'purpose':
        approval = replace(approval, purpose='restore')
    elif case == 'target-changed':
        approval = replace(approval, canonical_path=tmp_path / 'other')
    elif case == 'nonempty':
        target.mkdir(exist_ok=True)
        (target / 'foreign.txt').write_bytes(b'keep')
    elif case == 'overlap':
        approval = replace(approval, canonical_path=fixture.root)
    else:
        fixture.quiescence.valid = False
    before = payload_bytes(fixture.root)
    with pytest.raises(ProtectionError):
        service.backup(actor, fixture.project_id, command_id=command(), approval=approval, limits=limits())
    assert payload_bytes(fixture.root) == before
    if case == 'nonempty':
        assert (target / 'foreign.txt').read_bytes() == b'keep'


@pending
@pytest.mark.parametrize('member', ['catalog.sqlite3', 'archive-object'])
def test_p3_missing_required_material_cannot_restore_even_if_outer_hash_is_recomputed(tmp_path, member):
    from project_management.app.api.protection import ProtectionError

    fixture = build_project(tmp_path)
    service = planned_service(fixture)
    _, receipt = backed_up(service, fixture, tmp_path)
    capsule = receipt.capsule_path
    manifest = json.loads((capsule / 'manifest.json').read_bytes())
    selected = 'catalog.sqlite3' if member == 'catalog.sqlite3' else next(
        row['path'] for row in manifest['files'] if '/objects/' in row['path']
    )
    (capsule / selected).unlink()
    manifest['files'] = [row for row in manifest['files'] if row['path'] != selected]
    raw = json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()
    (capsule / 'manifest.json').write_bytes(raw)
    from hashlib import sha256

    receipt = replace(receipt, manifest_sha256=sha256(raw).hexdigest())
    approval = approve(service, fixture, tmp_path / 'restore', 'restore', backup_command_id=receipt.command_id)
    with pytest.raises(ProtectionError):
        service.restore(fixture.actor, fixture.project_id, command_id=command(), receipt=receipt,
                        approval=approval, limits=limits())
    assert payload_bytes(fixture.root) == fixture.original_bytes


def test_p4_changed_source_inside_original_fence_never_verifies(tmp_path):
    from project_management.app.api.protection import ProtectionError

    fixture = build_project(tmp_path)
    service = planned_service(fixture)
    target = tmp_path / 'backup'
    approval = approve(service, fixture, target, 'backup')
    changed = []

    def drift_after_catalog_copy():
        if not changed and list(target.glob('capsules/*/catalog.sqlite3')):
            changed.append(True)
            path = next(path for path in fixture.root.rglob('*') if path.is_file() and '/objects/' in path.as_posix())
            path.write_bytes(b'synthetic changed source')

    fixture.quiescence.on_check = drift_after_catalog_copy
    with pytest.raises(ProtectionError):
        service.backup(fixture.actor, fixture.project_id, command_id=command(), approval=approval, limits=limits())
    assert changed, 'test must cross the actual catalog-copy boundary, not fail during setup'


@pending
def test_p5_same_command_replays_original_receipt_and_changed_request_conflicts(tmp_path):
    from project_management.app.api.protection import ProtectionError

    fixture = build_project(tmp_path)
    service = planned_service(fixture)
    approval, verified = backed_up(service, fixture, tmp_path)
    # Simulate a caller losing the return; only original persisted status is authoritative.
    restarted = planned_service(fixture)
    status = restarted.status(fixture.actor, fixture.project_id, command_id=verified.command_id)
    replay = restarted.backup(
        fixture.actor, fixture.project_id, command_id=verified.command_id, approval=approval, limits=limits(),
    )
    assert status == replay == verified
    with pytest.raises(ProtectionError):
        restarted.backup(fixture.actor, fixture.project_id, command_id=verified.command_id,
                         approval=approval, limits=limits(max_bytes=1))
    assert payload_bytes(fixture.root) == fixture.original_bytes


@pending
@pytest.mark.parametrize('failure', ['bytes', 'files', 'io-target-replaced'])
def test_p5_partial_failure_is_not_a_verified_backup(tmp_path, failure):
    from project_management.app.api.protection import ProtectionError

    fixture = build_project(tmp_path)
    service = planned_service(fixture)
    target = tmp_path / 'backup'
    approval = approve(service, fixture, target, 'backup')
    bound = limits(max_bytes=1) if failure == 'bytes' else limits(max_files=1)
    if failure == 'io-target-replaced':
        # No deletion of an approved directory: rename our own fixture, replace by a file.
        if target.exists():
            target.rename(tmp_path / 'retained-approved-target')
        target.write_bytes(b'not a directory')
        bound = limits()
    with pytest.raises(ProtectionError):
        service.backup(fixture.actor, fixture.project_id, command_id=command(), approval=approval, limits=bound)
    assert payload_bytes(fixture.root) == fixture.original_bytes


def test_p6_rebind_is_explicit_physical_only_and_never_overwrites(tmp_path):
    from project_management.app.api.protection import ProtectionError

    fixture = build_project(tmp_path)
    service = planned_service(fixture)
    _, receipt = backed_up(service, fixture, tmp_path)
    approval = approve(service, fixture, tmp_path / 'restore', 'restore', backup_command_id=receipt.command_id)
    restored = service.restore(fixture.actor, fixture.project_id, command_id=command(),
                               receipt=receipt, approval=approval, limits=limits())
    allowed = {'archive-root.json', f'projects/{fixture.project_id}/stages/{fixture.case.stage.id}/archive/.git/config'}
    assert {row.path for row in restored.changed_metadata} == allowed
    for row in restored.changed_metadata:
        assert row.old_sha256 != row.new_sha256
    assert payload_bytes(restored.archive_root) == fixture.original_bytes
    before = payload_bytes(restored.root)
    with pytest.raises(ProtectionError):
        service.restore(fixture.actor, fixture.project_id, command_id=command(), receipt=receipt,
                        approval=approval, limits=limits())
    assert payload_bytes(restored.root) == before


@pending
def test_p7_retention_never_deletes_original_unfinished_or_only_backup(tmp_path):
    from project_management.app.api.protection import ProtectionError  # noqa: F401

    fixture = build_project(tmp_path)
    service = planned_service(fixture)
    _, receipt = backed_up(service, fixture, tmp_path)
    before = payload_bytes(receipt.capsule_path)
    preview = service.retention_preview(fixture.actor, fixture.project_id, receipt=receipt)
    assert preview.delete_allowed is False
    assert payload_bytes(fixture.root) == fixture.original_bytes
    assert payload_bytes(receipt.capsule_path) == before
