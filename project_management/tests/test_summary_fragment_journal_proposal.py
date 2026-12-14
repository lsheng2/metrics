"""Unfrozen FRAG03/05/06/08/09 drafts use real archive and service boundaries.

Expected-failure collection is preparation evidence, not executed business acceptance.
Projection digest assertions use canonical_bytes(candidate); full schema freeze is pending.
"""
from dataclasses import replace
from datetime import timedelta
import hashlib
import json

import pytest

from project_management.app.domain.capture_values import canonical_bytes
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.task_runs import TaskUsage
from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.summary_fragment_support import (
    ACTION, FRAGMENT_PROFILE, KNOWN_USAGE, MERGE_PROFILE, POSITION, VERIFICATION, WHAT,
    FragmentPort, advance, arguments, assert_unchanged, capture_large, drive,
    expected_outputs, immutable_files, prepare, receipt_rows, reopen, scenario,
)


def stop_without_acceptance(case, service, attempt, **kwargs):
    for _ in range(80):
        try:
            step = advance(case, service, attempt, **kwargs)
        except AnalysisError as error:
            return error.code
        assert step.state != 'accepted', 'A fenced parent cannot advance accepted revision.'
        if step.state not in {'queued', 'running'}:
            return step.error_code or step.state
    raise AssertionError('The bounded advance loop never reported a stopping condition.')


def assert_no_acceptance(case, archive, key):
    repository = archive._read_repository(*arguments(case))
    assert archive._analysis_accepted(repository, key) == (None, None)
    assert not repository.list_files('analysis_adoptions')


def assert_retained_receipts(case, archive, attempt, port):
    receipts = receipt_rows(case, archive, attempt)
    assert len(receipts) == len(port.results)
    by_key = {row.request.client_run_key: row for row in receipts}
    assert set(by_key) == set(port.results)
    for key, (snapshot, result) in port.results.items():
        assert by_key[key].snapshot == snapshot
        assert by_key[key].result == result
        assert by_key[key].result.usage == result.usage
    return receipts


@pytest.mark.xfail(reason='W5.FRAG-03: draft original-key parent/child journal acceptance')
def test_lost_fragment_start_reopens_original_request_without_later_dispatch():
    from project_management.app.api.ai_profiles import load_fragment_recipe
    from project_management.app.domain.summary_fragment_contracts import FragmentBudget

    case = scenario()
    with case.archive_service() as (root, archive):
        key = capture_large(case, archive)
        port = FragmentPort(root, lost_submit=True)
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(),
                                   FragmentBudget(max_starts=17, max_total_tokens=10000))
        port.attempt = attempt
        assert len(attempt.plan.fragments) >= 2
        assert all(MERGE_PROFILE not in path.read_text(encoding='utf-8')
                   for path in root.rglob('request.json')), 'Planning must not invent merge bytes.'
        first = advance(case, service, attempt)
        assert first.state == 'unknown'
        assert len(port.starts) == 1
        request = port.starts[0]
        assert request.profile_id == FRAGMENT_PROFILE
        assert request.client_run_key == attempt.plan.fragments[0].client_run_key
        before = immutable_files(root, attempt.attempt_id)
        reopened = reopen(archive)
        restored = reopened.read_analysis_attempt(*arguments(case), attempt.attempt_id)
        assert restored.plan.canonical_json == attempt.plan.canonical_json
        assert restored.deadline_at == attempt.deadline_at
        assert restored.plan.merge_key == attempt.plan.merge_key
        recovered = SummaryAnalysisService(reopened, case.contract, port)
        for _ in range(2):
            step = recovered.recover(*arguments(case), attempt.attempt_id, principal=case.principal())
            assert step.state == 'unknown'
        assert len(port.starts) == 1
        assert [value for method, value in port.calls if method == 'lookup'] == [request, request]
        assert_unchanged(before)
        assert_no_acceptance(case, reopened, key)
        assert receipt_rows(case, reopened, attempt) == ()
        assert not any(row.profile_id == MERGE_PROFILE for row in port.starts)


