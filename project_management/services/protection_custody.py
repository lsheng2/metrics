"""Owner validators used for custody only; no current-use/read permission is granted."""
from project_management.app.domain.capture_values import decode_json
from project_management.app.domain.captures import ArchiveError, SourceChainKey
from project_management.services.capture_attachment_index import require_snapshot_metadata


def audit_capture(archive, actor, project_id, stage_id, manifest, budget):
    repository = archive._read_repository(actor, project_id, stage_id)
    record = archive._attachment_index(repository, manifest)
    if record is not None:
        binding, value, grant = record
        if grant not in archive._summary_authority.attachment_history(actor, project_id, grant.grant_id):
            raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
        key = SourceChainKey(grant.provider_id, grant.endpoint_id, grant.parent_stable_id,
                             grant.principal_id, grant.stage_definition_hash)
        snapshot = archive.read_snapshot(actor, project_id, stage_id, manifest.intent.capture_id, key)
        require_snapshot_metadata(snapshot, grant)
        admitted = decode_json(repository.read_file(f'captures/{manifest.intent.capture_id}/admission.json'))
        for entry in value['entries']:
            budget.check()
            page = next(row for row in manifest.pages if row.page_id == entry['page_id'])
            archive._require_raw_page_provenance(repository, manifest, admitted, page)
    prefix = f'captures/{manifest.intent.capture_id}'
    if prefix + '/supplemental.json' not in repository.list_files(prefix):
        return
    admitted = decode_json(repository.read_file(prefix + '/admission.json'))
    archive._require_dependency_admission(manifest.intent, admitted)
    value = decode_json(repository.read_file(prefix + '/supplemental.json'))
    grants = archive._validate_dependency_index(manifest.intent, value)
    from project_management.storage.paths import read_bytes
    pending = archive._pending(manifest.intent)
    if decode_json(read_bytes(pending.root, 'intent.json')) != admitted:
        raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
    for grant in grants:
        budget.check()
        if grant not in archive._summary_authority.repository.history(actor, project_id, grant.grant_id):
            raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
        entry = value['snapshots'].get(grant.grant_id)
        if entry is None:
            if manifest.complete:
                raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
            continue
        if entry != decode_json(read_bytes(pending.root, f'dependencies/{grant.grant_id}.json')):
            raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
        snapshot = archive._validate_dependency_entry(
            manifest.intent, grant, entry, manifest.membership, [(None, row) for row in manifest.snapshots])
        for page_id in snapshot.raw_page_ids:
            page = next((row for row in manifest.pages if row.page_id == page_id), None)
            if page is None:
                raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
            archive._require_raw_page_provenance(repository, manifest, admitted, page)
