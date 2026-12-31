"""Use consent commands on the existing supplemental input owner."""

from uuid import uuid4

from project_management.app.domain.capture_values import content_hash
from project_management.app.domain.captures import SourceChainKey
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_use import (
    SummaryUseError, SummaryUseGrant, SummaryUseGrantRequest,
)
from project_management.out.orm_repository import storage_errors
from project_management.out.summary_use import OrmSummaryUseRepository

PROFILE = 'metrics.project_summary@4'
DIGEST = '8e5c9ab8b85e0a6c1e68d1239e936befe66ebf3848cb8acabf2bdc83552563e4'


def _command(request_id, payload):
    if (type(request_id) is not str or not request_id or len(request_id) > 160
            or any(ord(char) < 33 or ord(char) > 126 for char in request_id)):
        raise SummaryUseError('INPUT_MODEL_USE_REVISION_CONFLICT')
    return content_hash(payload)


def _source(service, actor, project_id, stage_id, grant_id, revision):
    grant = service.repository.current(actor, project_id, grant_id)
    service.require_current_dependency(
        actor, project_id, stage_id, grant_id=grant_id, expected_revision=revision,
        parent_source_key=SourceChainKey(
            grant.provider_id, grant.endpoint_id, grant.parent_stable_id,
            grant.principal_id, grant.stage_definition_hash,
        ), target_stable_id=grant.target_stable_id,
    )
    return grant


def grant_summary_use(service, actor, project_id, stage_id, request, *, expected_project_revision):
    if not isinstance(request, SummaryUseGrantRequest):
        raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
    digest = _command(request.request_id, (
        'grant-summary-use', str(project_id), str(stage_id), request, expected_project_revision,
    ))
    repository = OrmSummaryUseRepository()
    with storage_errors(), service._authority_boundary(actor, project_id):
        replay = repository.replay(actor, project_id, request.request_id, digest)
        if replay is not None:
            return replay
        identity = request.profile_revision, request.profile_definition_sha256
        if identity != (PROFILE, DIGEST):
            from project_management.app.domain.ai_profiles import load_fragment_recipe

            recipe = load_fragment_recipe()
            allowed = {(f'{profile.id}@{profile.version}', profile.definition_sha256)
                       for profile in (recipe.fragment, recipe.merge)}
            if identity not in allowed:
                raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
        for label in (request.model_provider, request.model_name):
            if (type(label) is not str or not label.strip() or len(label) > 160
                    or any(ord(char) < 32 for char in label)):
                raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')

        def recheck():
            return _source(service, actor, project_id, stage_id,
                           request.grant_id, request.expected_grant_revision)

        grant = recheck()
        value = SummaryUseGrant(
            str(uuid4()), 1, 'active', grant.grant_id, grant.revision,
            str(project_id), str(stage_id), actor.subject, request.profile_revision,
            request.profile_definition_sha256, request.model_provider, request.model_name,
            request.request_id, None, '',
        )
        return repository.create(actor, value, digest,
                                 expected_project_revision=expected_project_revision, recheck=recheck)


def revoke_summary_use(service, actor, project_id, use_id, *, request_id,
                       expected_revision, expected_project_revision):
    digest = _command(request_id, (
        'revoke-summary-use', str(project_id), str(use_id), request_id,
        expected_revision, expected_project_revision,
    ))
    with storage_errors(), service._authority_boundary(actor, project_id):
        return OrmSummaryUseRepository().revoke(
            actor, project_id, use_id, request_id=request_id, command_hash=digest,
            expected_revision=expected_revision, expected_project_revision=expected_project_revision,
        )


def require_current_summary_use(service, actor, project_id, stage_id, use_id, *,
                                expected_revision, profile_revision, profile_definition_sha256,
                                model_provider, model_name):
    with storage_errors(), service._authority_boundary(actor, project_id):
        use = OrmSummaryUseRepository().current(actor, project_id, use_id)
        if use.state != 'active':
            raise SummaryUseError('INPUT_MODEL_USE_REVOKED')
        if type(expected_revision) is not int or use.revision != expected_revision:
            raise SummaryUseError('INPUT_MODEL_USE_REVISION_CONFLICT')
        if (use.stage_id != str(stage_id) or use.owner_subject != actor.subject
                or (use.profile_revision, use.profile_definition_sha256,
                    use.model_provider, use.model_name) !=
                (profile_revision, profile_definition_sha256, model_provider, model_name)):
            raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
        _source(service, actor, project_id, stage_id, use.grant_id, use.grant_revision)
        return use
