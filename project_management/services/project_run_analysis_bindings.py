"""Typed operation/attempt checks shared by execution and terminal recovery."""
from project_management.app.api.ai_profiles import load_fragment_recipe
from project_management.app.domain.capture_values import content_hash
from project_management.app.domain.run_fragment_contracts import FragmentRunBinding, FragmentRunRequest
from project_management.app.domain.run_fragment_values import fragment_recipe_for_binding
from project_management.app.domain.run_values import parse_instant
from project_management.app.domain.summary_contracts import AnalysisAttempt, AnalysisError
from project_management.app.domain.summary_fragment_contracts import FragmentAnalysisAttempt
from project_management.app.domain.summary_fragment_plan import read_fragment_plan
from project_management.app.domain.task_runs import TaskRunAdmissionMetadata, TaskRunBinding, TaskRunError


def analysis_principal(service, binding, *, check_runtime=True):
    if isinstance(binding, FragmentRunBinding):
        try:
            fragment_recipe_for_binding(binding)
            if check_runtime:
                metadata = service.analysis_service.task_run_port.admission_metadata()
                if (not isinstance(metadata, TaskRunAdmissionMetadata)
                        or metadata.model_identity != binding.fragment.model_identity
                        or metadata.runtime_version != binding.fragment.runtime_version):
                    raise ValueError
        except (AnalysisError, AttributeError, TypeError, ValueError, TaskRunError):
            raise AnalysisError('ANALYSIS_CONTRACT_INVALID') from None
        return binding.principal
    contract = service.analysis_service.contract
    if (not isinstance(binding, TaskRunBinding) or binding.profile_id != contract.profile.id
            or binding.profile_version != contract.profile.version
            or binding.profile_definition_sha256 != contract.definition_hash
            or binding.output_schema_sha256 != contract.output_schema_hash):
        raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
    return binding.principal


def operation_prepare_arguments(request, binding, operation):
    if not isinstance(request, FragmentRunRequest):
        if isinstance(binding, FragmentRunBinding):
            raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
        return {'expected_capture_id': operation.capture_id}
    try:
        recipe = fragment_recipe_for_binding(binding)
        if request.recipe != binding.recipe:
            raise ValueError
    except (AnalysisError, TypeError, ValueError):
        raise AnalysisError('ANALYSIS_CONTRACT_INVALID') from None
    return {'recipe': recipe, 'budget': request.budget, 'expected_capture_id': operation.capture_id}


def operation_attempt_deadline(operation, request, binding, attempt, source_key_hash):
    fragment = isinstance(request, FragmentRunRequest)
    if not (isinstance(binding, FragmentRunBinding) and isinstance(attempt, FragmentAnalysisAttempt)
            if fragment else isinstance(binding, TaskRunBinding) and isinstance(attempt, AnalysisAttempt)):
        raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
    try:
        # Both kinds pass the same association gate; neither has an authorization fast path.
        expected = (operation.project_id, operation.stage_id, source_key_hash,
                    operation.capture_id, binding.principal)
        actual = (attempt.project_id, attempt.stage_id, content_hash(attempt.source_key),
                  attempt.prepared.target_capture_id, attempt.principal)
        if actual != expected or attempt.deadline_at > parse_instant(operation.deadline_at):
            raise ValueError
        if fragment:
            recipe = fragment_recipe_for_binding(binding)
            if (recipe != load_fragment_recipe(plan_json=attempt.plan.canonical_json)
                    or attempt.recipe != request.recipe or attempt.recipe != binding.recipe
                    or attempt.budget != request.budget
                    or attempt.plan != read_fragment_plan(attempt.plan.canonical_json)
                    or attempt.plan.deadline_at != attempt.deadline_at):
                raise ValueError
        elif (binding.profile_id, binding.profile_version, binding.profile_definition_sha256,
              binding.output_schema_sha256) != (
                  attempt.request.profile_id, attempt.request.profile_version,
                  attempt.profile_definition_hash, attempt.output_schema_hash):
            raise ValueError
    except (AnalysisError, AttributeError, TypeError, ValueError):
        raise AnalysisError('ANALYSIS_CONTRACT_INVALID') from None
    return attempt.deadline_at


def fragment_cancel_arguments(service, binding, arguments, operation, request, key_hash, remaining):
    attempt = service.archive.read_analysis_attempt(*arguments)
    operation_attempt_deadline(operation, request, binding, attempt, key_hash)
    # A metadata/plan read must not renew the worker's original shared cancel phase.
    return {'observation_budget': remaining}