@pytest.mark.xfail(reason='W5.FRAG-05: draft current-capture fence after an actual fragment result')
def test_new_capture_fences_the_next_child_without_erasing_the_completed_receipt():
    from project_management.app.api.ai_profiles import load_fragment_recipe
    from project_management.app.domain.summary_fragment_contracts import FragmentBudget

    case = scenario()
    with case.archive_service() as (root, archive):
        key = capture_large(case, archive)
        port = FragmentPort(root)
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(),
                                   FragmentBudget(max_starts=17, max_total_tokens=None))
        port.attempt = attempt
        # Mutate the real source owner only after the external runtime completed.
        port.after_result = lambda: capture_large(case, archive, size=92000)
        code = stop_without_acceptance(case, service, attempt)
        assert code in {'ANALYSIS_SOURCE_CHANGED', 'ANALYSIS_ACCEPTANCE_CONFLICT'}
        assert len(port.starts) == 1
        assert_no_acceptance(case, archive, key)
        assert_retained_receipts(case, reopen(archive), attempt, port)


@pytest.mark.xfail(reason='W5.FRAG-06: draft real-journal projection and production-reader acceptance')
def test_all_fragments_and_one_merge_accept_once_and_reopen_through_production_reader():
    from project_management.app.api.ai_profiles import load_fragment_recipe
    from project_management.app.domain.summary_fragment_contracts import FragmentBudget
    from project_management.app.domain.report_contracts import ReportSelection
    from project_management.services.report_sources import ReportSourceReader

    case = scenario()
    with case.archive_service() as (root, archive):
        key = capture_large(case, archive)
        # Unknown usage is admissible only when no total-token admission fact is required.
        port = FragmentPort(root, usage=None)
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(),
                                   FragmentBudget(max_starts=17, max_total_tokens=None))
        port.attempt = attempt
        accepted = drive(case, service, attempt)
        fragments = len(attempt.plan.fragments)
        assert len(port.starts) == fragments + 1
        assert [request.profile_id for request in port.starts] == [FRAGMENT_PROFILE] * fragments + [MERGE_PROFILE]
        assert accepted.revision == 1
        assert accepted.input_hash == attempt.plan.logical_input_sha256
        assert accepted.candidate['what'] == WHAT
        assert accepted.candidate['current_position'] == POSITION
        assert accepted.candidate['verification'] == VERIFICATION
        assert accepted.candidate['next_actions'][0]['action'] == ACTION['action']
        assert accepted.candidate['next_actions'][0]['owner_id'] == 'qa-b'
        assert accepted.candidate['next_actions'][0]['owner_confirmed'] is False
        assert accepted.projection_sha256 == hashlib.sha256(canonical_bytes(accepted.candidate)).hexdigest()
        assert not hasattr(accepted, 'run_result')
        assert not hasattr(accepted, 'profile_definition_hash')
        expected_merge = expected_outputs(attempt.plan, attempt.prepared.input_content)[1]
        assert json.loads(accepted.merge_result.content_json) == expected_merge
        assert accepted.merge_result.usage is None
        assert len(accepted.child_receipts) == fragments
        assert all(row.result.usage is None for row in accepted.child_receipts)
        for row in accepted.child_receipts:
            expected_snapshot, expected_result = port.results[row.request.client_run_key]
            assert row.snapshot == expected_snapshot
            assert row.result == expected_result
        before = immutable_files(root, attempt.attempt_id)
        reopened = reopen(archive)
        service = SummaryAnalysisService(reopened, case.contract, port)
        repeated = drive(case, service, attempt)
        assert repeated == accepted
        assert len(port.starts) == fragments + 1
        assert_unchanged(before)
        repository = reopened._read_repository(*arguments(case))
        assert len(reopened._analysis_accepted_history(repository, key)) == 1
        review = reopened.read_analysis_review(*arguments(case), accepted.summary_id)
        assert review.trust_level == 'system_validated'
        assert review.candidate == accepted.candidate
        snapshot = ReportSourceReader(reopened, case.contract).read(
            *arguments(case), ReportSelection(attempt.prepared.target_capture_id, purpose='standup'),
        )
        assert len(snapshot.rows) == 1
        row = snapshot.rows[0]
        assert row.status == 'Fixed'
        assert row.what == WHAT and row.current_position == POSITION
        assert row.verification == VERIFICATION
        assert row.next_actions[0]['owner_id'] == 'qa-b'
        assert row.summary_ref.summary_id == accepted.summary_id
        assert row.summary_ref.projection_sha256 == accepted.projection_sha256
        assert row.summary_ref.output_sha256 == accepted.merge_result.output_sha256
        assert row.pending_reason is None
        assert not repository.list_files('analysis_adoptions')


