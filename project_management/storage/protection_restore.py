"""Physical-only copy/rebind under the original approved destination capability."""
from dataclasses import asdict
from contextlib import contextmanager
from hashlib import sha256
import json

from project_management.app.domain.protection import MetadataChange, ProtectionError, RestoreReceipt
from project_management.storage.git_safety import configuration_bytes
from project_management.storage.protection_archive import (
    held_inventory, bytes_inventory, directory_inventory, validate_archive,
)
from project_management.storage.protection_capsule import held_capsule, stage_ids
from project_management.storage.protection_catalog import verify_catalog
from project_management.storage.protection_wire import raw


def copy_restored(target, receipt, backup_request, restore_request, budget, readback, read_scope):
    project_id = restore_request['project_id']
    archive_root = target.root / 'archive'
    with held_capsule(receipt, backup_request, check=budget.check) as (manifest, original):
        for directory in manifest['directories']:
            budget.check()
            target.ensure_directory(directory)
        changed, expected = [], {}
        identities = {'target': target.owner.identity,
                      'archive': target._pin(archive_root).identity}
        marker = manifest['archive']['root']
        for row in manifest['files']:
            budget.check()
            path, value = row['path'], original[row['path']]
            replacement = value
            relative = path.removeprefix('archive/')
            if path == 'archive/archive-root.json':
                replacement = raw({**marker, 'canonical_root': str(archive_root)})
            elif path.startswith('archive/') and relative.endswith('/archive/.git/config'):
                stage_root = archive_root / relative.removesuffix('/archive/.git/config')
                replacement = configuration_bytes(stage_root / 'runtime' / 'empty-hooks',
                                                  marker['author_name'], marker['author_email'])
            if replacement != value:
                budget.write(target, 'owner-transition/original/' + relative, value)
                changed.append(MetadataChange(relative, sha256(value).hexdigest(), sha256(replacement).hexdigest()))
            identity = budget.write(target, path, replacement)
            if path == 'catalog.sqlite3':
                identities['catalog'] = identity
            expected[path] = sha256(replacement).hexdigest()
        transition = dict(schema_version=1, backup_command_id=receipt.command_id,
                          manifest_sha256=receipt.manifest_sha256,
                          changed_metadata=[asdict(row) for row in changed])
        budget.write(target, 'owner-transition.json', raw(transition))
        material = dict(manifest=manifest, member_sha256=expected, transition=transition, identities=identities)
        with held_restored_material(target.root, restore_request, material, budget) as observed:
            with read_scope(observed, material):
                readback(target.root, restore_request, manifest, observed['archive_bytes'], budget)
        return RestoreReceipt(
            restore_request['command_id'], 'verified_inactive', target.root,
            target.root / 'catalog.sqlite3', archive_root, receipt.manifest_sha256, False, tuple(changed),
        ), material


@contextmanager
def held_restored_material(root, request, material, budget):
    manifest, expected = material['manifest'], material['member_sha256']
    old_metadata, changes = {}, []
    for row in manifest['files']:
        name = row['path']
        if name == 'archive/archive-root.json' or name.startswith('archive/') and name.endswith('/archive/.git/config'):
            relative = name[8:]
            old_metadata['owner-transition/original/' + relative] = row['sha256']
            changes.append(dict(path=relative, old_sha256=row['sha256'], new_sha256=expected[name]))
    transition = dict(schema_version=1, backup_command_id=request['source']['backup_command_id'],
                      manifest_sha256=request['source']['manifest_sha256'], changed_metadata=changes)
    with held_inventory(root, ['catalog.sqlite3', 'archive', 'owner-transition', 'owner-transition.json'], limits=budget.limits,
                        check=budget.check) as (tree, leaves):
        data = bytes_inventory(leaves, budget.check)
        identities = dict(target=tree.owner.identity, archive=tree._pin(root / 'archive').identity,
                          catalog=leaves['catalog.sqlite3'].identity)
        if identities != material['identities']:
            raise ProtectionError('PROTECTION_TARGET_CHANGED')
        contents = {path: value for path, value in data.items()
                    if path == 'catalog.sqlite3' or path.startswith('archive/')}
        originals = {path: sha256(value).hexdigest() for path, value in data.items()
                     if path.startswith('owner-transition/')}
        if (originals != old_metadata or data['owner-transition.json'] != raw(transition)
                or {path: sha256(value).hexdigest() for path, value in contents.items()} != expected):
            raise ProtectionError('PROTECTION_RESTORE_INVALID')
        directories = [path for path in directory_inventory(tree) if path == 'archive' or path.startswith('archive/')]
        if directories != sorted(manifest['directories']):
            raise ProtectionError('PROTECTION_RESTORE_INVALID')
        catalog = verify_catalog(data['catalog.sqlite3'], request['actor_subject'], request['project_id'],
                                 max_bytes=budget.limits.max_bytes, check=budget.check)
        if catalog != manifest['catalog']:
            raise ProtectionError('PROTECTION_RESTORE_INVALID')
        archive = {path[8:]: value for path, value in data.items() if path.startswith('archive/')}
        observed = validate_archive(archive, request['project_id'], stage_ids(data['catalog.sqlite3']),
                                    budget=budget.limits.max_bytes, physical_root=root / 'archive', check=budget.check)
        if (observed['heads'] != manifest['archive']['heads']
                or observed['root'] != {**manifest['archive']['root'], 'canonical_root': str(root / 'archive')}):
            raise ProtectionError('PROTECTION_RESTORE_INVALID')
        yield dict(tree=tree, leaves=leaves, catalog_metadata=catalog, archive_bytes=archive)
        budget.check()
        if bytes_inventory(leaves, budget.check) != data:
            raise ProtectionError('PROTECTION_RESTORE_INVALID')
