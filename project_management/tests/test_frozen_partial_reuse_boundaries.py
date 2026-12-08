from datetime import UTC, datetime, timedelta

import pytest

from project_management.app.api.summary_analysis import AnalysisError
from project_management.tests.provider_list_approval_proposal_support import files
from project_management.tests.provider_list_capture_proposal_support import CaptureScenario, assert_closed


pytestmark = pytest.mark.django_db(transaction=True)


def accepted_item(scenario, stage):
    report, port = scenario.report(stage)
    args = (scenario.actor, scenario.project.id, stage.id)
    assert report.capture.capture(scenario.capture_context(stage)).complete
    analysis = report.run.analysis_service
    prepared = analysis.prepare(
        *args, scenario.key(stage, '101'), principal=scenario.principal_value(),
        deadline_at=datetime.now(UTC) + timedelta(minutes=4),
    )
    accepted = analysis.advance(
        *args, prepared.attempt.attempt_id, principal=scenario.principal_value(),
    )
    assert accepted.state == 'accepted'
    return report, port, accepted.accepted


@pytest.mark.parametrize('drift,code', [
    ('marker', 'SOURCE_UNSTABLE'), ('principal', 'PRINCIPAL_CHANGED'),
])
def test_failed_final_binding_cannot_reuse_unchanged_accepted_item(tmp_path, monkeypatch, drift, code):
    s = CaptureScenario(tmp_path, monkeypatch)
    stage = s.approve()
    report, port, _ = accepted_item(s, stage)
    args = (s.actor, s.project.id, stage.id)
    original = s.transport.responder
    principal_reads = []

    def respond(path, params):
        if path.endswith('/myself'):
            principal_reads.append(path)
            if len(principal_reads) == 2:
                if drift == 'principal':
                    return 200, {'key': 'changed-at-final'}
                s.issues[1]['fields']['updated'] = '2026-12-04T00:00:00.000+0000'
        return original(path, params)

    s.transport.responder = respond
    context = s.capture_context(stage)
    receipt = report.capture.capture(context)
    assert (receipt.complete, receipt.membership_complete, receipt.failure_code) == (False, True, code)
    current = report.archive.read_capture(*args, context.capture_id)
    assert [row.identity.stable_id for row in current.snapshots] == ['101', '102']
    before, calls = files(s.archive_root), list(port.calls)
    with pytest.raises(AnalysisError) as refused:
        report.run.analysis_service.prepare(
            *args, s.key(stage, '101'), principal=s.principal_value(),
            deadline_at=datetime.now(UTC) + timedelta(minutes=4),
        )
    assert refused.value.code == 'ANALYSIS_SOURCE_INCOMPLETE'
    assert files(s.archive_root) == before and port.calls == calls
    assert_closed(s)


def test_missing_other_item_still_reuses_verified_accepted_material(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    stage = s.approve()
    report, port, accepted = accepted_item(s, stage)
    args = (s.actor, s.project.id, stage.id)
    s.metadata_status['102'] = 403
    receipt = report.capture.capture(s.capture_context(stage))
    assert (receipt.complete, receipt.membership_complete, receipt.failure_code) == (
        False, True, 'CAPTURE_DETAILS_PENDING',
    )
    before, calls = files(s.archive_root), list(port.calls)
    result = report.run.analysis_service.prepare(
        *args, s.key(stage, '101'), principal=s.principal_value(),
        deadline_at=datetime.now(UTC) + timedelta(minutes=4),
    )
    assert result.kind == 'no_work' and result.accepted == accepted
    assert files(s.archive_root) == before and port.calls == calls
    assert_closed(s)
