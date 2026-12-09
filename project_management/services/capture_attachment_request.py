"""Persist original local intent before provider work; interrupted attempts never redownload."""

from dataclasses import replace
from project_management.app.domain.capture_values import canonical_bytes, decode_json, stored_snapshot_from_mapping
from project_management.app.domain.captures import ArchiveError, CaptureReceipt
from project_management.app.domain.input_grants import InputGrantError
from project_management.storage.admission import admit, finalize_growth
from project_management.storage.paths import read_bytes, write_bytes


class AttachmentRequests:
    def begin_attachment_capture(self, context, reads, grant, required_parts):
        project, stage = self._stage_for_write(context.actor, context.project_id, context.stage_id)
        self._validate_root_before_lock()
        request = decode_json(canonical_bytes({
            'context': context, 'attachment_reads': reads, 'grant': grant, 'required_parts': required_parts,
        }))
        with self._locks(project, stage):
            repository = self.repository_factory.open(self.config, project, stage, context.actor.subject)
            repository.verify_identity()
            capture_path = f'attachment-captures/{context.capture_id}.json'
            request_path = f'attachment-requests/{context.request_id}.json'
            existed = False
            for path in (capture_path, request_path):
                if (repository.runtime / path).exists():
                    existed = True
                    if decode_json(read_bytes(repository.runtime, path)) != request:
                        raise ArchiveError('ARCHIVE_CAPTURE_CONFLICT')
            if existed:
                path = f'captures/{context.capture_id}/manifest.json'
                if path not in repository.list_files(f'captures/{context.capture_id}'):
                    raise InputGrantError('INPUT_ATTACHMENT_CAPTURE_UNCERTAIN')
                manifest = self._read_manifest(repository, context.capture_id)
                record = self._attachment_index(repository, manifest)
                if record is None or record[2] != grant:
                    raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
                receipt = self._receipt_from_manifest(repository, manifest)
                pending = self._pending(manifest.intent)
                if (pending.root / 'receipt.json').exists():
                    try:
                        value = decode_json(read_bytes(pending.root, 'receipt.json'))
                        saved = CaptureReceipt(**{**value, 'snapshots': tuple(
                            stored_snapshot_from_mapping(row) for row in value['snapshots'])})
                        if (saved.checkout_state not in ('current', 'stale')
                                or replace(saved, checkout_state=receipt.checkout_state) != receipt):
                            raise ValueError
                    except (KeyError, TypeError, ValueError):
                        raise ArchiveError('ARCHIVE_MANIFEST_INVALID') from None
                    return saved
                # A committed capture may have lost only its local receipt write.
                pending.write_receipt(receipt)
                return receipt
            payload = canonical_bytes(request)
            admit(self.config.root, repository.stage_root, repository.runtime, self.config.limits,
                  finalize_growth(2, 2 * len(payload)))
            for path in (capture_path, request_path):
                write_bytes(repository.runtime, path, payload, immutable=True)
        return None
