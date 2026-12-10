"""Mandatory populated Q4/Q5 catalog closure: real producer commands, no dummy rows."""
from types import SimpleNamespace
from uuid import UUID, uuid5

import pytest

from project_management.tests.protection_proposal_support import (
    append_pending, approve, backed_up, build_project, command, limits, payload_bytes, planned_service, restored_readers,
)
from project_management.tests.protection_family_proposal_support import (
    FixtureStopped, assert_project_only_catalog, catalog_connection, catalog_rows,
)


pytestmark = pytest.mark.django_db(transaction=True)
pending = pytest.mark.xfail(reason='PROTECTION Q4/Q5 complete catalog capsule not implemented', raises=ImportError)


def restore(service, fixture, tmp_path):
    _, receipt = backed_up(service, fixture, tmp_path)
    approval = approve(service, fixture, tmp_path / 'restore', 'restore', backup_command_id=receipt.command_id)
    return service.restore(fixture.actor, fixture.project_id, command_id=command(), receipt=receipt,
                           approval=approval, limits=limits())


def test_q4_real_template_use_series_policy_and_meeting_history_roundtrip(tmp_path):
    from project_management.app.api.protection import ProtectionError  # noqa: F401
    from project_management.app.api import reports
    from project_management.tests.history_persistence_fixtures import calendar, continuity_document

    fixture = build_project(tmp_path, include_pending=False)
    templates = reports.ReportTemplateService()
    document, policy = continuity_document(), {'schema_version': 2, 'instructions': {}, 'daily_note_instructions': None}
    template = templates.create(fixture.actor, fixture.project_id, command_id=command(),
                                name='Qualified continuity', document=document, fill_policy=policy)
    template = templates.save(
        fixture.actor, fixture.project_id, str(template.template_id), command_id=command(),
        expected_revision=template.revision, expected_revision_hash=template.revision_hash,
        name='Qualified continuity revision two', document=document, fill_policy=policy,
    )
    selected = reports.UserTemplateSelection(str(template.template_id), template.revision, template.revision_hash)
    continuity = reports.ReportContinuityService(
        fixture.archive, reports.ReportSourceReader(fixture.archive, fixture.case.contract), template_service=templates,
    )
    args = fixture.actor, fixture.project_id, fixture.case.stage.id
    series = continuity.create_series(*args, command_id=command(), name='Qualified series',
                                      calendar=calendar(), template_selection=selected)
    series = continuity.save_series_policy(
        *args, command_id=command(), series_id=series.series_id, expected_revision=series.revision,
        expected_revision_hash=series.revision_hash, name='Qualified series revision two',
        calendar=calendar(), template_selection=selected,
    )
    prepare_id, create_id = command(), command()
    selection = reports.ReportSelection(capture_id=fixture.captured.capture_id)
    pinned = templates.use(
        fixture.actor, fixture.project_id, command_id=create_id,
        draft_id=str(uuid5(UUID(fixture.case.stage.id), f'draft:{create_id}')),
        request_hash=reports.authored_create_template_use_request_hash(selection, selected, prepare_id),
        selection=selected, use_mode='continuity_prepare',
    )
    continuity.prepare_context(
        *args, preparation_id=prepare_id, create_command_id=create_id,
        series_id=series.series_id, series_policy_hash=series.revision_hash, meeting_date='2026-11-02',
        expected_baseline_ref=None, selection=selection, template_use_hash=reports.pinned_template_use_hash(pinned),
    )
    authored = fixture.reports.create_authored(*args, command_id=create_id, selection=selection,
                                              template=selected, preparation_id=prepare_id)
    assert authored.snapshot.capture_id == fixture.captured.capture_id
    meetings = reports.ReportMeetingService(continuity)
    for action in ('skip', 'restore'):
        view = meetings.read(*args, series_id=series.series_id, from_date='2026-11-03', through_date='2026-11-03')
        meetings.change(
            *args, series_id=series.series_id, command_id=command(), expected_revision=view.revision,
            expected_revision_hash=view.revision_hash, expected_series_policy_hash=series.revision_hash,
            action=action, from_date=view.from_date, through_date=view.through_date, reason='Synthetic qualification',
        )
    append_pending(fixture)
    before, originals = catalog_rows(fixture.project_id), payload_bytes(fixture.root)
    for name in ('ReportTemplateUse', 'ReportTemplateUsage', 'ReportTemplateCommand',
                 'ReportSeries', 'ReportSeriesCommand', 'ReportSeriesPolicyRevisionRecord', 'ReportMeetingChange'):
        assert before[name][1], name
    service = planned_service(fixture)
    restored = restore(service, fixture, tmp_path)
    with restored_readers(fixture, restored, protection_service=service) as readers:
        assert_project_only_catalog(fixture.project_id)
        assert catalog_rows(fixture.project_id) == before
        observed = reports.ReportContinuityService(
            readers.archive, reports.ReportSourceReader(readers.archive, fixture.case.contract),
        ).get_series_policy(*args, series_id=series.series_id, revision=series.revision)
        assert observed == series
        assert readers.reports.get(*args, authored.draft_id) == authored
    assert payload_bytes(restored.archive_root) == originals


