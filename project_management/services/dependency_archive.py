"""Supplemental role in the existing capture commit/object store, never a source chain."""

from project_management.app.domain.capture_values import (
    canonical_bytes, content_hash, decode_json, decode_snapshot,
)
from project_management.app.domain.capture_validation import item_key, validate_snapshot
from project_management.app.domain.captures import ArchiveError
from project_management.app.domain.input_grants import InputGrant, InputGrantError
from project_management.storage.admission import admit, finalize_growth
from project_management.storage.paths import read_bytes, write_bytes


class DependencyArchive:
    def prepare_dependencies(self, actor, intent, input_value, grants):
        project, stage = self._validate_intent_for_write(actor, intent)
        value = decode_json(canonical_bytes({
            'schema_version': 1, 'role': 'supplemental', 'intent_hash': content_hash(intent),
            'input': input_value, 'grants': grants, 'snapshots': {},
        }))
        self._validate_dependency_index(intent, value)
        self._validate_root_before_lock()
        with self._locks(project, stage):
            pending = self._pending(intent)
            self._require_prepared(pending, intent)
            self._require_dependency_admission(intent, decode_json(read_bytes(pending.root, 'intent.json')))
            repository = self.repository_factory.open(self.config, project, stage, actor.subject)
            data = canonical_bytes(value)
            admit(self.config.root, repository.stage_root, pending.root, self.config.limits,
                  finalize_growth(1, len(data)))
            write_bytes(pending.root, 'dependency-intent.json', data, immutable=True)

    def _validate_dependency_index(self, intent, value):
        try:
            if (set(value) != {'schema_version', 'role', 'intent_hash', 'input', 'grants', 'snapshots'}
                    or value['schema_version'] != 1 or value['role'] != 'supplemental'
                    or value['intent_hash'] != content_hash(intent)
                    or content_hash(value['input']) != intent.original_input_hash):
                raise ValueError
            context = value['input']['context']
            if any(context[name] != getattr(intent, name)
                   for name in ('project_id', 'stage_id', 'capture_id', 'request_id')):
                raise ValueError
            if (context['deadline_at'] != intent.deadline_at.isoformat()
                    or value['input']['required_parts'] != list(intent.required_parts)):
                raise ValueError
            reads = value['input']['dependency_reads']
            grants = [InputGrant(**row) for row in value['grants']]
            if not reads or len(reads) != len(grants) or len({g.grant_id for g in grants}) != len(grants):
                raise ValueError
            for read, grant, payload in zip(reads, grants, value['grants']):
                if read != dict(grant_id=grant.grant_id, expected_revision=grant.revision,
                                parent_stable_id=grant.parent_stable_id, target_stable_id=grant.target_stable_id):
                    raise ValueError
                if (grant.state != 'active' or type(grant.revision) is not int or grant.revision < 1
                        or grant.project_id != intent.project_id or grant.stage_id != intent.stage_id
                        or grant.owner_subject != context['actor']['subject']
                        or (grant.provider_id, grant.endpoint_id, grant.principal_id, grant.stage_definition_hash)
                        != (intent.source.provider_id, intent.source.endpoint_id,
                            intent.source.principal_id, intent.source.rule_hash)
                        or content_hash({k: v for k, v in payload.items()
                                         if k != 'revision_hash'}) != grant.revision_hash):
                    raise ValueError
            if not isinstance(value['snapshots'], dict) or not set(value['snapshots']) <= {g.grant_id for g in grants}:
                raise ValueError
            return grants
        except (KeyError, TypeError, ValueError, AttributeError):
            raise ArchiveError('ARCHIVE_MANIFEST_INVALID') from None

    def append_dependency(self, actor, intent, grant, snapshot):
        project, stage = self._validate_intent_for_write(actor, intent)
        self._validate_deadline(intent)
        snapshot = decode_snapshot(canonical_bytes(snapshot))
        validate_snapshot(snapshot)
        self._validate_snapshot_identity(intent, snapshot)
        self._validate_root_before_lock()
        with self._locks(project, stage):
            pending = self._pending(intent)
            self._require_prepared(pending, intent)
            value = decode_json(read_bytes(pending.root, 'dependency-intent.json'))
            grants = self._validate_dependency_index(intent, value)
            if grant not in grants or snapshot.identity.stable_id != grant.target_stable_id:
                raise ArchiveError('ARCHIVE_IDENTITY_MISMATCH')
            self._validate_snapshot_pages(pending, snapshot)
            parent = next((row for row, _ in pending.snapshots()
                           if row.identity.stable_id == grant.parent_stable_id), None)
            if parent is None:
                raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
            data = canonical_bytes({
                'role': 'supplemental', 'grant_id': grant.grant_id,
                'grant_revision_hash': grant.revision_hash, 'intent_hash': content_hash(intent),
                'parent_source_hash': self._source_hash(parent),
                'source_hash': self._source_hash(snapshot), 'snapshot': snapshot,
            })
            if len(data) > self.config.limits.max_raw_page_bytes:
                raise ArchiveError('ARCHIVE_QUOTA_EXCEEDED')
            repository = self.repository_factory.open(self.config, project, stage, actor.subject)
            admit(self.config.root, repository.stage_root, pending.root, self.config.limits,
                  finalize_growth(1, len(data)))
            write_bytes(pending.root, f'dependencies/{grant.grant_id}.json', data, immutable=True)

    def _dependency_files(self, pending, intent, membership, snapshots, complete):
        admitted = decode_json(read_bytes(pending.root, 'intent.json'))
        selected = admitted.get('dependency_input_hash')
        if not (pending.root / 'dependency-intent.json').exists():
            if selected is not None or (pending.root / 'dependencies').exists():
                raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
            return {}
        self._require_dependency_admission(intent, admitted)
        value = decode_json(read_bytes(pending.root, 'dependency-intent.json'))
        grants = self._validate_dependency_index(intent, value)
        for grant in grants:
            path = pending.root / 'dependencies' / f'{grant.grant_id}.json'
            if not path.exists():
                if complete:
                    raise ArchiveError('ARCHIVE_COVERAGE_INCOMPLETE')
                continue
            entry = decode_json(read_bytes(pending.root, f'dependencies/{grant.grant_id}.json'))
            snapshot = self._validate_dependency_entry(intent, grant, entry, membership, snapshots)
            self._validate_snapshot_pages(pending, snapshot)
            if complete:
                self._require_complete_dependency(snapshot, intent)
                for page_id in snapshot.raw_page_ids:
                    page = decode_json(read_bytes(pending.root, f'pages/{page_id}/intent.json'))
                    if page.get('partial') or page.get('error_code'):
                        raise ArchiveError('ARCHIVE_COVERAGE_INCOMPLETE')
            value['snapshots'][grant.grant_id] = entry
        return {f'captures/{intent.capture_id}/supplemental.json': canonical_bytes(value)}

    def _require_dependency_admission(self, intent, admitted):
        if (admitted.get('intent_hash') != content_hash(intent)
                or admitted.get('dependency_input_hash') != intent.original_input_hash):
            raise ArchiveError('ARCHIVE_MANIFEST_INVALID')

    def _validate_dependency_entry(self, intent, grant, entry, membership, snapshots):
        try:
            snapshot = decode_snapshot(canonical_bytes(entry['snapshot']))
            self._validate_snapshot_identity(intent, snapshot)
            parent = next((ref for _, ref in snapshots if ref.identity.stable_id == grant.parent_stable_id), None)
            if (entry['role'] != 'supplemental' or entry['intent_hash'] != content_hash(intent)
                    or entry['grant_id'] != grant.grant_id or entry['grant_revision_hash'] != grant.revision_hash
                    or parent is None or entry['parent_source_hash'] != parent.source_hash
                    or entry['source_hash'] != self._source_hash(snapshot)
                    or snapshot.identity.stable_id != grant.target_stable_id
                    or any(item_key(row) == item_key(snapshot.identity) for row in membership.items)):
                raise ValueError
            return snapshot
        except (KeyError, TypeError, ValueError):
            raise ArchiveError('ARCHIVE_MANIFEST_INVALID') from None

    def _require_complete_dependency(self, snapshot, intent):
        if (not snapshot.consistent or not snapshot.raw_page_ids
                or any(getattr(snapshot.coverage, part).state != 'complete' for part in intent.required_parts)):
            raise InputGrantError('INPUT_DEPENDENCY_INCOMPLETE')

    def read_dependency_snapshot(self, actor, project_id, stage_id, capture_id, grant):
        repository = self._read_repository(actor, project_id, stage_id)
        manifest = self._read_manifest(repository, capture_id)
        if not manifest.complete:
            raise InputGrantError('INPUT_DEPENDENCY_INCOMPLETE')
        path = f'captures/{capture_id}/supplemental.json'
        if path not in repository.list_files(f'captures/{capture_id}'):
            raise InputGrantError('INPUT_DEPENDENCY_INCOMPLETE')
        value = decode_json(repository.read_file(path))
        self._require_dependency_admission(
            manifest.intent, decode_json(repository.read_file(f'captures/{capture_id}/admission.json')),
        )
        if grant not in self._validate_dependency_index(manifest.intent, value):
            raise InputGrantError('INPUT_DEPENDENCY_INCOMPLETE')
        entry = value['snapshots'].get(grant.grant_id)
        if entry is None:
            raise InputGrantError('INPUT_DEPENDENCY_INCOMPLETE')
        snapshot = self._validate_dependency_entry(
            manifest.intent, grant, entry, manifest.membership, [(None, ref) for ref in manifest.snapshots],
        )
        self._require_complete_dependency(snapshot, manifest.intent)
        page_intents = decode_json(repository.read_file(f'captures/{capture_id}/page-intents.json'))
        for page_id in snapshot.raw_page_ids:
            page = next((row for row in page_intents if row['page_id'] == page_id), None)
            if (page is None or page.get('intent_hash') != content_hash(manifest.intent)
                    or page.get('partial') or page.get('error_code')
                    or page.get('item') is None
                    or tuple(page['item'][key] for key in ('provider_id', 'endpoint_id', 'stable_id'))
                    != item_key(snapshot.identity)):
                raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
            self.read_page(actor, project_id, stage_id, capture_id, page_id)
        return snapshot
