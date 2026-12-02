from datetime import UTC, datetime, timedelta

import pytest

from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.summary_fixtures import SummaryScenario
from project_management.tests.test_summary_observation_budget import BudgetPort


@pytest.mark.parametrize('expires_before_claim', [True, False], ids=['before-claim', 'after-claim'])
def test_observation_expiry_respects_durable_dispatch_state(expires_before_claim):
    scenario = SummaryScenario()
    scenario.setUp()
    with scenario.archive_service() as (root, archive):
        key = scenario.capture_source(archive)
        attempt = archive.prepare_analysis(
            scenario.actor, scenario.project.id, scenario.stage.id, key,
            scenario.contract, scenario.principal(), datetime.now(UTC) + timedelta(minutes=5),
        ).attempt
        arguments = (scenario.actor, scenario.project.id, scenario.stage.id, attempt.attempt_id)
        snapshot, result = scenario.responses(attempt)
        port = BudgetPort(snapshot, result)
        service = SummaryAnalysisService(archive, scenario.contract, port)
        budget = iter([0] if expires_before_claim else [5, 0])
        before = scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main')

        step = service.advance(
            *arguments, principal=attempt.principal, observation_budget=lambda: next(budget),
        )

        assert step.state == 'unknown'
        assert step.error_code == 'runtime_call_timeout'
        assert not port.calls
        reopened = type(archive)(archive.project_api, archive.repository_factory, archive.config)
        original = reopened.read_analysis_attempt(*arguments)
        assert original.request == attempt.request
        assert original.dispatched is not expires_before_claim
        observations = reopened.read_analysis_observations(*arguments)
        if expires_before_claim:
            assert observations == ()
            assert scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main') == before
        else:
            assert len(observations) == 1
            assert observations[0]['state'] == 'unknown'
            assert observations[0]['code'] == 'runtime_call_timeout'
            assert observations[0]['operation'] == 'submit'
