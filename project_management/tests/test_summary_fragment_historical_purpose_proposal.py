"""New-recipe historical purpose at the real continuity material-persistence consumer."""
import json
from uuid import UUID, uuid5

import pytest

from project_management.tests.summary_fragment_support import FragmentPort, claim_id, citation_for, drive
from project_management.tests.supplemental_ai_proposal_support import capture_example, source  # noqa: F401
from project_management.tests.test_summary_fragment_authority_proposal import (
    FRAGMENT_PROFILE, MERGE_PROFILE, UncitedSupplementalFragmentPort, actor_arguments, setup, use_for,
)


class PrimaryFragmentPort(FragmentPort):
    def planned_outputs(self):
        original = json.loads(self.attempt.prepared.input_content)
        assert original['supplemental'] == []
        assert original['baseline']['summary_id'] is None
        assert not any(row['ref_id'].startswith('supplemental:') for row in original['evidence'])
        index, row = next((index, row) for index, row in enumerate(original['evidence'])
                          if row['ref_id'] == 'fields' and row['capture_id'] == original['target_capture_id'])
        outputs, selected = [], []
        for part in self.attempt.plan.fragments:
            pieces = [piece for piece in json.loads(part.input_json)['records']
                      if piece['record_id'] == f'/evidence/{index}']
            citation = citation_for({'records': pieces}, row['value']['summary'])
            claims = [] if citation is None else [
                {'kind': kind, 'value': f"The captured summary states: {row['value']['summary']}",
                 'citations': [citation]} for kind in ('what', 'current_position', 'verification')
            ]
            output = {'plan_digest': self.attempt.plan.plan_digest, 'fragment_key': part.client_run_key,
                      'claims': claims}
            outputs.append(output)
            selected.extend(claim_id(output, ordinal, claim) for ordinal, claim in enumerate(claims))
        assert len(selected) == 3
        return outputs, {'plan_digest': self.attempt.plan.plan_digest, 'selected_claim_ids': selected}


class AcceptSuccessorAfterRead:
    """A scheduling seam: always return the real reader's unchanged A material."""
    def __init__(self, reader, callback, before_read):
        self.reader, self.callback, self.before_read = reader, callback, before_read
        self.material = None

    def __getattr__(self, name):
        return getattr(self.reader, name)

    def read(self, *args, **kwargs):
        assert self.material is None, 'One real material observation, not a canned replay.'
        self.before_read()
        self.material = self.reader.read(*args, **kwargs)
        self.callback(self.material)
        return self.material


@pytest.mark.django_db(transaction=True)
def test_continuity_persistence_rejects_actual_a_material_after_real_clean_b_acceptance(source):
    from project_management.app.api import reports
    from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_profile
    from project_management.services.report_sources import ReportSourceReader
    from project_management.tests.history_persistence_fixtures import calendar, continuity_document
    from project_management.tests.provider_list_approval_proposal_support import uid
    from project_management.tests.report_render_fixtures import daily_template

    example = capture_example(source)
    args = actor_arguments(example)
    archive = example.scenario.pipeline_value.archive
    templates = reports.ReportTemplateService()
    template = templates.create(
        args[0], args[1], command_id=uid(), name='Synthetic historical-purpose matrix',
        document=continuity_document(),
        fill_policy={'schema_version': 2, 'instructions': {}, 'daily_note_instructions': None},
    )
    selected_template = reports.UserTemplateSelection(str(template.template_id), template.revision, template.revision_hash)
    continuity = reports.ReportContinuityService(archive, None, template_service=templates)
    series = continuity.create_series(*args, command_id=uid(), name='Synthetic purpose series',
                                      calendar=calendar(), template_selection=selected_template)
    preparation_id, command_id = uid(), uid()
    draft_id = str(uuid5(UUID(str(args[2])), f'draft:{command_id}'))
    selection = reports.ReportSelection(example.receipt.capture_id, purpose='standup')
    pinned = templates.use(
        args[0], args[1], command_id=command_id, draft_id=draft_id,
        request_hash=reports.authored_create_template_use_request_hash(selection, selected_template, preparation_id),
        selection=selected_template, use_mode='continuity_prepare',
    )
    recipe = load_fragment_recipe()
    fragment = use_for(example, load_task_profile(FRAGMENT_PROFILE))
    merge = use_for(example, load_task_profile(MERGE_PROFILE))
    case, _, service_a, port_a, attempt_a = setup(
        example, recipe, fragment, merge, port_type=UncitedSupplementalFragmentPort,
    )
    accepted_a, calls_a = None, None
    state = {}

    def accept_a_before_read():
        nonlocal accepted_a, calls_a
        accepted_a = drive(case, service_a, attempt_a)
        assert accepted_a.revision == 1
        assert not any(ref.startswith('supplemental:') for ref in accepted_a.candidate['evidence'])
        assert archive.read_analysis_review(*args, accepted_a.summary_id).trust_level == 'system_validated'
        calls_a = list(port_a.calls)

    def accept_b(material):
        assert material.rows[0].summary_ref.summary_id == accepted_a.summary_id
        _, _, service_b, port_b, attempt_b = setup(example, recipe, None, None, port_type=PrimaryFragmentPort)
        assert attempt_b.prepared.base_summary_id is None
        assert attempt_b.prepared.expected_revision == accepted_a.revision
        accepted_b = drive(case, service_b, attempt_b)
        assert accepted_b.revision == 2 and accepted_b.target_capture_id == accepted_a.target_capture_id
        assert archive.read_analysis_review(*args, accepted_b.summary_id).trust_level == 'system_validated'
        current = ReportSourceReader(archive, service_b.contract).read(*args, selection)
        assert current.rows[0].summary_ref.summary_id == accepted_b.summary_id
        state.update(accepted_b=accepted_b, port_b=port_b, calls_b=list(port_b.calls), inventory=source.inventory())

    race_reader = AcceptSuccessorAfterRead(ReportSourceReader(archive, service_a.contract), accept_b, accept_a_before_read)
    continuity.source_reader = race_reader
    with pytest.raises(reports.ReportError) as denied:
        continuity.prepare_context(
            *args, preparation_id=preparation_id, create_command_id=command_id,
            series_id=series.series_id, series_policy_hash=series.revision_hash,
            meeting_date='2026-11-02', expected_baseline_ref=None, selection=selection,
            template_use_hash=reports.pinned_template_use_hash(pinned),
        )
    assert denied.value.code == 'REPORT_SUPPLEMENTAL_USE_UNSUPPORTED'
    assert state and race_reader.material.rows[0].summary_ref.summary_id == accepted_a.summary_id
    assert source.inventory() == state['inventory']
    assert port_a.calls == calls_a and state['port_b'].calls == state['calls_b']
    # A real current-material consumer succeeds for clean B; a latest-only guard
    # therefore cannot explain the required refusal of the retained A context.
    drafts = reports.ReportDraftService(archive, ReportSourceReader(archive, service_a.contract), reports.ReportRenderer())
    clean = drafts.create(*args, command_id=uid(), selection=selection, template=daily_template())
    assert clean.revision == 1
    repository = archive._read_repository(*args)
    history = archive._analysis_accepted_history(repository, example.scenario.key(example.scenario.stage, '101'))
    assert [row[0].summary_id for row in history] == [accepted_a.summary_id, state['accepted_b'].summary_id]
    assert not repository.list_files('analysis_adoptions') and not repository.list_files('report_publications')
