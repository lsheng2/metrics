"""Real owner-produced dual consent must enable, not merely refuse, the recipe."""
import pytest

from project_management.tests.supplemental_ai_proposal_support import capture_example, source  # noqa: F401
from project_management.tests.summary_fragment_support import drive, reopen
from project_management.tests.test_summary_fragment_authority_proposal import (
    FRAGMENT_PROFILE, MERGE_PROFILE, TEXT, actor_arguments, setup, use_for,
)

pytestmark = pytest.mark.django_db(transaction=True)


def test_two_current_consents_cannot_pair_different_retained_captures(source):
    from datetime import UTC, datetime, timedelta
    from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_contract, load_task_profile
    from project_management.app.api.supplemental_inputs import DependencyRead, SummaryUseSelection
    from project_management.services.summary_analysis import SummaryAnalysisService
    from project_management.tests.supplemental_input_proposal_support import capture
    from project_management.tests.test_summary_fragment_authority_proposal import SupplementalFragmentPort, selection

    example = capture_example(source)
    fragment = use_for(example, load_task_profile(FRAGMENT_PROFILE))
    merge = use_for(example, load_task_profile(MERGE_PROFILE))
    newer = capture(source, example.authority, DependencyRead(example.grant.grant_id, example.grant.revision, '101', '201'))
    assert newer.complete and newer.capture_id != example.receipt.capture_id
    archive = source.pipeline_value.archive
    port = SupplementalFragmentPort(archive.config.root)
    service = SummaryAnalysisService(archive, load_task_contract('metrics.project_summary'), port,
                                     supplemental_inputs=example.authority)
    before = source.inventory()
    from project_management.app.domain.summary_contracts import AnalysisError

    with pytest.raises(AnalysisError) as denied:
        service.prepare(*actor_arguments(example), source.key(source.stage, '101'),
                        principal=source.principal_value(), deadline_at=datetime.now(UTC) + timedelta(seconds=240),
                        recipe=load_fragment_recipe(), supplemental_uses=(selection(example, fragment),),
                        merge_supplemental_uses=(SummaryUseSelection(merge.use_id, merge.revision, newer.capture_id),))
    assert denied.value.code == 'ANALYSIS_SOURCE_CHANGED'
    assert source.inventory() == before and port.starts == []


def test_dual_owner_consents_accept_and_reopen_the_retained_material(source):
    from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_profile
    from project_management.app.api.reports import ReportSelection
    from project_management.services.report_sources import ReportSourceReader
    from project_management.services.summary_analysis import SummaryAnalysisService

    example = capture_example(source)
    fragment = use_for(example, load_task_profile(FRAGMENT_PROFILE))
    merge = use_for(example, load_task_profile(MERGE_PROFILE))
    assert fragment.use_id != merge.use_id
    assert fragment.grant_id == merge.grant_id == example.grant.grant_id
    case, archive, service, port, attempt = setup(example, load_fragment_recipe(), fragment, merge)
    accepted = drive(case, service, attempt)
    assert accepted.revision == 1 and accepted.candidate['what'] == TEXT
    assert [request.profile_id for request in port.starts] == (
        [FRAGMENT_PROFILE] * len(attempt.plan.fragments) + [MERGE_PROFILE])
    reopened = reopen(archive)
    SummaryAnalysisService(reopened, service.contract, port, supplemental_inputs=example.authority)
    args = actor_arguments(example)
    review = reopened.read_analysis_review(*args, accepted.summary_id)
    assert review.trust_level == 'system_validated'
    material = ReportSourceReader(reopened, service.contract).read(*args, ReportSelection(example.receipt.capture_id))
    assert material.rows[0].summary_ref.summary_id == accepted.summary_id
    assert any(row['ref_id'].startswith('supplemental:') for row in material.rows[0].evidence)
    assert len(reopened.read_analysis_receipts(*args, attempt.attempt_id)) == len(attempt.plan.fragments) + 1


