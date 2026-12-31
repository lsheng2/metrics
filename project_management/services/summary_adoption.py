from datetime import UTC, datetime
import uuid

from project_management.app.api.ai_profiles import load_fragment_recipe
from project_management.app.domain.capture_values import canonical_bytes, content_hash
from project_management.app.domain.captures import ArchiveError
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.contracts import ProjectError
from project_management.app.domain.summary_fragment_contracts import FragmentAcceptedSummary, FragmentAnalysisAttempt


def matches_fragment_baseline(item, recipe):
    """A shared recipe/projection label does not authorize reuse across profile pairs."""
    return (isinstance(item.summary, FragmentAcceptedSummary)
            and isinstance(item.attempt, FragmentAnalysisAttempt)
            and item.summary.recipe == recipe.name
            and item.summary.projection_schema_sha256 == recipe.projection_schema_sha256
            and load_fragment_recipe(plan_json=item.attempt.plan.canonical_json) == recipe)


class SummaryAdoptions:
    def _adoption_path(self, item):
        return f'analysis_adoptions/{content_hash(item.attempt.source_key)}/{item.summary.revision:08d}.json'

    def _adoption_binding(self, repository, item):
        summary = item.summary
        identity = ({'recipe': summary.recipe, 'projection_schema_sha256': summary.projection_schema_sha256,
                     'plan_digest': summary.plan_digest} if isinstance(summary, FragmentAcceptedSummary)
                    else {'profile_definition_sha256': summary.profile_definition_hash})
        return {
            **identity, 'project_id': repository.project.id, 'stage_id': repository.stage.id,
            'owner_subject': repository.owner_subject,
            'source_key_hash': content_hash(item.attempt.source_key),
            'summary_id': summary.summary_id, 'revision': summary.revision,
            'candidate_sha256': content_hash(summary.candidate),
            'target_capture_id': summary.target_capture_id, 'source_hash': summary.source_hash,
        }

    def _validate_adoption(self, repository, item, path):
        record = self._analysis_envelope(repository, path, 'adopted')
        try:
            binding = dict(record['payload'])
            adopted_at = datetime.fromisoformat(binding.pop('adopted_at'))
            if (record['attempt_id'] != item.attempt.attempt_id or adopted_at.utcoffset() is None
                    or canonical_bytes(binding) != canonical_bytes(self._adoption_binding(repository, item))):
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise AnalysisError('ANALYSIS_INVALID') from None

    def _analysis_is_adopted(self, repository, item):
        path = self._adoption_path(item)
        if path not in repository.list_files(path):
            return False
        self._validate_adoption(repository, item, path)
        return True

    def _trusted_analysis_baseline(self, repository, source_key, material, *, contract=None, model_identity=None,
                                   recipe=None):
        items = {self._adoption_path(item): item for item in material}
        adopted = []
        for path in repository.list_files(f'analysis_adoptions/{content_hash(source_key)}'):
            if path not in items:
                raise AnalysisError('ANALYSIS_INVALID')
            item = items[path]
            self._validate_adoption(repository, item, path)
            fragmented = isinstance(item.summary, FragmentAcceptedSummary)
            if recipe is not None:
                if not matches_fragment_baseline(item, recipe):
                    continue
            elif fragmented or contract is not None and item.summary.profile_definition_hash != contract.definition_hash:
                continue
            try:
                self._require_summary_current(repository, item.dependencies, model_identity=model_identity)
            except ProjectError as error:
                if not error.code.startswith(('INPUT_MODEL_USE_', 'INPUT_GRANT_')) and error.code != 'SOURCE_CHANGED':
                    raise
                continue
            adopted.append(item.summary)
        return max(adopted, key=lambda summary: summary.revision) if adopted else None

    def adopt_analysis(self, actor, project_id, stage_id, summary_id, *,
                       expected_revision, expected_content_sha256):
        with self._analysis_repository(actor, project_id, stage_id, observation=True) as repository:
            with repository.open_read_view() as view:
                item, _ = self._verified_summary_by_id(view, summary_id)
                self._require_summary_current(view, item.dependencies)
                summary = item.summary
                if (type(expected_revision) is not int or expected_revision != summary.revision
                        or expected_content_sha256 != content_hash(summary.candidate)):
                    raise AnalysisError('ANALYSIS_ACCEPTANCE_CONFLICT')
                if self._analysis_is_adopted(view, item):
                    return
                self._stage_for_write(actor, project_id, stage_id)
                if (repository.runtime / 'active-capture.json').exists():
                    raise ArchiveError('ARCHIVE_BUSY')
                try:
                    chain, _ = self._analysis_source(view, item.attempt.source_key)
                except AnalysisError:
                    raise AnalysisError('ANALYSIS_ACCEPTANCE_CONFLICT') from None
                if (len(self._analysis_accepted_paths(view, item.attempt.source_key)) != summary.revision
                        or chain[-1].capture_id != summary.target_capture_id
                        or chain[-1].source_hash != summary.source_hash):
                    raise AnalysisError('ANALYSIS_ACCEPTANCE_CONFLICT')
                payload = self._adoption_binding(view, item)
                payload['adopted_at'] = datetime.now(UTC).isoformat()
            envelope = self._analysis_event(item.attempt.attempt_id, 'adopted', payload)
            record_id = str(uuid.uuid5(uuid.UUID(summary.summary_id), 'adopted'))
            self._commit_analysis_event(repository, record_id, 'analysis_adoptions',
                                        self._adoption_path(item), envelope)
