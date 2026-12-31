"""Received execution facts survive later transport and business failures."""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from project_management.app.api.ai_profiles import load_fragment_recipe
from project_management.app.domain.capture_values import canonical_bytes, decode_json
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_fragment_contracts import FragmentBudget
from project_management.app.domain.task_runs import TaskRunError
from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.summary_fragment_support import (
    FRAGMENT_PROFILE, MERGE_PROFILE, FragmentPort, advance, arguments, assert_unchanged,
    immutable_files, persisted_request, prepare, reopen, scenario,
)
from project_management.tests.test_summary_fragment_cancel_recovery import prepare_successor
from project_management.tests.test_summary_fragment_reader_integrity_proposal import FaultFactory


class FactPort(FragmentPort):
    def __init__(self, root, family, *, refusal=None, via='start'):
        super().__init__(root)
        self.profile = FRAGMENT_PROFILE if family == 'fragment' else MERGE_PROFILE
        self.refusal, self.via = refusal, via
        self.original = None
        self.unavailable = False
        self.lookup_error = None

    def start(self, principal, request, *, timeout=None):
        if request.profile_id != self.profile:
            return super().start(principal, request, timeout=timeout)
        assert self.original is None, 'No repeated POST or replacement key is allowed.'
        self.original = request
        if self.refusal:
            persisted_request(self.root, self.attempt.attempt_id, request)
            self.starts.append(request)
            self.calls.append(('start', request))
            raise TaskRunError('RUN_UNAVAILABLE', runtime_code=self.refusal, retry='observe')
        snapshot = super().start(principal, request, timeout=timeout)
        if self.via == 'lookup':
            raise TaskRunError('RUN_UNAVAILABLE', runtime_code='runtime_call_timeout', retry='observe')
        return replace(snapshot, status='running') if self.via == 'get' else snapshot

    def lookup(self, principal, request, *, timeout=None):
        assert request == self.original
        if self.unavailable or self.lookup_error:
            self.calls.append(('lookup', request))
            raise TaskRunError('RUN_UNAVAILABLE', runtime_code=self.lookup_error or 'run_not_found', retry='observe')
        return super().lookup(principal, request, timeout=timeout)

    def get(self, principal, request, run_id, *, timeout=None):
        assert request == self.original
        if self.unavailable:
            self.calls.append(('get', request))
            raise TaskRunError('RUN_UNAVAILABLE', runtime_code='run_not_found', retry='observe')
        return super().get(principal, request, run_id, timeout=timeout)

    def result(self, principal, request, run_id, *, timeout=None):
        if request == self.original:
            self.calls.append(('result', request))
            assert self.results[request.client_run_key][0].run_id == run_id
            raise TaskRunError('RUN_UNAVAILABLE', runtime_code='runtime_call_timeout', retry='observe')
        return super().result(principal, request, run_id, timeout=timeout)


def reach_original(case, service, attempt, port):
    for _ in range(len(attempt.plan.fragments) + 1):
        step = advance(case, service, attempt)
        if port.original is not None:
            return step
        assert step.state == 'running'
    raise AssertionError('No original child was dispatched.')


@pytest.mark.parametrize('family,consumer', [('fragment', 'legacy'), ('merge', 'fragment')])
def test_original_submit_refusal_survives_reopen_cancel_and_source_successor(family, consumer):
    """Detect discarded submit refusal or a replacement start after definitive non-admission."""
    case = scenario()
    with case.archive_service() as (root, archive):
        key = case.capture_source(archive)
        port = FactPort(root, family, refusal='admission_paused')
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(), FragmentBudget())
        port.attempt = attempt
        assert reach_original(case, service, attempt, port).state == 'rejected'
        before = immutable_files(root, attempt.attempt_id)
        errors = [decode_json(raw)['payload']['error'] for path, raw in before.items()
                  if 'observations' in path.parts and 'error' in decode_json(raw)['payload']]
        assert errors == [{'operation': 'submit', 'code': 'RUN_UNAVAILABLE',
                           'runtime_code': 'admission_paused', 'retry': 'observe'}]
        restored = reopen(archive)
        service = SummaryAnalysisService(restored, case.contract, port)
        calls = tuple(port.calls)
        assert service.recover(*arguments(case), attempt.attempt_id, principal=case.principal()).state == 'rejected'
        assert service.cancel(*arguments(case), attempt.attempt_id, principal=case.principal()).state == 'rejected'
        assert advance(case, service, attempt).state == 'rejected'
        assert tuple(port.calls) == calls
        assert len(port.starts) == (1 if family == 'fragment' else len(attempt.plan.fragments) + 1)
        assert all(request.deadline_at == attempt.deadline_at for request in port.starts)
        case.capture_source(restored)
        assert prepare_successor(case, service, key, consumer).kind == 'ready'
        _, receipts, active, accepted = restored._fragment_progress(
            *arguments(case), attempt.attempt_id, case.principal())
        assert active[0] == port.original and accepted is None
        assert len(receipts) == len(port.starts) - 1
        assert_unchanged(before)


