"""Local observed attachment authority; no credentials or binary transport."""

from uuid import uuid4

from project_management.app.domain.attachment_grants import (
    AttachmentGrant, AttachmentGrantRequest, explicit_id, observed_metadata,
)
from project_management.app.domain.capture_values import content_hash
from project_management.app.domain.captures import SourceChainKey
from project_management.app.domain.contracts import ProjectError
from project_management.app.domain.input_grants import InputGrantError


def _revision(value):
    if type(value) is not int or value < 0:
        raise InputGrantError('INPUT_GRANT_REVISION_CONFLICT')


def _latest(service, actor, project_id, stage_id):
    after, latest = None, None
    while True:
        page = service.archive.list_capture_metadata(actor, project_id, stage_id, after=after)
        if page.items:
            latest = page.items[-1].receipt.capture_id
        after = page.next_cursor
        if after is None:
            return latest


def _observation(service, actor, project_id, stage_id, parent_id, *, evidence=None, complete=False):
    stage, endpoint = service._stage(actor, project_id, stage_id)
    if not explicit_id(parent_id):
        raise InputGrantError('INPUT_GRANT_TARGET_INVALID')
    if complete and (type(evidence) is not str or not evidence):
        raise InputGrantError('INPUT_GRANT_TARGET_INVALID')
    capture_id = _latest(service, actor, project_id, stage_id)
    if capture_id is None or (evidence is not None and evidence != capture_id):
        raise InputGrantError('INPUT_GRANT_RELATION_CHANGED')
    manifest = service.archive.read_capture(actor, project_id, stage_id, capture_id)
    if manifest.failure_code == 'INPUT_GRANT_RELATION_CHANGED':
        raise InputGrantError('INPUT_GRANT_RELATION_CHANGED')
    source = manifest.intent.source
    if (manifest.intent.project_id != str(project_id) or manifest.intent.stage_id != str(stage_id)
            or source.provider_id != 'jira' or source.endpoint_id != endpoint
            or source.endpoint_url != stage.descriptor.endpoint or source.rule_hash != stage.definition_hash):
        raise InputGrantError('INPUT_GRANT_SCOPE_MISMATCH')
    resolution = service.archive.read_source_resolution(actor, project_id, stage_id)
    if resolution is None or (
        resolution.provider_id, resolution.endpoint_id, resolution.principal_id, resolution.original_rule_hash
    ) != (source.provider_id, source.endpoint_id, source.principal_id, source.rule_hash):
        raise ProjectError('SOURCE_CHANGED')
    identity = (source.provider_id, source.endpoint_id, parent_id)
    parent = next((row for row in manifest.snapshots if (
        row.identity.provider_id, row.identity.endpoint_id, row.identity.stable_id
    ) == identity), None)
    if parent is None or not any(
        (row.provider_id, row.endpoint_id, row.stable_id) == identity for row in manifest.membership.items
    ):
        raise InputGrantError('INPUT_GRANT_TARGET_INVALID')
    if ((complete and not manifest.complete) or manifest.membership.coverage.state != 'complete'):
        raise InputGrantError('INPUT_GRANT_RELATION_CHANGED')
    key = SourceChainKey(*identity, source.principal_id, source.rule_hash)
    snapshot = service.archive.read_snapshot(actor, project_id, stage_id, capture_id, key)
    if (not snapshot.consistent
            or any(getattr(snapshot.coverage, part).state != 'complete'
                   for part in ('facts', 'comments', 'history'))
            or snapshot.coverage.attachments.reason_code != 'BODY_NOT_REQUESTED'):
        raise InputGrantError('INPUT_GRANT_RELATION_CHANGED')
    raw = snapshot.facts.get('attachment')
    if not isinstance(raw, (list, tuple)):
        raise InputGrantError('INPUT_GRANT_TARGET_INVALID')
    values = tuple(observed_metadata(row) for row in raw)
    if (len({row.attachment_id for row in values}) != len(values)
            or dict(snapshot.attachments_by_id) != {row['id']: row for row in raw}):
        raise InputGrantError('INPUT_GRANT_TARGET_INVALID')
    return stage, manifest, parent, values


def list_attachments(self, actor, project_id, stage_id, *, evidence_capture_id, parent_stable_id):
    with self._authority_boundary(actor, project_id):
        return _observation(self, actor, project_id, stage_id, parent_stable_id,
                            evidence=evidence_capture_id, complete=True)[3]


