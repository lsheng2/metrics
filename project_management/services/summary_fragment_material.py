from uuid import UUID, uuid5

from project_management.app.api.ai_profiles import load_fragment_recipe
from project_management.app.domain.capture_values import canonical_bytes, decode_json
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_delta import build_analysis_input
from project_management.app.domain.summary_fragment_contracts import FragmentAcceptedSummary, FragmentAnalysisAttempt, RECIPE
from project_management.app.domain.summary_fragment_claims import assemble_summary_projection, validate_fragment_claims
from project_management.services.summary_fragment_records import read_runs
from project_management.services.summary_adoption import matches_fragment_baseline


def verify_fragment_material(archive, repository, source_key, attempt, accepted, chain, sources, verified):
    from project_management.services.summary_material import VerifiedSummaryMaterial

    if not isinstance(accepted, FragmentAcceptedSummary) or not isinstance(attempt, FragmentAnalysisAttempt):
        raise AnalysisError('ANALYSIS_RESULT_INVALID')
    revision = len(verified)
    baseline = next((item for item in verified if item.summary.summary_id == attempt.prepared.base_summary_id), None)
    if (attempt.source_key != source_key or not attempt.dispatched
            or accepted.summary_id != str(uuid5(UUID(attempt.attempt_id), 'accepted'))
            or accepted.revision != revision + 1 or attempt.prepared.expected_revision != revision
            or attempt.prepared.base_summary_id != (baseline.summary.summary_id if baseline else None)
            or accepted.target_capture_id != attempt.prepared.target_capture_id
            or accepted.source_hash != attempt.prepared.source_hash
            or accepted.input_hash != attempt.prepared.input_hash or accepted.plan_digest != attempt.plan.plan_digest):
        raise AnalysisError('ANALYSIS_RESULT_INVALID')
    recipe = load_fragment_recipe(plan_json=attempt.plan.canonical_json)
    if baseline is not None:
        if not matches_fragment_baseline(baseline, recipe) or not archive._analysis_is_adopted(repository, baseline):
            raise AnalysisError('ANALYSIS_RESULT_INVALID')
    rebuilt = build_analysis_input(repository.project.id, repository.stage, source_key, chain, sources,
                                   RECIPE, baseline.summary if baseline else None, expected_revision=revision)
    from project_management.services.summary_dependencies import (
        historical_supplemental, merge_dependencies, require_fragment_execution_identity,
    )

    rebuilt = historical_supplemental(
        archive, repository, rebuilt, attempt.prepared,
        recipe=recipe,
    )
    if rebuilt != attempt.prepared:
        raise AnalysisError('ANALYSIS_RESULT_INVALID')
    dependencies = merge_dependencies(decode_json(rebuilt.input_content.encode()),
                                      baseline.dependencies if baseline else ())
    receipts, active = read_runs(archive, repository, attempt)
    if active is not None or len(receipts) != len(attempt.plan.fragments) + 1:
        raise AnalysisError('ANALYSIS_RESULT_INVALID')
    require_fragment_execution_identity(dependencies, receipts)
    claims = tuple(claim for row in receipts[:-1] for claim in validate_fragment_claims(
        attempt.plan, row.request.client_run_key, decode_json(row.result.content_json.encode()),
    ))
    projection = assemble_summary_projection(attempt.plan, claims, decode_json(receipts[-1].result.content_json.encode()))
    if (accepted.child_receipts != receipts[:-1] or accepted.merge_result != receipts[-1].result
            or canonical_bytes(accepted.candidate) != canonical_bytes(projection.candidate)
            or accepted.projection_sha256 != projection.projection_sha256
            or accepted.projection_schema_sha256 != projection.projection_schema_sha256
            or canonical_bytes(accepted.inherited_lineage) != canonical_bytes(projection.inherited_lineage)):
        raise AnalysisError('ANALYSIS_RESULT_INVALID')
    return VerifiedSummaryMaterial(accepted, attempt, decode_json(canonical_bytes(receipts[-1].snapshot)),
                                   rebuilt, dependencies)