def test_q5_real_F_import_plan_command_and_originals_roundtrip_offline(tmp_path, monkeypatch):
    from project_management.app.api.protection import ProtectionError  # noqa: F401
    from project_management.app.api import ApiForProjectManagement, history_import
    from project_management.app.api.factories import build_capture_archive_service
    from project_management.out.dashboard_scope_catalog import DashboardScopeCatalog
    from bug_metrics.app.api.provider_profile_registry import ProjectProviderProfileRegistry
    from project_management.tests.provider_list_capture_proposal_support import CaptureScenario
    from project_management.tests.history_import_proposal_support import prepare, service, preview, apply, assert_item
    from dataclasses import replace

    scenario = CaptureScenario(tmp_path, monkeypatch)
    scenario.stage = scenario.approve(ids=('101',))
    scenario.pipeline_value = scenario.pipeline()
    prepare(scenario)
    importer = service(history_import, scenario)
    plan = preview(history_import, scenario, importer)
    imported = apply(scenario, importer, plan)
    original_item = assert_item(importer, scenario, imported)
    assert imported.verification == 'historical_only'
    fixture = SimpleNamespace(
        actor=scenario.actor, project_id=scenario.project.id, api=scenario.api,
        archive=scenario.pipeline_value.archive, root=scenario.archive_root, quiescence=FixtureStopped(),
    )
    before, originals = catalog_rows(fixture.project_id), payload_bytes(fixture.root)
    assert before['ProjectHistoryImportPlan'][1] and before['ProjectHistoryImportCommand'][1]
    protection = planned_service(fixture)
    restored = restore(protection, fixture, tmp_path)
    scenario.donor.root.rename(tmp_path / 'unavailable-F-source')
    empty = ProjectProviderProfileRegistry.from_records([])
    with protection.open_restored_catalog(
        fixture.actor, fixture.project_id, restore_command_id=restored.command_id,
    ) as verified, catalog_connection(verified.catalog_path, readonly=True):
        assert_project_only_catalog(fixture.project_id)
        assert catalog_rows(fixture.project_id) == before
        api = ApiForProjectManagement(DashboardScopeCatalog(registry_loader=lambda: empty))
        archive = build_capture_archive_service(
            project_api=api, config=replace(fixture.archive.config, root=restored.archive_root),
        )
        offline = history_import.HistoryImportService(api, archive, source_bindings=(), profile_registry=empty)
        assert offline.get(scenario.actor, fixture.project_id, scenario.stage.id, imported.import_id) == imported
        assert assert_item(offline, scenario, imported) == original_item
    assert payload_bytes(restored.archive_root) == originals