def grant_attachment(self, actor, project_id, stage_id, request, *, expected_project_revision):
    if not isinstance(request, AttachmentGrantRequest):
        raise InputGrantError('INPUT_GRANT_TARGET_INVALID')
    _revision(expected_project_revision)
    digest = self._command(request.request_id, (
        'grant-attachment', str(project_id), str(stage_id), request, expected_project_revision,
    ))
    replay = self.attachment_repository.replay(actor, project_id, request.request_id, digest)
    if replay is not None:
        return replay
    # Owner/provider refusal precedes metadata validation and any archive work.
    self._stage(actor, project_id, stage_id)
    if not explicit_id(request.attachment_id):
        raise InputGrantError('INPUT_GRANT_TARGET_INVALID')
    stage, manifest, parent, values = _observation(
        self, actor, project_id, stage_id, request.parent_stable_id,
        evidence=request.evidence_capture_id, complete=True,
    )
    metadata = next((row for row in values if row.attachment_id == request.attachment_id), None)
    if metadata is None:
        raise InputGrantError('INPUT_GRANT_TARGET_INVALID')
    source = manifest.intent.source
    value = AttachmentGrant(
        str(uuid4()), 1, 'active', str(project_id), str(stage_id), actor.subject,
        stage.selection.profile_id, source.provider_id, source.endpoint_id, source.principal_id,
        source.rule_hash, request.parent_stable_id, request.attachment_id, request.evidence_capture_id,
        parent.source_hash, metadata, content_hash(metadata), request.request_id, None, '',
    )

    def recheck():
        current = _observation(self, actor, project_id, stage_id, request.parent_stable_id,
                               evidence=request.evidence_capture_id, complete=True)
        if current != (stage, manifest, parent, values):
            raise InputGrantError('INPUT_GRANT_RELATION_CHANGED')

    return self.attachment_repository.create(
        actor, value, digest, expected_project_revision=expected_project_revision, recheck=recheck,
    )


def revoke_attachment(self, actor, project_id, grant_id, *, request_id, expected_revision,
                      expected_project_revision):
    _revision(expected_revision)
    _revision(expected_project_revision)
    digest = self._command(request_id, (
        'revoke-attachment', str(project_id), str(grant_id), request_id,
        expected_revision, expected_project_revision,
    ))
    return self.attachment_repository.revoke(
        actor, project_id, grant_id, request_id=request_id, command_hash=digest,
        expected_revision=expected_revision, expected_project_revision=expected_project_revision,
    )


def attachment_history(self, actor, project_id, grant_id):
    return self.attachment_repository.history(actor, project_id, grant_id)


def require_current_attachment(self, actor, project_id, stage_id, *, grant_id, expected_revision,
                               parent_source_key, attachment_id, metadata_sha256):
    grant = self.attachment_repository.current(actor, project_id, grant_id)
    if grant.state == 'revoked':
        raise InputGrantError('INPUT_GRANT_REVOKED')
    _revision(expected_revision)
    if expected_revision != grant.revision:
        raise InputGrantError('INPUT_GRANT_REVISION_CONFLICT')
    key = SourceChainKey(grant.provider_id, grant.endpoint_id, grant.parent_stable_id,
                         grant.principal_id, grant.stage_definition_hash)
    if (grant.stage_id != str(stage_id) or grant.owner_subject != actor.subject
            or key != parent_source_key or attachment_id != grant.attachment_id
            or metadata_sha256 != grant.metadata_sha256):
        raise InputGrantError('INPUT_GRANT_SCOPE_MISMATCH')
    self._require_retained_resolution(actor, project_id, stage_id, grant)
    try:
        stage, manifest, _, values = _observation(self, actor, project_id, stage_id, grant.parent_stable_id)
    except InputGrantError as error:
        if error.code == 'INPUT_GRANT_TARGET_INVALID':
            raise InputGrantError('INPUT_GRANT_RELATION_CHANGED') from None
        raise
    if (stage.selection.profile_id != grant.profile_id or stage.definition_hash != grant.stage_definition_hash
            or manifest.intent.source.principal_id != grant.principal_id):
        raise InputGrantError('INPUT_GRANT_SCOPE_MISMATCH')
    current = next((row for row in values if row.attachment_id == attachment_id), None)
    if current != grant.metadata or content_hash(current) != metadata_sha256:
        raise InputGrantError('INPUT_GRANT_RELATION_CHANGED')
