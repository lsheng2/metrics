"""One bounded synchronous capsule; verification is custody, not restore activation."""
from contextlib import contextmanager
from datetime import UTC, datetime
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from time import monotonic

from project_management.app.domain.protection import ProtectionError
from project_management.storage.protection_archive import (
    held_inventory, bytes_inventory, validate_archive, directory_inventory, validate_directories,
)
from project_management.storage.protection_catalog import export_catalog, verify_catalog
from project_management.storage.protection_native import NativeTree
from project_management.storage.protection_snapshot import hold_snapshot
from project_management.storage.protection_wire import raw


class Budget:
    def __init__(self, limits, deadline):
        self.limits, self.deadline = limits, deadline
        self.end = monotonic() + max(0, (deadline - datetime.now(UTC)).total_seconds())
        self.bytes = self.files = 0

    def check(self):
        if monotonic() >= self.end or datetime.now(UTC) >= self.deadline:
            raise ProtectionError('PROTECTION_DEADLINE_EXCEEDED')

    def remaining(self):
        self.check()
        return min(self.end - monotonic(), (self.deadline - datetime.now(UTC)).total_seconds())

    def charge(self, data):
        self.check()
        self.bytes += len(data)
        self.files += 1
        if self.bytes > self.limits.max_bytes or self.files > self.limits.max_files:
            raise ProtectionError('PROTECTION_LIMIT_EXCEEDED')

    def reserve_read(self, size):
        self.check()
        if (type(size) is not int or size < 0 or size > self.limits.max_bytes - self.bytes
                or self.files >= self.limits.max_files):
            raise ProtectionError('PROTECTION_LIMIT_EXCEEDED')
        self.bytes += size
        self.files += 1

    def write(self, tree, path, data):
        self.charge(data)
        return tree.write(path, data)


def stage_ids(data):
    connection = sqlite3.connect(':memory:')
    try:
        connection.deserialize(data)
        from uuid import UUID
        return {str(UUID(row[0])): dict(descriptor_hash=row[1], descriptor=json.loads(row[2]), owner_subject=row[3])
                for row in connection.execute(
                    'SELECT s.id,s.definition_hash,s.descriptor_json,p.owner_subject '
                    'FROM project_management_projectstage s JOIN project_management_project p ON p.id=s.project_id '
                    'ORDER BY s.id')}
    finally:
        connection.close()


def capture(service, actor, project_id, request, target, budget, guard):
    root = service.archive.config.root
    # The caller retains CONTROL and the current receiver lease across record and copy.
    with _borrowed_guard(guard):
        with hold_snapshot(service.project_api, service.archive, actor, project_id, deadline_at=budget.deadline) as db:
            if service._database_identity() != request['source']['database']:
                raise ProtectionError('PROTECTION_SOURCE_CHANGED')
            data, catalog = export_catalog(db, actor, project_id, max_bytes=budget.limits.max_bytes, check=budget.check)
            prefixes = ['archive-root.json']
            project_path = root / 'projects' / project_id
            if project_path.exists():
                prefixes.append('projects/' + project_id)
            with held_inventory(root, prefixes, limits=budget.limits, check=budget.check) as (source, leaves):
                if source.owner.identity != request['source']['archive_identity']:
                    raise ProtectionError('PROTECTION_SOURCE_CHANGED')
                unknown_root = {path.name for path in root.iterdir()} - {'archive-root.json', 'projects', 'budget.lock'}
                if unknown_root:
                    raise ProtectionError('PROTECTION_ARCHIVE_INVALID')
                original = bytes_inventory(leaves, budget.check)
                stages = stage_ids(data)
                directories = directory_inventory(source)
                validate_directories(directories, project_id, stages)
                archive = validate_archive(original, project_id, stages, budget=budget.limits.max_bytes,
                                           physical_root=root, check=budget.check)
                prefix = 'capsules/' + request['command_id']
                for directory in directories:
                    budget.check()
                    target.ensure_directory(prefix + '/archive/' + directory)
                budget.write(target, prefix + '/catalog.sqlite3', data)
                guard.check()
                files = [dict(path='catalog.sqlite3', sha256=sha256(data).hexdigest(), size_bytes=len(data))]
                for name, value in original.items():
                    budget.write(target, prefix + '/archive/' + name, value)
                    files.append(dict(path='archive/' + name, sha256=sha256(value).hexdigest(), size_bytes=len(value)))
                guard.check()
                if (bytes_inventory(leaves, budget.check) != original
                        or export_catalog(db, actor, project_id, max_bytes=budget.limits.max_bytes, check=budget.check)[0] != data
                        or service._database_identity() != request['source']['database']):
                    raise ProtectionError('PROTECTION_SOURCE_CHANGED')
                manifest = dict(
                    schema_version=1, kind='metrics.project-protection/1', project_id=project_id,
                    actor_subject=actor.subject, command_id=request['command_id'],
                    source=request['source'], catalog=catalog, archive=archive,
                    files=files, directories=['archive', *('archive/' + name for name in directories)],
                    exclusions=['shared-root other projects', 'budget.lock', 'stage runtime/archive.lock',
                                'stage runtime/operations/execution.lock'],
                )
                contents = raw(manifest)
                budget.write(target, prefix + '/manifest.json', contents)
                return sha256(contents).hexdigest()


