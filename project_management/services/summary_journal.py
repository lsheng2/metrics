from contextlib import contextmanager
from datetime import UTC, datetime
import uuid

from project_management.app.domain.capture_values import canonical_bytes, content_hash, decode_json
from project_management.app.domain.captures import ArchiveError
from project_management.app.domain.contracts import ProjectError
from project_management.app.domain.summary_contracts import (
    AcceptedSummary, AnalysisAttempt, AnalysisError, AnalysisPreparation,
)
from project_management.app.domain.summary_attempts import attempt_blocks_new_input
from project_management.app.domain.summary_delta import build_analysis_input
from project_management.app.api.ai_profiles import load_task_contract
from project_management.app.domain.summary_input import unchanged_since
from project_management.app.domain.task_run_codec import cancellation_from_record, snapshot_from_record
from project_management.app.domain.task_run_observations import execution_is_settled
from project_management.services.summary_journal_reads import SummaryJournalReads, complete_source, validate_principal
from project_management.services.summary_material import verified_accepted_material
from project_management.services.summary_adoption import SummaryAdoptions
from project_management.services.summary_authority import SummaryAuthority
from project_management.services.summary_supplemental import (
    append_current_supplemental, verify_retained_supplemental_input,
)
from project_management.app.domain.summary_use import SummaryUseSelection, SummaryUseError
from project_management.storage.admission import admit, finalize_growth


from project_management.services.summary_fragment_journal import FragmentJournal
from project_management.services.summary_fragment_records import blocks_new_input as fragment_blocks_new_input
from project_management.app.domain.summary_fragment_contracts import FragmentAnalysisAttempt, FragmentAcceptedSummary


