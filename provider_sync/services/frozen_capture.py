from bug_metrics.app.api.provider_connections import ConnectionError
from project_management.app.api import ProjectError
from project_management.app.api.capture_archive import SourceResolutionInput, WorkItemIdentity
from provider_sync.app.api.access_contracts import AccessError


class FrozenCaptureScope:
    def __init__(self, context, stage, connection_resolver, registry_loader):
        # Import at composition time: the owner API also composes provider access.
        from project_management.app.api.provider_lists import build_frozen_list_reader

        self.context = context
        self.stage = stage
        self.connection_resolver = connection_resolver
        self.registry_loader = registry_loader
        self.reader = build_frozen_list_reader()
        self.population = self._read()
        self.identities = tuple(
            WorkItemIdentity(row.provider_id, row.endpoint_id, row.stable_id, row.display_key or row.stable_id)
            for row in self.population.identities
        )
        if len(self.identities) > context.limits.max_members:
            raise AccessError('PROVIDER_RECORD_LIMIT')
        self.endpoint = self.check_profile()

    def _read(self):
        value = self.reader.read_population(
            self.context.actor, self.context.project_id, self.stage.selection.frozen_list_id,
        )
        if (value.metadata.stage_id != self.stage.id
                or value.metadata.project_id != self.context.project_id):
            raise ProjectError('SOURCE_CHANGED')
        return value

    def check_profile(self):
        profile = self.population.metadata.profile
        current = self.registry_loader().resolve_profile(profile.profile_id).profile
        if current is None:
            raise ProjectError('SOURCE_UNAVAILABLE')
        if current.provider_id != profile.provider_id:
            raise ProjectError('SOURCE_CHANGED')
        try:
            info = self.connection_resolver.describe_record(current)
        except ConnectionError:
            raise ProjectError('SOURCE_UNAVAILABLE') from None
        if (info.endpoint.endpoint_id != profile.endpoint_id
                or info.endpoint.base_url != profile.endpoint_url
                or (hasattr(self, 'endpoint') and info.endpoint != self.endpoint)):
            raise AccessError('PROVIDER_ENDPOINT_INVALID')
        return info.endpoint

    def recheck(self):
        if self._read() != self.population:
            raise ProjectError('SOURCE_CHANGED')
        self.check_profile()

    def resolve(self, principal):
        metadata = self.population.metadata
        if (principal.provider_id != metadata.profile.provider_id
                or principal.endpoint_id != metadata.profile.endpoint_id):
            raise AccessError('SOURCE_CHANGED')
        if metadata.principal_id is not None and metadata.principal_id != principal.principal_id:
            raise AccessError('PRINCIPAL_CHANGED')
        return SourceResolutionInput(
            self.stage.definition_hash, principal.provider_id, principal.endpoint_id,
            principal.principal_id, self.stage.descriptor.query, (), 'frozen-work-items-v1',
        )