@pytest.mark.parametrize('family,via,consumer', [
    ('fragment', 'start', 'legacy'), ('merge', 'lookup', 'fragment'), ('merge', 'get', 'legacy'),
])
def test_succeeded_execution_survives_result_failure_and_unavailable_reopen(family, via, consumer):
    """Detect saving succeeded/usage only after a fallible result call returns."""
    case = scenario()
    with case.archive_service() as (root, archive):
        key = case.capture_source(archive)
        port = FactPort(root, family, via=via)
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(), FragmentBudget())
        port.attempt = attempt
        reach_original(case, service, attempt, port)
        if via != 'start':
            assert advance(case, service, attempt).state == 'unknown'
        assert ('result', port.original) in port.calls
        expected = port.results[port.original.client_run_key][0]
        restored = reopen(archive)
        _, receipts, active, accepted = restored._fragment_progress(
            *arguments(case), attempt.attempt_id, case.principal())
        assert active == (port.original, expected), 'Result failure must not erase known terminal facts.'
        assert active[1].dispatch.usage.total_tokens == 138
        assert accepted is None and len(receipts) == len(port.starts) - 1
        before = immutable_files(root, attempt.attempt_id)
        port.unavailable = True
        service = SummaryAnalysisService(restored, case.contract, port)
        assert service.recover(*arguments(case), attempt.attempt_id, principal=case.principal()).state == 'unknown'
        assert restored._fragment_progress(*arguments(case), attempt.attempt_id, case.principal())[2] == active
        case.capture_source(restored)
        assert prepare_successor(case, service, key, consumer).kind == 'ready'
        assert service.cancel(*arguments(case), attempt.attempt_id, principal=case.principal()).state == 'succeeded'
        assert service.recover(*arguments(case), attempt.attempt_id, principal=case.principal()).state == 'succeeded'
        assert restored._fragment_progress(*arguments(case), attempt.attempt_id, case.principal())[3] is None
        assert len(port.starts) == (1 if family == 'fragment' else len(attempt.plan.fragments) + 1)
        assert all(request.deadline_at == attempt.deadline_at for request in port.starts)
        assert_unchanged(before)


def test_transport_and_lookup_refusal_codes_never_prove_original_submit_rejection():
    """Detect classifying retry advice, lookup errors or absence as rejected submit."""
    case = scenario()
    with case.archive_service() as (root, archive):
        key = case.capture_source(archive)
        port = FactPort(root, 'fragment', refusal='runtime_call_timeout')
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(), FragmentBudget())
        port.attempt = attempt
        assert reach_original(case, service, attempt, port).state == 'unknown'
        service = SummaryAnalysisService(reopen(archive), case.contract, port)
        for code in ('admission_paused', 'admission_undetermined', 'idempotency_conflict', None):
            port.lookup_error = code
            assert advance(case, service, attempt).state == 'unknown'
        assert service.cancel(*arguments(case), attempt.attempt_id, principal=case.principal()).state == 'cancel_requested'
        case.capture_source(archive)
        for consumer in ('legacy', 'fragment'):
            with pytest.raises(AnalysisError) as blocked:
                prepare_successor(case, service, key, consumer)
            assert blocked.value.code == 'ANALYSIS_ATTEMPT_PENDING'
        assert len(port.starts) == 1


def test_error_observation_reader_rejects_foreign_binding_and_corrupt_variant():
    """Detect trusting unbound or malformed persisted refusal facts at the original reader."""
    case = scenario()
    with case.archive_service() as (root, archive):
        key = case.capture_source(archive)
        port = FactPort(root, 'fragment', refusal='admission_paused')
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(), FragmentBudget())
        port.attempt = attempt
        assert reach_original(case, service, attempt, port).state == 'rejected'
        before = immutable_files(root, attempt.attempt_id)
        for fault in ('foreign-hash', 'extra-field', 'bad-operation', 'bad-code'):
            hits = []

            def corrupt(path, commit, raw):
                if '/observations/' not in path or attempt.attempt_id not in path:
                    return raw
                record = decode_json(raw)
                if 'error' not in record['payload']:
                    return raw
                hits.append(path)
                payload = record['payload']
                if fault == 'foreign-hash':
                    payload['request_hash'] = '0' * 64
                elif fault == 'extra-field':
                    payload['error']['run_id'] = 'invented'
                elif fault == 'bad-operation':
                    payload['error']['operation'] = 'invented'
                else:
                    payload['error']['code'] = 5
                return canonical_bytes(record)

            broken = type(archive)(archive.project_api, FaultFactory(archive.repository_factory,
                                   SimpleNamespace(apply=corrupt)), archive.config)
            with pytest.raises(AnalysisError) as denied:
                SummaryAnalysisService(broken, case.contract, port).recover(
                    *arguments(case), attempt.attempt_id, principal=case.principal())
            assert hits and denied.value.code == 'ANALYSIS_RESULT_INVALID'
        assert SummaryAnalysisService(reopen(archive), case.contract, port).recover(
            *arguments(case), attempt.attempt_id, principal=case.principal()).state == 'rejected'
        assert_unchanged(before)


@pytest.mark.parametrize('code,rejected', [
    ('admission_paused', True), ('admission_queue_full', True), ('retained_bytes_exhausted', True),
    ('runtime_call_timeout', False), ('admission_undetermined', False), ('idempotency_conflict', False),
])
def test_error_fact_classification_uses_operation_and_effective_code_not_retry(code, rejected):
    """Detect expanding refusal authority to non-submit errors, wrapper codes or retry hints."""
    from project_management.app.domain.summary_fragment_contracts import FragmentRunError

    for operation in ('submit', 'lookup', 'get', 'result', 'cancel', 'observe'):
        for retry in ('observe', 'correct', 'repair'):
            assert FragmentRunError(operation, 'RUN_UNAVAILABLE', code, retry).rejected is (
                rejected and operation == 'submit')
    assert not FragmentRunError('submit', 'admission_paused', 'runtime_call_timeout', 'correct').rejected
    assert FragmentRunError('submit', 'admission_paused', None, 'observe').rejected
