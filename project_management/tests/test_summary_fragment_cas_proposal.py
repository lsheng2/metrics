"""FRAG05 CAS windows use a genuinely settled-but-not-yet-accepted old attempt."""
from datetime import UTC, datetime, timedelta

import pytest

from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.summary_fragment_support import (
    FRAGMENT_PROFILE, MERGE_PROFILE, FragmentPort, arguments, prepare, reopen, scenario,
)
from project_management.tests.test_summary_fragment_journal_proposal import stop_without_acceptance


@pytest.mark.parametrize('window', ['before-first-start', 'before-merge', 'during-merge-result'])
@pytest.mark.xfail(reason='W5.FRAG-05: recipe-aware accepted-revision dispatch and acceptance fences')
def test_late_real_acceptance_moves_cas_without_changing_capture_or_mocking_business_logic(window):
    from project_management.app.api.ai_profiles import load_fragment_recipe
    from project_management.app.domain.summary_fragment_contracts import FragmentBudget

    case = scenario()
    with case.archive_service() as (root, archive):
        key = case.capture_source(archive)
        old = SummaryAnalysisService(archive, case.contract, None).prepare(
            *arguments(case), key, principal=case.principal(),
            deadline_at=datetime.now(UTC) + timedelta(seconds=240),
        ).attempt
        assert archive.claim_analysis_dispatch(*arguments(case), old.attempt_id) is True
        snapshot, result = case.responses(old)
        archive.record_analysis_observation(*arguments(case), old.attempt_id, {'snapshot': snapshot})
        # Existing policy distinguishes settled execution from domain acceptance:
        # this old result is real journal input, but has not advanced accepted CAS.
        port = FragmentPort(root)
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(),
                                   FragmentBudget(max_starts=17, max_total_tokens=None))
        port.attempt = attempt
        assert attempt.prepared.expected_revision == 0
        assert attempt.prepared.target_capture_id == old.prepared.target_capture_id
        accepted = []

        def late_acceptance():
            accepted.append(archive.accept_analysis(
                *arguments(case), old.attempt_id, snapshot, result, case.contract,
            ))

        if window == 'before-first-start':
            late_acceptance()
        else:
            selected_profile = FRAGMENT_PROFILE if window == 'before-merge' else MERGE_PROFILE

            def after_result():
                if port.starts[-1].profile_id == selected_profile:
                    late_acceptance()
                else:
                    port.after_result = after_result

            port.after_result = after_result
        code = stop_without_acceptance(case, service, attempt)
        assert code == 'ANALYSIS_ACCEPTANCE_CONFLICT'
        assert len(accepted) == 1 and accepted[0].revision == 1
        assert accepted[0].target_capture_id == attempt.prepared.target_capture_id
        expected_starts = (0 if window == 'before-first-start' else
                           1 if window == 'before-merge' else len(attempt.plan.fragments) + 1)
        assert len(port.starts) == expected_starts
        assert sum(request.profile_id == MERGE_PROFILE for request in port.starts) == (
            1 if window == 'during-merge-result' else 0)
        restored = reopen(archive)
        repository = restored._read_repository(*arguments(case))
        history = restored._analysis_accepted_history(repository, key)
        assert len(history) == 1 and history[0][0].summary_id == accepted[0].summary_id
        assert not repository.list_files('analysis_adoptions')
