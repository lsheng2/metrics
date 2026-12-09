"""Narrow qualification of selection admission and baseline destination changes."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
import json
import uuid

import pytest

from project_management.app.api import ProjectError
from project_management.app.api.summary_analysis import SummaryAnalysisService
from project_management.app.api.supplemental_inputs import SummaryUseGrantRequest, SummaryUseSelection
from project_management.app.domain.capture_values import content_hash
from project_management.app.domain.task_runs import TaskRunAdmissionMetadata
from project_management.tests.provider_list_capture_proposal_support import SummaryPort
from project_management.tests.summary_fixtures import SummaryScenario
from project_management.tests.supplemental_ai_amendment_support import unselected
from project_management.tests.supplemental_ai_proposal_support import (
    advance, capture_example, consent, execution_contract, prepare, revision, source,  # noqa: F401
)


def test_invalid_selection_shape_denies_before_archive_work_or_model_admission():
    scenario = SummaryScenario()
    scenario.setUp()
    contract = execution_contract()
    port = SummaryPort(contract)
    row = SummaryUseSelection(str(uuid.uuid4()), 1, str(uuid.uuid4()))
    cases = (None, False, True, {}, 'use-id', (object(),), (row, row))
    with scenario.archive_service() as (root, archive):
        service = SummaryAnalysisService(archive, contract, port)
        before = tuple(sorted(str(path.relative_to(root)) for path in root.rglob('*')))
        for selection in cases:
            with pytest.raises(ProjectError) as denied:
                service.prepare(
                    scenario.actor, scenario.project.id, scenario.stage.id,
                    scenario.source_key(scenario.intent()), principal=scenario.principal(),
                    deadline_at=datetime.now(UTC) + timedelta(seconds=240),
                    supplemental_uses=selection,
                )
            assert denied.value.code == 'INPUT_MODEL_USE_SCOPE_MISMATCH'
            assert tuple(sorted(str(path.relative_to(root)) for path in root.rglob('*'))) == before
        assert port.calls == []


class NextModelPort(SummaryPort):
    """Only the configured external runtime identity differs."""

    def admission_metadata(self):
        return TaskRunAdmissionMetadata(
            model_identity={'provider': 'typed-test-port', 'model': 'scripted-next'},
            runtime_version='0.1.0-test',
        )

    def dispatch(self, *args, **kwargs):
        return replace(super().dispatch(*args, **kwargs), model='scripted-next')


@pytest.mark.django_db(transaction=True)
def test_active_adopted_baseline_is_omitted_for_another_permitted_model_and_empty_selection(source):
    example = capture_example(source)
    contract = execution_contract()
    s = example.scenario
    archive = s.pipeline_value.archive
    args = (s.actor, s.project.id, s.stage.id)
    original_port = SummaryPort(contract)
    original_service = SummaryAnalysisService(
        archive, contract, original_port, supplemental_inputs=example.authority,
    )
    original_use = consent(example, contract)
    original = prepare(example, original_service, original_use)
    accepted = advance(example, original_service, original).accepted
    assert accepted is not None
    archive.adopt_analysis(
        *args, accepted.summary_id, expected_revision=accepted.revision,
        expected_content_sha256=content_hash(accepted.candidate),
    )
    next_use = example.authority.grant_summary_use(
        *args, SummaryUseGrantRequest(
            request_id=str(uuid.uuid4()), grant_id=example.grant.grant_id,
            expected_grant_revision=example.grant.revision,
            profile_revision=contract.profile_ref, profile_definition_sha256=contract.definition_hash,
            model_provider='typed-test-port', model_name='scripted-next',
        ), expected_project_revision=revision(s),
    )
    assert next_use.state == 'active' and next_use.use_id != original_use.use_id
    assert prepare(example, original_service, original_use).accepted.summary_id == accepted.summary_id
    next_port = NextModelPort(contract)
    next_service = SummaryAnalysisService(archive, contract, next_port, supplemental_inputs=example.authority)
    before = s.inventory()
    with pytest.raises(ProjectError) as mismatched:
        prepare(example, next_service, original_use)
    assert mismatched.value.code == 'INPUT_MODEL_USE_SCOPE_MISMATCH'
    assert s.inventory() == before and next_port.calls == []

    clean = unselected(example, next_service)
    value = json.loads(clean.attempt.request.input_json)
    assert value['supplemental'] == []
    assert value['baseline'] == {'summary_id': None, 'accepted_revision': 0, 'capture_id': None, 'text': None}
    assert 'EXACT DEPENDENCY BODY' not in clean.attempt.request.input_json
    successor = advance(example, next_service, clean).accepted
    assert successor is not None and successor.revision == accepted.revision + 1
    assert successor.target_capture_id == accepted.target_capture_id
    assert archive.read_analysis_trust(*args, accepted.summary_id) == 'human_adopted'
    assert archive.read_analysis_trust(*args, successor.summary_id) == 'system_validated'
    allowed = prepare(example, next_service, next_use)
    assert allowed.kind == 'ready' and 'EXACT DEPENDENCY BODY' in allowed.attempt.request.input_json
    assert len([call for call in next_port.calls if call[0] == 'start']) == 1
