"""Historical input integrity and current permission are separate decisions."""

from project_management.app.domain.capture_values import canonical_bytes, content_hash, decode_json
from project_management.app.domain.contracts import ProjectActor
from project_management.app.domain.captures import SourceChainKey
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_use import SummaryUseError
from project_management.out.summary_use import OrmSummaryUseRepository

PROFILE = 'metrics.project_summary@4'
DIGEST = '8e5c9ab8b85e0a6c1e68d1239e936befe66ebf3848cb8acabf2bdc83552563e4'


def merge_dependencies(value, inherited=()):
    rows = {content_hash(row): row for row in (*inherited, *value.get('supplemental', ()))}
    return tuple(rows.values())


def historical_supplemental(archive, repository, primary, original, *, recipe=None):
    from project_management.services.summary_supplemental import project_supplemental

    from project_management.app.domain.summary_fragment_contracts import RECIPE
    from project_management.services.summary_supplemental import validate_fragment_pair

    value = decode_json(original.input_content.encode())
    rows = value.get('supplemental', ())
    fragmented = value.get('recipe') == RECIPE
    if fragmented:
        if recipe is None:
            raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
        validate_fragment_pair(rows, recipe)
    if not rows:
        return primary
    actor = ProjectActor(repository.owner_subject)
    manifests, evidence, retained = [], [], {}
    for row in rows:
        capture_id = row['capture_id']
        if capture_id != primary.target_capture_id:
            raise AnalysisError('ANALYSIS_SOURCE_CHANGED')
        material_key = (capture_id, row['grant_id'])
        if material_key not in retained:
            manifest = archive._read_manifest(repository, capture_id)
            index = decode_json(repository.read_file(f'captures/{capture_id}/supplemental.json'))
            grants = archive._validate_dependency_index(manifest.intent, index)
            grant = next((g for g in grants if g.grant_id == row['grant_id']), None)
            if grant is None:
                raise AnalysisError('ANALYSIS_EVIDENCE_INVALID')
            snapshot = archive.read_dependency_snapshot(
                actor, repository.project.id, repository.stage.id, capture_id, grant,
            )
            retained[material_key] = grant, snapshot
        grant, snapshot = retained[material_key]
        use = OrmSummaryUseRepository().historical(
            actor, repository.project.id, row['use_id'], row['use_revision'],
        )
        if (use.state != 'active' or use.grant_id != grant.grant_id or use.grant_revision != grant.revision
                or use.stage_id != repository.stage.id or use.owner_subject != repository.owner_subject
                or (use.profile_revision, use.profile_definition_sha256) != (
                    (row['profile_revision'], row['profile_definition_sha256']) if fragmented else (PROFILE, DIGEST))):
            raise AnalysisError('ANALYSIS_EVIDENCE_INVALID')
        key = SourceChainKey(grant.provider_id, grant.endpoint_id, grant.target_stable_id,
                             grant.principal_id, grant.stage_definition_hash)
        projected, items = project_supplemental(grant, use, capture_id, key, snapshot)
        if fragmented:
            parent = SourceChainKey(grant.provider_id, grant.endpoint_id, grant.parent_stable_id,
                                    grant.principal_id, grant.stage_definition_hash)
            if parent != primary.source_key:
                raise AnalysisError('ANALYSIS_EVIDENCE_INVALID')
            projected.update(profile_revision=use.profile_revision,
                             profile_definition_sha256=use.profile_definition_sha256)
        if canonical_bytes(projected) != canonical_bytes(row):
            raise AnalysisError('ANALYSIS_EVIDENCE_INVALID')
        manifests.append(projected)
        if not fragmented or not evidence:
            evidence.extend(items)
    from project_management.services.summary_supplemental import extend_input
    return extend_input(primary, manifests, evidence)


def require_fragment_execution_identity(dependencies, receipts):
    """Historical identity proof, not permission to use the material currently."""
    if not dependencies:
        return
    for receipt in receipts:
        request = receipt.request
        selected = [row for row in dependencies if (
            row.get('profile_revision'), row.get('profile_definition_sha256')) == (
                f'{request.profile_id}@{request.profile_version}', request.profile_definition_sha256)]
        if not selected:
            raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
        for dispatch in (receipt.snapshot.dispatch, receipt.result.dispatch):
            if any((dispatch.provider, dispatch.model) != (row['model_provider'], row['model_name'])
                   for row in selected):
                raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')


def require_current_dependencies(archive, actor, project_id, stage_id, dependencies, *, model_identity=None):
    if not dependencies:
        return
    authority = getattr(archive, '_summary_authority', None)
    if authority is None:
        raise SummaryUseError('INPUT_MODEL_USE_REQUIRED')
    from project_management.app.api.ai_profiles import load_task_profile

    for row in dependencies:
        profile = (row.get('profile_revision', PROFILE), row.get('profile_definition_sha256', DIGEST))
        if profile != (PROFILE, DIGEST):
            # Historical consent remains exact; it never becomes consent for today's profile.
            supported = {'metrics.project_summary_fragment@1', 'metrics.project_summary_fragment@2',
                         'metrics.project_summary_merge@1'}
            if profile[0] not in supported:
                raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
            profile_id, version = profile[0].split('@')
            try:
                load_task_profile(profile_id, version=version, definition_sha256=profile[1])
            except AnalysisError:
                raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH') from None
        model = {'provider': row['model_provider'], 'model': row['model_name']}
        if model_identity is not None and model != dict(model_identity):
            raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
        use = authority.require_current_summary_use(
            actor, project_id, stage_id, row['use_id'], expected_revision=row['use_revision'],
            profile_revision=profile[0], profile_definition_sha256=profile[1],
            model_provider=model['provider'], model_name=model['model'],
        )
        grant = authority.repository.current(actor, project_id, use.grant_id)
        key = SourceChainKey(grant.provider_id, grant.endpoint_id, grant.target_stable_id,
                             grant.principal_id, grant.stage_definition_hash)
        if (use.revision_hash != row['use_revision_hash'] or grant.grant_id != row['grant_id']
                or grant.revision != row['grant_revision'] or grant.revision_hash != row['grant_revision_hash']
                or grant.parent_stable_id != row['parent_stable_id']
                or canonical_bytes(key) != canonical_bytes(row['source_key'])):
            raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
        authority._require_retained_resolution(actor, project_id, stage_id, grant)
