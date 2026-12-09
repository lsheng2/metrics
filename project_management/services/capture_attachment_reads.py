"""Binary page capability, including legacy read_page; hashes never confer rights."""

from contextlib import contextmanager
from project_management.app.domain.attachment_grants import AttachmentEvidence
from project_management.app.domain.capture_values import canonical_bytes, decode_json
from project_management.app.domain.captures import ArchiveError, SourceChainKey
from project_management.app.domain.input_grants import InputGrantError
from project_management.services.capture_attachment_index import (
    require_snapshot_metadata, validate_entry, validate_index,
)
from project_management.storage.paths import read_bytes


class AttachmentReads:
    def _attachment_index(self, repository, manifest):
        prefix = f'captures/{manifest.intent.capture_id}'
        admitted = decode_json(repository.read_file(prefix + '/admission.json'))
        binding = admitted.get('attachment_binding')
        intents = decode_json(repository.read_file(prefix + '/page-intents.json'))
        files = repository.list_files(prefix)
        sidecar = prefix + '/attachments.json'
        pending = self._pending(manifest.intent)
        original = decode_json(read_bytes(pending.root, 'intent.json')) if pending.root.exists() else None
        selected = (binding is not None or sidecar in files
                    or any(row.get('role') == 'attachment_binary' for row in intents)
                    or (original is not None and original.get('attachment_binding') is not None))
        if not selected:
            return None
        if binding is None or sidecar not in files or original != admitted:
            raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
        if (canonical_bytes(pending.page_intents()) != canonical_bytes(intents)
                or {row.page_id: row for row in pending.pages()}
                != {row.page_id: row for row in manifest.pages}):
            raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
        value = decode_json(repository.read_file(sidecar))
        grant = validate_index(manifest.intent, value, binding)
        pages = [row for row in manifest.pages if row.page_id == binding['page_id']]
        if len(pages) != len(value['entries']) or (manifest.complete and not pages):
            raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
        for entry in value['entries']:
            validate_entry(manifest.intent, binding, grant, entry, manifest.membership,
                           manifest.snapshots, manifest.pages, intents)
            if entry['complete'] != manifest.complete or entry['failure_code'] != manifest.failure_code:
                raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
        return binding, value, grant

    @contextmanager
    def _attachment_read_boundary(self, actor, project_id, stage_id, repository, manifest, page_id):
        record = self._attachment_index(repository, manifest)
        if record is None or page_id != record[0]['page_id']:
            yield
            return
        authority = getattr(self, '_summary_authority', None)
        if authority is None:
            raise InputGrantError('INPUT_GRANT_REQUIRED')
        binding, value, grant = record
        key = SourceChainKey(grant.provider_id, grant.endpoint_id, grant.parent_stable_id,
                             grant.principal_id, grant.stage_definition_hash)

        def recheck():
            authority.require_current_attachment(
                actor, project_id, stage_id, grant_id=grant.grant_id, expected_revision=grant.revision,
                parent_source_key=key, attachment_id=grant.attachment_id, metadata_sha256=grant.metadata_sha256,
            )
            if grant not in authority.attachment_history(actor, project_id, grant.grant_id):
                raise ArchiveError('ARCHIVE_MANIFEST_INVALID')

        with authority._authority_boundary(actor, project_id):
            recheck()
            if not manifest.complete or not value['entries'] or not value['entries'][0]['complete']:
                raise InputGrantError('INPUT_ATTACHMENT_INCOMPLETE')
            snapshot = self.read_snapshot(actor, project_id, stage_id, manifest.intent.capture_id, key)
            require_snapshot_metadata(snapshot, grant)
            yield
            recheck()

    def _read_attachment_evidence(self, actor, project_id, stage_id, capture_id, grant):
        repository = self._read_repository(actor, project_id, stage_id)
        manifest = self._read_manifest(repository, capture_id)
        record = self._attachment_index(repository, manifest)
        if record is None or record[2] != grant:
            raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
        if not manifest.complete or not record[1]['entries']:
            raise InputGrantError('INPUT_ATTACHMENT_INCOMPLETE')
        page_id = record[0]['page_id']
        payload = self.read_page(actor, project_id, stage_id, capture_id, page_id)
        page = next(row for row in manifest.pages if row.page_id == page_id)
        key = SourceChainKey(grant.provider_id, grant.endpoint_id, grant.parent_stable_id,
                             grant.principal_id, grant.stage_definition_hash)
        return AttachmentEvidence(grant.grant_id, grant.revision, capture_id, key, grant.metadata, page, payload)


def read_attachment(self, actor, project_id, stage_id, capture_id, *, grant_id, expected_revision):
    with self._authority_boundary(actor, project_id):
        grant = self.attachment_repository.current(actor, project_id, grant_id)
        key = SourceChainKey(grant.provider_id, grant.endpoint_id, grant.parent_stable_id,
                             grant.principal_id, grant.stage_definition_hash)
        self.require_current_attachment(
            actor, project_id, stage_id, grant_id=grant_id, expected_revision=expected_revision,
            parent_source_key=key, attachment_id=grant.attachment_id, metadata_sha256=grant.metadata_sha256,
        )
        return self.archive._read_attachment_evidence(actor, project_id, stage_id, capture_id, grant)
