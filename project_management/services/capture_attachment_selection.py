"""Selection admission only. Binary IO stays disabled until custody fences exist."""

from project_management.app.domain.attachment_grants import AttachmentRead
from project_management.app.domain.captures import SourceChainKey
from project_management.app.domain.input_grants import InputGrantError


def admit_attachment_selection(service, context, reads, dependency_reads):
    if not isinstance(reads, tuple) or len(reads) != 1 or dependency_reads:
        raise InputGrantError('INPUT_GRANT_SCOPE_MISMATCH')
    if service is None:
        raise InputGrantError('INPUT_GRANT_REQUIRED')
    read = reads[0]
    if not isinstance(read, AttachmentRead):
        raise InputGrantError('INPUT_GRANT_TARGET_INVALID')
    grant = service.attachment_repository.current(context.actor, context.project_id, read.grant_id)
    key = SourceChainKey(grant.provider_id, grant.endpoint_id, read.parent_stable_id,
                         grant.principal_id, grant.stage_definition_hash)
    service.require_current_attachment(
        context.actor, context.project_id, context.stage_id,
        grant_id=read.grant_id, expected_revision=read.expected_revision,
        parent_source_key=key, attachment_id=read.attachment_id, metadata_sha256=grant.metadata_sha256,
    )
    return grant
