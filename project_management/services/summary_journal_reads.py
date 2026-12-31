from copy import deepcopy
from dataclasses import replace
from datetime import datetime
import uuid

from project_management.app.domain.capture_values import (
    canonical_bytes, content_hash, decode_json, decode_snapshot, sha256_bytes,
)
from project_management.app.domain.captures import SourceChainKey
from project_management.app.domain.summary_contracts import (
    AcceptedSummary, AnalysisAttempt, AnalysisError, AnalysisReview, PreparedAnalysis,
)
from project_management.app.domain.summary_input import MAX_CHAIN, complete_source
from project_management.storage.paths import validate_uuid
from project_management.app.domain.task_run_codec import principal_from_record, request_from_record
from project_management.app.domain.task_runs import TaskPrincipal
from project_management.app.spi.archive_reads import ArchiveBlobRequest
from project_management.app.api.ai_profiles import load_task_contract
from project_management.services.summary_material import verified_accepted_material
from project_management.services.summary_fragment_records import read_attempt as read_fragment_attempt, accepted_from_record
from project_management.app.domain.summary_fragment_contracts import FragmentAnalysisAttempt


def validate_principal(principal, owner_subject):
    if not isinstance(principal, TaskPrincipal) or principal.subject != owner_subject:
        raise AnalysisError('ANALYSIS_PRINCIPAL_MISMATCH')


