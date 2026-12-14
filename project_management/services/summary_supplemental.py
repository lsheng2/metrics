"""Current retained-input reconstruction, not dispatch or editorial permission."""

from collections.abc import Mapping
from dataclasses import replace

from project_management.app.api.ai_profiles import load_task_contract
from project_management.app.domain.capture_values import canonical_bytes, content_hash, decode_json
from project_management.app.domain.captures import SourceChainKey
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_delta import build_analysis_input
from project_management.app.domain.summary_input import MAX_EVIDENCE, MAX_INPUT_BYTES
from project_management.app.domain.summary_use import SummaryUseError, SummaryUseSelection


def build_retained_supplemental_input(archive, authority, actor, project_id, stage_id, prepared,
                                    selections, *, contract, model_identity):
    """Rebuild one-hop input and an eligible baseline from their actual owners."""
    if authority is None:
        raise SummaryUseError('INPUT_MODEL_USE_REQUIRED')
    if (not isinstance(selections, (tuple, list)) or len(selections) > 1
            or any(not isinstance(row, SummaryUseSelection) for row in selections)):
        raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
    contract = load_task_contract(
        contract.profile.id, version=contract.profile.version,
        definition_sha256=contract.definition_hash, output_schema_sha256=contract.output_schema_hash,
    )
    if contract.profile_ref != 'metrics.project_summary@4':
        raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
    if selections and (
        not isinstance(model_identity, Mapping)
        or any(type(model_identity.get(key)) is not str or not model_identity[key].strip()
               for key in ('provider', 'model'))
    ):
        raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
    with authority._authority_boundary(actor, project_id):
        repository = archive._read_repository(actor, project_id, stage_id)
        chain, snapshots = archive._analysis_source(repository, prepared.source_key)
        target = chain[-1]
        if target.capture_id != prepared.target_capture_id or target.source_hash != prepared.source_hash:
            raise AnalysisError('ANALYSIS_SOURCE_CHANGED')
        baseline = None
        if prepared.base_summary_id is not None:
            from project_management.services.summary_dependencies import require_current_dependencies
            item, _ = archive._verified_summary_by_id(repository, prepared.base_summary_id)
            if item.attempt.source_key != prepared.source_key:
                raise AnalysisError('ANALYSIS_SOURCE_CHANGED')
            if item.dependencies and model_identity is None:
                raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
            require_current_dependencies(archive, actor, project_id, stage_id, item.dependencies,
                                         model_identity=model_identity)
            baseline = item.summary
        rebuilt = build_analysis_input(
            project_id, repository.stage, prepared.source_key, chain, snapshots, contract.profile_ref,
            baseline, expected_revision=prepared.expected_revision,
        )
        return append_current_supplemental(
            authority, actor, project_id, stage_id, rebuilt, selections,
            contract=contract, model_identity=model_identity,
        )


def append_current_supplemental(authority, actor, project_id, stage_id, prepared, selections,
                                *, contract, model_identity):
    if not selections:
        return prepared
    if authority is None:
        raise SummaryUseError('INPUT_MODEL_USE_REQUIRED')
    if (len(selections) > 1 or contract.profile_ref != 'metrics.project_summary@4'
            or any(not isinstance(row, SummaryUseSelection) for row in selections)
            or not isinstance(model_identity, Mapping)
            or not all(model_identity.get(key) for key in ('provider', 'model'))):
        raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
    manifests, evidence = [], []
    for selection in selections:
        manifest, items = _selected(authority, actor, project_id, stage_id, prepared,
                                    selection, contract, model_identity)
        manifests.append(manifest)
        evidence.extend(items)
    result = extend_input(prepared, manifests, evidence)
    contract.validate_input(decode_json(result.input_content.encode()))
    return result


def append_fragment_supplemental(authority, actor, project_id, stage_id, prepared,
                                 fragment_uses, merge_uses, *, recipe, model_identity):
    for selections in (fragment_uses, merge_uses):
        if (not isinstance(selections, (tuple, list)) or len(selections) > 1
                or any(not isinstance(row, SummaryUseSelection) for row in selections)):
            raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
    if len(fragment_uses) != len(merge_uses):
        raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
    if not fragment_uses:
        return prepared
    if authority is None:
        raise SummaryUseError('INPUT_MODEL_USE_REQUIRED')
    if (not isinstance(model_identity, Mapping)
            or any(type(model_identity.get(key)) is not str or not model_identity[key].strip()
                   for key in ('provider', 'model'))):
        raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
    manifests, evidence = [], []
    for selections, profile in ((fragment_uses, recipe.fragment), (merge_uses, recipe.merge)):
        contract = load_task_contract(profile.id, version=profile.version,
                                      definition_sha256=profile.definition_sha256,
                                      output_schema_sha256=profile.output_schema_sha256)
        row, items = _selected(authority, actor, project_id, stage_id, prepared,
                               selections[0], contract, model_identity)
        row.update(profile_revision=contract.profile_ref, profile_definition_sha256=contract.definition_hash)
        manifests.append(row)
        if not evidence:
            evidence.extend(items)
    validate_fragment_pair(manifests, recipe)
    return extend_input(prepared, manifests, evidence)


