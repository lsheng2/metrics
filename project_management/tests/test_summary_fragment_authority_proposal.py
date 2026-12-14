"""FRAG05/07: actual supplemental owner grants, not a mocked permission service."""
from datetime import UTC, datetime, timedelta
import json
from types import SimpleNamespace

import pytest

from project_management.app.api import ProjectError
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.provider_list_approval_proposal_support import uid
from project_management.tests.supplemental_ai_proposal_support import (
    capture_example, revision, revoke_use, source,  # noqa: F401
)
from project_management.tests.summary_fragment_support import (
    FRAGMENT_PROFILE, MERGE_PROFILE, FragmentPort, advance, claim_id, citation_for, drive,
)
from project_management.tests.test_summary_fragment_journal_proposal import stop_without_acceptance


pytestmark = pytest.mark.django_db(transaction=True)
QUOTE = 'EXACT DEPENDENCY BODY'
TEXT = 'The linked evidence says EXACT DEPENDENCY BODY.'


class SupplementalFragmentPort(FragmentPort):
    def planned_outputs(self):
        outputs, ids = [], []
        for fragment in self.attempt.plan.fragments:
            payload = json.loads(fragment.input_json)
            citation = citation_for(payload, QUOTE)
            claims = ([] if citation is None else [
                {'kind': kind, 'value': TEXT, 'citations': [citation]}
                for kind in ('what', 'current_position', 'verification')
            ])
            output = {'plan_digest': payload['plan_digest'],
                      'fragment_key': payload['fragment_key'], 'claims': claims}
            outputs.append(output)
            ids.extend(claim_id(output, index, claim) for index, claim in enumerate(claims))
        assert ids, 'The model fixture must actually receive the authorized retained body.'
        return outputs, {'plan_digest': self.attempt.plan.plan_digest, 'selected_claim_ids': ids}


class UncitedSupplementalFragmentPort(SupplementalFragmentPort):
    def planned_outputs(self):
        outputs, _ = super().planned_outputs()
        source = json.loads(self.attempt.prepared.input_content)
        current = [(index, row) for index, row in enumerate(source['evidence'])
                   if row['ref_id'] == 'fields' and row['capture_id'] == source['target_capture_id']]
        assert len(current) == 1
        index, row = current[0]
        quote = row['value']['summary']
        selected = []
        for fragment, output in zip(self.attempt.plan.fragments, outputs, strict=True):
            payload = json.loads(fragment.input_json)
            pieces = [piece for piece in payload['records'] if piece['record_id'] == f'/evidence/{index}']
            citation = citation_for({'records': pieces}, quote)
            if citation is None:
                continue
            for kind in ('what', 'current_position', 'verification'):
                claim = {'kind': kind, 'value': f'The captured summary states: {quote}', 'citations': [citation]}
                selected.append(claim_id(output, len(output['claims']), claim))
                output['claims'].append(claim)
        assert len(selected) == 3
        return outputs, {'plan_digest': self.attempt.plan.plan_digest, 'selected_claim_ids': selected}


def actor_arguments(example):
    s = example.scenario
    return s.actor, s.project.id, s.stage.id


def use_for(example, profile):
    from project_management.app.api.supplemental_inputs import SummaryUseGrantRequest

    s = example.scenario
    return example.authority.grant_summary_use(
        *actor_arguments(example), SummaryUseGrantRequest(
            request_id=uid(), grant_id=example.grant.grant_id,
            expected_grant_revision=example.grant.revision,
            profile_revision=f'{profile.id}@{profile.version}',
            profile_definition_sha256=profile.definition_sha256,
            model_provider='openai-compatible', model_name='scripted',
        ), expected_project_revision=revision(s),
    )


def selection(example, use):
    from project_management.app.api.supplemental_inputs import SummaryUseSelection

    return SummaryUseSelection(use.use_id, use.revision, example.receipt.capture_id)


def setup(example, recipe, fragment_use, merge_use, *, port_type=SupplementalFragmentPort):
    from project_management.app.domain.summary_fragment_contracts import FragmentBudget
    from project_management.app.api.ai_profiles import load_task_contract

    s = example.scenario
    archive = s.pipeline_value.archive
    port = port_type(archive.config.root)
    service = SummaryAnalysisService(archive, load_task_contract('metrics.project_summary'), port,
                                     supplemental_inputs=example.authority)
    prepared = service.prepare(
        *actor_arguments(example), s.key(s.stage, '101'), principal=s.principal_value(),
        deadline_at=datetime.now(UTC) + timedelta(seconds=240), recipe=recipe,
        budget=FragmentBudget(max_starts=17, max_total_tokens=None),
        supplemental_uses=(() if fragment_use is None else (selection(example, fragment_use),)),
        merge_supplemental_uses=(() if merge_use is None else (selection(example, merge_use),)),
    )
    port.attempt = prepared.attempt
    case = SimpleNamespace(actor=s.actor, project=s.project, stage=s.stage, principal=s.principal_value)
    return case, archive, service, port, prepared.attempt