@contextmanager
def _borrowed_guard(guard):
    guard.check()
    yield guard
    guard.check()


@contextmanager
def held_capsule(receipt, request, *, check):
    root = receipt.capsule_path
    limits = request['limits']
    from project_management.app.domain.protection import ProtectionLimits
    bounds = ProtectionLimits(**limits)
    # Manifest is bounded and authority is its protected original digest.
    with NativeTree(root) as tree:
        with tree.open_read('manifest.json') as handle:
            encoded = handle.read(bounds.max_bytes)
        if sha256(encoded).hexdigest() != receipt.manifest_sha256:
            raise ProtectionError('PROTECTION_CAPSULE_INVALID')
        manifest = json.loads(encoded)
        if (set(manifest) != {'schema_version', 'kind', 'project_id', 'actor_subject', 'command_id',
                             'source', 'catalog', 'archive', 'files', 'directories', 'exclusions'}
                or type(manifest['schema_version']) is not int
                or manifest['schema_version'] != 1 or manifest['kind'] != 'metrics.project-protection/1'
                or manifest['project_id'] != request['project_id']
                or manifest['actor_subject'] != request['actor_subject']
                or manifest['command_id'] != request['command_id'] or manifest['source'] != request['source']):
            raise ProtectionError('PROTECTION_CAPSULE_INVALID')
        names = [row['path'] for row in manifest['files']]
        if len(names) != len(set(names)) or 'catalog.sqlite3' not in names:
            raise ProtectionError('PROTECTION_CAPSULE_INVALID')
        roots = [child.name for child in root.iterdir()]
        with held_inventory(root, roots, limits=bounds, check=check) as (held, leaves):
            if set(leaves) != {*names, 'manifest.json'}:
                raise ProtectionError('PROTECTION_CAPSULE_INVALID')
            if directory_inventory(held) != sorted(manifest['directories']):
                raise ProtectionError('PROTECTION_CAPSULE_INVALID')
            data = bytes_inventory(leaves, check)
            _validate_contents(manifest, data, request, bounds, root, check)
            yield manifest, data
            check()
            if bytes_inventory(leaves, check) != data:
                raise ProtectionError('PROTECTION_CAPSULE_INVALID')


def _validate_contents(manifest, data, request, bounds, root, check):
    for row in manifest['files']:
        if (set(row) != {'path', 'sha256', 'size_bytes'} or type(row['size_bytes']) is not int
                or len(data[row['path']]) != row['size_bytes']
                or sha256(data[row['path']]).hexdigest() != row['sha256']):
            raise ProtectionError('PROTECTION_CAPSULE_INVALID')
    catalog = data['catalog.sqlite3']
    if verify_catalog(catalog, request['actor_subject'], request['project_id'],
                      max_bytes=bounds.max_bytes, check=check) != manifest['catalog']:
        raise ProtectionError('PROTECTION_CAPSULE_INVALID')
    archive = {name[8:]: value for name, value in data.items() if name.startswith('archive/')}
    validate_directories([name[8:] for name in manifest['directories'] if name != 'archive'],
                         request['project_id'], stage_ids(catalog))
    if validate_archive(archive, request['project_id'], stage_ids(catalog),
                        budget=bounds.max_bytes, physical_root=root / 'archive', check=check) != manifest['archive']:
        raise ProtectionError('PROTECTION_CAPSULE_INVALID')


def verify_material(receipt, request, *, check):
    with held_capsule(receipt, request, check=check) as (manifest, _):
        return manifest
