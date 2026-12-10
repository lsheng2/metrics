"""Protected offline restore commands; original source objects are never consulted."""
from datetime import UTC, datetime, timedelta
from dataclasses import asdict, fields
from pathlib import Path

from project_management.app.domain.protection import (
    ProtectionError, ProtectionLimits, RestoreReceipt, MetadataChange, MaterialAudit,
)
from project_management.storage.protection_capsule import Budget
from project_management.storage.protection_native import NativeTree
from project_management.storage.protection_restore import copy_restored
from project_management.services.protection_scopes import ProtectionReadScopes
from project_management.storage.protection_read_scope import require_scope
from project_management.storage.protection_wire import identifier, encode, raw, digest


class ProtectionRestores(ProtectionReadScopes):
    def restore(self, actor, project_id, *, command_id, receipt, approval, limits):
        self._actor(actor, project_id)
        identifier(command_id)
        if not isinstance(limits, ProtectionLimits):
            raise ProtectionError('PROTECTION_LIMIT_INVALID')
        with self.control.acquire() as control:
            original = self._status(control, actor, project_id, receipt.command_id)
            if original != receipt or original.state != 'verified':
                raise ProtectionError('PROTECTION_RECEIPT_INVALID')
            target_record = self._approval(control, actor, project_id, approval, purpose='restore')
            if approval.backup_command_id != original.command_id:
                raise ProtectionError('PROTECTION_APPROVAL_INVALID')
            key = 'commands/' + command_id
            if control.exists(key + '/request.json'):
                request = self._request(control, actor, project_id, command_id)
                if request['approval'] != encode(approval) or request['limits'] != encode(limits):
                    raise ProtectionError('PROTECTION_COMMAND_CONFLICT')
                return self._restore_status(control, actor, project_id, command_id, request)
            backup_request = self._request(control, actor, project_id, original.command_id)
            backup_approval = control.read('targets/' + backup_request['approval']['approval_hash'] + '.json')
            with NativeTree(original.capsule_path.parent.parent, protected=True) as source:
                if source.owner.identity != backup_approval['binding']['target_identity']:
                    raise ProtectionError('PROTECTION_TARGET_CHANGED')
                with NativeTree(approval.canonical_path, protected=True) as target:
                    if target.owner.identity != target_record['binding']['target_identity'] or not target.empty():
                        raise ProtectionError('PROTECTION_TARGET_CHANGED')
                    deadline = datetime.now(UTC) + timedelta(seconds=limits.timeout_seconds)
                    request = dict(schema_version=1, command_id=command_id, project_id=str(project_id),
                                   actor_subject=actor.subject, approval=encode(approval), limits=encode(limits),
                                   deadline_at=encode(deadline), source=dict(
                                       backup_command_id=original.command_id, request_hash=original.request_hash,
                                       manifest_sha256=original.manifest_sha256))
                    budget = Budget(limits, deadline)
                    budget.charge(raw(request))
                    budget.charge(b' ' * 4096)
                    control.write(key + '/request.json', request)
                    try:
                        def read_scope(observed, material):
                            return self._held_read_scope(
                                control, actor, project_id, request, material, budget, observed)
                        result, material = copy_restored(
                            target, original, backup_request, request, budget, self.readback, read_scope)
                        budget.charge(raw(material))
                        control.write(key + '/material.json', material)
                        budget.write(target, 'restore-receipt.json', raw(result))
                        budget.charge(raw(result))
                        control.write(key + '/restored.json', dict(request_hash=digest(request), result=encode(result)))
                        return result
                    except Exception as error:
                        result = RestoreReceipt(command_id, 'partial', target.root, target.root / 'catalog.sqlite3',
                                                target.root / 'archive', original.manifest_sha256, False, ())
                        control.write(key + '/restore-partial.json',
                                      dict(request_hash=digest(request), result=encode(result)))
                        raise ProtectionError(getattr(error, 'code', 'PROTECTION_RESTORE_FAILED')) from error

    def _restore_status(self, control, actor, project_id, command_id, request):
        from project_management.app.domain.protection import TargetApproval
        approval = TargetApproval(**{**request['approval'],
                                    'canonical_path': Path(request['approval']['canonical_path'])})
        record = self._approval(control, actor, project_id, approval, purpose='restore')
        with NativeTree(approval.canonical_path, protected=True) as target:
            if target.owner.identity != record['binding']['target_identity']:
                raise ProtectionError('PROTECTION_TARGET_CHANGED')
        for name in ('restored', 'restore-partial'):
            path = 'commands/' + command_id + '/' + name + '.json'
            if control.exists(path):
                value = control.read(path)
                if set(value) != {'request_hash', 'result'} or value['request_hash'] != digest(request):
                    raise ProtectionError('PROTECTION_RECORD_INVALID')
                row = value['result']
                if set(row) != {field.name for field in fields(RestoreReceipt)} or row['activation_performed'] is not False:
                    raise ProtectionError('PROTECTION_RECORD_INVALID')
                result = RestoreReceipt(**{
                    **row, 'root': Path(row['root']), 'catalog_path': Path(row['catalog_path']),
                    'archive_root': Path(row['archive_root']),
                    'changed_metadata': tuple(MetadataChange(**item) for item in row['changed_metadata']),
                })
                if (result.command_id != command_id or result.root != approval.canonical_path
                        or result.catalog_path != result.root / 'catalog.sqlite3'
                        or result.archive_root != result.root / 'archive'
                        or result.manifest_sha256 != request['source']['manifest_sha256']):
                    raise ProtectionError('PROTECTION_RECORD_INVALID')
                return result
        raise ProtectionError('PROTECTION_IO_UNKNOWN')

    def audit_restored_material(self, actor, project_id, *, restore_command_id):
        self._actor(actor, project_id)
        identifier(restore_command_id)
        with self.open_restored_catalog(actor, project_id, restore_command_id=restore_command_id) as result:
            scope = require_scope(actor, project_id, result.archive_root)
            self.readback(result.root, scope.request, scope.material['manifest'], scope.archive_bytes, scope.budget)
            return MaterialAudit('verified_custody', scope.catalog_metadata['rows_sha256'],
                                 scope.material['member_sha256'], False)