@pytest.mark.parametrize('missing', ['fragment', 'merge', 'legacy-v4-only'])
@pytest.mark.xfail(reason='W5.FRAG-05: both actual model profiles require explicit current grants')
def test_collection_or_legacy_use_never_authorizes_the_two_new_profile_uses(source, missing):
    from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_profile

    recipe = load_fragment_recipe()
    example = capture_example(source)
    fragment = use_for(example, load_task_profile(FRAGMENT_PROFILE))
    merge = use_for(example, load_task_profile(MERGE_PROFILE))
    if missing == 'fragment':
        revoke_use(example, fragment)
    elif missing == 'merge':
        revoke_use(example, merge)
    else:
        revoke_use(example, fragment)
        revoke_use(example, merge)
        legacy = use_for(example, load_task_profile('metrics.project_summary'))
        fragment = merge = legacy
    before = source.inventory()
    with pytest.raises(ProjectError) as denied:
        setup(example, recipe, fragment, merge)
    assert denied.value.code in {'INPUT_MODEL_USE_REVOKED', 'INPUT_MODEL_USE_SCOPE_MISMATCH'}
    assert source.inventory() == before


@pytest.mark.parametrize('profile', [FRAGMENT_PROFILE, MERGE_PROFILE])
@pytest.mark.parametrize('window', ['before-start', 'before-merge', 'during-merge-result'])
@pytest.mark.xfail(reason='W5.FRAG-05: revocation fences actual-profile fragment and merge windows')
def test_revoked_actual_profile_use_fences_remaining_work_without_recalling_old_observation(source, profile, window):
    from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_profile

    recipe = load_fragment_recipe()
    example = capture_example(source)
    fragment = use_for(example, load_task_profile(FRAGMENT_PROFILE))
    merge = use_for(example, load_task_profile(MERGE_PROFILE))
    case, archive, service, port, attempt = setup(example, recipe, fragment, merge)
    withdrawn = fragment if profile == FRAGMENT_PROFILE else merge
    if window == 'before-start':
        revoke_use(example, withdrawn)
    else:
        trigger = FRAGMENT_PROFILE if window == 'before-merge' else MERGE_PROFILE

        def after_result():
            if port.starts[-1].profile_id == trigger:
                revoke_use(example, withdrawn)
            else:
                port.after_result = after_result

        port.after_result = after_result
    with pytest.raises(ProjectError) as denied:
        stop_without_acceptance(case, service, attempt)
    assert denied.value.code == 'INPUT_MODEL_USE_REVOKED'
    assert len(port.starts) == (0 if window == 'before-start' else
                                1 if window == 'before-merge' else len(attempt.plan.fragments) + 1)
    repository = archive._read_repository(*actor_arguments(example))
    assert archive._analysis_accepted(repository, source.key(source.stage, '101')) == (None, None)
    assert not repository.list_files('analysis_adoptions')
    if port.starts:
        # Current-use content cannot be recovered through a new public receipt reader.
        with pytest.raises(ProjectError):
            archive.read_analysis_receipts(*actor_arguments(example), attempt.attempt_id)


@pytest.mark.xfail(reason='W5.FRAG-05/07: new @1 profiles cannot bypass the existing persistent-use fence')
def test_dual_profile_summary_consent_still_cannot_create_persistent_report_copies(source):
    from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_profile
    from project_management.app.api.reports import ReportDraftService, ReportError, ReportRenderer, ReportSelection
    from project_management.services.report_sources import ReportSourceReader
    from project_management.tests.report_render_fixtures import daily_template

    recipe = load_fragment_recipe()
    example = capture_example(source)
    fragment = use_for(example, load_task_profile(FRAGMENT_PROFILE))
    merge = use_for(example, load_task_profile(MERGE_PROFILE))
    case, archive, service, port, attempt = setup(example, recipe, fragment, merge)
    accepted = drive(case, service, attempt)
    assert accepted.candidate['what'] == TEXT
    assert [request.profile_id for request in port.starts] == (
        [FRAGMENT_PROFILE] * len(attempt.plan.fragments) + [MERGE_PROFILE])
    reader = ReportSourceReader(archive, service.contract)
    selected = ReportSelection(example.receipt.capture_id)
    material = reader.read(*actor_arguments(example), selected)
    assert any(row['ref_id'].startswith('supplemental:') for row in material.rows[0].evidence)
    drafts = ReportDraftService(archive, reader, ReportRenderer())
    before = source.inventory()
    with pytest.raises(ReportError) as denied:
        drafts.create(*actor_arguments(example), command_id=uid(), selection=selected, template=daily_template())
    assert denied.value.code == 'REPORT_SUPPLEMENTAL_USE_UNSUPPORTED'
    assert source.inventory() == before
    revoke_use(example, merge)
    with pytest.raises(ProjectError):
        archive.read_analysis_review(*actor_arguments(example), accepted.summary_id)