def validate_fragment_pair(rows, recipe):
    if not isinstance(rows, (list, tuple)) or len(rows) not in (0, 2):
        raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
    if not rows:
        return
    material_keys = ('grant_id', 'grant_revision', 'grant_revision_hash', 'capture_id',
                     'parent_stable_id', 'source_key', 'snapshot_sha256', 'model_provider', 'model_name')
    for row, profile in zip(rows, (recipe.fragment, recipe.merge), strict=True):
        if (row['profile_revision'], row['profile_definition_sha256']) != (
                f'{profile.id}@{profile.version}', profile.definition_sha256):
            raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
    if canonical_bytes({key: rows[0][key] for key in material_keys}) != canonical_bytes(
            {key: rows[1][key] for key in material_keys}):
        raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')


def extend_input(prepared, manifests, evidence):
    value = decode_json(prepared.input_content.encode())
    value['supplemental'] = manifests
    value['evidence'].extend(evidence)
    payload = canonical_bytes(value)
    from project_management.app.domain.summary_fragment_contracts import RECIPE, MAX_LOGICAL_BYTES

    fragmented = value.get('recipe') == RECIPE
    if ((not fragmented and len(value['evidence']) > MAX_EVIDENCE)
            or len(payload) > (MAX_LOGICAL_BYTES if fragmented else MAX_INPUT_BYTES)):
        raise AnalysisError('ANALYSIS_INPUT_LIMIT')
    return replace(prepared, input_content=payload.decode(), input_hash=content_hash(value))


def _selected(authority, actor, project_id, stage_id, prepared, selection, contract, model):
    if selection.capture_id != prepared.target_capture_id:
        raise AnalysisError('ANALYSIS_SOURCE_CHANGED')
    use = authority.require_current_summary_use(
        actor, project_id, stage_id, selection.use_id, expected_revision=selection.expected_revision,
        profile_revision=contract.profile_ref, profile_definition_sha256=contract.definition_hash,
        model_provider=model['provider'], model_name=model['model'],
    )
    grant = authority.repository.current(actor, project_id, use.grant_id)
    parent = SourceChainKey(grant.provider_id, grant.endpoint_id, grant.parent_stable_id,
                            grant.principal_id, grant.stage_definition_hash)
    if parent != prepared.source_key:
        raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
    retained = authority.read_dependency(
        actor, project_id, stage_id, selection.capture_id,
        grant_id=grant.grant_id, expected_revision=use.grant_revision,
    )
    return project_supplemental(grant, use, selection.capture_id, retained.source_key, retained.snapshot)


def project_supplemental(grant, use, capture_id, source_key, snapshot):
    manifest = {
        'grant_id': grant.grant_id, 'grant_revision': grant.revision,
        'grant_revision_hash': grant.revision_hash,
        'use_id': use.use_id, 'use_revision': use.revision, 'use_revision_hash': use.revision_hash,
        'capture_id': capture_id, 'parent_stable_id': grant.parent_stable_id,
        'source_key': source_key, 'snapshot_sha256': content_hash(snapshot),
        'model_provider': use.model_provider, 'model_name': use.model_name,
    }
    return manifest, _evidence(grant.grant_id, capture_id, snapshot)


def _evidence(grant_id, capture_id, snapshot):
    values = [('field', 'fields', '/fields', snapshot.facts)]
    for kind, collection, items in (
        ('comment', 'comments', snapshot.comments_by_id), ('history', 'history', snapshot.history_by_id),
    ):
        for source_id, value in sorted(items.items()):
            escaped = source_id.replace('~', '~0').replace('/', '~1')
            values.append((kind, source_id, f'/{collection}/{escaped}', value))
    return [{
        'ref_id': f'supplemental:{grant_id}:{capture_id}:'
                  + ('fields' if kind == 'field' else f'{kind}:{source_id}'),
        'kind': kind, 'source_id': source_id, 'json_pointer': pointer, 'value': value,
        'source_hash': content_hash(value), 'capture_id': capture_id,
    } for kind, source_id, pointer, value in values]


def verify_retained_supplemental_input(archive, authority, actor, project_id, stage_id, prepared,
                                       *, model_identity):
    """Compare caller-rehashed bytes to actual E/use owners and retained values."""
    try:
        value = decode_json(prepared.input_content.encode())
        if content_hash(value) != prepared.input_hash:
            raise AnalysisError('ANALYSIS_EVIDENCE_INVALID')
        rows = value['supplemental']
        if not isinstance(rows, list) or len(rows) > 1:
            raise AnalysisError('ANALYSIS_EVIDENCE_INVALID')
        selections = tuple(SummaryUseSelection(row['use_id'], row['use_revision'], row['capture_id'])
                           for row in rows)
        from project_management.app.api.ai_profiles import load_task_profile

        profile = load_task_profile(
            'metrics.project_summary', version='4',
            definition_sha256='8e5c9ab8b85e0a6c1e68d1239e936befe66ebf3848cb8acabf2bdc83552563e4',
        )
        contract = load_task_contract(
            profile.id, version=profile.version, definition_sha256=profile.definition_sha256,
            output_schema_sha256=profile.output_schema_sha256,
        )
        rebuilt = build_retained_supplemental_input(
            archive, authority, actor, project_id, stage_id, prepared, selections,
            contract=contract, model_identity=model_identity,
        )
        if rebuilt != prepared:
            raise AnalysisError('ANALYSIS_EVIDENCE_INVALID')
    except (KeyError, TypeError, ValueError, AttributeError):
        raise AnalysisError('ANALYSIS_EVIDENCE_INVALID') from None