@pytest.mark.xfail(reason='W5.FRAG-08: draft paid fragment results survive actual complete merge overflow')
def test_merge_overflow_retains_each_paid_result_and_never_starts_merge():
    from project_management.app.api.ai_profiles import load_fragment_recipe
    from project_management.app.domain.summary_fragment_contracts import FragmentBudget

    case = scenario()
    with case.archive_service() as (root, archive):
        key = capture_large(case, archive, size=420000)
        port = FragmentPort(root, overflow=True)
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(),
                                   FragmentBudget(max_starts=17, max_total_tokens=None))
        port.attempt = attempt
        outputs, _ = expected_outputs(attempt.plan, attempt.prepared.input_content, overflow=True)
        # Even the claims without receipt envelopes exceed the actual merge byte ceiling.
        assert len(canonical_bytes([claim for output in outputs for claim in output['claims']])) > 65536
        assert all(len(canonical_bytes(output)) < 16384 for output in outputs)
        code = stop_without_acceptance(case, service, attempt)
        assert code == 'ANALYSIS_INPUT_LIMIT'
        assert len(port.starts) == len(attempt.plan.fragments)
        assert all(request.profile_id == FRAGMENT_PROFILE for request in port.starts)
        receipts = assert_retained_receipts(case, reopen(archive), attempt, port)
        assert all(row.result.usage == KNOWN_USAGE for row in receipts)
        before = immutable_files(root, attempt.attempt_id)
        reopened = reopen(archive)
        repeated = SummaryAnalysisService(reopened, case.contract, port)
        assert stop_without_acceptance(case, repeated, attempt) == 'ANALYSIS_INPUT_LIMIT'
        assert len(port.starts) == len(attempt.plan.fragments)
        assert_unchanged(before)
        assert_no_acceptance(case, reopened, key)


@pytest.mark.parametrize('condition', ['cancel', 'deadline', 'tokens-exhausted', 'total-unknown', 'estimated-total'])
@pytest.mark.xfail(reason='W5.FRAG-09: draft inter-child admission barriers preserve runtime usage')
def test_inter_child_barrier_stops_new_calls_but_keeps_completed_receipt(condition):
    from project_management.app.api.ai_profiles import load_fragment_recipe
    from project_management.app.domain.summary_fragment_contracts import FragmentBudget

    case = scenario()
    usage = (TaskUsage(input_tokens=101, output_tokens=37, total_tokens=None, source='provider_reported')
             if condition == 'total-unknown' else KNOWN_USAGE)
    if condition == 'estimated-total':
        usage = replace(KNOWN_USAGE, source='deterministic_estimate')
    token_budget = 138 if condition == 'tokens-exhausted' else 10000
    with case.archive_service() as (root, archive):
        key = capture_large(case, archive)
        port = FragmentPort(root, usage=usage)
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(),
                                   FragmentBudget(max_starts=17, max_total_tokens=token_budget))
        port.attempt = attempt
        if condition == 'cancel':
            port.after_result = lambda: service.cancel(
                *arguments(case), attempt.attempt_id, principal=case.principal(),
            )
        elif condition == 'deadline':
            clock = [service.clock()]
            service.clock = lambda: clock[0]
            port.after_result = lambda: clock.__setitem__(0, attempt.deadline_at + timedelta(seconds=1))
        stop_without_acceptance(case, service, attempt)
        assert len(port.starts) == 1
        assert port.starts[0].deadline_at == attempt.deadline_at
        receipts = assert_retained_receipts(case, reopen(archive), attempt, port)
        assert len(receipts) == 1
        assert receipts[0].result.usage == usage
        if condition == 'total-unknown':
            assert receipts[0].result.usage.total_tokens is None
            assert receipts[0].result.usage.source == 'provider_reported'
        before = immutable_files(root, attempt.attempt_id)
        stop_without_acceptance(case, service, attempt)
        assert len(port.starts) == 1
        assert_unchanged(before)
        assert_no_acceptance(case, archive, key)


