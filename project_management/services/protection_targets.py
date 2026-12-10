"""Target observation/approval authority stays in the independent CONTROL owner."""
from dataclasses import asdict
from pathlib import Path

from project_management.app.domain.protection import ProtectionError, TargetApproval, TargetPreview
from project_management.storage.protection_native import NativeTree, canonical, current_sid
from project_management.storage.protection_schema import SCHEMA_SHA256
from project_management.storage.protection_wire import digest, encode, identifier


class ProtectionTargets:
    def _actor(self, actor, project_id):
        identifier(str(project_id))
        if actor.subject != self.owner_subject:
            raise ProtectionError('PROTECTION_NOT_AUTHORIZED')

    def _owned_source(self, actor, project_id):
        if self.project_api is None or self.archive is None or self.identity is None:
            raise ProtectionError('PROTECTION_SOURCE_UNAVAILABLE')
        from project_management.models import Project
        from django.db import DatabaseError
        try:
            owned = Project.objects.filter(pk=project_id, owner_subject=actor.subject).exists()
        except DatabaseError:
            raise ProtectionError('PROTECTION_SOURCE_UNAVAILABLE') from None
        if not owned:
            raise ProtectionError('PROTECTION_NOT_AUTHORIZED')

    def _safe_target(self, path):
        path = canonical(path)
        forbidden = [self.control.root, Path(__file__).resolve().parents[2]]
        if self.archive is not None:
            forbidden.append(self.archive.config.root)
            if hasattr(self.quiescence, 'root'):
                forbidden.append(self.quiescence.root)
            from django.db import connections
            name = str(connections['default'].settings_dict['NAME'])
            if Path(name).is_absolute():
                forbidden.append(Path(name))
        for other in forbidden:
            left, right = str(path).casefold(), str(other).casefold()
            if left == right or left.startswith(right + '\\') or right.startswith(left + '\\'):
                raise ProtectionError('PROTECTION_TARGET_UNSAFE')
        return path

    def _observe_target(self, path):
        path = self._safe_target(path)
        if not path.parent.is_dir():
            raise ProtectionError('PROTECTION_TARGET_UNSAFE')
        with NativeTree(path.parent) as parent:
            if not path.exists():
                return dict(path=str(path), parent_identity=parent.owner.identity, target_identity=None)
            with NativeTree(path, protected=True) as target:
                if not target.empty():
                    raise ProtectionError('PROTECTION_TARGET_NOT_EMPTY')
                return dict(path=str(path), parent_identity=parent.owner.identity,
                            target_identity=target.owner.identity)

    def preview_target(self, actor, project_id, *, path, purpose, backup_command_id=None):
        self._actor(actor, project_id)
        if purpose != 'backup' or backup_command_id is not None:
            raise ProtectionError('PROTECTION_RESTORE_NOT_ENABLED')
        self._owned_source(actor, project_id)
        observation = self._observe_target(path)
        payload = dict(observation=observation, purpose=purpose, project_id=str(project_id),
                       actor_subject=actor.subject, os_owner_sid=str(current_sid()))
        return TargetPreview(digest(payload), Path(observation['path']), purpose,
                             str(project_id), actor.subject, None)

    def approve_target(self, actor, project_id, *, preview, expected_hash):
        self._actor(actor, project_id)
        if not isinstance(preview, TargetPreview) or preview.preview_hash != expected_hash:
            raise ProtectionError('PROTECTION_APPROVAL_INVALID')
        self._owned_source(actor, project_id)
        # CONTROL capability is outermost, including target admission updates.
        with self.control.acquire(create=True) as control:
            current = self.preview_target(actor, project_id, path=preview.canonical_path,
                                          purpose=preview.purpose, backup_command_id=preview.backup_command_id)
            if current != preview:
                raise ProtectionError('PROTECTION_TARGET_CHANGED')
            self._distinct_target(control, preview.canonical_path)
            with NativeTree(preview.canonical_path, create=True, protected=True) as target:
                if not target.empty():
                    raise ProtectionError('PROTECTION_TARGET_NOT_EMPTY')
                with NativeTree(self.archive.config.root) as source:
                    source_binding = dict(
                        archive_root=str(source.root), archive_identity=source.owner.identity,
                        identity=encode(self.identity), schema_sha256=SCHEMA_SHA256,
                        database=self._database_identity(),
                    )
                payload = dict(preview=encode(preview), target_identity=target.owner.identity,
                               source=source_binding, os_owner_sid=str(current_sid()))
                approval = TargetApproval(digest(payload), preview.canonical_path, preview.purpose,
                                          str(project_id), actor.subject, preview.backup_command_id)
                control.write('targets/' + approval.approval_hash + '.json',
                              dict(approval=encode(approval), binding=payload))
                return approval

    def _database_identity(self):
        from django.db import connections
        name = str(connections['default'].settings_dict['NAME'])
        if name == ':memory:' or (name.startswith('file:memorydb_') and 'mode=memory' in name):
            return {'kind': 'injected-sqlite-memory', 'name': name}
        path = canonical(Path(name))
        with NativeTree(path.parent) as tree, tree.metadata(path.name) as handle:
            return {'kind': 'sqlite-file', 'path': str(path), 'identity': handle.identity}

    def _distinct_target(self, control, target):
        directory = control.tree.root / 'targets'
        if not directory.exists():
            return
        control.tree._pin(directory)
        selected = str(target).casefold()
        for path in directory.iterdir():
            identifier(path.stem, hashed=True)
            if path.suffix != '.json':
                raise ProtectionError('PROTECTION_OWNER_UNAVAILABLE')
            record = control.read('targets/' + path.name)
            other = str(record['approval']['canonical_path']).casefold()
            if selected == other or selected.startswith(other + '\\') or other.startswith(selected + '\\'):
                raise ProtectionError('PROTECTION_TARGET_UNSAFE')

    def _approval(self, control, actor, project_id, approval):
        if not isinstance(approval, TargetApproval):
            raise ProtectionError('PROTECTION_APPROVAL_INVALID')
        identifier(approval.approval_hash, hashed=True)
        record = control.read('targets/' + approval.approval_hash + '.json')
        if (set(record) != {'approval', 'binding'} or record['approval'] != encode(approval)
                or record['binding']['os_owner_sid'] != str(current_sid())
                or digest(record['binding']) != approval.approval_hash
                or approval.actor_subject != actor.subject or approval.project_id != str(project_id)
                or approval.purpose != 'backup'):
            raise ProtectionError('PROTECTION_APPROVAL_INVALID')
        return record
