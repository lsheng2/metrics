from dataclasses import dataclass
from uuid import UUID, uuid5

from project_management.app.domain.capture_values import canonical_bytes, decode_json, decode_snapshot
from project_management.app.domain.summary_contracts import AcceptedSummary, AnalysisAttempt, AnalysisError, PreparedAnalysis
from project_management.app.domain.summary_delta import build_analysis_input
from project_management.app.domain.summary_input import MAX_CHAIN
from project_management.app.domain.task_run_codec import result_from_record, snapshot_from_record
from project_management.app.api.ai_profiles import load_task_contract
from project_management.services.summary_dependencies import historical_supplemental, merge_dependencies
from project_management.app.domain.summary_fragment_contracts import FragmentAnalysisAttempt
from project_management.services.summary_fragment_material import verify_fragment_material


@dataclass(frozen=True, slots=True)
class VerifiedSummaryMaterial:
    summary: AcceptedSummary
    attempt: AnalysisAttempt
    snapshot: dict
    prepared: PreparedAnalysis
    dependencies: tuple = ()


def verified_accepted_material(archive, repository, source_key, contract, chain, snapshots=None, *, through_revision=None):
    history = archive._analysis_accepted_history(repository, source_key)
    if through_revision is not None:
        if type(through_revision) is not int or not 1 <= through_revision <= len(history):
            raise AnalysisError('ANALYSIS_RESULT_INVALID')
        history = history[:through_revision]
    if not history:
        return ()
    if len(chain) > MAX_CHAIN:
        raise AnalysisError('ANALYSIS_CHAIN_LIMIT')
    if snapshots is None:
        snapshots = tuple(decode_snapshot(repository.read_file(reference.git_path)) for reference in chain)
    if len(snapshots) != len(chain):
        raise AnalysisError('ANALYSIS_SOURCE_CHANGED')
    for reference, source in zip(chain, snapshots):
        if archive._source_hash(source) != reference.source_hash or source.identity != reference.identity:
            raise AnalysisError('ANALYSIS_SOURCE_CHANGED')
    positions = {reference.capture_id: index for index, reference in enumerate(chain)}
    if len(positions) != len(chain):
        raise AnalysisError('ANALYSIS_SOURCE_CHANGED')
    verified = []
    previous_index = -1
    for accepted, envelope in history:
        attempt = archive._analysis_attempt(repository, envelope['attempt_id'])
        try:
            if isinstance(attempt, FragmentAnalysisAttempt):
                index = positions[accepted.target_capture_id]
                if index < previous_index or any(item.summary.input_hash == accepted.input_hash for item in verified):
                    raise AnalysisError('ANALYSIS_RESULT_INVALID')
                verified.append(verify_fragment_material(
                    archive, repository, source_key, attempt, accepted, chain[:index + 1], snapshots[:index + 1], verified,
                ))
                previous_index = index
                continue
            request = attempt.request
            historical_contract = load_task_contract(
                request.profile_id, version=request.profile_version,
                definition_sha256=request.profile_definition_sha256,
                output_schema_sha256=request.output_schema_sha256,
            )
            snapshot = envelope['payload']['snapshot']
            candidate = historical_contract.validate_result(
                attempt.prepared, attempt.request, snapshot_from_record(snapshot),
                result_from_record(accepted.run_result),
            )
            historical_contract.validate_request(attempt.request)
            expected_revision = verified[-1].summary.revision if verified else 0
            baseline_id = attempt.prepared.base_summary_id
            baseline = next((item.summary for item in verified if item.summary.summary_id == baseline_id), None)
            if (not attempt.dispatched or attempt.source_key != source_key
                    or accepted.summary_id != str(uuid5(UUID(attempt.attempt_id), 'accepted'))
                    or accepted.revision != expected_revision + 1
                    or attempt.prepared.expected_revision != expected_revision
                    or baseline_id != (None if baseline is None else baseline.summary_id)
                    or accepted.profile_definition_hash != historical_contract.definition_hash
                    or accepted.input_hash != attempt.prepared.input_hash
                    or accepted.target_capture_id != attempt.prepared.target_capture_id
                    or accepted.source_hash != attempt.prepared.source_hash
                    or canonical_bytes(candidate) != canonical_bytes(accepted.candidate)):
                raise AnalysisError('ANALYSIS_RESULT_INVALID')
            index = positions[accepted.target_capture_id]
            if index < previous_index:
                raise AnalysisError('ANALYSIS_SOURCE_CHANGED')
            if any(item.summary.input_hash == accepted.input_hash for item in verified):
                raise AnalysisError('ANALYSIS_RESULT_INVALID')
            prepared = build_analysis_input(
                repository.project.id, repository.stage, source_key, chain[:index + 1], snapshots[:index + 1],
                historical_contract.profile_ref, baseline, expected_revision=expected_revision,
            )
            prepared = historical_supplemental(archive, repository, prepared, attempt.prepared)
            if prepared != attempt.prepared:
                raise AnalysisError('ANALYSIS_RESULT_INVALID')
            inherited = next((item.dependencies for item in verified
                              if item.summary.summary_id == baseline_id), ())
            dependencies = merge_dependencies(decode_json(prepared.input_content.encode()), inherited)
            verified.append(VerifiedSummaryMaterial(
                accepted, attempt, decode_json(canonical_bytes(snapshot)), prepared, dependencies,
            ))
            previous_index = index
        except (KeyError, TypeError, ValueError, AttributeError):
            raise AnalysisError('ANALYSIS_RESULT_INVALID') from None
    return tuple(verified)