@pytest.mark.parametrize('window', ['before-start', 'before-merge', 'during-merge-result'])
def test_changed_actual_model_fences_new_dispatch_and_acceptance(source, window):
    from project_management.app.api import ProjectError
    from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_profile
    from project_management.app.domain.task_runs import TaskRunAdmissionMetadata
    from project_management.tests.test_summary_fragment_authority_proposal import SupplementalFragmentPort
    from project_management.tests.test_summary_fragment_journal_proposal import stop_without_acceptance

    class ChangingModelPort(SupplementalFragmentPort):
        model = 'scripted'

        def admission_metadata(self):
            return TaskRunAdmissionMetadata(
                model_identity={'provider': 'openai-compatible', 'model': self.model},
                runtime_version='0.1.1.dev12',
            )

    example = capture_example(source)
    fragment = use_for(example, load_task_profile(FRAGMENT_PROFILE))
    merge = use_for(example, load_task_profile(MERGE_PROFILE))
    case, archive, service, port, attempt = setup(
        example, load_fragment_recipe(), fragment, merge, port_type=ChangingModelPort,
    )
    if window == 'before-start':
        port.model = 'other-model'
    else:
        trigger = FRAGMENT_PROFILE if window == 'before-merge' else MERGE_PROFILE

        def change_after_result():
            if port.starts[-1].profile_id == trigger:
                port.model = 'other-model'
            else:
                port.after_result = change_after_result

        port.after_result = change_after_result
    with pytest.raises(ProjectError) as denied:
        stop_without_acceptance(case, service, attempt)
    assert denied.value.code == 'INPUT_MODEL_USE_SCOPE_MISMATCH'
    assert len(port.starts) == (0 if window == 'before-start' else
                                1 if window == 'before-merge' else len(attempt.plan.fragments) + 1)
    repository = archive._read_repository(*actor_arguments(example))
    assert archive._analysis_accepted(repository, source.key(source.stage, '101')) == (None, None)


def test_revoked_dual_input_allows_only_original_key_internal_observation(source):
    from project_management.app.api import ProjectError
    from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_profile
    from project_management.services.summary_analysis import SummaryAnalysisService
    from project_management.tests.supplemental_ai_proposal_support import revoke_use
    from project_management.tests.summary_fragment_support import advance

    example = capture_example(source)
    fragment = use_for(example, load_task_profile(FRAGMENT_PROFILE))
    merge = use_for(example, load_task_profile(MERGE_PROFILE))
    case, archive, service, port, attempt = setup(example, load_fragment_recipe(), fragment, merge)
    port.lost_submit = True
    assert advance(case, service, attempt).state == 'unknown'
    original = port.starts[0]
    revoke_use(example, merge)
    reopened = reopen(archive)
    recovery = SummaryAnalysisService(reopened, service.contract, port, supplemental_inputs=example.authority)
    assert advance(case, recovery, attempt).state == 'unknown'
    assert len(port.starts) == 1 and port.calls[-1] == ('lookup', original)
    with pytest.raises(ProjectError):
        reopened.read_analysis_receipts(*actor_arguments(example), attempt.attempt_id)
    with pytest.raises(ProjectError):
        reopened.read_analysis_attempt(*actor_arguments(example), attempt.attempt_id)


def test_uncited_adopted_baseline_keeps_both_uses_when_new_selection_is_empty(source):
    from project_management.app.api import ProjectError
    from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_profile
    from project_management.app.domain.capture_values import content_hash
    from project_management.tests.supplemental_ai_proposal_support import revoke_use
    from project_management.tests.summary_fragment_support import advance
    from project_management.tests.test_summary_fragment_authority_proposal import UncitedSupplementalFragmentPort

    example = capture_example(source)
    fragment = use_for(example, load_task_profile(FRAGMENT_PROFILE))
    merge = use_for(example, load_task_profile(MERGE_PROFILE))
    case, archive, service, port, attempt = setup(
        example, load_fragment_recipe(), fragment, merge, port_type=UncitedSupplementalFragmentPort,
    )
    accepted = drive(case, service, attempt)
    assert not any(ref.startswith('supplemental:') for ref in accepted.candidate['evidence'])
    archive.adopt_analysis(*actor_arguments(example), accepted.summary_id,
                           expected_revision=accepted.revision, expected_content_sha256=content_hash(accepted.candidate))
    _, _, successor, successor_port, next_attempt = setup(example, load_fragment_recipe(), None, None)
    assert next_attempt.prepared.base_summary_id == accepted.summary_id
    revoke_use(example, merge)
    with pytest.raises(ProjectError) as denied:
        advance(case, successor, next_attempt)
    assert denied.value.code == 'INPUT_MODEL_USE_REVOKED' and successor_port.starts == []
