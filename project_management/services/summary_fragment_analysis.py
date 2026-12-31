"""Bounded application orchestration over the existing native task-run port."""
import math
import time

from project_management.app.domain.summary_contracts import AnalysisCancellation, AnalysisError, AnalysisStep
from project_management.app.domain.summary_fragment_contracts import FragmentRunError
from project_management.app.domain.task_run_observations import execution_is_settled
from project_management.app.domain.task_runs import TaskRunError
from project_management.services.summary_fragment_records import contract_for_request


def advance_fragment(service, arguments, principal, *, cancel_requested=None, observation_budget=None):
    attempt, receipts, active, accepted = service.archive._fragment_progress(*arguments, principal)
    if accepted is not None:
        return AnalysisStep('accepted', attempt.attempt_id, accepted)
    deadline = time.monotonic() + 30

    def remaining():
        seconds = deadline - time.monotonic() if observation_budget is None else observation_budget()
        if type(seconds) not in (float, int) or not math.isfinite(seconds):
            raise AnalysisError('ANALYSIS_INVALID')
        if seconds <= 0:
            raise TaskRunError('RUN_UNAVAILABLE', runtime_code='runtime_call_timeout', retry='observe')
        return seconds

    request, operation = None, 'observe'

    def call(method, *args, operation_name):
        nonlocal operation
        timeout = remaining()
        operation = operation_name
        value = method(*args, timeout=timeout)
        operation = 'observe'
        return value

    try:
        if active is not None and isinstance(active[1], FragmentRunError):
            return AnalysisStep('rejected', attempt.attempt_id,
                                error_code=active[1].runtime_code or active[1].code)
        canceled = attempt.cancel_requested or cancel_requested is not None and cancel_requested()
        # Cancellation fences admission, not observation of an already-owned key.
        if canceled and active is None:
            return AnalysisStep('canceled', attempt.attempt_id, error_code='ANALYSIS_CANCELED')
        if canceled and active[1] is not None and execution_is_settled(active[1]):
            return AnalysisStep(active[1].status, attempt.attempt_id, error_code=active[1].error_code)
        if active is None and len(receipts) == len(attempt.plan.fragments) + 1:
            if attempt.deadline_at <= service.clock():
                raise AnalysisError('ANALYSIS_DEADLINE_EXPIRED')
            accepted = service.archive.accept_fragment_analysis(
                *arguments, principal, cancel_requested=cancel_requested, **service._authority_arguments(),
            )
            return AnalysisStep('accepted', attempt.attempt_id, accepted)
        if active is None:
            if attempt.deadline_at <= service.clock():
                raise AnalysisError('ANALYSIS_DEADLINE_EXPIRED')
            remaining()
            request, claimed = service.archive.claim_fragment_dispatch(
                *arguments, principal, cancel_requested=cancel_requested, **service._authority_arguments(),
            )
            snapshot = call(service.task_run_port.start if claimed else service.task_run_port.lookup,
                            principal, request, operation_name='submit' if claimed else 'lookup')
        else:
            request, previous = active
            snapshot = (call(service.task_run_port.lookup, principal, request, operation_name='lookup') if previous is None
                        else call(service.task_run_port.get, principal, request, previous.run_id, operation_name='get'))
        if snapshot is None:
            return AnalysisStep('unknown', attempt.attempt_id)
        contract_for_request(request).validate_snapshot(request, snapshot)
        service.archive.record_fragment_observation(*arguments, principal, request, snapshot)
        # Active execution remains observable without certifying dispatch or accepting output.
        if snapshot.status in {'queued', 'running'}:
            return AnalysisStep(snapshot.status, attempt.attempt_id, error_code=snapshot.error_code)
        if canceled or snapshot.status != 'succeeded' or snapshot.dispatch.uncertainty == 'unknown':
            state = 'unknown' if snapshot.dispatch.uncertainty == 'unknown' else snapshot.status
            return AnalysisStep(state, attempt.attempt_id, error_code=snapshot.error_code)
        result = call(service.task_run_port.result, principal, request, snapshot.run_id, operation_name='result')
        service.archive.record_fragment_receipt(*arguments, principal, request, snapshot, result)
        # The completed receipt is retained before any new-admission or acceptance fence.
        if request.client_run_key != attempt.plan.merge_key:
            return AnalysisStep('running', attempt.attempt_id)
        remaining()
        if attempt.deadline_at <= service.clock():
            raise AnalysisError('ANALYSIS_DEADLINE_EXPIRED')
        accepted = service.archive.accept_fragment_analysis(
            *arguments, principal, cancel_requested=cancel_requested, **service._authority_arguments(),
        )
        return AnalysisStep('accepted', attempt.attempt_id, accepted)
    except TaskRunError as error:
        observation = FragmentRunError(operation, error.code, error.runtime_code, error.retry)
        if request is not None and operation != 'observe':
            service.archive.record_fragment_observation(*arguments, principal, request, observation)
        return AnalysisStep('rejected' if observation.rejected else 'unknown', attempt.attempt_id,
                            error_code=error.runtime_code or error.code)
    except AnalysisError as error:
        if error.code == 'ANALYSIS_CANCELED':
            return AnalysisStep('canceled', attempt.attempt_id, error_code=error.code)
        raise


