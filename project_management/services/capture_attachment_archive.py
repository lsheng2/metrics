from project_management.app.domain.attachment_grants import AttachmentPageInput
from project_management.app.domain.capture_values import canonical_bytes, content_hash, decode_json
from project_management.app.domain.captures import ArchiveError, SourceChainKey
from project_management.services.capture_attachment_index import (
    index_from_binding, require_snapshot_metadata, validate_entry, validate_index,
)
from project_management.storage.paths import read_bytes


class AttachmentArchive:
    def _attachment_pages(self, pending, pages):
        binding = decode_json(read_bytes(pending.root, 'intent.json')).get('attachment_binding')
        if binding is None:
            return pages
        # Selected captures expose the designated binary diagnostic last, not a hash-order guess.
        return tuple(sorted(pages, key=lambda row: row.page_id == binding['page_id']))

    def append_attachment_page(self, actor, intent, page):
        if not isinstance(page, AttachmentPageInput):
            raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
        return self._append_page(actor, intent, page.raw, attachment=page)

    def _attachment_page_intent(self, pending, intent, page_intent, attachment):
        admitted = decode_json(read_bytes(pending.root, 'intent.json'))
        binding = admitted.get('attachment_binding')
        if attachment is None:
            if binding and page_intent['page_id'] == binding['page_id']:
                raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
            return page_intent
        if not binding or page_intent['page_id'] != binding['page_id']:
            raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
        grant = validate_index(intent, index_from_binding(intent, binding), binding)
        if (attachment.grant_id != grant.grant_id or attachment.grant_revision != grant.revision
                or attachment.attachment_id != grant.attachment_id
                or attachment.metadata_sha256 != grant.metadata_sha256):
            raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
        return {**page_intent, 'role': 'attachment_binary', 'grant_id': grant.grant_id,
                'grant_revision': grant.revision, 'metadata_sha256': grant.metadata_sha256}

    def _attachment_files(self, pending, intent, membership, snapshots, pages, complete, failure):
        binding = decode_json(read_bytes(pending.root, 'intent.json')).get('attachment_binding')
        if binding is None:
            return {}
        value = index_from_binding(intent, binding)
        grant = validate_index(intent, value, binding)
        page = next((row for row in pages if row.page_id == binding['page_id']), None)
        if page is not None:
            parent = next((ref for _, ref in snapshots if ref.identity.stable_id == grant.parent_stable_id), None)
            if parent is None:
                raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
            entry = decode_json(canonical_bytes({
                'role': 'attachment_binary', 'grant_id': grant.grant_id, 'grant_revision': grant.revision,
                'grant_revision_hash': grant.revision_hash, 'parent_stable_id': grant.parent_stable_id,
                'parent_source_key': SourceChainKey(grant.provider_id, grant.endpoint_id, grant.parent_stable_id,
                                                    grant.principal_id, grant.stage_definition_hash),
                'parent_source_hash': parent.source_hash, 'metadata': grant.metadata,
                'metadata_sha256': grant.metadata_sha256, 'page_id': page.page_id,
                'sha256': page.sha256, 'size_bytes': page.size_bytes, 'complete': complete,
                'failure_code': failure,
            }))
            entry['entry_sha256'] = content_hash(entry)
            validate_entry(intent, binding, grant, entry, membership, [ref for _, ref in snapshots],
                           pages, pending.page_intents())
            value['entries'] = [entry]
        if complete:
            if page is None:
                raise ArchiveError('ARCHIVE_COVERAGE_INCOMPLETE')
            raw = next(row for row in pending.page_intents() if row['page_id'] == page.page_id)
            if raw.get('partial') or raw.get('error_code'):
                raise ArchiveError('ARCHIVE_COVERAGE_INCOMPLETE')
            snapshot = next(row for row, _ in snapshots if row.identity.stable_id == grant.parent_stable_id)
            require_snapshot_metadata(snapshot, grant)
        return {f'captures/{intent.capture_id}/attachments.json': canonical_bytes(value)}
