"""Explicit local project protection; finite immutable outcomes, no task engine."""
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pywintypes

from project_management.app.domain.protection import ProtectionError, ProtectionLimits, ProtectionReceipt, RetentionPreview
from project_management.services.protection_targets import ProtectionTargets
from project_management.services.protection_restore import ProtectionRestores
from project_management.storage.protection_control import ControlStore
from project_management.storage.protection_native import NativeTree
from project_management.storage.protection_capsule import Budget, capture, verify_material
from project_management.storage.protection_wire import digest, encode, identifier, raw, receipt_from


class ProtectionService(ProtectionRestores, ProtectionTargets):
    encode = staticmethod(encode)

    def __init__(self, *, project_api, archive, identity, quiescence, control_root, owner_subject, readback):
        self.project_api, self.archive = project_api, archive
        self.identity, self.quiescence = identity, quiescence
        self.owner_subject = owner_subject
        self.control = ControlStore(Path(control_root), owner_subject)
        self.readback = readback

    def resolve_approval(self, actor, project_id, *, approval_hash, purpose='backup'):
        self._actor(actor, project_id)
        identifier(approval_hash, hashed=True)
        from project_management.app.domain.protection import TargetApproval
        with self.control.acquire() as control:
            row = control.read('targets/' + approval_hash + '.json')['approval']
            approval = TargetApproval(**{**row, 'canonical_path': Path(row['canonical_path'])})
            self._approval(control, actor, project_id, approval, purpose=purpose)
            return approval

    def backup(self, actor, project_id, *, command_id, approval, limits):
        self._actor(actor, project_id)
        identifier(command_id)
        if not isinstance(limits, ProtectionLimits):
            raise ProtectionError('PROTECTION_LIMIT_INVALID')
        with self.control.acquire() as control:
            target_record = self._approval(control, actor, project_id, approval)
            key = 'commands/' + command_id
            if control.exists(key + '/request.json'):
                request = self._request(control, actor, project_id, command_id)
                if request['approval'] != encode(approval) or request['limits'] != encode(limits):
                    raise ProtectionError('PROTECTION_COMMAND_CONFLICT')
                return self._status(control, actor, project_id, command_id)
            self._owned_source(actor, project_id)
            if target_record['binding']['source']['identity'] != encode(self.identity):
                raise ProtectionError('PROTECTION_SOURCE_CHANGED')
            with NativeTree(approval.canonical_path, protected=True) as target:
                if target.owner.identity != target_record['binding']['target_identity']:
                    raise ProtectionError('PROTECTION_TARGET_CHANGED')
                if {path.name for path in target.root.iterdir()} - {'capsules', 'receipt.json', 'verified.json'}:
                    raise ProtectionError('PROTECTION_TARGET_CHANGED')
                if not target.empty():
                    raise ProtectionError('PROTECTION_TARGET_NOT_EMPTY')
                deadline = datetime.now(UTC) + timedelta(seconds=limits.timeout_seconds)
                with self.quiescence.acquire(actor, project_id, deadline) as guard:
                    source = {**target_record['binding']['source'],
                              'receiver_binding': getattr(guard, 'binding', None)}
                    request = dict(schema_version=1, command_id=command_id, project_id=str(project_id),
                                   actor_subject=actor.subject, approval=encode(approval),
                                   limits=encode(limits), deadline_at=encode(deadline), source=source)
                    return self._copy(actor, project_id, request, target, limits, deadline, control, key, guard)

    def _copy(self, actor, project_id, request, target, limits, deadline, control, key, guard):
        command_id = request['command_id']
        result = ProtectionReceipt(command_id, digest(request), 'prepared',
                                   target.root / 'capsules' / command_id, None, deadline, None)
        budget = Budget(limits, deadline)
        budget.charge(b' ' * 1024)  # Reserve one bounded terminal refusal, including its metadata.
        budget.charge(raw(request))
        control.write(key + '/request.json', request)
        try:
            self._outcome(control, key, result, budget)
            result = replace(result, state='copying')
            self._outcome(control, key, result, budget)
            manifest_hash = capture(self, actor, str(project_id), request, target, budget, guard)
            result = replace(result, state='copied', manifest_sha256=manifest_hash)
            self._outcome(control, key, result, budget)
            budget.write(target, 'receipt.json', raw(result))
            final_raw = raw(replace(result, state='verified'))
            budget.charge(final_raw)
            budget.charge(final_raw)
            # This immutable reservation prevents verification from gaining a new budget.
            budget.charge(b' ' * 256)
            control.write(key + '/usage.json', dict(bytes_reserved=budget.bytes, files_reserved=budget.files))
            return result
        except (ProtectionError, OSError, pywintypes.error) as error:
            failure = replace(result, state='partial', error_code=getattr(error, 'code', 'PROTECTION_IO_UNKNOWN'))
            control.write(key + '/partial.json', encode(failure))
            raise ProtectionError(failure.error_code) from None

    def _outcome(self, control, key, receipt, budget):
        budget.charge(raw(receipt))
        control.write(key + '/' + receipt.state + '.json', encode(receipt))

    def _request(self, control, actor, project_id, command_id):
        request = control.read('commands/' + command_id + '/request.json')
        if (set(request) != {'schema_version', 'command_id', 'project_id', 'actor_subject', 'approval',
                            'limits', 'deadline_at', 'source'}
                or type(request['schema_version']) is not int
                or request['actor_subject'] != actor.subject or request['project_id'] != str(project_id)
                or request['command_id'] != command_id or request['schema_version'] != 1):
            raise ProtectionError('PROTECTION_NOT_AUTHORIZED')
        return request

    def _status(self, control, actor, project_id, command_id):
        request = self._request(control, actor, project_id, command_id)
        if request['approval']['purpose'] == 'restore':
            return self._restore_status(control, actor, project_id, command_id, request)
        from project_management.app.domain.protection import TargetApproval
        approval = TargetApproval(**{**request['approval'],
                                    'canonical_path': Path(request['approval']['canonical_path'])})
        target_record = self._approval(control, actor, project_id, approval)
        with NativeTree(approval.canonical_path, protected=True) as target:
            if target.owner.identity != target_record['binding']['target_identity']:
                raise ProtectionError('PROTECTION_TARGET_CHANGED')
        for state in ('verified', 'failed', 'unknown', 'partial', 'copied', 'copying', 'prepared'):
            path = 'commands/' + command_id + '/' + state + '.json'
            if control.exists(path):
                receipt = receipt_from(control.read(path))
                if (receipt.request_hash != digest(request) or receipt.command_id != command_id
                        or receipt.capsule_path != approval.canonical_path / 'capsules' / command_id
                        or encode(receipt.deadline_at) != request['deadline_at'] or receipt.state != state):
                    raise ProtectionError('PROTECTION_RECORD_INVALID')
                # Holding CONTROL excludes a live synchronous writer. An abandoned
                # in-progress receipt is uncertainty, never permission for another copy.
                if state in ('prepared', 'copying'):
                    return replace(receipt, state='unknown', error_code='PROTECTION_IO_UNKNOWN')
                return receipt
        raise ProtectionError('PROTECTION_IO_UNKNOWN')

    def status(self, actor, project_id, *, command_id):
        self._actor(actor, project_id)
        identifier(command_id)
        with self.control.acquire() as control:
            return self._status(control, actor, project_id, command_id)

    def verify(self, actor, project_id, *, receipt):
        self._actor(actor, project_id)
        if not isinstance(receipt, ProtectionReceipt):
            raise ProtectionError('PROTECTION_RECEIPT_INVALID')
        identifier(receipt.command_id)
        with self.control.acquire() as control:
            stored = self._status(control, actor, project_id, receipt.command_id)
            if stored != receipt or stored.state not in ('copied', 'verified'):
                raise ProtectionError('PROTECTION_RECEIPT_INVALID')
            request = self._request(control, actor, project_id, receipt.command_id)
            bounds = ProtectionLimits(**request['limits'])
            usage = control.read('commands/' + stored.command_id + '/usage.json')
            if (set(usage) != {'bytes_reserved', 'files_reserved'}
                    or type(usage['bytes_reserved']) is not int or type(usage['files_reserved']) is not int
                    or not 0 < usage['bytes_reserved'] <= bounds.max_bytes
                    or not 0 < usage['files_reserved'] <= bounds.max_files):
                raise ProtectionError('PROTECTION_LIMIT_EXCEEDED')
            if stored.state == 'verified':
                # Observation may be later; it grants no fresh copy budget or source capture.
                # A fresh bounded read-only observation is not a copy/command deadline reset.
                check = Budget(bounds, datetime.now(UTC) + timedelta(seconds=bounds.timeout_seconds)).check
            else:
                check = Budget(bounds, stored.deadline_at).check
            with NativeTree(stored.capsule_path.parent.parent, protected=True) as target:
                approved = control.read('targets/' + request['approval']['approval_hash'] + '.json')
                if target.owner.identity != approved['binding']['target_identity']:
                    raise ProtectionError('PROTECTION_TARGET_CHANGED')
                verify_material(stored, request, check=check)
                if stored.state == 'verified':
                    return stored
                result = replace(stored, state='verified')
                # Publish durable verified last; a lost target write must not report success.
                target.write('verified.json', raw(result))
                control.write('commands/' + stored.command_id + '/verified.json', encode(result))
                return result

    def retention_preview(self, actor, project_id, *, receipt):
        self._actor(actor, project_id)
        verified = self.verify(actor, project_id, receipt=receipt)
        if verified.state != 'verified':
            raise ProtectionError('PROTECTION_RECEIPT_INVALID')
        return RetentionPreview(False, (), (
            'ORIGINALS_AND_UNFINISHED_EVIDENCE_RETAINED', 'DELETION_NOT_AUTHORIZED',
        ))