@pytest.mark.xfail(reason='W5.FRAG-05/07: original uncited input lineage fences every persistent consumer')
def test_uncited_supplemental_lineage_fences_persistent_and_secondary_entries(source):
    from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_contract, load_task_profile
    from project_management.app.api.reports import ReportDraftService, ReportError, ReportRenderer, ReportSelection
    from project_management.app.domain.report_authoring import AuthoringTemplateSelection
    from project_management.app.domain.report_templates import UserTemplateSelection
    from project_management.app.domain.report_continuity import PublicationRef
    from project_management.services.report_assists import ReportAssistService
    from project_management.services.report_continuity import ReportContinuityService
    from project_management.services.report_preparation import ReportPreparationService
    from project_management.services.report_sources import ReportSourceReader
    from project_management.tests.report_render_fixtures import daily_template

    example = capture_example(source)
    fragment = use_for(example, load_task_profile(FRAGMENT_PROFILE))
    merge = use_for(example, load_task_profile(MERGE_PROFILE))
    case, archive, service, port, attempt = setup(
        example, load_fragment_recipe(), fragment, merge, port_type=UncitedSupplementalFragmentPort,
    )
    accepted = drive(case, service, attempt)
    assert not any(ref.startswith('supplemental:') for ref in accepted.candidate['evidence'])
    # Both models actually observed the authorized supplemental evidence/claims.
    assert any(QUOTE in request.input_json for request in port.starts if request.profile_id == FRAGMENT_PROFILE)
    assert any(TEXT in request.input_json for request in port.starts if request.profile_id == MERGE_PROFILE)
    args = actor_arguments(example)
    reader = ReportSourceReader(archive, service.contract)
    drafts = ReportDraftService(archive, reader, ReportRenderer())
    continuity = ReportContinuityService(archive, reader, template_service=drafts.template_service)
    preparations = ReportPreparationService(continuity, drafts, drafts.template_service)
    assists = ReportAssistService(drafts, load_task_contract('metrics.report_authoring'),
                                  task_run_port=port, principal_resolver=lambda actor: case.principal())
    selected = ReportSelection(example.receipt.capture_id)
    template = UserTemplateSelection(uid(), 1, 'a' * 64)
    entries = (
        lambda: drafts.create(*args, command_id=uid(), selection=selected, template=daily_template()),
        lambda: drafts.create_authored(*args, command_id=uid(), selection=selected,
                                       template=AuthoringTemplateSelection('builtin', 'daily-standup', '2')),
        lambda: drafts.create_linked_revision(*args, command_id=uid(),
                                              publication_ref=PublicationRef(uid(), 'a' * 64, 'b' * 40)),
        lambda: drafts.create_period_view(*args, command_id=uid(), series_id=uid(),
                                          period_key='intel-workweek:7:2026:ww45',
                                          selected_publication_refs=(), template=template),
        lambda: preparations.prepare(
            *args, command_id=uid(), series_id=uid(), meeting_date='2026-11-02',
            expected_series_policy_hash='a' * 64, expected_baseline_ref=None,
            template_selection=template, source_mode='saved_capture', capture_id=selected.capture_id,
            analysis_mode='manual_only', acknowledge_gap_draft_ids=(),
        ),
        lambda: preparations.prepare_worker_context(*args, None, None),
        lambda: assists.submit(*args, uid(), command_id=uid(), expected_revision=1,
                                expected_revision_hash='a' * 64, target_ids=(), instruction='Summarize'),
        lambda: reader.read(*args, ReportSelection(selected.capture_id, purpose='historical_export')),
    )
    before, calls = source.inventory(), list(port.calls)
    for entry in entries:
        with pytest.raises(ReportError) as denied:
            entry()
        assert denied.value.code == 'REPORT_SUPPLEMENTAL_USE_UNSUPPORTED'
        assert source.inventory() == before
        assert port.calls == calls