@pytest.mark.parametrize('part', ['facts', 'comments', 'history'])
@pytest.mark.xfail(reason='W5.FRAG-05: required primary coverage remains mandatory for explicit recipes')
def test_incomplete_required_primary_coverage_refuses_before_any_dispatch(part):
    from project_management.app.api.ai_profiles import load_fragment_recipe
    from project_management.app.domain.summary_fragment_contracts import FragmentBudget

    case = scenario()
    with case.archive_service() as (root, archive):
        _, source = case.summary_source()
        coverage = replace(getattr(source.coverage, part), state='partial', reason_code='FETCH_INCOMPLETE')
        source = replace(source, coverage=replace(source.coverage, **{part: coverage}))
        key = case.capture_source(archive, source)
        port = FragmentPort(root)
        before = {path: path.read_bytes() for path in root.rglob('*.json')}
        with pytest.raises(AnalysisError) as denied:
            prepare(case, archive, port, key, load_fragment_recipe(),
                    FragmentBudget(max_starts=17, max_total_tokens=None))
        assert denied.value.code == 'ANALYSIS_SOURCE_INCOMPLETE'
        assert port.starts == [] and port.results == {}
        assert {path: path.read_bytes() for path in root.rglob('*.json')} == before
        assert_no_acceptance(case, archive, key)


@pytest.mark.xfail(reason='W5.FRAG-09: draft receipt-derived subsequent admission, not runtime token cap')
def test_positive_remaining_budget_admits_second_call_then_actual_total_blocks_third():
    from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_profile
    from project_management.app.domain.summary_fragment_contracts import FragmentBudget

    case = scenario()
    with case.archive_service() as (root, archive):
        key = capture_large(case, archive, size=180000)
        port = FragmentPort(root, usage=KNOWN_USAGE)
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(),
                                   FragmentBudget(max_starts=17, max_total_tokens=200))
        port.attempt = attempt
        assert len(attempt.plan.fragments) >= 3
        # Each actual response reports 138 tokens. After the first receipt, 62
        # remain: another start is admissible, not guaranteed to consume <=62.
        # After the second receipt, the ceiling is exhausted; no third start.
        stop_without_acceptance(case, service, attempt)
        assert len(port.starts) == 2
        assert [request.client_run_key for request in port.starts] == [
            part.client_run_key for part in attempt.plan.fragments[:2]
        ]
        for request in port.starts:
            profile = load_task_profile(request.profile_id, version=request.profile_version,
                                        definition_sha256=request.profile_definition_sha256)
            assert dict(request.limits) == dict(profile.limits)
            assert set(request.limits) == {'max_input_bytes', 'max_output_bytes'}
            assert 'max_total_tokens' not in request.limits
            assert request.deadline_at == attempt.deadline_at
        receipts = assert_retained_receipts(case, reopen(archive), attempt, port)
        assert [row.result.usage.total_tokens for row in receipts] == [138, 138]
        assert all(row.result.usage.source == 'provider_reported' for row in receipts)
        assert 200 - receipts[0].result.usage.total_tokens == 62
        assert sum(row.result.usage.total_tokens for row in receipts) == 276
        before = immutable_files(root, attempt.attempt_id)
        reopened = reopen(archive)
        recovered = SummaryAnalysisService(reopened, case.contract, port)
        stop_without_acceptance(case, recovered, attempt)
        assert len(port.starts) == 2
        assert_unchanged(before)
        assert_no_acceptance(case, reopened, key)


@pytest.mark.xfail(reason='W5.FRAG-02/09: insufficient original start budget refuses before dispatch')
def test_plan_cannot_expand_a_lower_original_start_budget():
    from project_management.app.api.ai_profiles import load_fragment_recipe
    from project_management.app.domain.summary_fragment_contracts import FragmentBudget

    case = scenario()
    with case.archive_service() as (root, archive):
        key = capture_large(case, archive)
        port = FragmentPort(root)
        before = {path: path.read_bytes() for path in root.rglob('*.json')}
        with pytest.raises(AnalysisError) as denied:
            prepare(case, archive, port, key, load_fragment_recipe(),
                    FragmentBudget(max_starts=1, max_total_tokens=None))
        assert denied.value.code == 'ANALYSIS_INPUT_LIMIT'
        assert port.starts == [] and port.results == {}
        assert {path: path.read_bytes() for path in root.rglob('*.json')} == before
        assert_no_acceptance(case, archive, key)
