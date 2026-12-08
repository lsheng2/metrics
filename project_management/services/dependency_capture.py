"""Explicit single-hop reads; the normal capture population never includes them."""

from project_management.app.domain.captures import SourceChainKey
from project_management.app.domain.input_grants import DependencyRead, InputGrantError


class DependencyCapture:
    def __init__(self, service, context, reads):
        if service is None:
            raise InputGrantError('INPUT_GRANT_REQUIRED')
        self.service, self.context = service, context
        self.reads = tuple(reads)
        self.grants = []
        seen = set()
        for read in self.reads:
            if not isinstance(read, DependencyRead):
                raise InputGrantError('INPUT_GRANT_TARGET_INVALID')
            grant = service.repository.current(context.actor, context.project_id, read.grant_id)
            self._require(read, grant)
            if (read.parent_stable_id, read.target_stable_id) in seen:
                raise InputGrantError('INPUT_GRANT_SCOPE_MISMATCH')
            seen.add((read.parent_stable_id, read.target_stable_id))
            self.grants.append(grant)

    def _require(self, read, grant, source=None):
        key = SourceChainKey(
            source.provider_id if source else grant.provider_id,
            source.endpoint_id if source else grant.endpoint_id,
            read.parent_stable_id,
            source.principal_id if source else grant.principal_id,
            source.rule_hash if source else grant.stage_definition_hash,
        )
        self.service.require_current_dependency(
            self.context.actor, self.context.project_id, self.context.stage_id,
            grant_id=read.grant_id, expected_revision=read.expected_revision,
            parent_source_key=key, target_stable_id=read.target_stable_id,
        )

    def recheck(self, source):
        for read, grant in zip(self.reads, self.grants):
            self._require(read, grant, source)

    def capture(self, access, archive, intent, lease, membership):
        self.recheck(lease.source_identity)
        for read, grant in zip(self.reads, self.grants):
            parent = next((row for row in membership.members
                           if row.identity.stable_id == read.parent_stable_id), None)
            if parent is None:
                raise InputGrantError('INPUT_GRANT_SCOPE_MISMATCH')
            result = access.capture_dependency(
                lease, grant_id=read.grant_id, expected_revision=read.expected_revision,
                parent_marker=parent, target_stable_id=read.target_stable_id,
            )
            self.recheck(lease.source_identity)
            if result.snapshot is not None:
                archive.append_dependency(self.context.actor, intent, grant, result.snapshot)
            if (result.snapshot is None or not result.snapshot.consistent or result.failures
                    or any(getattr(result.coverage, part).state != 'complete'
                           for part in intent.required_parts)):
                return next(iter(result.failures), 'INPUT_DEPENDENCY_INCOMPLETE')
        return None