class SummaryJournal(FragmentJournal, SummaryAuthority, SummaryAdoptions, SummaryJournalReads):
    @contextmanager
    def _analysis_repository(self, actor, project_id, stage_id, *, observation=False):
        access = self._stage_for_read if observation else self._stage_for_write
        project, stage = access(actor, project_id, stage_id)
        self._validate_root_before_lock()
        with self._summary_boundary(actor, project_id), self._locks(project, stage):
            project, stage = access(actor, project_id, stage_id)
            repository = self.repository_factory.open(self.config, project, stage, actor.subject)
            repository.verify_identity()
            if not observation and (repository.runtime / 'active-capture.json').exists():
                raise ArchiveError('ARCHIVE_BUSY')
            yield repository

    def prepare_analysis(self, actor, project_id, stage_id, source_key, contract, principal, deadline_at,
                         *, cancel_requested=None, supplemental_uses=(), model_identity=None,
                         expected_capture_id=None):
        validate_principal(principal, actor.subject)
        contract = load_task_contract(
            contract.profile.id, version=contract.profile.version,
            definition_sha256=contract.definition_hash, output_schema_sha256=contract.output_schema_hash,
        )
        if contract.definition_hash != load_task_contract(contract.profile.id).definition_hash:
            raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
        with self._analysis_repository(actor, project_id, stage_id) as repository:
            chain, snapshots, source_complete = self._analysis_source_state(
                repository, source_key, allow_partial_reuse=True,
            )
            if expected_capture_id is not None and chain[-1].capture_id != expected_capture_id:
                raise AnalysisError('ANALYSIS_SOURCE_CHANGED')
            material = verified_accepted_material(self, repository, source_key, contract, chain, snapshots)
            accepted = material[-1].summary if material else None
            # Validate explicit selection even on a no-work path.
            current_uses = []
            if supplemental_uses:
                selected = build_analysis_input(project_id, repository.stage, source_key, chain, snapshots,
                                                contract.profile_ref, expected_revision=accepted.revision if accepted else 0)
                selected = append_current_supplemental(
                    getattr(self, '_summary_authority', None), actor, project_id, stage_id, selected,
                    supplemental_uses, contract=contract, model_identity=model_identity,
                )
                current_uses = decode_json(selected.input_content.encode()).get('supplemental', [])
            if accepted is not None:
                previous_uses = decode_json(material[-1].prepared.input_content.encode()).get('supplemental', [])
                if (not isinstance(accepted, FragmentAcceptedSummary)
                        and accepted.profile_definition_hash == contract.definition_hash
                        and previous_uses == current_uses
                        and unchanged_since(accepted.target_capture_id, accepted.source_hash, chain)):
                    start = next(index for index, row in enumerate(chain) if row.capture_id == accepted.target_capture_id)
                    if all(complete_source(snapshot) for snapshot in snapshots[start:]):
                        try:
                            self._require_summary_current(repository, material[-1].dependencies,
                                                          model_identity=model_identity)
                        except ProjectError as error:
                            if supplemental_uses or not error.code.startswith(('INPUT_MODEL_USE_', 'INPUT_GRANT_')):
                                raise
                        else:
                            return AnalysisPreparation('no_work', attempt=material[-1].attempt, accepted=accepted)
            if not source_complete:
                raise AnalysisError('ANALYSIS_SOURCE_INCOMPLETE')
            baseline = self._trusted_analysis_baseline(repository, source_key, material, contract=contract,
                                                       model_identity=model_identity)
            prepared = build_analysis_input(project_id, repository.stage, source_key, chain, snapshots,
                                            contract.profile_ref, baseline,
                                            expected_revision=accepted.revision if accepted else 0)
            prepared = append_current_supplemental(
                getattr(self, '_summary_authority', None), actor, project_id, stage_id, prepared,
                supplemental_uses, contract=contract, model_identity=model_identity,
            )
            dependencies = self._summary_dependencies(repository, prepared)
            if dependencies and model_identity is None:
                raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
            self._require_summary_current(repository, dependencies, model_identity=model_identity)
            contract.validate_input(decode_json(prepared.input_content.encode('utf-8')))
            attempt_id = str(uuid.uuid5(uuid.UUID(stage_id), prepared.input_hash))
            intent_path = f'analysis_attempts/{attempt_id}/intent.json'
            if intent_path in repository.list_files(f'analysis_attempts/{attempt_id}'):
                existing = self._analysis_attempt(repository, attempt_id)
                if existing.principal != principal:
                    raise AnalysisError('ANALYSIS_PRINCIPAL_MISMATCH')
                return AnalysisPreparation('ready', existing)
            self._cancel_if_requested(cancel_requested)
            self._require_no_pending_analysis(repository, source_key, contract, material, chain[-1].capture_id)
            self._analysis_deadline(deadline_at)
            request = contract.make_request(prepared, attempt_id, deadline_at)
            contract.validate_request(request)
            attempt = AnalysisAttempt(attempt_id, project_id, stage_id, source_key, principal, prepared, request,
                                      contract.definition_hash, contract.output_schema_hash)
            self._append_analysis(repository, attempt_id, 'intent', attempt, intent_path)
            return AnalysisPreparation('ready', self._analysis_attempt(repository, attempt_id))

    def claim_analysis_dispatch(self, actor, project_id, stage_id, attempt_id, *, cancel_requested=None,
                                model_identity=None):
        with self._analysis_repository(actor, project_id, stage_id) as repository:
            attempt, intent, _ = self._analysis_attempt_material(repository, attempt_id, reuse_paths=True)
            if attempt.cancel_requested:
                raise AnalysisError('ANALYSIS_CANCELED')
            self._cancel_if_requested(cancel_requested)
            self._analysis_deadline(attempt.request.deadline_at)
            if len(self._analysis_observation_paths(repository, attempt_id)) >= 16:
                raise AnalysisError('ANALYSIS_OBSERVATION_LIMIT')
            if attempt.dispatched:
                return False
            if attempt.profile_definition_hash != load_task_contract(attempt.request.profile_id).definition_hash:
                raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
            if attempt.request.profile_version == '4' and getattr(self, '_summary_authority', None) is not None:
                verify_retained_supplemental_input(
                    self, getattr(self, '_summary_authority', None), actor, project_id, stage_id,
                    attempt.prepared, model_identity=model_identity,
                )
            else:
                self._require_summary_current(repository, self._summary_dependencies(repository, attempt.prepared),
                                              model_identity=model_identity)
            chain, _ = self._analysis_source(repository, attempt.source_key)
            if chain[-1].capture_id != attempt.prepared.target_capture_id:
                raise AnalysisError('ANALYSIS_SOURCE_CHANGED')
            payload = {'intent_hash': content_hash(intent), 'claimed_at': datetime.now(UTC).isoformat()}
            self._append_analysis(repository, attempt_id, 'dispatch', payload,
                                  f'analysis_attempts/{attempt_id}/dispatch.json')
            return True

    def request_analysis_cancel(self, actor, project_id, stage_id, attempt_id):
        with self._analysis_repository(actor, project_id, stage_id, observation=True) as repository:
            attempt, intent, _ = self._analysis_attempt_material(repository, attempt_id, reuse_paths=True)
            self._require_summary_current(repository, self._summary_dependencies(repository, attempt.prepared))
            if attempt.cancel_requested:
                return attempt
            payload = {'intent_hash': content_hash(intent), 'requested_at': datetime.now(UTC).isoformat()}
            self._append_analysis(repository, attempt_id, 'cancel', payload,
                                  f'analysis_attempts/{attempt_id}/cancel.json')
            return self._analysis_attempt(repository, attempt_id)

    def record_analysis_observation(self, actor, project_id, stage_id, attempt_id, observation, *, cancellation=False):
        with self._analysis_repository(actor, project_id, stage_id, observation=True) as repository:
            attempt, _, _ = self._analysis_attempt_material(repository, attempt_id, reuse_paths=True)
            if not attempt.dispatched:
                raise AnalysisError('ANALYSIS_INVALID')
            paths = self._analysis_observation_paths(repository, attempt_id)
            sequence = len(paths) + 1
            if cancellation:
                if not attempt.cancel_requested:
                    raise AnalysisError('ANALYSIS_CANCELED')
                cancellation_recorded = any('cancel' in self._analysis_envelope(repository, path, 'observation')['payload']
                                            for path in paths)
                if cancellation_recorded or sequence > 17:
                    raise AnalysisError('ANALYSIS_OBSERVATION_LIMIT')
            elif sequence > 16:
                raise AnalysisError('ANALYSIS_OBSERVATION_LIMIT')
            self._append_analysis(repository, attempt_id, 'observation', observation,
                                  f'analysis_attempts/{attempt_id}/observations/{sequence:08d}.json',
                                  event_name=f'observation:{sequence:08d}')

    def _record_analysis_settlement(self, actor, project_id, stage_id, attempt_id, observation, contract):
        with self._analysis_repository(actor, project_id, stage_id, observation=True) as repository:
            attempt, _, paths = self._analysis_attempt_material(repository, attempt_id, reuse_paths=True)
            if not attempt.dispatched or len(self._analysis_observation_paths(repository, attempt_id)) not in {16, 17}:
                raise AnalysisError('ANALYSIS_INVALID')
            try:
                data = decode_json(canonical_bytes(observation))
                snapshot = snapshot_from_record(data['snapshot'])
                if 'cancel' in data:
                    acknowledgment = cancellation_from_record(data['cancel'])
                    if (not attempt.cancel_requested or acknowledgment.run_id != snapshot.run_id
                            or data.get('run_id') != snapshot.run_id):
                        raise ValueError
            except (KeyError, TypeError, ValueError):
                raise AnalysisError('ANALYSIS_RESULT_INVALID') from None
            contract.validate_snapshot(attempt.request, snapshot)
            if not execution_is_settled(snapshot):
                raise AnalysisError('ANALYSIS_RESULT_INVALID')
            for previous in self._analysis_observations(repository, attempt_id):
                if 'snapshot' in previous:
                    recorded = snapshot_from_record(previous['snapshot'])
                    contract.validate_snapshot(attempt.request, recorded)
                    if recorded.run_id != snapshot.run_id:
                        raise AnalysisError('ANALYSIS_RESULT_INVALID')
            path = f'analysis_attempts/{attempt_id}/settlement.json'
            if path in paths:
                existing = self._analysis_envelope(repository, path, 'settlement')
                if existing['attempt_id'] != attempt_id or canonical_bytes(existing['payload']) != canonical_bytes(data):
                    raise AnalysisError('ANALYSIS_RESULT_INVALID')
                return
            self._append_analysis(repository, attempt_id, 'settlement', data, path)

    def accept_analysis(self, actor, project_id, stage_id, attempt_id, snapshot, result, contract,
                        *, cancel_requested=None, model_identity=None):
        with self._analysis_repository(actor, project_id, stage_id) as repository:
            attempt = self._analysis_attempt(repository, attempt_id)
            if not attempt.dispatched:
                raise AnalysisError('ANALYSIS_INVALID')
            dependencies = self._summary_dependencies(repository, attempt.prepared)
            self._require_summary_current(repository, dependencies, model_identity=model_identity)
            for dispatch in (snapshot.dispatch, result.dispatch):
                self._require_summary_current(
                    repository, dependencies, model_identity={'provider': dispatch.provider, 'model': dispatch.model},
                )
            for accepted, record in self._analysis_accepted_history(repository, attempt.source_key):
                if record['attempt_id'] == attempt_id:
                    request = attempt.request
                    historical_contract = load_task_contract(
                        request.profile_id, version=request.profile_version,
                        definition_sha256=request.profile_definition_sha256,
                        output_schema_sha256=request.output_schema_sha256,
                    )
                    candidate = historical_contract.validate_result(attempt.prepared, request, snapshot, result)
                    if (canonical_bytes(accepted.run_result) != canonical_bytes(result)
                            or canonical_bytes(accepted.candidate) != canonical_bytes(candidate)):
                        raise AnalysisError('ANALYSIS_RESULT_INVALID')
                    chain = tuple(self._source_chain(repository, attempt.source_key, repository.head()))
                    material = verified_accepted_material(
                        self, repository, attempt.source_key, contract, chain, through_revision=accepted.revision,
                    )
                    return material[-1].summary
            candidate = contract.validate_result(attempt.prepared, attempt.request, snapshot, result)
            if attempt.cancel_requested:
                raise AnalysisError('ANALYSIS_CANCELED')
            self._cancel_if_requested(cancel_requested)
            self._analysis_deadline(attempt.request.deadline_at)
            try:
                chain, sources = self._analysis_source(repository, attempt.source_key)
            except AnalysisError:
                raise AnalysisError('ANALYSIS_ACCEPTANCE_CONFLICT') from None
            target = chain[-1]
            if (target.capture_id != attempt.prepared.target_capture_id
                    or target.source_hash != attempt.prepared.source_hash):
                raise AnalysisError('ANALYSIS_ACCEPTANCE_CONFLICT')
            material = verified_accepted_material(self, repository, attempt.source_key, contract, chain, sources)
            existing = material[-1].summary if material else None
            if attempt.prepared.expected_revision != (existing.revision if existing else 0):
                raise AnalysisError('ANALYSIS_ACCEPTANCE_CONFLICT')
            baseline = self._trusted_analysis_baseline(
                repository, attempt.source_key, material, contract=contract,
                model_identity={'provider': snapshot.dispatch.provider, 'model': snapshot.dispatch.model},
            )
            rebuilt = build_analysis_input(project_id, repository.stage, attempt.source_key, chain, sources,
                                           contract.profile_ref, baseline,
                                           expected_revision=existing.revision if existing else 0)
            rows = decode_json(attempt.prepared.input_content.encode()).get('supplemental', ())
            selections = tuple(SummaryUseSelection(row['use_id'], row['use_revision'], row['capture_id']) for row in rows)
            rebuilt = append_current_supplemental(
                getattr(self, '_summary_authority', None), actor, project_id, stage_id, rebuilt, selections,
                contract=contract, model_identity={'provider': snapshot.dispatch.provider, 'model': snapshot.dispatch.model},
            )
            if rebuilt != attempt.prepared:
                raise AnalysisError('ANALYSIS_ACCEPTANCE_CONFLICT')
            accepted = AcceptedSummary(str(uuid.uuid5(uuid.UUID(attempt_id), 'accepted')), rebuilt.expected_revision + 1,
                                       target.capture_id, target.source_hash, contract.definition_hash,
                                       attempt.prepared.input_hash, candidate, decode_json(canonical_bytes(result)))
            key_hash = content_hash(attempt.source_key)
            envelope = self._analysis_event(attempt_id, 'accepted', {'summary': accepted, 'snapshot': snapshot})
            envelope.update(source_key_hash=key_hash, revision=accepted.revision)
            record_id = str(uuid.uuid5(uuid.UUID(stage_id), f'accepted:{key_hash}:{accepted.revision:08d}'))
            path = f'accepted_summaries/{key_hash}/{accepted.revision:08d}.json'
            self._commit_analysis_event(repository, record_id, 'accepted_summaries', path, envelope)
            return self._analysis_accepted(repository, attempt.source_key)[0]

    def _require_no_pending_analysis(self, repository, source_key, contract, material, target_capture_id):
        accepted_ids = {item.attempt.attempt_id for item in material}
        for path in repository.list_files('analysis_attempts'):
            if path.endswith('/intent.json'):
                attempt = self._analysis_attempt(repository, path.split('/')[1])
                if attempt.source_key == source_key:
                    if isinstance(attempt, FragmentAnalysisAttempt):
                        if fragment_blocks_new_input(self, repository, attempt,
                                                     accepted_attempt_ids=accepted_ids,
                                                     target_capture_id=target_capture_id):
                            raise AnalysisError('ANALYSIS_ATTEMPT_PENDING')
                        continue
                    observations = self._analysis_observations(repository, attempt.attempt_id)
                    historical = load_task_contract(
                        attempt.request.profile_id, version=attempt.request.profile_version,
                        definition_sha256=attempt.profile_definition_hash,
                        output_schema_sha256=attempt.output_schema_hash,
                    )
                    if attempt_blocks_new_input(attempt, observations, historical,
                                                accepted_attempt_ids=accepted_ids,
                                                target_capture_id=target_capture_id):
                        raise AnalysisError('ANALYSIS_ATTEMPT_PENDING')

    def _analysis_deadline(self, value):
        if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
            raise AnalysisError('ANALYSIS_INVALID')
        remaining = (value - datetime.now(UTC)).total_seconds()
        if remaining <= 0:
            raise AnalysisError('ANALYSIS_DEADLINE_EXPIRED')
        if remaining > 600:
            raise AnalysisError('ANALYSIS_INVALID')

    def _cancel_if_requested(self, cancel_requested):
        if cancel_requested is not None and cancel_requested():
            raise AnalysisError('ANALYSIS_CANCELED')

    def _analysis_event(self, attempt_id, kind, payload):
        return {'schema_version': 2, 'kind': kind, 'attempt_id': attempt_id, 'payload': payload}

    def _append_analysis(self, repository, attempt_id, kind, payload, path, *, event_name=None):
        envelope = self._analysis_event(attempt_id, kind, payload)
        record_id = str(uuid.uuid5(uuid.UUID(attempt_id), event_name or kind))
        self._commit_analysis_event(repository, record_id, 'analysis_attempts', path, envelope)

    def _commit_analysis_event(self, repository, record_id, namespace, path, envelope, *, expected_head=...):
        payload = canonical_bytes(envelope)
        admit(self.config.root, repository.stage_root, repository.archive / namespace,
              self.config.limits, finalize_growth(1, len(payload)))
        head = repository.head() if expected_head is ... else expected_head
        repository.append_record(record_id, namespace, {path: payload}, expected_head=head,
                                 record_fingerprint=content_hash(envelope))
