"""Explicit-v4 internal entry and purpose separation; default activation is separate."""

import json
import uuid

import pytest

from project_management.tests.supplemental_ai_proposal_support import (
    advance, capture_example, consent, execution_contract, prepare, revoke_use, source,  # noqa: F401
)


def test_dependency_closure_keeps_uncited_original_and_inherited_inputs():
    from project_management.services.summary_dependencies import merge_dependencies

    inherited = ({'use_id': 'old', 'capture_id': 'first'},)
    original = {'supplemental': [{'use_id': 'new', 'capture_id': 'second'}],
                'evidence': [{'ref_id': 'fields'}]}
    assert merge_dependencies(original, inherited) == inherited + tuple(original['supplemental'])
    assert merge_dependencies({'supplemental': []}, inherited) == inherited


@pytest.mark.django_db(transaction=True)
def test_selected_summary_accepts_and_reviews_but_cannot_be_persisted_as_report(source):
    from project_management.app.api.summary_analysis import SummaryAnalysisService
    from project_management.app.api.reports import ReportDraftService, ReportError, ReportRenderer, ReportSelection
    from project_management.services.report_sources import ReportSourceReader
    from project_management.tests.provider_list_capture_proposal_support import SummaryPort
    from project_management.tests.report_render_fixtures import daily_template

    example = capture_example(source)
    contract = execution_contract()
    port = SummaryPort(contract)  # Output cites fields only: input dependency still carries purpose.
    s = example.scenario
    archive = s.pipeline_value.archive
    service = SummaryAnalysisService(archive, contract, port, supplemental_inputs=example.authority)
    prepared = prepare(example, service, consent(example, contract))
    assert 'EXACT DEPENDENCY BODY' in prepared.attempt.request.input_json
    accepted = advance(example, service, prepared).accepted
    assert accepted is not None and accepted.candidate['evidence'] == ['fields']
    review = archive.read_analysis_review(s.actor, s.project.id, s.stage.id, accepted.summary_id)
    assert review.trust_level == 'system_validated'
    assert any(row['ref_id'].startswith('supplemental:') for row in review.evidence)
    drafts = ReportDraftService(archive, ReportSourceReader(archive, contract), ReportRenderer())
    before = s.inventory()
    with pytest.raises(ReportError) as denied:
        drafts.create(s.actor, s.project.id, s.stage.id, command_id=str(uuid.uuid4()),
                      selection=ReportSelection(example.receipt.capture_id), template=daily_template())
    assert denied.value.code == 'REPORT_SUPPLEMENTAL_USE_UNSUPPORTED'
    assert s.inventory() == before
    assert len([call for call in port.calls if call[0] == 'start']) == 1


def selected(source):
    from project_management.app.api.summary_analysis import SummaryAnalysisService
    from project_management.tests.provider_list_capture_proposal_support import SummaryPort

    example = capture_example(source)
    contract = execution_contract()
    port = SummaryPort(contract)
    service = SummaryAnalysisService(example.scenario.pipeline_value.archive, contract, port,
                                     supplemental_inputs=example.authority)
    use = consent(example, contract)
    return example, service, port, use, prepare(example, service, use)


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('fence', ['before-claim', 'after-claim', 'result'])
def test_revocation_serializes_admission_and_never_holds_database_over_model(source, fence):
    from django.db import connection
    from project_management.app.api import ProjectError

    example, service, port, use, prepared = selected(source)
    start = port.start

    def external_start(*args, **kwargs):
        assert not connection.in_atomic_block
        if fence == 'after-claim':
            revoke_use(example, use)
        return start(*args, **kwargs)

    port.start = external_start
    if fence == 'before-claim':
        revoke_use(example, use)
    elif fence == 'result':
        port.on_result = lambda: revoke_use(example, use)
    with pytest.raises(ProjectError) as denied:
        advance(example, service, prepared)
    assert denied.value.code == 'INPUT_MODEL_USE_REVOKED'
    assert len([call for call in port.calls if call[0] == 'start']) == (0 if fence == 'before-claim' else 1)
    assert not any(call[0] == 'cancel' for call in port.calls)


