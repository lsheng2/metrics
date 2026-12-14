"""Cancellation fences admission, not original-key execution observation."""
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from project_management.app.api.ai_profiles import load_fragment_recipe
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_fragment_contracts import FragmentBudget
from project_management.app.domain.task_runs import TaskResultSummary, TaskRunCancellation, TaskRunError
from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.summary_fragment_support import (
    FRAGMENT_PROFILE, MERGE_PROFILE, FragmentPort, advance, arguments,
    assert_unchanged, immutable_files, prepare, reopen, scenario,
)


class OutstandingPort(FragmentPort):
    """External TaskRunPort: cancel acknowledgement does not settle execution."""
    def __init__(self, root, family, initial):
        super().__init__(root)
        self.profile = FRAGMENT_PROFILE if family == 'fragment' else MERGE_PROFILE
        self.initial = initial
        self.original = self.current = None
        self.visible = initial != 'lost'
        self.timeouts = []

    def _bounded(self, timeout):
        assert 0 < timeout <= 2
        self.timeouts.append(timeout)

    def start(self, principal, request, *, timeout=None):
        self._bounded(timeout)
        snapshot = super().start(principal, request, timeout=timeout)
        if request.profile_id != self.profile:
            return snapshot
        assert self.original is None, 'Cancellation must never dispatch a replacement child.'
        self.original = request
        self.set_state('running' if self.initial == 'lost' else self.initial)
        if self.initial == 'lost':
            raise TaskRunError('RUN_UNAVAILABLE', runtime_code='runtime_call_timeout', retry='observe')
        return self.current

    def set_state(self, status, *, uncertainty='dispatched', error_code=None):
        succeeded = self.results[self.original.client_run_key][0]
        self.current = replace(
            succeeded, status=status, dispatch=replace(succeeded.dispatch, uncertainty=uncertainty),
            result=succeeded.result if status == 'succeeded' else TaskResultSummary(
                output_sha256=None, output_schema_sha256=None, usage=None),
            error_code=error_code, retry='observe' if error_code is not None else None,
        )

    def lookup(self, principal, request, *, timeout=None):
        self._bounded(timeout)
        assert principal == self.attempt.principal and request == self.original
        self.calls.append(('lookup', request))
        return self.current if self.visible else None

    def get(self, principal, request, run_id, *, timeout=None):
        self._bounded(timeout)
        assert principal == self.attempt.principal and request == self.original
        assert run_id == self.current.run_id
        self.calls.append(('get', request))
        return self.current

    def result(self, principal, request, run_id, *, timeout=None):
        self._bounded(timeout)
        return super().result(principal, request, run_id, timeout=timeout)

    def cancel(self, principal, run_id, *, timeout=None):
        self._bounded(timeout)
        assert principal == self.attempt.principal and run_id == self.current.run_id
        self.calls.append(('cancel', run_id))
        return TaskRunCancellation(run_id=run_id, canceled=True)


def observe(case, service, attempt, method):
    return getattr(service, method)(
        *arguments(case), attempt.attempt_id, principal=case.principal(), observation_budget=lambda: 2,
    )


def prepare_successor(case, service, key, consumer):
    options = {'recipe': load_fragment_recipe(), 'budget': FragmentBudget()} if consumer == 'fragment' else {}
    return service.prepare(*arguments(case), key, principal=case.principal(),
                           deadline_at=datetime.now(UTC) + timedelta(seconds=240), **options)


