"""Historical-only reads from a read-only catalog; no provider/principal remapping."""
import base64

from project_management.app.domain.history_import import HistoryImportPage
from project_management.app.domain.history_import_values import content_hash, decode_json, plan_from, require
from project_management.out.provider_lists import ProjectFrozenListReader
from .authority import owned
from project_management.app.domain.history_import import HistoryImportError
from project_management.app.domain.protection import ProtectionError
from project_management.storage.protection_read_scope import require_scope


def require_history_scope(service, actor, project_id):
    try:
        require_scope(actor, project_id, service.archive.config.root)
    except ProtectionError:
        raise HistoryImportError('IMPORT_SOURCE_UNAUTHORIZED') from None


def historical_target(service, actor, project_id, stage_id, import_id):
    require_history_scope(service, actor, project_id)
    project, stage = owned(service, actor, project_id, stage_id)
    require(stage.descriptor.provider_id == 'jira' and stage.selection.frozen_list_id is not None,
            'IMPORT_SOURCE_UNAUTHORIZED')
    population = ProjectFrozenListReader().read_population(actor, project_id, stage.selection.frozen_list_id)
    require(population.metadata.stage_id == str(stage_id), 'IMPORT_SOURCE_UNAUTHORIZED')
    repository = service.archive._read_repository(actor, project_id, stage_id)
    from .retained import manifest_path
    value = decode_json(repository.read_file(manifest_path(import_id)))
    plan = plan_from(value['plan'])
    stored, _ = service.repository.plan(actor, project_id, stage_id, plan.plan_id)
    require(stored == plan and plan.verification == 'historical_only', 'IMPORT_SOURCE_UNAUTHORIZED')
    capture = service.archive._read_manifest(repository, plan.target_capture_id)
    source = capture.intent.source
    require(capture.complete and not capture.failure_code and capture.membership.coverage.state == 'complete',
            'IMPORT_SOURCE_UNAUTHORIZED')
    require((source.provider_id, source.endpoint_id, source.endpoint_url, source.rule_hash) == (
        'jira', population.metadata.profile.endpoint_id, stage.descriptor.endpoint, stage.definition_hash),
        'IMPORT_SOURCE_UNAUTHORIZED')
    ids = tuple(sorted(item.stable_id for item in population.identities))
    require(tuple(sorted(item.stable_id for item in capture.membership.items)) == ids
            and tuple(sorted(item.identity.stable_id for item in capture.snapshots)) == ids,
            'IMPORT_SOURCE_UNAUTHORIZED')
    return project, stage, repository, {
        'project_revision': service.repository.revision(actor, project_id),
        # This is preserved historical plan provenance, expressly not current profile admission.
        'target_binding_hash': plan.target_binding_hash, 'target_capture_id': plan.target_capture_id,
        'target_archive_head': repository.head(), 'membership_hash': content_hash(ids),
        'stage_definition_hash': stage.definition_hash,
    }, ids


def historical_listing(service, actor, project_id, stage_id, *, limit, after):
    require_history_scope(service, actor, project_id)
    from .retained import load
    require(type(limit) is int and 1 <= limit <= 100, 'IMPORT_LIMIT')
    owned(service, actor, project_id, stage_id)
    repository = service.archive._read_repository(actor, project_id, stage_id)
    scope = content_hash(['historical_only', actor.subject, str(project_id), str(stage_id), repository.head()])
    last = None
    if after is not None:
        require(type(after) is str and len(after) <= 1024, 'IMPORT_LIMIT')
        cursor = decode_json(base64.b64decode(after, altchars=b'-_', validate=True))
        require(cursor['scope'] == scope, 'IMPORT_PLAN_CHANGED')
        last = cursor['last']
    paths = sorted(path for path in repository.list_files('history_imports') if path.endswith('/manifest.json'))
    require(len(paths) <= 4096, 'IMPORT_LIMIT')
    ids = [path.split('/')[1] for path in paths]
    require(last is None or last in ids, 'IMPORT_PLAN_CHANGED')
    selected = ids[ids.index(last) + 1:] if last is not None else ids
    items = tuple(load(service, actor, project_id, stage_id, value)[0] for value in selected[:limit])
    next_cursor = None
    if len(selected) > limit:
        from project_management.app.domain.history_import_values import canonical_bytes
        next_cursor = base64.urlsafe_b64encode(canonical_bytes({'scope': scope, 'last': selected[limit - 1]})).decode()
    return HistoryImportPage(items, next_cursor)
