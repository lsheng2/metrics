"""Real owner/lease/archive checks; mutations are storage fault injection only."""

import pytest

from project_management.app.api import ProjectActor, ProjectError
from project_management.app.api.capture_archive import ArchiveError, CaptureIntent
from project_management.app.api.supplemental_inputs import DependencyRead
from project_management.app.domain.capture_values import canonical_bytes, content_hash, decode_json
from project_management.tests.test_input_grants import owned
from project_management.tests.supplemental_input_proposal_support import source, configured_access
from provider_sync.app.api.access_contracts import AccessError, WorkItemMarker
from project_management.app.api.capture_archive import WorkItemIdentity
from provider_sync.app.api.access import ArchivePageSink


pytestmark = pytest.mark.django_db(transaction=True)


def test_foreign_service_cannot_spend_owned_lease(owned):
    s, authority, grant = owned
    access = configured_access(s, authority)
    other = configured_access(s, authority)
    with access.open_capture(s.capture_context(s.stage), online=True) as lease:
        parent = WorkItemMarker(WorkItemIdentity('jira', grant.endpoint_id, '101', 'ALPHA-101'), '', '', {})
        before = lease.usage, len(s.transport.requests), s.inventory()
        with pytest.raises(AccessError) as denied:
            other.capture_dependency(lease, grant_id=grant.grant_id, expected_revision=1,
                                     parent_marker=parent, target_stable_id='201')
        assert denied.value.code == 'INVALID_ARGUMENTS'
        assert before == (lease.usage, len(s.transport.requests), s.inventory())


@pytest.mark.parametrize('case,code', [('owner', 'PROJECT_NOT_FOUND'), ('project', 'INPUT_GRANT_SCOPE_MISMATCH')])
def test_dependency_read_rejects_foreign_authority_before_archive(owned, case, code):
    s, authority, grant = owned
    before = s.inventory(), len(s.credentials), len(s.transport.requests)
    with pytest.raises(ProjectError) as denied:
        authority.read_dependency(
            ProjectActor('foreign') if case == 'owner' else s.actor,
            s.other.id if case == 'project' else s.project.id, s.stage.id, grant.evidence_capture_id,
            grant_id=grant.grant_id, expected_revision=1,
        )
    assert denied.value.code == code
    assert before == (s.inventory(), len(s.credentials), len(s.transport.requests))


def test_direct_provider_denies_grant_for_another_stage_before_usage(owned):
    s, authority, grant = owned
    stage = s.approve(ids=('101',), key='another-stage')
    access = configured_access(s, authority)
    with access.open_capture(s.capture_context(stage), online=True) as lease:
        parent = WorkItemMarker(WorkItemIdentity('jira', grant.endpoint_id, '101', 'ALPHA-101'), '', '', {})
        before = lease.usage, len(s.transport.requests), s.inventory()
        with pytest.raises(ProjectError) as denied:
            access.capture_dependency(lease, grant_id=grant.grant_id, expected_revision=1,
                                     parent_marker=parent, target_stable_id='201')
        assert denied.value.code == 'INPUT_GRANT_SCOPE_MISMATCH'
        assert before == (lease.usage, len(s.transport.requests), s.inventory())


def test_direct_provider_requires_captured_parent_not_enumeration_metadata(owned):
    s, authority, grant = owned
    access, archive = configured_access(s, authority), s.pipeline_value.archive
    context = s.capture_context(s.stage)
    with access.open_capture(context, online=True) as lease:
        intent = CaptureIntent(context.project_id, context.stage_id, context.capture_id, context.request_id,
                               lease.source_identity, 'a' * 64, ('facts', 'comments', 'history'), context.deadline_at)
        archive.prepare(context.actor, intent)
        lease.attach_archive_sink(ArchivePageSink(intent, lambda page: archive.append_page(context.actor, intent, page)))
        parent = access.enumerate(lease).members[0]
        before = lease.usage, len(s.transport.requests), s.inventory()
        with pytest.raises(ProjectError) as denied:
            access.capture_dependency(lease, grant_id=grant.grant_id, expected_revision=1,
                                     parent_marker=parent, target_stable_id='201')
        assert denied.value.code == 'INPUT_DEPENDENCY_INCOMPLETE'
        assert before == (lease.usage, len(s.transport.requests), s.inventory())


