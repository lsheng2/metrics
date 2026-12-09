"""Same-lease primary identity and metadata authorize one internal binary target."""

from project_management.app.api.capture_archive import AttachmentMetadata, RawPageRef, SourceChainKey
from project_management.app.api.supplemental_inputs import InputGrantError
from provider_sync.app.api.access_contracts import AccessError, AttachmentObservation
from provider_sync.app.spi.capture import AttachmentBinaryTarget
from provider_sync.services.capture_session import fingerprint


def metadata(value):
    try:
        result = AttachmentMetadata(value['id'], value['filename'], value['size'],
                                    value['mimeType'], value['content'])
        if (type(result.attachment_id) is not str or type(result.size_bytes) is not int
                or result.size_bytes < 0):
            raise ValueError
        return result
    except (KeyError, TypeError, ValueError):
        raise InputGrantError('INPUT_GRANT_RELATION_CHANGED') from None


def capture_attachment(self, lease, *, grant_id, expected_revision, parent_marker, attachment_id):
    if lease not in self._leases:
        raise AccessError('INVALID_ARGUMENTS')
    lease._require_open()
    if self.grant_authority is None:
        raise AccessError('CAPABILITY_UNAVAILABLE')
    context, source = lease.context, lease.source_identity
    history = self.grant_authority.attachment_history(context.actor, context.project_id, grant_id)
    grant = history[-1]
    key = SourceChainKey(source.provider_id, source.endpoint_id, parent_marker.identity.stable_id,
                         source.principal_id, source.rule_hash)

    def recheck():
        self.grant_authority.require_current_attachment(
            context.actor, context.project_id, context.stage_id, grant_id=grant_id,
            expected_revision=expected_revision, parent_source_key=key,
            attachment_id=attachment_id, metadata_sha256=grant.metadata_sha256,
        )

    recheck()
    if (not lease._attached or lease._final or lease.membership is None
            or parent_marker not in lease.membership.members
            or getattr(lease, '_attachment_captured', False)):
        raise InputGrantError('INPUT_GRANT_SCOPE_MISMATCH')
    observation = lease._observations.get(parent_marker.identity.stable_id)
    snapshot = observation.snapshot if observation else None
    if snapshot is None or not snapshot.consistent or observation.failures:
        raise InputGrantError('INPUT_GRANT_RELATION_CHANGED')
    if metadata(snapshot.attachments_by_id.get(attachment_id)) != grant.metadata:
        raise InputGrantError('INPUT_GRANT_RELATION_CHANGED')
    if lease.session._sink is None or lease.session._sink.append_binary is None:
        raise AccessError('CAPABILITY_UNAVAILABLE')
    lease.session._dependency_guards.append(recheck)
    # Only this service-created target object is accepted by the session.
    selected = lease.session.get_json(
        '/rest/api/2/attachment/' + attachment_id, {}, item=parent_marker.identity,
        page_key=f'attachment-metadata:{attachment_id}',
    )
    current = metadata(selected.value)
    if current != grant.metadata or fingerprint({
        'attachment_id': current.attachment_id, 'filename': current.filename, 'size_bytes': current.size_bytes,
        'mime_type': current.mime_type, 'content_uri': current.content_uri,
    }) != grant.metadata_sha256:
        raise InputGrantError('INPUT_GRANT_RELATION_CHANGED')
    recheck()
    target = AttachmentBinaryTarget(grant.parent_stable_id, attachment_id, current.content_uri,
                                    current.size_bytes, current.mime_type, grant.metadata_sha256,
                                    grant.grant_id, grant.revision)
    lease._attachment_captured = True
    lease.session._binary_target = target
    captured = lease.session.get_binary(target, item=parent_marker.identity, page_key=f'attachment:{attachment_id}')
    after = lease.session.get_json(
        '/rest/api/2/issue/' + grant.parent_stable_id, {'fields': 'attachment'}, item=parent_marker.identity,
        page_key=f'attachment-parent-after:{attachment_id}',
    ).value
    rows = after.get('fields', {}).get('attachment')
    if (after.get('id') != grant.parent_stable_id or not isinstance(rows, list)
            or len([row for row in rows if isinstance(row, dict) and row.get('id') == attachment_id]) != 1):
        raise InputGrantError('INPUT_GRANT_RELATION_CHANGED')
    if metadata(next(row for row in rows if row.get('id') == attachment_id)) != current:
        raise InputGrantError('INPUT_GRANT_RELATION_CHANGED')
    recheck()
    return AttachmentObservation(current, RawPageRef(captured.raw_page_id, captured.sha256,
        captured.size_bytes, captured.content_type, captured.request_fingerprint), lease.usage)
