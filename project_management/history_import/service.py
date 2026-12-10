from datetime import UTC, datetime, timedelta
from functools import wraps
from pathlib import Path

from django.db import DatabaseError

from project_management.app.domain.captures import ArchiveError
from project_management.app.domain.history_import import HistoryImportError, HistorySourceBinding
from project_management.app.domain.history_import_values import (
    canonical_bytes, content_hash, decode_json, identifier, json_value, plan_from, require,
    timestamp, validate_selection,
)
from project_management.out.history_import import HistoryImportRepository
from project_management.storage.admission import admit, finalize_growth
from project_management.storage.objects import ObjectStore
from .authority import current, owned
from .native import NativeHistoryReader
from . import retained


def boundary(write=False):
    def decorate(method):
        @wraps(method)
        def guarded(self, actor, project_id, stage_id, *args, **kwargs):
            try:
                from project_management.storage.readonly_catalog import is_readonly_catalog
                if is_readonly_catalog():
                    from .protection_read import require_history_scope
                    require_history_scope(self, actor, project_id)
                owned(self, actor, project_id, stage_id,
                      code='IMPORT_PLAN_CHANGED' if write else 'IMPORT_SOURCE_UNAUTHORIZED')
                return method(self, actor, project_id, stage_id, *args, **kwargs)
            except ArchiveError as error:
                code = ('IMPORT_STORAGE_UNAVAILABLE' if write and error.code in {
                    'ARCHIVE_STORAGE_UNAVAILABLE', 'ARCHIVE_GIT_FAILED', 'ARCHIVE_BUSY',
                } else 'IMPORT_SOURCE_INVALID')
                if error.code == 'ARCHIVE_CHAIN_CONFLICT':
                    code = 'IMPORT_PLAN_CHANGED'
                if error.code == 'ARCHIVE_QUOTA_EXCEEDED':
                    code = 'IMPORT_LIMIT'
                raise HistoryImportError(code) from None
            except (OSError, DatabaseError):
                raise HistoryImportError('IMPORT_STORAGE_UNAVAILABLE') from None
            except (KeyError, TypeError, ValueError, UnicodeError, RecursionError):
                raise HistoryImportError('IMPORT_SOURCE_INVALID') from None
        return guarded
    return decorate