@pytest.mark.django_db(transaction=True)
def test_revoked_unknown_request_remains_principal_gated_original_key_observation(source):
    from dataclasses import replace
    from project_management.app.api import ProjectError
    from project_management.app.api.summary_analysis import AnalysisError

    example, service, port, use, prepared = selected(source)
    port.force_unknown = True
    assert advance(example, service, prepared).state == 'unknown'
    revoke_use(example, use)
    assert advance(example, service, prepared).state == 'unknown'
    s = example.scenario
    args = (s.actor, s.project.id, s.stage.id, prepared.attempt.attempt_id)
    with pytest.raises(ProjectError):
        service.archive.read_analysis_attempt(*args)
    with pytest.raises(ProjectError):
        service.cancel(*args, principal=s.principal_value())
    with pytest.raises(AnalysisError):
        service.recover(*args, principal=replace(s.principal_value(), runtime_subject='foreign'))
    assert service.recover(*args, principal=s.principal_value()).state == 'unknown'
    assert len([call for call in port.calls if call[0] == 'start']) == 1
    observed = [call for call in port.calls if call[0] in {'lookup', 'get'}]
    assert observed and all(call[2] == prepared.attempt.request for call in observed)
    assert not any(call[0] == 'cancel' for call in port.calls)


@pytest.mark.django_db(transaction=True)
def test_revoked_history_denies_all_current_reads_but_clean_same_capture_can_advance(source):
    from project_management.app.api import ProjectError
    from project_management.app.api.reports import ReportSelection
    from project_management.app.domain.capture_values import content_hash
    from project_management.services.report_sources import ReportSourceReader
    from project_management.tests.supplemental_ai_amendment_support import unselected, replay

    example, service, port, use, original = selected(source)
    before = advance(example, service, original).accepted
    s, archive = example.scenario, service.archive
    args = (s.actor, s.project.id, s.stage.id)
    original_report = ReportSourceReader(archive, service.contract).read(
        *args, ReportSelection(example.receipt.capture_id),
    )
    archive.adopt_analysis(*args, before.summary_id, expected_revision=before.revision,
                           expected_content_sha256=content_hash(before.candidate))
    revoke_use(example, use)
    for read in (
        lambda: archive.read_analysis_review(*args, before.summary_id),
        lambda: archive.read_analysis_trust(*args, before.summary_id),
        lambda: archive.read_analysis_attempt(*args, original.attempt.attempt_id),
        lambda: archive.adopt_analysis(*args, before.summary_id, expected_revision=before.revision,
                                       expected_content_sha256=content_hash(before.candidate)),
        lambda: replay(example, original, port, service.contract),
        lambda: prepare(example, service, use),
    ):
        with pytest.raises(ProjectError) as denied:
            read()
        assert denied.value.code == 'INPUT_MODEL_USE_REVOKED'
    reader = ReportSourceReader(archive, service.contract)
    repository = archive._read_repository(*args)
    report = reader.read_from_repository(
        s.actor, repository.project, repository.stage, repository,
        ReportSelection(example.receipt.capture_id), repository.head(),
    )
    row = report.rows[0]
    assert (row.pending_reason, row.summary_ref, row.what, row.evidence, row.status) == (
        'summary_authority_revoked', None, None, (), 'Open',
    )
    assert reader.read(*args, ReportSelection(example.receipt.capture_id)).rows == report.rows
    clean = unselected(example, service)
    value = json.loads(clean.attempt.request.input_json)
    assert value['supplemental'] == [] and value['baseline']['summary_id'] is None
    assert 'EXACT DEPENDENCY BODY' not in clean.attempt.request.input_json
    after = advance(example, service, clean).accepted
    assert after.revision == before.revision + 1 and after.target_capture_id == before.target_capture_id
    assert archive.read_analysis_review(*args, after.summary_id).trust_level == 'system_validated'
    assert unselected(example, service).accepted.summary_id == after.summary_id
    with pytest.raises(ProjectError):
        archive.read_analysis_review(*args, before.summary_id)
    from project_management.app.api.reports import ReportError
    with archive._report_repository(*args, write=True) as repository:
        with pytest.raises(ReportError) as old_snapshot:
            archive._require_report_material_purpose(repository, original_report)
        assert old_snapshot.value.code == 'REPORT_SUPPLEMENTAL_USE_UNSUPPORTED'


