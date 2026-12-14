"""New recipe must consume the real catalog/project owner before later model calls."""
from dataclasses import replace
from datetime import UTC, datetime, timedelta
import json
import pytest

from project_management.app.api import ProjectError
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.supplemental_input_proposal_support import prepare_source, source  # noqa: F401
from project_management.tests.summary_fragment_support import (
    FragmentPort, claim_id, citation_for, immutable_files, assert_unchanged,
)


pytestmark = pytest.mark.django_db(transaction=True)


class PrimaryFragmentPort(FragmentPort):
    def planned_outputs(self):
        outputs, selected = [], []
        literals = (
            ('what', 'Interface check.', 'Interface check'),
            ('current_position', 'The item is marked Closed.', 'Closed'),
            ('verification', 'The supplied description requests investigation of retained evidence.',
             'Investigate retained evidence.'),
        )
        for fragment in self.attempt.plan.fragments:
            payload = json.loads(fragment.input_json)
            claims = []
            for kind, value, quote in literals:
                citation = citation_for(payload, quote)
                if citation is not None:
                    claims.append({'kind': kind, 'value': value, 'citations': [citation]})
            output = {'plan_digest': payload['plan_digest'], 'fragment_key': payload['fragment_key'],
                      'claims': claims}
            outputs.append(output)
            selected.extend(claim_id(output, index, claim) for index, claim in enumerate(claims))
        assert len(selected) == 3
        return outputs, {'plan_digest': self.attempt.plan.plan_digest, 'selected_claim_ids': selected}


@pytest.mark.parametrize('window', ['before-start', 'after-fragment'])
@pytest.mark.parametrize('change', ['profile-disabled', 'project-archived', 'runtime-principal'])
@pytest.mark.xfail(reason='W5.FRAG-05: real primary owner and bound-principal admission fences')
def test_current_primary_authority_and_principal_are_rechecked_without_business_mocks(source, window, change):
    from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_contract
    from project_management.app.domain.summary_fragment_contracts import FragmentBudget

    recipe = load_fragment_recipe()
    s = prepare_source(source)
    archive = s.pipeline_value.archive
    port = PrimaryFragmentPort(archive.config.root)
    service = SummaryAnalysisService(archive, load_task_contract('metrics.project_summary'), port)
    original_principal = s.principal_value()
    prepared = service.prepare(
        s.actor, s.project.id, s.stage.id, s.key(s.stage, '101'), principal=original_principal,
        deadline_at=datetime.now(UTC) + timedelta(seconds=240), recipe=recipe,
        budget=FragmentBudget(max_starts=17, max_total_tokens=None),
    )
    attempt = prepared.attempt
    port.attempt = attempt
    caller = [original_principal]
    applied = []
    retained_before_change = {}

    def change_authority():
        assert not applied
        retained_before_change.update(immutable_files(archive.config.root, attempt.attempt_id))
        if change == 'profile-disabled':
            # External profile configuration changes; real registry/catalog and
            # ProjectManagementService must recompute the stage's source status.
            s.records[0]['enabled'] = False
            detail = s.api.get_project(s.actor, s.project.id)
            stage = next(row for row in detail.stages if row.id == s.stage.id)
            assert stage.source_status == 'unavailable'
        elif change == 'project-archived':
            assert s.api.archive_project(s.actor, s.project.id).archived is True
        else:
            caller[0] = replace(original_principal, runtime_subject='different-authenticated-runtime-subject')
        applied.append(change)

    if window == 'before-start':
        change_authority()
    else:
        port.after_result = change_authority
    rejected = None
    for _ in range(80):
        try:
            step = service.advance(s.actor, s.project.id, s.stage.id, attempt.attempt_id,
                                   principal=caller[0])
        except (ProjectError, AnalysisError) as error:
            rejected = error.code
            break
        assert step.state != 'accepted'
        if step.state not in {'queued', 'running'}:
            rejected = step.error_code
            break
    assert applied == [change]
    assert rejected == {
        'profile-disabled': 'SOURCE_CHANGED',
        'project-archived': 'PROJECT_ARCHIVED',
        'runtime-principal': 'ANALYSIS_PRINCIPAL_MISMATCH',
    }[change]
    assert len(port.starts) == (0 if window == 'before-start' else 1)
    repository = archive._read_repository(s.actor, s.project.id, s.stage.id)
    assert archive._analysis_accepted(repository, s.key(s.stage, '101')) == (None, None)
    assert not repository.list_files('analysis_adoptions')
    assert retained_before_change
    assert_unchanged(retained_before_change)