class SummaryJournalReads:
    def _analysis_envelope(self, repository, path, kind):
        return self._decode_analysis_envelope(repository.read_file(path), kind)

    def _decode_analysis_envelope(self, data, kind):
        value = decode_json(data)
        if (not isinstance(value, dict) or type(value.get('schema_version')) is not int
                or value['schema_version'] not in (2, 3) or value.get('kind') != kind
                or not isinstance(value.get('payload'), dict)):
            raise AnalysisError('ANALYSIS_INVALID')
        validate_uuid(value.get('attempt_id'))
        return value

    def _analysis_source(self, repository, source_key):
        chain, snapshots, _ = self._analysis_source_state(repository, source_key)
        return chain, snapshots

    def _analysis_source_state(self, repository, source_key, *, allow_partial_reuse=False):
        with repository.open_read_view() as view:
            head = view.head()
            manifests = self._manifests(view, head)
            if not manifests:
                raise AnalysisError('ANALYSIS_SOURCE_INCOMPLETE')
            current = manifests[-1]
            chain = tuple(self._source_chain_from_manifests(manifests, source_key))
            if len(chain) > MAX_CHAIN:
                raise AnalysisError('ANALYSIS_CHAIN_LIMIT')
            reusable_partial = (
                allow_partial_reuse and view.stage.descriptor.query_kind == 'frozen_work_items'
                and current.failure_code == 'CAPTURE_DETAILS_PENDING'
            )
            if (not chain or (not current.complete and not reusable_partial)
                    or current.membership.coverage.state != 'complete'
                    or current.intent.capture_id != chain[-1].capture_id
                    or source_key.rule_hash != view.stage.definition_hash
                    or not any(self._source_key(current.intent, member) == source_key for member in current.membership.items)):
                raise AnalysisError('ANALYSIS_SOURCE_INCOMPLETE')
            contents = view.read_files(tuple(ArchiveBlobRequest(head, reference.git_path) for reference in chain))
            snapshots = []
            for reference, data in zip(chain, contents, strict=True):
                snapshot = decode_snapshot(data)
                if self._source_hash(snapshot) != reference.source_hash or snapshot.identity != reference.identity:
                    raise AnalysisError('ANALYSIS_SOURCE_CHANGED')
                snapshots.append(snapshot)
            if not complete_source(snapshots[-1]):
                raise AnalysisError('ANALYSIS_SOURCE_INCOMPLETE')
            return chain, tuple(snapshots), current.complete

    def _analysis_attempt(self, repository, attempt_id):
        return self._analysis_attempt_material(repository, attempt_id)[0]

    def _analysis_attempt_material(self, repository, attempt_id, *, reuse_paths=False):
        validate_uuid(attempt_id)
        path = f'analysis_attempts/{attempt_id}/intent.json'
        envelope = self._analysis_envelope(repository, path, 'intent')
        if envelope['schema_version'] == 3:
            attempt, paths = read_fragment_attempt(repository, attempt_id, envelope)
            if self._analysis_cancel_requested(repository, attempt_id, envelope, paths=paths):
                attempt = replace(attempt, cancel_requested=True)
            return attempt, envelope, paths if reuse_paths else None
        try:
            data = dict(envelope['payload'])
            data['source_key'] = SourceChainKey(**data['source_key'])
            prepared = dict(data['prepared'])
            prepared['source_key'] = SourceChainKey(**prepared['source_key'])
            data['prepared'] = PreparedAnalysis(**prepared)
            data['principal'] = principal_from_record(data['principal'])
            data['request'] = request_from_record(data['request'])
            attempt = AnalysisAttempt(**data)
            validate_principal(attempt.principal, repository.owner_subject)
            if (type(attempt.prepared.expected_revision) is not int or attempt.prepared.expected_revision < 0
                    or attempt.attempt_id != attempt_id or envelope['attempt_id'] != attempt_id
                    or attempt.project_id != repository.project.id or attempt.stage_id != repository.stage.id
                    or attempt.source_key != attempt.prepared.source_key
                    or str(uuid.uuid5(uuid.UUID(attempt.stage_id), attempt.prepared.input_hash)) != attempt_id
                    or attempt.request.client_run_key != attempt_id
                    or attempt.request.input_json != attempt.prepared.input_content
                    or attempt.request.input_sha256 != attempt.prepared.input_hash
                    or attempt.request.profile_definition_sha256 != attempt.profile_definition_hash
                    or attempt.request.output_schema_sha256 != attempt.output_schema_hash
                    or sha256_bytes(attempt.prepared.input_content.encode()) != attempt.prepared.input_hash):
                raise ValueError
            # Only locked write preparation reuses this call-local, pre-append listing.
            paths = tuple(repository.list_files(f'analysis_attempts/{attempt_id}')) if reuse_paths else None
            if self._analysis_cancel_requested(repository, attempt_id, envelope, paths=paths):
                attempt = replace(attempt, cancel_requested=True)
            dispatch_path = f'analysis_attempts/{attempt_id}/dispatch.json'
            if dispatch_path in (repository.list_files(f'analysis_attempts/{attempt_id}') if paths is None else paths):
                dispatch = self._analysis_envelope(repository, dispatch_path, 'dispatch')
                if (dispatch['attempt_id'] != attempt_id
                        or dispatch['payload']['intent_hash'] != content_hash(envelope)):
                    raise ValueError
                attempt = replace(attempt, dispatched=True)
            return attempt, envelope, paths
        except (KeyError, ValueError, TypeError, AttributeError):
            raise AnalysisError('ANALYSIS_INVALID') from None

    def _analysis_cancel_requested(self, repository, attempt_id, intent, *, paths=None):
        path = f'analysis_attempts/{attempt_id}/cancel.json'
        if path not in (repository.list_files(f'analysis_attempts/{attempt_id}') if paths is None else paths):
            return False
        cancel = self._analysis_envelope(repository, path, 'cancel')
        return self._decode_analysis_cancel(attempt_id, intent, cancel)

    def _decode_analysis_cancel(self, attempt_id, intent, cancel):
        try:
            if (cancel['attempt_id'] != attempt_id
                    or cancel['payload']['intent_hash'] != content_hash(intent)
                    or type(cancel['payload']['requested_at']) is not str):
                raise ValueError
            datetime.fromisoformat(cancel['payload']['requested_at'])
            return True
        except (KeyError, ValueError, TypeError):
            raise AnalysisError('ANALYSIS_INVALID') from None

    def _analysis_accepted(self, repository, source_key):
        paths = self._analysis_accepted_paths(repository, source_key)
        if not paths:
            return None, None
        return self._analysis_accepted_record(repository, source_key, paths[-1], len(paths))

    def _analysis_accepted_history(self, repository, source_key):
        paths = self._analysis_accepted_paths(repository, source_key)
        return tuple(self._analysis_accepted_record(repository, source_key, path, index)
                     for index, path in enumerate(paths, 1))

    def _analysis_accepted_paths(self, repository, source_key):
        source_hash = content_hash(source_key)
        paths = sorted(repository.list_files(f'accepted_summaries/{source_hash}'))
        if len(paths) > MAX_CHAIN:
            raise AnalysisError('ANALYSIS_CHAIN_LIMIT')
        for index, path in enumerate(paths, 1):
            if path != f'accepted_summaries/{source_hash}/{index:08d}.json':
                raise AnalysisError('ANALYSIS_INVALID')
        return paths

    def _analysis_accepted_record(self, repository, source_key, path, revision):
        source_hash = content_hash(source_key)
        value = self._analysis_envelope(repository, path, 'accepted')
        try:
            summary = (accepted_from_record(value['payload']['summary']) if value['schema_version'] == 3
                       else AcceptedSummary(**value['payload']['summary']))
            if (value.get('source_key_hash') != source_hash or type(value.get('revision')) is not int
                    or value['revision'] != revision or type(summary.revision) is not int
                    or summary.revision != revision
                    or summary.candidate['binding']['project_id'] != repository.project.id
                    or summary.candidate['binding']['stage_id'] != repository.stage.id
                    or summary.candidate['input_hash'] != summary.input_hash):
                raise ValueError
            return summary, value
        except (KeyError, ValueError, TypeError):
            raise AnalysisError('ANALYSIS_INVALID') from None

    def _analysis_observation_paths(self, repository, attempt_id):
        paths = sorted(repository.list_files(f'analysis_attempts/{attempt_id}/observations'))
        if any(path != f'analysis_attempts/{attempt_id}/observations/{index:08d}.json'
               for index, path in enumerate(paths, 1)):
            raise AnalysisError('ANALYSIS_INVALID')
        return paths

    def read_analysis_attempt(self, actor, project_id, stage_id, attempt_id):
        with self._summary_boundary(actor, project_id):
            repository = self._read_repository(actor, project_id, stage_id)
            attempt = self._analysis_attempt(repository, attempt_id)
            self._require_summary_current(repository, self._summary_dependencies(repository, attempt.prepared))
            return attempt

    def _verified_summary_by_id(self, repository, summary_id):
        validate_uuid(summary_id)
        paths = repository.list_files('accepted_summaries')
        contents = repository.read_files(tuple(ArchiveBlobRequest(repository.head(), path) for path in paths))
        matches = []
        for path, data in zip(paths, contents, strict=True):
            envelope = self._decode_analysis_envelope(data, 'accepted')
            value = envelope['payload'].get('summary')
            if not isinstance(value, dict):
                raise AnalysisError('ANALYSIS_INVALID')
            if value.get('summary_id') != summary_id:
                continue
            attempt = self._analysis_attempt(repository, envelope['attempt_id'])
            contract = None
            if not isinstance(attempt, FragmentAnalysisAttempt):
                request = attempt.request
                contract = load_task_contract(
                    request.profile_id, version=request.profile_version,
                    definition_sha256=request.profile_definition_sha256,
                    output_schema_sha256=request.output_schema_sha256,
                )
            chain = tuple(self._source_chain(repository, attempt.source_key, repository.head()))
            material = verified_accepted_material(
                self, repository, attempt.source_key, contract, chain, through_revision=value.get('revision'),
            )
            selected = next((item for item in material if item.summary.summary_id == summary_id), None)
            if (selected is None
                    or path != f'accepted_summaries/{content_hash(attempt.source_key)}/{selected.summary.revision:08d}.json'):
                raise AnalysisError('ANALYSIS_RESULT_INVALID')
            matches.append((selected, material))
        if len(matches) != 1:
            raise AnalysisError('ANALYSIS_INVALID')
        return matches[0]

    def read_analysis_trust(self, actor, project_id, stage_id, summary_id):
        repository = self._read_repository(actor, project_id, stage_id)
        with self._summary_boundary(actor, project_id), repository.open_read_view() as view:
            item, _ = self._verified_summary_by_id(view, summary_id)
            self._require_summary_current(view, item.dependencies)
            return 'human_adopted' if self._analysis_is_adopted(view, item) else 'system_validated'

    def read_analysis_review(self, actor, project_id, stage_id, summary_id):
        repository = self._read_repository(actor, project_id, stage_id)
        with self._summary_boundary(actor, project_id), repository.open_read_view() as view:
            item, _ = self._verified_summary_by_id(view, summary_id)
            self._require_summary_current(view, item.dependencies)
            summary = item.summary
            source_input = decode_json(item.prepared.input_content.encode('utf-8'))
            return AnalysisReview(
                summary_id=summary.summary_id, revision=summary.revision,
                source_key=item.attempt.source_key, target_capture_id=summary.target_capture_id,
                candidate_sha256=content_hash(summary.candidate),
                trust_level='human_adopted' if self._analysis_is_adopted(view, item) else 'system_validated',
                candidate=deepcopy(summary.candidate), evidence=tuple(deepcopy(source_input['evidence'])),
            )

    def read_analysis_observations(self, actor, project_id, stage_id, attempt_id):
        repository = self._read_repository(actor, project_id, stage_id)
        self._analysis_attempt(repository, attempt_id)
        return self._analysis_observations(repository, attempt_id)

    def _analysis_observations(self, repository, attempt_id):
        observations = []
        with repository.open_read_view() as view:
            paths = list(self._analysis_observation_paths(view, attempt_id))
            settlement = f'analysis_attempts/{attempt_id}/settlement.json'
            if settlement in view.list_files(f'analysis_attempts/{attempt_id}'):
                paths.append(settlement)
            contents = view.read_files(tuple(ArchiveBlobRequest(view.head(), path) for path in paths))
            for path, data in zip(paths, contents, strict=True):
                envelope = self._decode_analysis_envelope(data, 'settlement' if path == settlement else 'observation')
                if envelope['attempt_id'] != attempt_id:
                    raise AnalysisError('ANALYSIS_INVALID')
                observations.append(deepcopy(envelope['payload']))
        return tuple(observations)