def cancel_fragment(service, arguments, principal, *, timeout_seconds, observation_budget):
    attempt = service.archive.request_analysis_cancel(*arguments)
    _, _, active, accepted = service.archive._fragment_progress(*arguments, principal)
    if active is None:
        return AnalysisCancellation('accepted' if accepted else 'canceled', attempt.attempt_id, None, None)
    request, snapshot = active
    if isinstance(snapshot, FragmentRunError):
        return AnalysisCancellation('rejected', attempt.attempt_id, None, None,
                                    snapshot.runtime_code or snapshot.code)
    operation = 'observe'
    deadline = time.monotonic() + timeout_seconds

    def remaining():
        left = deadline - time.monotonic()
        if observation_budget is not None:
            left = min(left, observation_budget())
        if left <= 0:
            raise TaskRunError('RUN_UNAVAILABLE', runtime_code='runtime_call_timeout', retry='observe')
        return left

    def call(operation_name, method, *args):
        nonlocal operation
        timeout = remaining()
        operation = operation_name
        value = method(*args, timeout=timeout)
        operation = 'observe'
        return value

    try:
        if snapshot is not None and execution_is_settled(snapshot):
            return AnalysisCancellation(snapshot.status, attempt.attempt_id, snapshot.run_id, None)
        snapshot = (call('lookup', service.task_run_port.lookup, principal, request) if snapshot is None
                    else call('get', service.task_run_port.get, principal, request, snapshot.run_id))
        if snapshot is None:
            return AnalysisCancellation('cancel_requested', attempt.attempt_id, None, None)
        contract_for_request(request).validate_snapshot(request, snapshot)
        service.archive.record_fragment_observation(*arguments, principal, request, snapshot)
        if execution_is_settled(snapshot):
            return AnalysisCancellation(snapshot.status, attempt.attempt_id, snapshot.run_id, None)
        result = call('cancel', service.task_run_port.cancel, principal, snapshot.run_id)
        if result.run_id != snapshot.run_id:
            raise AnalysisError('ANALYSIS_RESULT_INVALID')
        current = call('get', service.task_run_port.get, principal, request, snapshot.run_id)
        contract_for_request(request).validate_snapshot(request, current)
        service.archive.record_fragment_observation(*arguments, principal, request, current)
        state = current.status if execution_is_settled(current) else 'cancel_requested'
        return AnalysisCancellation(state, attempt.attempt_id, current.run_id, result.canceled)
    except TaskRunError as error:
        if operation != 'observe':
            service.archive.record_fragment_observation(
                *arguments, principal, request, FragmentRunError(operation, error.code, error.runtime_code, error.retry),
            )
        return AnalysisCancellation('cancel_requested', attempt.attempt_id,
                                    snapshot.run_id if snapshot else None, None, error.runtime_code or error.code)
