"""Backend-only admission controls; workspace/UI qualification remains separate."""
import pytest

from project_management.app.api import provider_lists, reports, supports_capture_query_kind
from project_management.tests.provider_list_approval_proposal_support import Scenario, preparation_args, uid


@pytest.mark.parametrize('kind,expected', [
    ('jql', True), ('saved_query', True), ('frozen_work_items', False), ('unknown', False), (None, False),
])
def test_capture_predicate_is_allowlist_not_metadata_status(kind, expected):
    assert supports_capture_query_kind(kind) is expected


@pytest.mark.django_db(transaction=True)
def test_list_keeps_local_archive_policy_and_missing_saved_capture_refusal(tmp_path, monkeypatch):
    s = Scenario(provider_lists, tmp_path, monkeypatch)
    stage = s.confirm(s.preview())
    report = s.report_services(stage)
    args = (s.actor, s.project.id, stage.id)
    identity = report.archive.initialize_stage(*args)
    assert report.archive.initialize_stage(*args) == identity
    revision = report.continuity.save_series_policy(
        *args, command_id=uid(), series_id=report.series.series_id, expected_revision=1,
        expected_revision_hash=report.series.revision_hash, name='Local policy',
        calendar=report.series.calendar, template_selection=report.template,
    )
    assert revision.revision == 2
    manual = preparation_args(report)
    manual.update(source_mode='saved_capture', capture_id=uid(),
                  expected_series_policy_hash=revision.revision_hash)
    s.refused('REPORT_SOURCE_CHANGED', lambda: report.preparation.prepare(*args, **manual), reports.ReportError)
    assert report.external.calls == []
