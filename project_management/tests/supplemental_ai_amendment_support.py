"""New amendment helpers only; frozen producer support remains unchanged."""

from datetime import UTC, datetime, timedelta
import inspect

from project_management.app.api.summary_analysis import SummaryAnalysisService
from project_management.tests.supplemental_ai_proposal_support import execution_contract


def implemented_contract():
    # Existing exact4 loads after I1, but orchestration does not exist yet.
    assert 'supplemental_inputs' in inspect.signature(SummaryAnalysisService).parameters, (
        'R2/R3 supplemental service composition not implemented'
    )
    assert 'supplemental_uses' in inspect.signature(SummaryAnalysisService.prepare).parameters
    return execution_contract()


def unselected(example, service):
    s = example.scenario
    return service.prepare(s.actor, s.project.id, s.stage.id, s.key(s.stage, '101'),
                           principal=s.principal_value(),
                           deadline_at=datetime.now(UTC) + timedelta(seconds=240),
                           supplemental_uses=())


def replay(example, prepared, port, contract):
    s = example.scenario
    request = prepared.attempt.request
    snapshot = port.lookup(s.principal_value(), request)
    result = port.result(s.principal_value(), request, snapshot.run_id)
    return s.pipeline_value.archive.accept_analysis(
        s.actor, s.project.id, s.stage.id, prepared.attempt.attempt_id, snapshot, result, contract,
    )
