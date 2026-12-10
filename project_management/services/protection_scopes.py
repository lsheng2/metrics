"""The sole installer of live historical-read authority, backed by held CONTROL."""
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path

from project_management.app.domain.protection import ProtectionError, ProtectionLimits, TargetApproval
from project_management.storage.protection_capsule import Budget
from project_management.storage.protection_read_scope import _install_scope, current_scope, require_scope
from project_management.storage.protection_restore import held_restored_material
from project_management.storage.protection_wire import encode, identifier, raw


class ProtectionReadScopes:
    @contextmanager
    def open_restored_catalog(self, actor, project_id, *, restore_command_id):
        self._actor(actor, project_id)
        identifier(restore_command_id)
        active = current_scope()
        if active is not None:
            if (active.actor != actor.subject or active.project_id != str(project_id)
                    or active.command_id != restore_command_id or active.control_root != self.control.root
                    or active.receipt is None):
                raise ProtectionError('PROTECTION_NOT_AUTHORIZED')
            require_scope(actor, project_id, active.root / 'archive')
            yield active.receipt
            require_scope(actor, project_id, active.root / 'archive')
            return
        with self.control.acquire() as control:
            request = self._request(control, actor, project_id, restore_command_id)
            if request['approval']['purpose'] != 'restore':
                raise ProtectionError('PROTECTION_NOT_AUTHORIZED')
            receipt = self._restore_status(control, actor, project_id, restore_command_id, request)
            if receipt.state != 'verified_inactive':
                raise ProtectionError('PROTECTION_RECEIPT_INVALID')
            limits = ProtectionLimits(**request['limits'])
            material = control.read('commands/' + restore_command_id + '/material.json', limit=limits.max_bytes)
            if (set(material) != {'manifest', 'member_sha256', 'transition', 'identities'}
                    or sha256(raw(material['manifest'])).hexdigest() != receipt.manifest_sha256):
                raise ProtectionError('PROTECTION_RECORD_INVALID')
            budget = Budget(limits, datetime.now(UTC) + timedelta(seconds=limits.timeout_seconds))
            with held_restored_material(receipt.root, request, material, budget) as observed:
                with self._held_read_scope(control, actor, project_id, request, material, budget, observed, receipt):
                    yield receipt

    def _held_read_scope(self, control, actor, project_id, request, material, budget, observed, receipt=None):
        """Initial readback and later observation share this validator and installer."""
        command_id = request['command_id']
        expected_owner = self.control._owner(control.tree)
        approval = TargetApproval(**{**request['approval'],
                                    'canonical_path': Path(request['approval']['canonical_path'])})
        target_record = self._approval(control, actor, project_id, approval, purpose='restore')
        identities = material['identities']
        if (observed['tree'].owner.identity != identities['target']
                or identities['target'] != target_record['binding']['target_identity']
                or observed['leaves']['catalog.sqlite3'].identity != identities['catalog']
                or observed['tree']._pin(approval.canonical_path / 'archive').identity != identities['archive']):
            raise ProtectionError('PROTECTION_TARGET_CHANGED')

        def validate_owner():
            budget.check()
            control.tree.owner.check_security()
            observed['tree'].owner.check_security()
            owner = control.read('owner.json')
            if type(owner.get('schema_version')) is not int or owner != expected_owner:
                raise ProtectionError('PROTECTION_OWNER_UNAVAILABLE')
            if self._request(control, actor, project_id, command_id) != request:
                raise ProtectionError('PROTECTION_NOT_AUTHORIZED')
            if self._approval(control, actor, project_id, approval, purpose='restore') != target_record:
                raise ProtectionError('PROTECTION_NOT_AUTHORIZED')
            if receipt is not None:
                if self._restore_status(control, actor, project_id, command_id, request) != receipt:
                    raise ProtectionError('PROTECTION_NOT_AUTHORIZED')
                if control.read('commands/' + command_id + '/material.json', limit=budget.limits.max_bytes) != material:
                    raise ProtectionError('PROTECTION_NOT_AUTHORIZED')
            elif (control.exists('commands/' + command_id + '/restored.json')
                  or control.exists('commands/' + command_id + '/restore-partial.json')):
                raise ProtectionError('PROTECTION_NOT_AUTHORIZED')
            observed['leaves']['catalog.sqlite3']._validate(False)

        validate_owner()
        return _install_scope(
            actor=actor, project_id=project_id, command_id=command_id, control_root=self.control.root,
            root=approval.canonical_path, identities=identities, budget=budget, validate_owner=validate_owner,
            receipt=receipt, material=material, request=request, catalog_metadata=observed['catalog_metadata'],
            archive_bytes=observed['archive_bytes'], read_members=observed['leaves'],
        )