@pytest.mark.django_db(transaction=True)
def test_uncited_adopted_dependency_survives_empty_selection_and_cannot_expand_purpose(source):
    from project_management.app.api import ProjectError
    from project_management.app.api.reports import ReportDraftService, ReportError, ReportRenderer, ReportSelection
    from project_management.app.domain.capture_values import content_hash
    from project_management.services.report_sources import ReportSourceReader
    from project_management.tests.report_render_fixtures import daily_template
    from project_management.tests.supplemental_ai_amendment_support import unselected

    example, service, port, use, original = selected(source)
    first = advance(example, service, original).accepted
    s, archive = example.scenario, service.archive
    args = (s.actor, s.project.id, s.stage.id)
    archive.adopt_analysis(*args, first.summary_id, expected_revision=first.revision,
                           expected_content_sha256=content_hash(first.candidate))
    next_input = unselected(example, service)
    wire = json.loads(next_input.attempt.request.input_json)
    assert wire['supplemental'] == [] and wire['baseline']['summary_id'] == first.summary_id
    second = advance(example, service, next_input).accepted
    assert second.revision == 2 and second.candidate['evidence'] == ['fields']
    assert archive.read_analysis_review(*args, second.summary_id).trust_level == 'system_validated'
    drafts = ReportDraftService(archive, ReportSourceReader(archive, service.contract), ReportRenderer())
    with pytest.raises(ReportError) as denied:
        drafts.create(*args, command_id=str(uuid.uuid4()), selection=ReportSelection(example.receipt.capture_id),
                      template=daily_template())
    assert denied.value.code == 'REPORT_SUPPLEMENTAL_USE_UNSUPPORTED'
    revoke_use(example, use)
    with pytest.raises(ProjectError) as revoked:
        archive.read_analysis_review(*args, second.summary_id)
    assert revoked.value.code == 'INPUT_MODEL_USE_REVOKED'


@pytest.mark.django_db(transaction=True)
def test_all_persistent_and_secondary_entries_refuse_uncited_summary_before_mutation(source):
    from project_management.app.api.ai_profiles import load_task_contract
    from project_management.app.api.reports import ReportDraftService, ReportError, ReportRenderer, ReportSelection
    from project_management.app.domain.report_authoring import AuthoringTemplateSelection
    from project_management.app.domain.report_templates import UserTemplateSelection
    from project_management.app.domain.report_continuity import PublicationRef
    from project_management.services.report_assists import ReportAssistService
    from project_management.services.report_continuity import ReportContinuityService
    from project_management.services.report_preparation import ReportPreparationService
    from project_management.services.report_sources import ReportSourceReader
    from project_management.tests.report_render_fixtures import daily_template

    example, service, port, use, prepared = selected(source)
    assert advance(example, service, prepared).accepted is not None
    s, archive = example.scenario, service.archive
    args = (s.actor, s.project.id, s.stage.id)
    reader = ReportSourceReader(archive, service.contract)
    drafts = ReportDraftService(archive, reader, ReportRenderer())
    continuity = ReportContinuityService(archive, reader, template_service=drafts.template_service)
    preparations = ReportPreparationService(continuity, drafts, drafts.template_service)
    assists = ReportAssistService(drafts, load_task_contract('metrics.report_authoring'),
                                  task_run_port=port, principal_resolver=lambda actor: s.principal_value())
    uid = lambda: str(uuid.uuid4())
    selection = ReportSelection(example.receipt.capture_id)
    template = UserTemplateSelection(uid(), 1, 'a' * 64)
    cases = (
        lambda: drafts.create(*args, command_id=uid(), selection=selection, template=daily_template()),
        lambda: drafts.create_authored(*args, command_id=uid(), selection=selection,
                                       template=AuthoringTemplateSelection('builtin', 'daily-standup', '2')),
        lambda: drafts.create_linked_revision(*args, command_id=uid(),
                                              publication_ref=PublicationRef(uid(), 'a' * 64, 'b' * 40)),
        lambda: drafts.create_period_view(*args, command_id=uid(), series_id=uid(),
                                          period_key='intel-workweek:7:2026:ww45',
                                          selected_publication_refs=(), template=template),
        lambda: preparations.prepare(
            *args, command_id=uid(), series_id=uid(), meeting_date='2026-11-02',
            expected_series_policy_hash='a' * 64, expected_baseline_ref=None,
            template_selection=template, source_mode='saved_capture', capture_id=selection.capture_id,
            analysis_mode='manual_only', acknowledge_gap_draft_ids=(),
        ),
        lambda: preparations.prepare_worker_context(*args, None, None),
        lambda: assists.submit(*args, uid(), command_id=uid(), expected_revision=1,
                                expected_revision_hash='a' * 64, target_ids=(), instruction='Summarize'),
        lambda: reader.read(*args, ReportSelection(example.receipt.capture_id, purpose='historical_export')),
    )
    before = s.inventory()
    for entry in cases:
        with pytest.raises(ReportError) as denied:
            entry()
        assert denied.value.code == 'REPORT_SUPPLEMENTAL_USE_UNSUPPORTED'
        assert s.inventory() == before
    assert len([call for call in port.calls if call[0] == 'start']) == 1


