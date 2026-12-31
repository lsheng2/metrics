from contextlib import nullcontext

from project_management.app.domain.capture_values import canonical_bytes, decode_json
from project_management.app.domain.contracts import ProjectActor
from project_management.app.domain.report_contracts import ReportError
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_fragment_contracts import FragmentAnalysisAttempt
from project_management.services.summary_dependencies import merge_dependencies, require_current_dependencies


class SummaryAuthority:
    def _summary_boundary(self, actor, project_id):
        authority = getattr(self, '_summary_authority', None)
        return nullcontext() if authority is None else authority._authority_boundary(actor, project_id)

    def _summary_dependencies(self, repository, prepared):
        inherited = ()
        if prepared.base_summary_id is not None:
            baseline, _ = self._verified_summary_by_id(repository, prepared.base_summary_id)
            if baseline.attempt.source_key != prepared.source_key:
                raise AnalysisError('ANALYSIS_SOURCE_CHANGED')
            inherited = baseline.dependencies
        return merge_dependencies(decode_json(prepared.input_content.encode()), inherited)

    def _require_summary_current(self, repository, dependencies, *, model_identity=None):
        require_current_dependencies(
            self, ProjectActor(repository.owner_subject), repository.project.id, repository.stage.id,
            dependencies, model_identity=model_identity,
        )

    def _read_analysis_for_observation(self, actor, project_id, stage_id, attempt_id, *, principal):
        repository = self._read_repository(actor, project_id, stage_id)
        attempt = self._analysis_attempt(repository, attempt_id)
        if attempt.principal != principal or principal.subject != actor.subject:
            raise AnalysisError('ANALYSIS_PRINCIPAL_MISMATCH')
        # Internal envelope access is not admission. The durable claim below is
        # the sole current-use/POST fence; public reads remain permission-gated.
        return attempt

    def _require_report_summary_purpose(self, repository):
        latest = {}
        for path in sorted(repository.list_files('accepted_summaries')):
            latest[path.rsplit('/', 1)[0]] = path
        for path in latest.values():
            record = self._analysis_envelope(repository, path, 'accepted')
            attempt = self._analysis_attempt(repository, record['attempt_id'])
            if not isinstance(attempt, FragmentAnalysisAttempt) and attempt.request.profile_version != '4':
                continue
            item, _ = self._verified_summary_by_id(repository, record['payload']['summary']['summary_id'])
            if item.dependencies:
                raise ReportError('REPORT_SUPPLEMENTAL_USE_UNSUPPORTED')

    def _check_report_summary_purpose(self, actor, project_id, stage_id):
        with self._analysis_repository(actor, project_id, stage_id, observation=True) as repository:
            self._require_report_summary_purpose(repository)

    def _require_report_material_purpose(self, repository, material):
        # Bind admission to original referenced summaries, not only today's latest
        # summary. A concurrent clean successor cannot launder an older snapshot.
        pending = [decode_json(canonical_bytes(material))]
        identities = set()
        while pending:
            item = pending.pop()
            if isinstance(item, dict):
                if isinstance(item.get('summary_id'), str):
                    identities.add(item['summary_id'])
                pending.extend(item.values())
            elif isinstance(item, list):
                pending.extend(item)
        if not identities:
            return
        for path in repository.list_files('accepted_summaries'):
            record = self._analysis_envelope(repository, path, 'accepted')
            summary_id = record['payload']['summary']['summary_id']
            if summary_id not in identities:
                continue
            attempt = self._analysis_attempt(repository, record['attempt_id'])
            if isinstance(attempt, FragmentAnalysisAttempt) or attempt.request.profile_version == '4':
                item, _ = self._verified_summary_by_id(repository, summary_id)
                if item.dependencies:
                    raise ReportError('REPORT_SUPPLEMENTAL_USE_UNSUPPORTED')
