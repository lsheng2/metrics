from collections.abc import Mapping
from contextlib import contextmanager
from uuid import uuid4
import re
from django.db import transaction
from django.db.models import F

from bug_metrics.app.api.provider_connections import (
    ConnectionError, create_provider_connection_resolver,
)
from bug_metrics.app.api.provider_profile_registry import ProjectProviderProfileRegistry
from project_management.app.domain.capture_values import content_hash
from project_management.app.domain.captures import SourceChainKey
from project_management.app.domain.contracts import ProjectError
from project_management.app.domain.input_grants import (
    DependencyEvidence, InputGrant, InputGrantError, LinkedItemGrantRequest,
)
from project_management.models import Project
from project_management.out.input_grants import OrmInputGrantRepository
from project_management.out.attachment_grants import OrmAttachmentGrantRepository
from project_management.services.capture_attachment_reads import read_attachment
from project_management.services.capture_attachment_grants import (
    list_attachments, grant_attachment, revoke_attachment, attachment_history, require_current_attachment,
)
from project_management.services.input_summary_use import (
    grant_summary_use, revoke_summary_use, require_current_summary_use,
)


class SupplementalInputService:
    read_attachment = read_attachment
    list_attachments = list_attachments
    grant_attachment = grant_attachment
    revoke_attachment = revoke_attachment
    attachment_history = attachment_history
    require_current_attachment = require_current_attachment
    grant_summary_use = grant_summary_use
    revoke_summary_use = revoke_summary_use
    require_current_summary_use = require_current_summary_use

    def __init__(self, project_api, archive):
        self.project_api, self.archive = project_api, archive
        self.repository = OrmInputGrantRepository()
        self.attachment_repository = OrmAttachmentGrantRepository()
        archive._summary_authority = self

    def _stage(self, actor, project_id, stage_id):
        detail = self.project_api.get_project(actor, project_id)
        if detail.project.archived:
            raise ProjectError('PROJECT_ARCHIVED')
        stage = next((row for row in detail.stages if row.id == str(stage_id)), None)
        if stage is None:
            raise InputGrantError('INPUT_GRANT_SCOPE_MISMATCH')
        if stage.descriptor.provider_id != 'jira':
            raise InputGrantError('INPUT_PART_UNQUALIFIED')
        if stage.source_status == 'unavailable':
            raise ProjectError('SOURCE_UNAVAILABLE')
        if stage.source_status != 'current':
            raise ProjectError('SOURCE_CHANGED')
        # Frozen-list descriptors preserve provenance, not current profile eligibility.
        registry = ProjectProviderProfileRegistry.load_default()
        profile = registry.resolve_profile(stage.selection.profile_id).profile
        if profile is None or not profile.enabled:
            raise ProjectError('SOURCE_UNAVAILABLE')
        try:
            info = create_provider_connection_resolver(profile_registry=registry).describe_profile(
                stage.selection.profile_id, expected_provider_id='jira',
            )
        except ConnectionError:
            raise ProjectError('SOURCE_UNAVAILABLE') from None
        if info.endpoint.base_url != stage.descriptor.endpoint:
            raise ProjectError('SOURCE_CHANGED')
        return stage, info.endpoint.endpoint_id

    def _command(self, request_id, payload):
        if (type(request_id) is not str or not request_id or len(request_id) > 160
                or any(ord(char) < 33 or ord(char) > 126 for char in request_id)):
            raise InputGrantError('INPUT_GRANT_REVISION_CONFLICT')
        return content_hash(payload)

    def grant_linked_item(self, actor, project_id, stage_id, request, *, expected_project_revision):
        if not isinstance(request, LinkedItemGrantRequest):
            raise InputGrantError('INPUT_GRANT_TARGET_INVALID')
        digest = self._command(request.request_id, (
            'grant-linked-item', str(project_id), str(stage_id), request, expected_project_revision,
        ))
        replay = self.repository.replay(actor, project_id, request.request_id, digest)
        if replay is not None:
            return replay
        stage, endpoint_id = self._stage(actor, project_id, stage_id)
        for value in (request.parent_stable_id, request.target_stable_id):
            if type(value) is not str or not re.fullmatch(r'[1-9][0-9]{0,63}', value):
                raise InputGrantError('INPUT_GRANT_TARGET_INVALID')
        manifest = self.archive.read_capture(
            actor, project_id, stage_id, request.evidence_capture_id,
        )
        source = manifest.intent.source
        if (not manifest.complete or manifest.intent.project_id != str(project_id)
                or manifest.intent.stage_id != str(stage_id)
                or manifest.intent.capture_id != request.evidence_capture_id
                or source.provider_id != 'jira' or source.endpoint_id != endpoint_id
                or source.endpoint_url != stage.descriptor.endpoint
                or source.rule_hash != stage.definition_hash):
            raise InputGrantError('INPUT_GRANT_SCOPE_MISMATCH')
        parent = next((row for row in manifest.snapshots
                       if row.identity.stable_id == request.parent_stable_id
                       and row.identity.provider_id == source.provider_id
                       and row.identity.endpoint_id == source.endpoint_id), None)
        # Display keys can change between fixed-list approval and capture.
        if parent is None or not any(
            (item.provider_id, item.endpoint_id, item.stable_id)
            == (source.provider_id, source.endpoint_id, request.parent_stable_id)
            for item in manifest.membership.items
        ):
            raise InputGrantError('INPUT_GRANT_TARGET_INVALID')
        key = SourceChainKey(source.provider_id, source.endpoint_id, request.parent_stable_id,
                             source.principal_id, source.rule_hash)
        snapshot = self.archive.read_snapshot(
            actor, project_id, stage_id, request.evidence_capture_id, key,
        )
        observed = any(
            isinstance(link, Mapping) and isinstance(link.get(direction), Mapping)
            and link[direction].get('id') == request.target_stable_id
            for link in snapshot.dependencies_by_id.values()
            for direction in ('inwardIssue', 'outwardIssue')
        )
        if not snapshot.consistent or not observed:
            raise InputGrantError('INPUT_GRANT_TARGET_INVALID')
        value = InputGrant(
            str(uuid4()), 1, 'active', str(project_id), str(stage_id), actor.subject,
            stage.selection.profile_id, source.provider_id, source.endpoint_id, source.principal_id,
            source.rule_hash, request.parent_stable_id, request.target_stable_id,
            request.evidence_capture_id, parent.source_hash, request.request_id, None, '',
        )

        def recheck():
            if self._stage(actor, project_id, stage_id) != (stage, endpoint_id):
                raise ProjectError('SOURCE_CHANGED')

        return self.repository.create(
            actor, value, digest, expected_project_revision=expected_project_revision, recheck=recheck,
        )

    def revoke(self, actor, project_id, grant_id, *, request_id, expected_revision,
               expected_project_revision):
        digest = self._command(request_id, (
            'revoke', str(project_id), str(grant_id), request_id,
            expected_revision, expected_project_revision,
        ))
        return self.repository.revoke(
            actor, project_id, grant_id, request_id=request_id, command_hash=digest,
            expected_revision=expected_revision, expected_project_revision=expected_project_revision,
        )

    def history(self, actor, project_id, grant_id):
        return self.repository.history(actor, project_id, grant_id)

    @contextmanager
    def _authority_boundary(self, actor, project_id):
        # A no-change write takes the same project row lock as grant/revoke CAS,
        # including SQLite, where select_for_update alone does not serialize writes.
        with transaction.atomic():
            project = self.repository.owned(actor, project_id)
            if not Project.objects.filter(pk=project.pk, owner_subject=actor.subject).update(revision=F('revision')):
                raise ProjectError('PROJECT_NOT_FOUND')
            yield

    def read_dependency(self, actor, project_id, stage_id, capture_id, *, grant_id, expected_revision):
        with self._authority_boundary(actor, project_id):
            grant = self.repository.current(actor, project_id, grant_id)
            key = SourceChainKey(grant.provider_id, grant.endpoint_id, grant.parent_stable_id,
                                 grant.principal_id, grant.stage_definition_hash)
            self.require_current_dependency(
                actor, project_id, stage_id, grant_id=grant_id, expected_revision=expected_revision,
                parent_source_key=key, target_stable_id=grant.target_stable_id,
            )
            self._require_retained_resolution(actor, project_id, stage_id, grant)
            snapshot = self.archive.read_dependency_snapshot(actor, project_id, stage_id, capture_id, grant)
            self.require_current_dependency(
                actor, project_id, stage_id, grant_id=grant_id, expected_revision=expected_revision,
                parent_source_key=key, target_stable_id=grant.target_stable_id,
            )
            self._require_retained_resolution(actor, project_id, stage_id, grant)
            return DependencyEvidence(
                grant.grant_id, grant.revision,
                SourceChainKey(grant.provider_id, grant.endpoint_id, grant.target_stable_id,
                               grant.principal_id, grant.stage_definition_hash), snapshot,
            )

    def _require_retained_resolution(self, actor, project_id, stage_id, grant):
        source = self.archive.read_source_resolution(actor, project_id, stage_id)
        if source is None or (
            source.provider_id, source.endpoint_id, source.principal_id, source.original_rule_hash
        ) != (grant.provider_id, grant.endpoint_id, grant.principal_id, grant.stage_definition_hash):
            raise ProjectError('SOURCE_CHANGED')

    def require_current_dependency(self, actor, project_id, stage_id, *, grant_id,
                                   expected_revision, parent_source_key, target_stable_id):
        grant = self.repository.current(actor, project_id, grant_id)
        if grant.state == 'revoked':
            raise InputGrantError('INPUT_GRANT_REVOKED')
        if type(expected_revision) is not int or expected_revision != grant.revision:
            raise InputGrantError('INPUT_GRANT_REVISION_CONFLICT')
        expected_key = SourceChainKey(
            grant.provider_id, grant.endpoint_id, grant.parent_stable_id,
            grant.principal_id, grant.stage_definition_hash,
        )
        if (grant.stage_id != str(stage_id) or grant.owner_subject != actor.subject
                or expected_key != parent_source_key or grant.target_stable_id != target_stable_id):
            raise InputGrantError('INPUT_GRANT_SCOPE_MISMATCH')
        stage, endpoint_id = self._stage(actor, project_id, stage_id)
        if (stage.definition_hash != grant.stage_definition_hash
                or stage.selection.profile_id != grant.profile_id or endpoint_id != grant.endpoint_id):
            raise InputGrantError('INPUT_GRANT_SCOPE_MISMATCH')