class HistoryImportService:
    def __init__(self, project_api, archive, *, source_bindings=(), profile_registry):
        self.project_api, self.archive = project_api, archive
        self.profile_registry = profile_registry
        self.repository = HistoryImportRepository()
        self.bindings = {}
        for binding in source_bindings:
            require(isinstance(binding, HistorySourceBinding))
            identifier(binding.source_id)
            identifier(binding.source_workspace_id)
            require(binding.source_id not in self.bindings and Path(binding.root).is_absolute())
            self.bindings[binding.source_id] = binding

    def _reader(self, selection, deadline=None):
        validate_selection(selection)
        require(selection.source_id in self.bindings)
        return NativeHistoryReader(self.bindings[selection.source_id], selection, deadline=deadline,
                                   max_bytes=min(256 * 1024**2, self.archive.config.limits.max_capture_bytes))

    @boundary()
    def preview(self, actor, project_id, stage_id, selection, *, expected_project_revision):
        project, stage, _, binding, ids = current(self, actor, project_id, stage_id, writing=True)
        require(type(expected_project_revision) is int and binding['project_revision'] == expected_project_revision,
                'IMPORT_PLAN_CHANGED')
        reader = self._reader(selection)
        inventory = reader.inspect()
        now = datetime.now(UTC)
        rejected = tuple(sorted(set(inventory['issue_ids']) - set(ids)))
        body = {
            'schema_version': 1, 'actor_subject': actor.subject, 'project_id': str(project_id),
            'stage_id': str(stage_id),
            **binding, 'source': selection, **inventory,
            'eligible_ids': tuple(sorted(set(inventory['issue_ids']) & set(ids))), 'rejected_ids': rejected,
            'created_at': now.isoformat(), 'expires_at': (now + timedelta(minutes=10)).isoformat(),
            'can_import': not rejected, 'verification': 'historical_only',
        }
        plan_id = content_hash(body)
        payload = {**body, 'plan_id': plan_id}
        payload['plan_hash'] = content_hash(payload)
        require(len(canonical_bytes(payload)) <= 1024**2, 'IMPORT_LIMIT')
        plan = plan_from(json_value(payload))
        custody = {'source_workspace_id': reader.binding.source_workspace_id,
                   'source_root_identity_hash': inventory['source_root_identity_hash']}
        with self.repository.authority(actor, project_id, revision=binding['project_revision']):
            check = current(self, actor, project_id, stage_id, writing=True, code='IMPORT_PLAN_CHANGED')
            require(check[3] == binding, 'IMPORT_PLAN_CHANGED')
            reader.io.unchanged()
            self.repository.store_plan(plan, custody)
        return plan

    @boundary(write=True)
    def apply(self, actor, project_id, stage_id, plan_id, *, expected_plan_hash, request_id, deadline_at):
        require(type(request_id) is str and 0 < len(request_id) <= 160
                and all(33 <= ord(c) <= 126 for c in request_id), 'IMPORT_CONFLICT')
        command_hash = content_hash({
            'actor_subject': actor.subject, 'project_id': str(project_id), 'stage_id': str(stage_id),
            'plan_id': plan_id, 'plan_hash': expected_plan_hash,
        })
        command = self.repository.command(actor, project_id, stage_id, request_id)
        if command is not None:
            require(command.command_hash == command_hash, 'IMPORT_CONFLICT')
            with self.repository.authority(actor, project_id):
                receipt = self._replay(actor, project_id, stage_id, command)
            if receipt is not None:
                return receipt
        plan, custody = self.repository.plan(actor, project_id, stage_id, plan_id)
        require(plan.plan_hash == expected_plan_hash, 'IMPORT_PLAN_CHANGED')
        require(plan.can_import, 'IMPORT_SOURCE_UNAUTHORIZED')
        now = datetime.now(UTC)
        require(now < timestamp(plan.expires_at) or command is not None, 'IMPORT_PLAN_EXPIRED')
        if command is None:
            require(isinstance(deadline_at, datetime) and deadline_at.tzinfo is not None, 'IMPORT_LIMIT')
            require(now < deadline_at <= now + timedelta(seconds=120), 'IMPORT_LIMIT')
        deadline = command.deadline_at if command else deadline_at
        require(now < deadline, 'IMPORT_LIMIT')
        target = current(self, actor, project_id, stage_id, writing=True, code='IMPORT_PLAN_CHANGED')
        self._match(plan, target)
        reader = self._reader(plan.source, deadline)
        inventory = reader.inspect()
        require(all(json_value(getattr(plan, k)) == json_value(v) for k, v in inventory.items()),
                'IMPORT_PLAN_CHANGED')
        require(custody['source_workspace_id'] == reader.binding.source_workspace_id
                and custody['source_root_identity_hash'] == reader.io.identity_hash, 'IMPORT_PLAN_CHANGED')
        import_id = content_hash(['pm-history-import-v1', str(project_id), str(stage_id), request_id, plan.plan_hash])
        if command is None:
            command = self.repository.accept(actor, plan, request_id, command_hash, import_id, now, deadline)
        # A concurrent same-key acceptance may have won after our initial read.
        # Its persisted deadline, not this caller's later budget, owns copying.
        reader.io.deadline = min(reader.io.deadline, command.deadline_at)
        return self._publish(actor, plan, custody, command, reader, target)

    def _match(self, plan, target):
        require(all(getattr(plan, key) == value for key, value in target[3].items()), 'IMPORT_PLAN_CHANGED')

    def _replay(self, actor, project_id, stage_id, command):
        target = current(self, actor, project_id, stage_id)
        path = retained.manifest_path(command.import_id)
        if path not in target[2].list_files('history_imports'):
            require(command.commit_id is None, 'IMPORT_NOT_FOUND')
            return None
        receipt, _, manifest, _ = retained.load(self, actor, project_id, stage_id, command.import_id, target)
        require(manifest['command_hash'] == command.command_hash
                and receipt.plan_id == command.plan_id and receipt.request_id == command.request_id)
        require(receipt.accepted_at == command.accepted_at.isoformat()
                and receipt.deadline_at == command.deadline_at.isoformat())
        self.repository.reconcile(command, receipt)
        return receipt

    def _publish(self, actor, plan, custody, command, reader, target):
        with self.archive._locks(target[0], target[1]):
            with self.repository.authority(actor, plan.project_id, revision=plan.project_revision):
                replay = self._replay(actor, plan.project_id, plan.stage_id, command)
                if replay:
                    return replay
                target = current(self, actor, plan.project_id, plan.stage_id, writing=True, code='IMPORT_PLAN_CHANGED')
                self._match(plan, target)
                repo = target[2]
                limits = self.archive.config.limits
                admit(self.archive.config.root, repo.stage_root,
                      repo.runtime / 'history_imports' / command.import_id, limits,
                      finalize_growth(len(plan.files) + 1, sum(f.size_bytes for f in plan.files)
                                      + len(canonical_bytes(plan))))
                objects = ObjectStore(repo.objects, limits.max_object_bytes)
                refs = []
                for file in plan.files:
                    reader.io.check_deadline()
                    refs.append(objects.put(reader.read_file(file), file.content_type, plan.plan_hash, file.file_id))
                reader.io.unchanged()
                self._match(plan, current(self, actor, plan.project_id, plan.stage_id,
                                          writing=True, code='IMPORT_PLAN_CHANGED'))
                reader.io.check_deadline()
                value = {
                    'schema_version': 1, 'import_id': command.import_id, 'request_id': command.request_id,
                    'command_hash': command.command_hash, 'plan': plan, 'objects': refs,
                    'source_workspace_id': custody['source_workspace_id'],
                    'accepted_at': command.accepted_at.isoformat(), 'deadline_at': command.deadline_at.isoformat(),
                    'imported_at': datetime.now(UTC).isoformat(),
                }
                raw = canonical_bytes(value)
                repo.append_record(command.import_id, 'history_imports',
                                   {retained.manifest_path(command.import_id): raw},
                                   expected_head=plan.target_archive_head, record_fingerprint=content_hash(value))
                return self._replay(actor, plan.project_id, plan.stage_id, command)

    @boundary()
    def get(self, actor, project_id, stage_id, import_id):
        with self.repository.authority(actor, project_id):
            return retained.load(self, actor, project_id, stage_id, import_id)[0]

    @boundary()
    def list(self, actor, project_id, stage_id, *, limit=50, after=None):
        with self.repository.authority(actor, project_id):
            return retained.listing(self, actor, project_id, stage_id, limit=limit, after=after)

    @boundary()
    def item(self, actor, project_id, stage_id, import_id, item_id):
        with self.repository.authority(actor, project_id):
            return retained.item(self, actor, project_id, stage_id, import_id, item_id)

    @boundary()
    def read_file(self, actor, project_id, stage_id, import_id, file_id):
        with self.repository.authority(actor, project_id):
            return retained.read_file(self, actor, project_id, stage_id, import_id, file_id)
