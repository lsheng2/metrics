"""Unfrozen FRAG07 drafts for immutable native @3/@4 histories.

Historical supplemental selections are NOT covered by these primary-only fixtures.
Actual host/model/path-canary delivery is covered by the separate ai_host draft.
"""
from datetime import UTC, datetime, timedelta
import json

import pytest

from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.task_runs import TaskRunError
from project_management.app.domain.capture_values import content_hash
from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.test_supplemental_summary_fences import exact_contract
from project_management.tests.summary_fragment_support import (
    FragmentPort, advance, arguments, assert_unchanged, capture_large, claim_id, drive,
    expected_outputs, immutable_files, prepare, reopen, scenario,
)


class LegacyPort:
    """Only legacy single-profile transport; never constructs a domain acceptance."""
    def __init__(self, case, *, lost_submit=False):
        self.case, self.lost_submit = case, lost_submit
        self.attempt = None
        self.calls = []
        self.pair = None

    def start(self, principal, request, *, timeout=None):
        self.calls.append(('start', request))
        assert request == self.attempt.request
        if self.lost_submit:
            raise TaskRunError('RUN_UNAVAILABLE', runtime_code='runtime_call_timeout', retry='observe')
        self.pair = self.case.responses(self.attempt)
        return self.pair[0]

    def lookup(self, principal, request, *, timeout=None):
        self.calls.append(('lookup', request))
        assert request == self.attempt.request
        return None if self.pair is None else self.pair[0]

    def get(self, principal, request, run_id, *, timeout=None):
        self.calls.append(('get', request))
        assert request == self.attempt.request and run_id == self.pair[0].run_id
        return self.pair[0]

    def result(self, principal, request, run_id, *, timeout=None):
        self.calls.append(('result', request))
        assert request == self.attempt.request and run_id == self.pair[1].run_id
        return self.pair[1]


@pytest.mark.parametrize('version', ['3', '4'])
@pytest.mark.xfail(reason='W5.FRAG-07: draft unchanged legacy acceptance beside an explicit new recipe')
def test_legacy_accepted_bytes_and_adoption_survive_new_recipe_without_trusted_baseline_promotion(monkeypatch, version):
    from project_management.app.api.ai_profiles import CURRENT_PROFILE_VERSIONS, load_fragment_recipe
    from project_management.app.domain.summary_fragment_contracts import FragmentBudget

    case = scenario()
    case.contract = exact_contract(version)
    monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, 'metrics.project_summary', version)
    with case.archive_service() as (root, archive):
        key = case.capture_source(archive)
        old_port = LegacyPort(case)
        old_service = SummaryAnalysisService(archive, case.contract, old_port)
        original = old_service.prepare(
            *arguments(case), key, principal=case.principal(),
            deadline_at=datetime.now(UTC) + timedelta(seconds=240),
        ).attempt
        old_port.attempt = original
        first = advance(case, old_service, original)
        assert first.state == 'accepted'
        old = first.accepted
        archive.adopt_analysis(*arguments(case), old.summary_id, expected_revision=old.revision,
                               expected_content_sha256=content_hash(old.candidate))
        preserved = {
            path: path.read_bytes() for path in root.rglob('*.json')
            if any(namespace in path.parts for namespace in (
                'analysis_attempts', 'accepted_summaries', 'analysis_adoptions',
            ))
        }
        old_request, old_result = original.request, old.run_result
        capture_large(case, archive)
        # Default oldsingle does not silently switch recipes when the payload grows.
        with pytest.raises(AnalysisError) as refused:
            old_service.prepare(*arguments(case), key, principal=case.principal(),
                                deadline_at=datetime.now(UTC) + timedelta(seconds=240))
        assert refused.value.code == 'ANALYSIS_INPUT_LIMIT'
        assert len([call for call in old_port.calls if call[0] == 'start']) == 1
        port = FragmentPort(root)
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(),
                                   FragmentBudget(max_starts=17, max_total_tokens=None))
        port.attempt = attempt
        assert attempt.prepared.base_summary_id is None
        assert attempt.prepared.expected_revision == old.revision
        source = json.loads(attempt.prepared.input_content)
        outputs, merge = expected_outputs(attempt.plan, attempt.prepared.input_content)
        actions = [(output, index, item) for output in outputs
                   for index, item in enumerate(output['claims']) if item['kind'] == 'next_action']
        assert len(actions) == 2, 'The same quote in both retained captures remains two claims.'
        observed_captures = set()
        for output, index, item in actions:
            pointer = item['citations'][0]['record_id']
            row = source['evidence'][int(pointer.rsplit('/', 1)[1])]
            observed_captures.add(row['capture_id'])
            chosen = claim_id(output, index, item) in merge['selected_claim_ids']
            assert chosen == (row['capture_id'] == source['target_capture_id'])
        assert observed_captures == {old.target_capture_id, attempt.prepared.target_capture_id}
        accepted = drive(case, service, attempt)
        assert accepted.revision == old.revision + 1
        reopened = reopen(archive)
        restored = reopened.read_analysis_attempt(*arguments(case), original.attempt_id)
        assert restored.request == old_request
        assert restored.request.profile_version == version
        repository = reopened._read_repository(*arguments(case))
        history = reopened._analysis_accepted_history(repository, key)
        assert len(history) == 2
        assert history[0][0].run_result == old_result
        assert reopened.read_analysis_review(*arguments(case), old.summary_id).trust_level == 'human_adopted'
        assert reopened.read_analysis_review(*arguments(case), accepted.summary_id).trust_level == 'system_validated'
        assert_unchanged(preserved)
        repeated = SummaryAnalysisService(reopened, case.contract, old_port).recover(
            *arguments(case), original.attempt_id, principal=case.principal(),
        )
        assert repeated.state == 'accepted' and repeated.accepted.summary_id == old.summary_id
        assert len([call for call in old_port.calls if call[0] == 'start']) == 1
        assert_unchanged(preserved)


