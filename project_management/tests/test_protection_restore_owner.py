"""Owned real archives; packed-format and inactive recovery boundary qualifiers."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path

import pytest

from project_management.tests.test_protection_capsule_owner import minimal_service
from project_management.tests.protection_proposal_support import approve, command, limits


pytestmark = pytest.mark.django_db(transaction=True)


def repack(fixture):
    from project_management.storage.git import GitRunner

    stage = fixture.root / 'projects' / fixture.project_id / 'stages' / fixture.case.stage.id
    git = GitRunner(stage / 'archive', stage / 'runtime' / 'empty-hooks', timeout=10)
    before = git.run(['rev-parse', 'HEAD']).stdout
    git.run(['repack', '-a', '-d'])
    git.run(['pack-refs', '--all', '--prune'])
    assert git.run(['rev-parse', 'HEAD']).stdout == before
    assert list((stage / 'archive' / '.git' / 'objects' / 'pack').glob('*.pack'))
    assert (stage / 'archive' / '.git' / 'packed-refs').is_file()
    return git, stage


def test_real_repacked_archive_backup_verify_preserves_original_pack_and_refs(tmp_path):
    fixture, service = minimal_service(tmp_path)
    _, stage = repack(fixture)
    original = {path.relative_to(fixture.root).as_posix(): path.read_bytes()
                for path in (stage / 'archive' / '.git').rglob('*') if path.is_file()}
    target = approve(service, fixture, tmp_path / 'backup', 'backup')
    copied = service.backup(fixture.actor, fixture.project_id, command_id=command(),
                            approval=target, limits=limits())
    verified = service.verify(fixture.actor, fixture.project_id, receipt=copied)
    assert verified.state == 'verified'
    for path, data in original.items():
        assert (verified.capsule_path / 'archive' / path).read_bytes() == data


@pytest.mark.parametrize('fault', ['missing-pack', 'missing-index', 'corrupt-pack', 'corrupt-index', 'corrupt-reverse'])
def test_packed_dependency_corruption_refuses_before_verified_copy(tmp_path, fault):
    from project_management.app.api.protection import ProtectionError
    import stat

    fixture, service = minimal_service(tmp_path)
    _, stage = repack(fixture)
    suffix = {'missing-pack': '.pack', 'missing-index': '.idx', 'corrupt-pack': '.pack',
              'corrupt-index': '.idx', 'corrupt-reverse': '.rev'}[fault]
    path = next((stage / 'archive' / '.git' / 'objects' / 'pack').glob('*' + suffix))
    # Git emits read-only pack files; alter only this owned fault-injection fixture.
    path.chmod(stat.S_IREAD | stat.S_IWRITE)
    if fault.startswith('missing'):
        path.unlink()
    else:
        data = path.read_bytes()
        path.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
    target = approve(service, fixture, tmp_path / 'backup', 'backup')
    with pytest.raises(ProtectionError):
        service.backup(fixture.actor, fixture.project_id, command_id=command(), approval=target, limits=limits())


def test_normal_capture_after_repack_keeps_loose_ref_precedence(tmp_path):
    fixture, service = minimal_service(tmp_path)
    git, stage = repack(fixture)
    packed = (stage / 'archive' / '.git' / 'packed-refs').read_bytes()
    old = git.run(['rev-parse', 'HEAD']).stdout.strip()
    fixture.case.capture_summary_source(fixture.archive)
    new = git.run(['rev-parse', 'HEAD']).stdout.strip()
    assert old != new and old in packed
    assert (stage / 'archive' / '.git' / 'refs' / 'heads' / 'main').read_bytes().strip() == new
    target = approve(service, fixture, tmp_path / 'backup', 'backup')
    copied = service.backup(fixture.actor, fixture.project_id, command_id=command(), approval=target, limits=limits())
    verified = service.verify(fixture.actor, fixture.project_id, receipt=copied)
    manifest = json.loads((verified.capsule_path / 'manifest.json').read_bytes())
    assert manifest['archive']['heads'][fixture.case.stage.id] == new.decode()
    git_copy = verified.capsule_path / 'archive' / stage.relative_to(fixture.root) / 'archive' / '.git'
    assert (git_copy / 'packed-refs').read_bytes() == packed


def test_missing_packed_parent_of_real_later_capture_is_not_a_complete_graph(tmp_path):
    import stat
    from project_management.app.api.protection import ProtectionError

    fixture, service = minimal_service(tmp_path)
    _, stage = repack(fixture)
    fixture.case.capture_summary_source(fixture.archive)
    metadata = stage / 'archive' / '.git'
    for path in (metadata / 'objects' / 'pack').iterdir():
        path.chmod(stat.S_IREAD | stat.S_IWRITE)
        path.unlink()
    (metadata / 'objects' / 'info' / 'packs').unlink()
    assert (metadata / 'refs' / 'heads' / 'main').is_file()
    target = approve(service, fixture, tmp_path / 'backup', 'backup')
    with pytest.raises(ProtectionError) as denied:
        service.backup(fixture.actor, fixture.project_id, command_id=command(), approval=target, limits=limits())
    assert denied.value.code == 'PROTECTION_ARCHIVE_INVALID'


def test_git_reader_native_spelling_cannot_switch_to_a_foreign_directory(tmp_path, monkeypatch):
    import win32api
    from project_management.storage.protection_native import git_read_address
    from project_management.app.api.protection import ProtectionError

    fixture, _ = minimal_service(tmp_path)
    root = fixture.root / 'projects' / fixture.project_id / 'stages' / fixture.case.stage.id / 'archive'
    foreign = tmp_path / 'independent'
    (foreign / '.git').mkdir(parents=True)
    monkeypatch.setattr(win32api, 'GetShortPathName', lambda value: str(foreign))
    with pytest.raises(ProtectionError):
        with git_read_address(root):
            pytest.fail('A spelling with a different native identity was admitted')


def test_restore_minimal_real_catalog_and_archive_without_source_objects(tmp_path):
    from project_management.app.api.protection import build_protection_service
    from project_management.tests.protection_family_proposal_support import catalog_connection
    from project_management.app.api import ApiForProjectManagement
    from project_management.tests.protection_proposal_support import SyntheticCatalog

    fixture, service = minimal_service(tmp_path)
    target = approve(service, fixture, tmp_path / 'backup', 'backup')
    copied = service.backup(fixture.actor, fixture.project_id, command_id=command(),
                            approval=target, limits=limits())
    verified = service.verify(fixture.actor, fixture.project_id, receipt=copied)
    offline = build_protection_service(
        project_api=None, archive=None, identity=None, quiescence=None,
        control_root=fixture.root.parent / 'api-control', owner_subject=fixture.actor.subject,
    )
    fixture.root.rename(tmp_path / 'unavailable-source')
    target = approve(offline, fixture, tmp_path / 'restored', 'restore', backup_command_id=verified.command_id)
    restored = offline.restore(fixture.actor, fixture.project_id, command_id=command(),
                               receipt=verified, approval=target, limits=limits())
    assert restored.state == 'verified_inactive' and restored.activation_performed is False
    with catalog_connection(restored.catalog_path, readonly=True):
        detail = ApiForProjectManagement(SyntheticCatalog()).get_project(fixture.actor, fixture.project_id)
        assert detail.project.name == 'Minimal' and len(detail.stages) == 1
    assert offline.status(fixture.actor, fixture.project_id, command_id=restored.command_id) == restored


def test_audit_requires_preserved_original_physical_metadata(tmp_path):
    from project_management.tests.protection_proposal_support import backed_up
    from project_management.app.api.protection import ProtectionError

    fixture, service = minimal_service(tmp_path)
    _, backup = backed_up(service, fixture, tmp_path)
    target = approve(service, fixture, tmp_path / 'restore', 'restore', backup_command_id=backup.command_id)
    restored = service.restore(fixture.actor, fixture.project_id, command_id=command(),
                               receipt=backup, approval=target, limits=limits())
    original = restored.root / 'owner-transition' / 'original' / 'archive-root.json'
    original.unlink()
    with pytest.raises(ProtectionError):
        service.audit_restored_material(fixture.actor, fixture.project_id, restore_command_id=restored.command_id)


@pytest.mark.parametrize('corruption', ['root-bool', 'head-blob', 'request-extra', 'manifest-bool'])
def test_strict_record_root_manifest_and_head_predicates(tmp_path, corruption):
    from project_management.app.api.protection import ProtectionError
    from project_management.storage.protection_capsule import verify_material
    from project_management.storage.git import GitRunner

    fixture, service = minimal_service(tmp_path)
    if corruption == 'root-bool':
        marker = fixture.root / 'archive-root.json'
        marker.write_text(json.dumps({**json.loads(marker.read_bytes()), 'schema_version': True}))
    if corruption == 'head-blob':
        stage = fixture.root / 'projects' / fixture.project_id / 'stages' / fixture.case.stage.id
        git = GitRunner(stage / 'archive', stage / 'runtime' / 'empty-hooks')
        blob = git.run(['hash-object', '-w', '--stdin'], input_data=b'not a commit').stdout
        (stage / 'archive' / '.git' / 'refs' / 'heads' / 'main').write_bytes(blob)
    target = approve(service, fixture, tmp_path / 'backup', 'backup')
    if corruption in ('root-bool', 'head-blob'):
        with pytest.raises(ProtectionError):
            service.backup(fixture.actor, fixture.project_id, command_id=command(), approval=target, limits=limits())
        return
    copied = service.backup(fixture.actor, fixture.project_id, command_id=command(), approval=target, limits=limits())
    request_path = fixture.root.parent / 'api-control' / 'commands' / copied.command_id / 'request.json'
    request = json.loads(request_path.read_bytes())
    if corruption == 'request-extra':
        request_path.write_text(json.dumps({**request, 'unreviewed': True}))
        with pytest.raises(ProtectionError):
            service.status(fixture.actor, fixture.project_id, command_id=copied.command_id)
    else:
        manifest_path = copied.capsule_path / 'manifest.json'
        manifest = json.loads(manifest_path.read_bytes())
        data = json.dumps({**manifest, 'schema_version': True}, sort_keys=True, separators=(',', ':')).encode()
        manifest_path.write_bytes(data)
        reference = replace(copied, manifest_sha256=sha256(data).hexdigest())
        with pytest.raises(ProtectionError):
            verify_material(reference, request, check=lambda: None)
