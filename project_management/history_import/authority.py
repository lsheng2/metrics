"""Current PM/Jira target authority, independent of historical source provenance."""

from bug_metrics.app.api.provider_connections import ConnectionError, create_provider_connection_resolver
from project_management.app.domain.captures import ArchiveError
from project_management.app.domain.contracts import ProjectError
from project_management.app.domain.history_import import HistoryImportError
from project_management.app.domain.history_import_values import content_hash, require
from project_management.out.provider_lists import ProjectFrozenListReader


def owned(service, actor, project_id, stage_id, *, code='IMPORT_SOURCE_UNAUTHORIZED'):
    try:
        detail = service.project_api.get_project(actor, project_id)
    except (ValueError, KeyError, TypeError):
        # The existing repository checks ownership before decoding stored stages.
        # Invalid stored target definitions are drift, not malformed donor data.
        raise HistoryImportError(code) from None
    stage = next((s for s in detail.stages if s.id == str(stage_id)), None)
    if stage is None:
        raise ProjectError('PROJECT_NOT_FOUND')
    return detail.project, stage


def current(service, actor, project_id, stage_id, *, writing=False, code='IMPORT_SOURCE_UNAUTHORIZED'):
    project, stage = owned(service, actor, project_id, stage_id, code=code)
    try:
        require(not writing or not project.archived, code)
        require(stage.source_status == 'current' and stage.descriptor.provider_id == 'jira'
                and stage.selection.frozen_list_id is not None, code)
        registry = service.profile_registry
        profile = registry.resolve_profile(stage.selection.profile_id).profile
        require(profile is not None and profile.enabled and profile.provider_id == 'jira', code)
        info = create_provider_connection_resolver(profile_registry=registry).describe_profile(
            stage.selection.profile_id, expected_provider_id='jira')
        require(info.endpoint.base_url == stage.descriptor.endpoint, code)
        population = ProjectFrozenListReader().read_population(
            actor, project_id, stage.selection.frozen_list_id)
        require(population.metadata.stage_id == str(stage_id), code)
        require(population.metadata.profile.endpoint_id == info.endpoint.endpoint_id, code)
        repo = service.archive._read_repository(actor, project_id, stage_id)
        manifests = service.archive._manifests(repo)
        require(bool(manifests), code)
        latest = manifests[-1]
        source = latest.intent.source
        require(latest.complete and not latest.failure_code and latest.membership.coverage.state == 'complete', code)
        require((source.provider_id, source.endpoint_id, source.endpoint_url, source.rule_hash) ==
                ('jira', info.endpoint.endpoint_id, stage.descriptor.endpoint, stage.definition_hash), code)
        ids = tuple(sorted(i.stable_id for i in population.identities))
        require(tuple(sorted(i.stable_id for i in latest.membership.items)) == ids, code)
        require(tuple(sorted(i.identity.stable_id for i in latest.snapshots)) == ids, code)
        require(all((i.provider_id, i.endpoint_id) == ('jira', source.endpoint_id)
                    for i in latest.membership.items), code)
        binding = content_hash({
            'stage': stage.definition_hash, 'profile_id': profile.profile_id,
            'profile_version': profile.source_version_hash, 'mapping': profile.mapping_version_hash,
            'population': population.metadata.population_hash, 'source': source,
        })
        return project, stage, repo, {
            'project_revision': service.repository.revision(actor, project_id),
            'target_binding_hash': binding, 'target_capture_id': latest.intent.capture_id,
            'target_archive_head': repo.head(), 'membership_hash': content_hash(ids),
            'stage_definition_hash': stage.definition_hash,
        }, ids
    except ArchiveError as error:
        if error.code == 'ARCHIVE_STORAGE_UNAVAILABLE':
            raise HistoryImportError('IMPORT_STORAGE_UNAVAILABLE') from None
        raise HistoryImportError(code) from None
    except ConnectionError:
        raise HistoryImportError(code) from None
    except ProjectError as error:
        if error.code == 'PROJECT_NOT_FOUND' or isinstance(error, HistoryImportError):
            raise
        raise HistoryImportError(code) from None
