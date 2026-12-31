"""Original submit authority is independent of observer append order."""
from dataclasses import replace

import pytest

from project_management.app.api.ai_profiles import load_fragment_recipe
from project_management.app.domain.capture_values import decode_json
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_fragment_contracts import FragmentBudget, FragmentRunError
from project_management.app.domain.task_runs import TaskRunError
from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.summary_fragment_support import (
    arguments, assert_unchanged, immutable_files, persisted_request, prepare, reopen, scenario,
)
from project_management.tests.test_summary_fragment_cancel_recovery import prepare_successor
from project_management.tests.test_summary_fragment_execution_facts import FactPort, reach_original


class InterleavedPort(FactPort):
    def start(self, principal, request, *, timeout=None):
        if request.profile_id != self.profile:
            return super().start(principal, request, timeout=timeout)
        assert self.original is None
        self.original = request
        persisted_request(self.root, self.attempt.attempt_id, request)
        self.starts.append(request)
        self.calls.append(('start', request))
        self.lookup_error = 'runtime_call_timeout'
        assert self.observe().state == 'unknown'
        raise TaskRunError('RUN_UNAVAILABLE', runtime_code='admission_paused', retry='observe')


@pytest.mark.parametrize('family,consumer', [('fragment', 'legacy'), ('merge', 'fragment')])
def test_original_refusal_arriving_after_observer_error_survives_reopen(family, consumer):
    """Detect positional submit guards rejecting a genuine outstanding start response."""
    case = scenario()
    with case.archive_service() as (root, archive):
        key = case.capture_source(archive)
        port = InterleavedPort(root, family, refusal='admission_paused')
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(), FragmentBudget())
        port.attempt = attempt
        observer = SummaryAnalysisService(reopen(archive), case.contract, port)
        port.observe = lambda: observer.recover(*arguments(case), attempt.attempt_id, principal=case.principal())
        assert reach_original(case, service, attempt, port).state == 'rejected'
        before = immutable_files(root, attempt.attempt_id)
        errors = [decode_json(raw)['payload']['error'] for path, raw in sorted(before.items())
                  if 'observations' in path.parts and 'error' in decode_json(raw)['payload']]
        assert [error['operation'] for error in errors] == ['lookup', 'submit']
        assert [error['runtime_code'] for error in errors] == ['runtime_call_timeout', 'admission_paused']
        restored = reopen(archive)
        service = SummaryAnalysisService(restored, case.contract, port)
        calls = tuple(port.calls)
        assert service.recover(*arguments(case), attempt.attempt_id, principal=case.principal()).state == 'rejected'
        assert service.cancel(*arguments(case), attempt.attempt_id, principal=case.principal()).state == 'rejected'
        case.capture_source(restored)
        assert prepare_successor(case, service, key, consumer).kind == 'ready'
        assert tuple(port.calls) == calls
        assert len(port.starts) == (1 if family == 'fragment' else len(attempt.plan.fragments) + 1)
        assert len({request.client_run_key for request in port.starts}) == len(port.starts)
        assert all(request.deadline_at == attempt.deadline_at for request in port.starts)
        assert restored._fragment_progress(*arguments(case), attempt.attempt_id, case.principal())[3] is None
        assert_unchanged(before)


def test_fact_compatibility_not_position_preserves_authority_and_rejects_contradiction():
    """Detect divergent append/replay rules or diagnostics erasing an authoritative fact."""
    from project_management.services.summary_fragment_records import observed_fact

    case = scenario()
    snapshot, _ = case.responses(case.attempt())
    refusal = FragmentRunError('submit', 'RUN_UNAVAILABLE', 'admission_paused', 'observe')
    uncertain = FragmentRunError('lookup', 'RUN_UNAVAILABLE', 'runtime_call_timeout', 'observe')
    fact = None
    for _ in range(16):
        fact = observed_fact(fact, uncertain)
    assert fact is None
    assert observed_fact(fact, refusal) == refusal
    assert observed_fact(refusal, uncertain) == refusal
    assert observed_fact(snapshot, uncertain) == snapshot
    assert observed_fact(refusal, refusal) == refusal
    unknown = replace(snapshot, dispatch=replace(snapshot.dispatch, uncertainty='unknown'))
    assert observed_fact(snapshot, unknown) == snapshot
    for previous, current in ((snapshot, refusal), (refusal, snapshot),
                              (snapshot, replace(snapshot, run_id='foreign-run')),
                              (snapshot, replace(snapshot, status='failed'))):
        with pytest.raises(AnalysisError) as denied:
            observed_fact(previous, current)
        assert denied.value.code == 'ANALYSIS_RESULT_INVALID'
