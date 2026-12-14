from datetime import UTC, datetime
import math
import time

from project_management.app.domain.capture_values import canonical_bytes
from project_management.app.api.ai_profiles import load_task_contract
from project_management.app.domain.summary_contracts import AnalysisCancellation, AnalysisError, AnalysisStep
from project_management.app.domain.task_run_codec import cancellation_from_record, snapshot_from_record
from project_management.app.domain.task_run_observations import execution_is_settled, submit_was_rejected
from project_management.app.domain.task_runs import TaskPrincipal, TaskRunError
from project_management.app.domain.validation import supports_capture_query_kind
from project_management.services.summary_journal_reads import validate_principal
from project_management.app.domain.summary_use import SummaryUseError, SummaryUseSelection
from project_management.app.domain.summary_fragment_contracts import FragmentAnalysisAttempt, FragmentBudget
from project_management.services.summary_fragment_analysis import advance_fragment, cancel_fragment


class SummaryAnalysisService:
    def __init__(self, archive, contract, task_run_port, clock=None, *, supplemental_inputs=None):
        self.archive = archive
        self.contract = contract
        self.task_run_port = task_run_port
        self.clock = clock or (lambda: datetime.now(UTC))
        self.supplemental_inputs = supplemental_inputs
        if supplemental_inputs is not None:
            self.archive._summary_authority = supplemental_inputs

    def _model_identity(self):
        metadata = getattr(self.task_run_port, 'admission_metadata', None)
        return None if metadata is None else getattr(metadata(), 'model_identity', None)

    def _authority_arguments(self):
        return {} if self.supplemental_inputs is None else {'model_identity': self._model_identity()}

    def _read_attempt(self, arguments, principal):
        if self.supplemental_inputs is not None:
            return self.archive._read_analysis_for_observation(*arguments, principal=principal)
        return self.archive.read_analysis_attempt(*arguments)

    def recover(self, actor, project_id, stage_id, attempt_id, *, principal, observation_budget=None):
        self._require_capture_source(actor, project_id, stage_id)
        validate_principal(principal, actor.subject)
        attempt = self._read_attempt((actor, project_id, stage_id, attempt_id), principal)
        if attempt.principal != principal:
            raise AnalysisError('ANALYSIS_PRINCIPAL_MISMATCH')
        if not attempt.dispatched:
            raise AnalysisError('ANALYSIS_ATTEMPT_PENDING')
        if isinstance(attempt, FragmentAnalysisAttempt):
            return advance_fragment(self, (actor, project_id, stage_id, attempt_id), principal,
                                    observation_budget=observation_budget)
        contract = load_task_contract(
            attempt.request.profile_id, version=attempt.request.profile_version,
            definition_sha256=attempt.profile_definition_hash, output_schema_sha256=attempt.output_schema_hash,
        )
        recovery = SummaryAnalysisService(self.archive, contract, self.task_run_port, clock=self.clock,
                                          supplemental_inputs=self.supplemental_inputs)
        return recovery.advance(actor, project_id, stage_id, attempt_id, principal=principal,
                                observation_budget=observation_budget)

    def prepare(self, actor, project_id, stage_id, source_key, *, principal, deadline_at, cancel_requested=None,
                supplemental_uses=(), expected_capture_id=None, recipe=None, budget=None,
                merge_supplemental_uses=()):
        self._require_capture_source(actor, project_id, stage_id)
        validate_principal(principal, actor.subject)
        if recipe is not None:
            return self.archive.prepare_fragment_analysis(
                actor, project_id, stage_id, source_key, principal, deadline_at, recipe,
                FragmentBudget() if budget is None else budget, cancel_requested=cancel_requested,
                expected_capture_id=expected_capture_id, supplemental_uses=supplemental_uses,
                merge_supplemental_uses=merge_supplemental_uses, **self._authority_arguments(),
            )
        if budget is not None or merge_supplemental_uses:
            raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
        if (not isinstance(supplemental_uses, (tuple, list)) or len(supplemental_uses) > 1
                or any(not isinstance(row, SummaryUseSelection) for row in supplemental_uses)):
            raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
        if supplemental_uses and self.supplemental_inputs is None:
            raise SummaryUseError('INPUT_MODEL_USE_REQUIRED')
        return self.archive.prepare_analysis(
            actor, project_id, stage_id, source_key, self.contract, principal, deadline_at,
            cancel_requested=cancel_requested, supplemental_uses=supplemental_uses,
            expected_capture_id=expected_capture_id,
            **self._authority_arguments(),
        )

    def _require_capture_source(self, actor, project_id, stage_id):
        _, stage = self.archive._stage_for_read(actor, project_id, stage_id)
        if not supports_capture_query_kind(stage.descriptor.query_kind):
            raise AnalysisError('ANALYSIS_SOURCE_UNSUPPORTED')

    def _attempt(self, arguments, principal):
        validate_principal(principal, arguments[0].subject)
        attempt = self._read_attempt(arguments, principal)
        if not isinstance(principal, TaskPrincipal) or attempt.principal != principal:
            raise AnalysisError('ANALYSIS_PRINCIPAL_MISMATCH')
        if not isinstance(attempt, FragmentAnalysisAttempt):
            self.contract.validate_request(attempt.request)
        return attempt

    def _observations(self, arguments, attempt):
        observations = self.archive.read_analysis_observations(*arguments)
        latest = None
        acknowledgement = None
        for observation in observations:
            if not isinstance(observation, dict):
                raise AnalysisError('ANALYSIS_INVALID')
            try:
                if 'snapshot' in observation:
                    snapshot = snapshot_from_record(observation['snapshot'])
                    self.contract.validate_snapshot(attempt.request, snapshot)
                    if latest is not None and latest.run_id != snapshot.run_id:
                        raise AnalysisError('ANALYSIS_RESULT_INVALID')
                    latest = snapshot
                if 'cancel' in observation:
                    acknowledgement = cancellation_from_record(observation['cancel'])
                    if observation.get('run_id') != acknowledgement.run_id:
                        raise AnalysisError('ANALYSIS_RESULT_INVALID')
            except (TypeError, ValueError):
                raise AnalysisError('ANALYSIS_RESULT_INVALID') from None
        if acknowledgement is not None and latest is not None and acknowledgement.run_id != latest.run_id:
            raise AnalysisError('ANALYSIS_RESULT_INVALID')
        return latest, acknowledgement

    def _record_observation(self, arguments, observation, *, cancellation=False):
        recorded = self.archive.read_analysis_observations(*arguments)
        if recorded and canonical_bytes(recorded[-1]) == canonical_bytes(observation):
            return
        snapshot = observation.get('snapshot')
        terminal = snapshot is not None and execution_is_settled(snapshot)
        if len(recorded) >= 16 and not terminal and not cancellation:
            return
        try:
            self.archive.record_analysis_observation(*arguments, observation, cancellation=cancellation)
        except AnalysisError as error:
            if error.code != 'ANALYSIS_OBSERVATION_LIMIT' or not terminal:
                raise
            self.archive._record_analysis_settlement(*arguments, observation, self.contract)

    def advance(self, actor, project_id, stage_id, attempt_id, *, principal, cancel_requested=None,
                observation_budget=None):
        self._require_capture_source(actor, project_id, stage_id)
        if observation_budget is None:
            observation_deadline = time.monotonic() + 30
            observation_budget = lambda: observation_deadline - time.monotonic()

        def remaining():
            seconds = observation_budget()
            if type(seconds) not in (int, float) or not math.isfinite(seconds):
                raise AnalysisError('ANALYSIS_INVALID')
            if seconds <= 0:
                raise TaskRunError('RUN_UNAVAILABLE', runtime_code='runtime_call_timeout', retry='observe')
            return seconds

        def call(method, *args):
            if cancel_requested is not None and cancel_requested():
                raise AnalysisError('ANALYSIS_CANCELED')
            return method(*args, timeout=remaining())

        arguments = (actor, project_id, stage_id, attempt_id)
        attempt = self._attempt(arguments, principal)
        if isinstance(attempt, FragmentAnalysisAttempt):
            return advance_fragment(self, arguments, principal, cancel_requested=cancel_requested,
                                    observation_budget=observation_budget)
        snapshot, _ = self._observations(arguments, attempt)
        dispatched = attempt.dispatched
        operation = 'observe'
        try:
            if attempt.cancel_requested:
                canceled = self.cancel(
                    *arguments, principal=principal, timeout_seconds=min(10, remaining()),
                    observation_budget=observation_budget,
                )
                return AnalysisStep(canceled.state, attempt_id, error_code=canceled.error_code)
            if not attempt.dispatched and attempt.request.deadline_at <= self.clock():
                raise AnalysisError('ANALYSIS_DEADLINE_EXPIRED')
            remaining()
            if not attempt.dispatched:
                claimed = self.archive.claim_analysis_dispatch(
                    *arguments, cancel_requested=cancel_requested, **self._authority_arguments(),
                )
                dispatched = True
                operation = 'submit' if claimed else 'observe'
            if snapshot is None:
                if operation == 'submit':
                    snapshot = call(self.task_run_port.start, principal, attempt.request)
                else:
                    snapshot = call(self.task_run_port.lookup, principal, attempt.request)
                    if snapshot is None:
                        self._record_observation(
                            arguments, {'state': 'unknown', 'operation': 'lookup'},
                        )
                        return AnalysisStep('unknown', attempt_id)
            else:
                snapshot = call(self.task_run_port.get, principal, attempt.request, snapshot.run_id)
            self.contract.validate_snapshot(attempt.request, snapshot)
            self._record_observation(arguments, {'snapshot': snapshot})
            if snapshot.status in {'queued', 'running'}:
                return AnalysisStep(snapshot.status, attempt_id, error_code=snapshot.error_code)
            if snapshot.dispatch.uncertainty == 'unknown':
                return AnalysisStep('unknown', attempt_id, error_code=snapshot.error_code)
            if snapshot.status != 'succeeded':
                return AnalysisStep(snapshot.status, attempt_id, error_code=snapshot.error_code)
            if attempt.request.deadline_at <= self.clock():
                raise AnalysisError('ANALYSIS_DEADLINE_EXPIRED')
            operation = 'result'
            result = call(self.task_run_port.result, principal, attempt.request, snapshot.run_id)
            self.contract.validate_result(attempt.prepared, attempt.request, snapshot, result)
            remaining()
            if attempt.request.deadline_at <= self.clock():
                raise AnalysisError('ANALYSIS_DEADLINE_EXPIRED')
            accepted = self.archive.accept_analysis(
                *arguments, snapshot, result, self.contract, cancel_requested=cancel_requested,
                **self._authority_arguments(),
            )
            return AnalysisStep('accepted', attempt_id, accepted)
        except AnalysisError as error:
            if error.code == 'ANALYSIS_CANCELED':
                return AnalysisStep('canceled', attempt_id, error_code=error.code)
            raise
        except TaskRunError as error:
            code = error.runtime_code or error.code
            observation = {'code': code, 'retry': error.retry, 'operation': operation}
            state = 'rejected' if submit_was_rejected(observation) else 'unknown'
            if dispatched:
                self._record_observation(arguments, {
                    **observation, 'state': state,
                })
            return AnalysisStep(state, attempt_id, error_code=code)

    def cancel(self, actor, project_id, stage_id, attempt_id, *, principal, timeout_seconds=10,
               observation_budget=None):
        if (type(timeout_seconds) not in (int, float)
                or not math.isfinite(timeout_seconds) or timeout_seconds <= 0):
            raise AnalysisError('ANALYSIS_INVALID')
        deadline = time.monotonic() + timeout_seconds

        def call(method, *args):
            remaining = deadline - time.monotonic()
            if observation_budget is not None:
                remaining = min(remaining, observation_budget())
            if remaining <= 0:
                raise TaskRunError('RUN_UNAVAILABLE', runtime_code='runtime_call_timeout', retry='observe')
            return method(*args, timeout=remaining)

        arguments = (actor, project_id, stage_id, attempt_id)
        attempt = self._attempt(arguments, principal)
        if isinstance(attempt, FragmentAnalysisAttempt):
            return cancel_fragment(self, arguments, principal, timeout_seconds=timeout_seconds,
                                   observation_budget=observation_budget)
        attempt = self.archive.request_analysis_cancel(*arguments)
        if not attempt.dispatched:
            return AnalysisCancellation('canceled', attempt_id, None, None)
        snapshot, acknowledgement = self._observations(arguments, attempt)
        new_acknowledgement = False
        try:
            if snapshot is None:
                snapshot = call(self.task_run_port.lookup, principal, attempt.request)
                if snapshot is None:
                    self._record_observation(
                        arguments, {'state': 'cancel_requested', 'operation': 'lookup'},
                    )
                    return AnalysisCancellation('cancel_requested', attempt_id, None, None)
                self.contract.validate_snapshot(attempt.request, snapshot)
            if acknowledgement is not None and execution_is_settled(snapshot):
                return AnalysisCancellation(snapshot.status, attempt_id, snapshot.run_id, acknowledgement.canceled)
            if acknowledgement is None:
                acknowledgement = call(self.task_run_port.cancel, principal, snapshot.run_id)
                new_acknowledgement = True
                if acknowledgement.run_id != snapshot.run_id:
                    raise AnalysisError('ANALYSIS_RESULT_INVALID')
            current = call(self.task_run_port.get, principal, attempt.request, snapshot.run_id)
            self.contract.validate_snapshot(attempt.request, current)
            if current.run_id != snapshot.run_id:
                raise AnalysisError('ANALYSIS_RESULT_INVALID')
            observation = {'snapshot': current}
            if new_acknowledgement:
                observation.update(run_id=current.run_id, cancel=acknowledgement)
            self._record_observation(arguments, observation, cancellation=new_acknowledgement)
            state = current.status if execution_is_settled(current) else 'cancel_requested'
            return AnalysisCancellation(state, attempt_id, current.run_id, acknowledgement.canceled)
        except TaskRunError as error:
            run_id = None if snapshot is None else snapshot.run_id
            observation = {
                'state': 'cancel_requested', 'run_id': run_id,
                'code': error.runtime_code or error.code, 'retry': error.retry,
            }
            if snapshot is not None:
                observation['snapshot'] = snapshot
            if new_acknowledgement:
                observation['cancel'] = acknowledgement
            self._record_observation(
                arguments, observation, cancellation=new_acknowledgement,
            )
            return AnalysisCancellation(
                'cancel_requested', attempt_id, run_id,
                None if acknowledgement is None else acknowledgement.canceled,
                error.runtime_code or error.code,
            )
