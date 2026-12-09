"""Mandatory Q3: preserve custody, never revive E/G/H current authority."""
from dataclasses import replace
from hashlib import sha256
import shutil

import pytest


pytestmark = pytest.mark.django_db(transaction=True)
pending = pytest.mark.xfail(reason='PROTECTION Q3 material verifier not implemented', raises=ImportError)


@pending
@pytest.mark.parametrize('revoked', [False, True])
def test_q3_real_grants_use_binary_custody_survive_but_current_reads_deny(tmp_path, monkeypatch, revoked):
    from project_management.app.api.protection import MaterialAudit  # noqa: F401
    from project_management.app.api import ApiForProjectManagement, ProjectError
    from project_management.app.api.factories import build_capture_archive_service
    from project_management.app.api.supplemental_inputs import SupplementalInputService
    from project_management.out.dashboard_scope_catalog import DashboardScopeCatalog
    from bug_metrics.app.api.provider_profile_registry import ProjectProviderProfileRegistry
    from project_management.tests.protection_family_proposal_support import (
        assert_project_only_catalog, catalog_connection, catalog_rows, permission_family,
    )
    from project_management.tests.protection_proposal_support import approve, backed_up, command, limits, payload_bytes, planned_service

    fixture, scenario, linked, use, binary_grant, binary, evidence = permission_family(
        tmp_path, monkeypatch, revoked=revoked,
    )
    expected_rows, original_bytes = catalog_rows(fixture.project_id), payload_bytes(fixture.root)
    assert len(expected_rows['ProjectInputGrant'][1]) == 2
    assert len(expected_rows['ProjectInputGrantRevision'][1]) == (4 if revoked else 2)
    assert len(expected_rows['SummaryUse'][1]) == 1
    assert len(expected_rows['SummaryUseRevision'][1]) == (2 if revoked else 1)
    assert len(expected_rows['ProjectFrozenList'][1]) == 1
    service = planned_service(fixture)
    _, receipt = backed_up(service, fixture, tmp_path)
    approval = approve(service, fixture, tmp_path / 'restore', 'restore', backup_command_id=receipt.command_id)
    restored = service.restore(fixture.actor, fixture.project_id, command_id=command(), receipt=receipt,
                               approval=approval, limits=limits())
    audit = service.audit_restored_material(fixture.actor, fixture.project_id, restore_command_id=restored.command_id)
    assert audit.state == 'verified_custody' and audit.current_authority is False
    for path, raw in original_bytes.items():
        assert audit.member_sha256['archive/' + path] == sha256(raw).hexdigest()
    assert payload_bytes(restored.archive_root) == original_bytes
    with catalog_connection(restored.catalog_path, readonly=True):
        assert_project_only_catalog(fixture.project_id)
        assert catalog_rows(fixture.project_id) == expected_rows

    # A separate owned writable clone lets genuine current-read fences execute.
    # Read-only SQLite failure is NOT accepted as evidence of grant revocation.
    scratch = tmp_path / 'permission-probe.sqlite3'
    shutil.copyfile(restored.catalog_path, scratch)
    credentials, requests = len(scenario.credentials), len(scenario.transport.sent)
    empty_registry = lambda: ProjectProviderProfileRegistry.from_records([])
    with catalog_connection(scratch, readonly=False), monkeypatch.context() as patched:
        patched.setattr(ProjectProviderProfileRegistry, 'load_default', staticmethod(empty_registry))
        api = ApiForProjectManagement(DashboardScopeCatalog(registry_loader=empty_registry))
        archive = build_capture_archive_service(
            project_api=api, config=replace(fixture.archive.config, root=restored.archive_root),
        )
        authority = SupplementalInputService(api, archive)
        calls = [
            lambda: authority.read_dependency(
                fixture.actor, fixture.project_id, scenario.stage.id, linked.receipt.capture_id,
                grant_id=linked.grant.grant_id, expected_revision=linked.grant.revision,
            ),
            lambda: authority.read_attachment(
                fixture.actor, fixture.project_id, scenario.stage.id, binary.capture_id,
                grant_id=binary_grant.grant_id, expected_revision=binary_grant.revision,
            ),
            lambda: archive.read_page(
                fixture.actor, fixture.project_id, scenario.stage.id, binary.capture_id, evidence.raw_page.page_id,
            ),
        ]
        for call in calls:
            with pytest.raises(ProjectError) as denied:
                call()
            assert denied.value.code in (
                {'INPUT_GRANT_REVOKED'} if revoked else {'SOURCE_UNAVAILABLE', 'SOURCE_CHANGED'}
            )
        with pytest.raises(ProjectError) as denied_use:
            authority.require_current_summary_use(
                fixture.actor, fixture.project_id, scenario.stage.id, use.use_id,
                expected_revision=use.revision, profile_revision=use.profile_revision,
                profile_definition_sha256=use.profile_definition_sha256,
                model_provider=use.model_provider, model_name=use.model_name,
            )
        assert denied_use.value.code in (
            {'INPUT_MODEL_USE_REVOKED'} if revoked else {'SOURCE_UNAVAILABLE', 'SOURCE_CHANGED'}
        )
        assert catalog_rows(fixture.project_id) == expected_rows
    assert (len(scenario.credentials), len(scenario.transport.sent)) == (credentials, requests)
    assert payload_bytes(fixture.root) == original_bytes
