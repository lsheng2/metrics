"""INPUT-G-7: summary consent cannot silently become editorial/export consent."""

import pytest

from project_management.tests.supplemental_ai_proposal_support import (
    advance, analysis, capture_example, consent, execution_contract, prepare, source,  # noqa: F401
)


@pytest.mark.django_db(transaction=True)
@pytest.mark.xfail(reason='INPUT-G-7 supplemental editorial admission fence absent', strict=False)
def test_summary_consent_does_not_authorize_persistent_editorial_or_export_copy(source):
    contract = execution_contract()
    from project_management.app.api.reports import ReportDraftService, ReportError, ReportRenderer, ReportSelection
    from project_management.services.report_sources import ReportSourceReader
    from project_management.tests.provider_list_approval_proposal_support import uid
    from project_management.tests.report_render_fixtures import daily_template

    example = capture_example(source)
    use = consent(example, contract)
    service, _ = analysis(example, contract)
    assert advance(example, service, prepare(example, service, use)).state == 'accepted'
    s = example.scenario
    archive = s.pipeline_value.archive
    reader = ReportSourceReader(archive, contract)
    selection = ReportSelection(example.receipt.capture_id)
    material = reader.read(s.actor, s.project.id, s.stage.id, selection)
    assert any(row['ref_id'].startswith('supplemental:') for row in material.rows[0].evidence)
    drafts = ReportDraftService(archive, reader, ReportRenderer())
    before = s.inventory()
    with pytest.raises(ReportError) as denied:
        drafts.create(s.actor, s.project.id, s.stage.id, command_id=uid(),
                      selection=selection, template=daily_template())
    assert denied.value.code == 'REPORT_SUPPLEMENTAL_USE_UNSUPPORTED'
    assert s.inventory() == before