@pytest.mark.parametrize('family,initial,terminal,method,consumer', [
    ('fragment', 'queued', 'succeeded', 'recover', 'legacy'),
    ('fragment', 'running', 'failed', 'advance', 'fragment'),
    ('fragment', 'lost', 'canceled', 'cancel', 'legacy'),
    ('merge', 'queued', 'failed', 'cancel', 'fragment'),
    ('merge', 'running', 'canceled', 'recover', 'legacy'),
    ('merge', 'lost', 'succeeded', 'advance', 'fragment'),
])
def test_canceled_outstanding_child_later_settles_original_key_after_reopen(
        family, initial, terminal, method, consumer):
    """Detect early canceled return, lost settlement, replacement start, or post-cancel acceptance."""
    case = scenario()
    with case.archive_service() as (root, archive):
        key = case.capture_source(archive)
        port = OutstandingPort(root, family, initial)
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(), FragmentBudget())
        port.attempt = attempt
        for _ in range(len(attempt.plan.fragments) + 1):
            step = advance(case, service, attempt, observation_budget=lambda: 2)
            if port.original is not None:
                break
            assert step.state == 'running'
        assert step.state == ('unknown' if initial == 'lost' else initial)
        original = port.original
        starts = tuple(port.starts)
        before = immutable_files(root, attempt.attempt_id)
        canceled = observe(case, service, attempt, 'cancel')
        assert canceled.state == 'cancel_requested'
        assert tuple(port.starts) == starts
        case.capture_source(archive)
        restored = reopen(archive)
        service = SummaryAnalysisService(restored, case.contract, port,
                                         clock=lambda: attempt.deadline_at + timedelta(seconds=1))
        for _ in range(2):
            step = observe(case, service, attempt, 'recover')
            assert step.state == ('unknown' if initial == 'lost' else initial)
            for successor in ('legacy', 'fragment'):
                with pytest.raises(AnalysisError) as pending:
                    prepare_successor(case, service, key, successor)
                assert pending.value.code == 'ANALYSIS_ATTEMPT_PENDING'
        # An uncertainty-marked terminal is still unresolved, even after cancel acknowledgement.
        port.visible = True
        port.set_state('failed', uncertainty='unknown', error_code='runtime_call_timeout')
        assert observe(case, service, attempt, 'advance').state == 'unknown'
        with pytest.raises(AnalysisError) as pending:
            prepare_successor(case, service, key, consumer)
        assert pending.value.code == 'ANALYSIS_ATTEMPT_PENDING'
        port.set_state(terminal)
        step = observe(case, service, attempt, method)
        assert step.state == terminal
        restored = reopen(restored)
        stored, receipts, active, accepted = restored._fragment_progress(
            *arguments(case), attempt.attempt_id, case.principal(),
        )
        assert stored.cancel_requested and stored.deadline_at == attempt.deadline_at
        assert active == (original, port.current), 'Keep runtime facts, not fabricated canceled execution.'
        assert accepted is None and len(receipts) == len(starts) - 1
        after = immutable_files(root, attempt.attempt_id)
        candidate = SummaryAnalysisService(restored, case.contract, port)
        assert prepare_successor(case, candidate, key, consumer).kind == 'ready'
        assert observe(case, candidate, attempt, 'recover').state == terminal
        assert tuple(port.starts) == starts
        assert all(request.deadline_at == attempt.deadline_at for request in port.starts)
        assert not any(name == 'result' and request == original for name, request in port.calls)
        assert_unchanged(before)
        assert_unchanged(after)


def test_unknown_terminal_observations_reserve_last_slot_for_original_settlement():
    """Detect consuming the reserved terminal slot with UNKNOWN execution facts."""
    case = scenario()
    with case.archive_service() as (root, archive):
        key = case.capture_source(archive)
        port = OutstandingPort(root, 'fragment', 'running')
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(), FragmentBudget())
        port.attempt = attempt
        assert advance(case, service, attempt, observation_budget=lambda: 2).state == 'running'
        observe(case, service, attempt, 'cancel')
        # Populate this existing append-only owner's ordinary observation allowance.
        for index in range(15):
            port.set_state('failed', uncertainty='unknown', error_code=f'uncertain_{index}')
            archive.record_fragment_observation(*arguments(case), attempt.attempt_id,
                                                case.principal(), port.original, port.current)
        before = immutable_files(root, attempt.attempt_id)
        port.set_state('failed', uncertainty='unknown', error_code='still_uncertain')
        service = SummaryAnalysisService(reopen(archive), case.contract, port)
        assert observe(case, service, attempt, 'recover').state == 'unknown'
        assert len([path for path in immutable_files(root, attempt.attempt_id)
                    if 'observations' in path.parts]) == 16
        port.set_state('failed')
        assert observe(case, service, attempt, 'recover').state == 'failed'
        assert len([path for path in immutable_files(root, attempt.attempt_id)
                    if 'observations' in path.parts]) == 17
        assert_unchanged(before)


def test_canceled_observation_budget_exhaustion_keeps_unknown_and_blocks_successor():
    """Detect cancellation bypassing the observation budget or refunding an unresolved key."""
    case = scenario()
    with case.archive_service() as (root, archive):
        key = case.capture_source(archive)
        port = OutstandingPort(root, 'fragment', 'lost')
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(), FragmentBudget())
        port.attempt = attempt
        assert advance(case, service, attempt, observation_budget=lambda: 2).state == 'unknown'
        observe(case, service, attempt, 'cancel')
        before = immutable_files(root, attempt.attempt_id)
        calls = tuple(port.calls)
        restored = reopen(archive)
        service = SummaryAnalysisService(restored, case.contract, port)
        step = service.recover(*arguments(case), attempt.attempt_id, principal=case.principal(),
                               observation_budget=lambda: 0)
        assert step.state == 'unknown' and step.error_code == 'runtime_call_timeout'
        assert tuple(port.calls) == calls
        case.capture_source(restored)
        with pytest.raises(AnalysisError) as pending:
            prepare_successor(case, service, key, 'fragment')
        assert pending.value.code == 'ANALYSIS_ATTEMPT_PENDING'
        assert_unchanged(before)