@pytest.mark.parametrize('version', ['3', '4'])
@pytest.mark.xfail(reason='W5.FRAG-07: draft unresolved legacy request retains its own recovery path')
def test_unknown_legacy_request_never_becomes_a_fragment_fallback(monkeypatch, version):
    from project_management.app.api.ai_profiles import CURRENT_PROFILE_VERSIONS, load_fragment_recipe
    from project_management.app.domain.summary_fragment_contracts import FragmentBudget

    case = scenario()
    case.contract = exact_contract(version)
    monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, 'metrics.project_summary', version)
    with case.archive_service() as (root, archive):
        key = case.capture_source(archive)
        old_port = LegacyPort(case, lost_submit=True)
        old_service = SummaryAnalysisService(archive, case.contract, old_port)
        attempt = old_service.prepare(
            *arguments(case), key, principal=case.principal(),
            deadline_at=datetime.now(UTC) + timedelta(seconds=240),
        ).attempt
        old_port.attempt = attempt
        assert advance(case, old_service, attempt).state == 'unknown'
        preserved = immutable_files(root, attempt.attempt_id)
        new_port = FragmentPort(root)
        with pytest.raises(AnalysisError) as denied:
            SummaryAnalysisService(archive, case.contract, new_port).prepare(
                *arguments(case), key, principal=case.principal(),
                deadline_at=attempt.request.deadline_at, recipe=load_fragment_recipe(),
                budget=FragmentBudget(max_starts=17, max_total_tokens=None),
            )
        assert denied.value.code == 'ANALYSIS_ATTEMPT_PENDING'
        assert new_port.starts == []
        recovered = SummaryAnalysisService(reopen(archive), case.contract, old_port).recover(
            *arguments(case), attempt.attempt_id, principal=case.principal(),
        )
        assert recovered.state == 'unknown'
        assert [request for method, request in old_port.calls if method == 'lookup'] == [attempt.request]
        assert [request for method, request in old_port.calls if method == 'start'] == [attempt.request]
        assert_unchanged(preserved)
