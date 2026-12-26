"""Profile rollout preserves durable attempts without silently reusing another recipe."""
from datetime import timedelta

import pytest

from project_management.app.api.ai_profiles import load_fragment_recipe
from project_management.app.domain.ai_profiles import CURRENT_PROFILE_VERSIONS
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_fragment_contracts import FragmentBudget
from project_management.tests.summary_fragment_support import (
    FRAGMENT_PROFILE, FragmentPort, arguments, assert_unchanged,
    immutable_files, prepare, scenario,
)


def test_same_input_new_recipe_refuses_existing_intent_without_replacing_identity(monkeypatch):
    case = scenario()
    with case.archive_service() as (root, archive):
        key = case.capture_source(archive, case.summary_source()[1])
        port = FragmentPort(root)
        monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, FRAGMENT_PROFILE, '1')
        old_recipe, budget = load_fragment_recipe(), FragmentBudget()
        service, attempt = prepare(case, archive, port, key, old_recipe, budget)
        before = immutable_files(root, attempt.attempt_id)
        head = archive._read_repository(*arguments(case)).head()
        # Same-recipe idempotency must retain the original deadline, not renew it.
        repeated = service.prepare(
            *arguments(case), key, principal=case.principal(),
            deadline_at=attempt.deadline_at + timedelta(seconds=1), recipe=old_recipe, budget=budget,
        )
        assert repeated.attempt == attempt
        monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, FRAGMENT_PROFILE, '2')
        with pytest.raises(AnalysisError) as refused:
            service.prepare(
                *arguments(case), key, principal=case.principal(),
                deadline_at=attempt.deadline_at + timedelta(seconds=1),
                recipe=load_fragment_recipe(), budget=budget,
            )
        assert refused.value.code == 'ANALYSIS_CONTRACT_INVALID'
        assert archive._read_repository(*arguments(case)).head() == head
        restored = archive.read_analysis_attempt(*arguments(case), attempt.attempt_id)
        assert restored == attempt
        assert restored.plan.canonical_json == attempt.plan.canonical_json
        assert restored.deadline_at == attempt.deadline_at
        assert_unchanged(before)
        assert not port.calls