@pytest.mark.django_db(transaction=True)
def test_missing_or_changed_runtime_metadata_refuses_before_dispatch(source):
    from dataclasses import replace
    from project_management.app.api import ProjectError
    from project_management.app.domain.task_runs import TaskRunAdmissionMetadata

    example, service, port, use, prepared = selected(source)
    admission = port.admission_metadata
    before = example.scenario.inventory()
    for metadata in (None, TaskRunAdmissionMetadata(
        model_identity={'provider': 'typed-test-port', 'model': 'different'}, runtime_version='test',
    )):
        port.admission_metadata = lambda: metadata
        with pytest.raises(ProjectError) as denied:
            advance(example, service, prepared)
        assert denied.value.code == 'INPUT_MODEL_USE_SCOPE_MISMATCH'
        assert example.scenario.inventory() == before
    assert not any(call[0] == 'start' for call in port.calls)
    port.admission_metadata = admission
    dispatch = port.dispatch
    port.dispatch = lambda *args, **kwargs: replace(dispatch(*args, **kwargs), model='different')
    with pytest.raises(ProjectError) as wrong_dispatch:
        advance(example, service, prepared)
    assert wrong_dispatch.value.code == 'INPUT_MODEL_USE_SCOPE_MISMATCH'
    assert len([call for call in port.calls if call[0] == 'start']) == 1


@pytest.mark.django_db(transaction=True)
def test_empty_v4_same_capture_selection_change_is_idempotent_without_default_promotion(source):
    from project_management.app.api.ai_profiles import CURRENT_PROFILE_VERSIONS
    from project_management.app.api.summary_analysis import SummaryAnalysisService
    from project_management.tests.provider_list_capture_proposal_support import SummaryPort
    from project_management.tests.supplemental_ai_amendment_support import unselected

    assert CURRENT_PROFILE_VERSIONS['metrics.project_summary'] == '3'
    example = capture_example(source)
    contract = execution_contract()
    port = SummaryPort(contract)
    s = example.scenario
    archive = s.pipeline_value.archive
    service = SummaryAnalysisService(archive, contract, port, supplemental_inputs=example.authority)
    initial = unselected(example, service)
    first = advance(example, service, initial).accepted
    use = consent(example, contract)
    following = prepare(example, service, use)
    assert following.kind == 'ready' and following.attempt.attempt_id != initial.attempt.attempt_id
    second = advance(example, service, following).accepted
    assert second.revision == 2 and first.target_capture_id == second.target_capture_id
    for item in (first, second):
        assert archive.read_analysis_review(
            s.actor, s.project.id, s.stage.id, item.summary_id,
        ).trust_level == 'system_validated'
    before = s.inventory()
    assert prepare(example, service, use).accepted.summary_id == second.summary_id
    assert s.inventory() == before
    assert len([call for call in port.calls if call[0] == 'start']) == 2
    assert CURRENT_PROFILE_VERSIONS['metrics.project_summary'] == '3'
