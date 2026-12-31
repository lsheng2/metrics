"""Current profile grant admission is separate from exact old command replay."""
from dataclasses import replace

import pytest

from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_profile
from project_management.app.api.supplemental_inputs import SummaryUseGrantRequest
from project_management.app.domain.ai_profiles import CURRENT_PROFILE_VERSIONS
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.tests.provider_list_approval_proposal_support import uid
from project_management.tests.supplemental_ai_proposal_support import (
    capture_example, revision, source,  # noqa: F401
)
from project_management.tests.summary_fragment_support import FRAGMENT_PROFILE, MERGE_PROFILE, drive
from project_management.tests.test_summary_fragment_authority_proposal import (
    TEXT, actor_arguments, setup, use_for,
)


pytestmark = pytest.mark.django_db(transaction=True)


def test_selected_profile_grant_accepts_v2_but_preserves_only_exact_v1_command_replay(source, monkeypatch):
    monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, FRAGMENT_PROFILE, '1')
    example = capture_example(source)
    old = load_task_profile(FRAGMENT_PROFILE)
    command = SummaryUseGrantRequest(
        request_id=uid(), grant_id=example.grant.grant_id,
        expected_grant_revision=example.grant.revision,
        profile_revision=f'{old.id}@{old.version}', profile_definition_sha256=old.definition_sha256,
        model_provider='openai-compatible', model_name='scripted',
    )
    before_revision = revision(source)
    old_use = example.authority.grant_summary_use(
        *actor_arguments(example), command, expected_project_revision=before_revision,
    )
    monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, FRAGMENT_PROFILE, '2')
    inventory = source.inventory()
    assert example.authority.grant_summary_use(
        *actor_arguments(example), command, expected_project_revision=before_revision,
    ) == old_use
    assert source.inventory() == inventory
    with pytest.raises(AnalysisError) as stale:
        example.authority.grant_summary_use(
            *actor_arguments(example), replace(command, request_id=uid(), model_name='other-scripted'),
            expected_project_revision=revision(source),
        )
    assert stale.value.code == 'ANALYSIS_CONTRACT_INVALID'
    assert source.inventory() == inventory
    current = load_task_profile(FRAGMENT_PROFILE)
    fragment, merge = use_for(example, current), use_for(example, load_task_profile(MERGE_PROFILE))
    assert fragment.profile_revision == 'metrics.project_summary_fragment@2'
    assert fragment.profile_definition_sha256 == current.definition_sha256
    case, archive, service, port, attempt = setup(example, load_fragment_recipe(), fragment, merge)
    accepted = drive(case, service, attempt)
    assert accepted.candidate['what'] == TEXT
    receipts = archive.read_analysis_receipts(*actor_arguments(example), attempt.attempt_id)
    assert [row.request.profile_version for row in receipts] == ['2'] * len(attempt.plan.fragments) + ['1']
    assert all(row.request.profile_definition_sha256 == current.definition_sha256 for row in receipts[:-1])