@pytest.mark.parametrize('fault', ['missing-intent', 'role', 'selection'])
def test_archive_refuses_missing_or_tampered_dependency_intent(owned, fault):
    s, authority, grant = owned
    access, archive = configured_access(s, authority), s.pipeline_value.archive
    context = s.capture_context(s.stage)
    with access.open_capture(context, online=True) as lease:
        material = dict(context=context, resolution=lease.resolved_scope,
                        required_parts=('facts', 'comments', 'history'),
                        dependency_reads=(DependencyRead(grant.grant_id, 1, '101', '201'),))
        intent = CaptureIntent(context.project_id, context.stage_id, context.capture_id, context.request_id,
                               lease.source_identity, content_hash(material),
                               ('facts', 'comments', 'history'), context.deadline_at)
        archive.prepare(context.actor, intent, dependency_input=material)
        archive.prepare_dependencies(context.actor, intent, material, (grant,))
        path = archive._pending(intent).root / 'dependency-intent.json'
        if fault == 'missing-intent':
            path.unlink()
        else:
            value = decode_json(path.read_bytes())
            if fault == 'role':
                value['role'] = 'main'
            else:
                value['input']['dependency_reads'][0]['target_stable_id'] = '301'
            path.write_bytes(canonical_bytes(value))
        with pytest.raises(ArchiveError) as denied:
            archive.finalize_partial(context.actor, context.project_id, context.stage_id, context.capture_id,
                                     failure_code='SYNTHETIC_INTERRUPTION')
        assert denied.value.code == 'ARCHIVE_MANIFEST_INVALID'
        assert not list((s.archive_root / 'projects' / s.project.id / 'stages' / s.stage.id /
                         'archive' / 'captures').glob('*/manifest.json'))


def test_default_capture_factory_shares_real_authority(owned, settings):
    from project_management.app.api.project_capture import build_project_capture_service
    from project_management.app.api.supplemental_inputs import SupplementalInputService

    s, _, _ = owned
    settings.METRICS_PROJECT_ARCHIVE_ROOT = str(s.archive_root)
    settings.METRICS_PROJECT_ARCHIVE_AUTHOR_NAME = 'D Oracle'
    settings.METRICS_PROJECT_ARCHIVE_AUTHOR_EMAIL = 'd-oracle@example.test'
    capture = build_project_capture_service()
    assert isinstance(capture.supplemental_inputs, SupplementalInputService)
    assert capture.provider_access.grant_authority is capture.supplemental_inputs
    assert capture.archive is capture.supplemental_inputs.archive
    assert capture.project_api is capture.supplemental_inputs.project_api


def test_main_member_dependency_overlap_finishes_partial_and_allows_next_capture(source):
    from project_management.app.api.supplemental_inputs import LinkedItemGrantRequest, SupplementalInputService
    from project_management.tests.provider_list_approval_proposal_support import uid
    from project_management.tests.provider_list_capture_proposal_support import assert_closed
    from project_management.tests.supplemental_input_proposal_support import capture, revision

    s = source
    s.stage = s.approve(ids=('101', '201'), key='overlapping-population')
    s.issues[0]['fields']['issuelinks'] = [{
        'id': '2001', 'type': {'id': '1', 'name': 'Relates'},
        'outwardIssue': {'id': '201', 'key': 'ALPHA-201'},
    }]
    original = s.pipeline_value.capture.capture(s.capture_context(s.stage))
    assert original.complete
    authority = SupplementalInputService(s.api, s.pipeline_value.archive)
    grant = authority.grant_linked_item(
        s.actor, s.project.id, s.stage.id,
        LinkedItemGrantRequest(uid(), original.capture_id, '101', '201'),
        expected_project_revision=revision(s),
    )
    before = len(s.transport.requests)
    result = capture(s, authority, DependencyRead(grant.grant_id, 1, '101', '201'))
    assert not result.complete and result.failure_code == 'INPUT_GRANT_SCOPE_MISMATCH'
    assert {row.identity.stable_id for row in result.snapshots} == {'101', '201'}
    details = [
        row for row in s.transport.requests[before:]
        if row[1].endswith('/issue/201') and row[2].get('fields') == '*all'
    ]
    # Only the main member's before/after consistency reads, no supplemental pass.
    assert len(details) == 2
    with pytest.raises(ProjectError) as denied:
        authority.read_dependency(s.actor, s.project.id, s.stage.id, result.capture_id,
                                  grant_id=grant.grant_id, expected_revision=1)
    assert denied.value.code == 'INPUT_DEPENDENCY_INCOMPLETE'
    next_capture = s.pipeline_value.capture.capture(s.capture_context(s.stage))
    assert next_capture.complete and next_capture.capture_id != result.capture_id
    assert_closed(s)
