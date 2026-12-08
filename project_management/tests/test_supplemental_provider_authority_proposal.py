"""INPUT-E direct provider authority and current-relation negative oracles."""

import pytest

from project_management.app.api import ProjectError
from project_management.app.api.capture_archive import CaptureIntent
from project_management.tests.provider_list_capture_proposal_support import assert_closed
from project_management.tests.supplemental_input_proposal_support import (
    capture, configured_access, grant, prepare_source, read_evidence, source, target_requests,
)
from provider_sync.app.api.access import ArchivePageSink
from provider_sync.app.api.access_contracts import AccessError


pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.parametrize('case', ['unconfigured', 'missing-grant'])
@pytest.mark.xfail(reason='INPUT-E-2 EXP-9 provider-owned grant authority is not implemented')
def test_direct_provider_refuses_unconfigured_authority_or_missing_grant(source, case):
    from project_management.app.api.supplemental_inputs import LinkedItemGrantRequest, SupplementalInputService

    s = prepare_source(source)
    authority = SupplementalInputService(s.api, s.pipeline_value.archive)
    granted = grant(s, authority, LinkedItemGrantRequest)
    access = configured_access(s, None if case == 'unconfigured' else authority)
    context = s.capture_context(s.stage)
    archive = s.pipeline_value.archive
    with access.open_capture(context, online=True) as lease:
        intent = CaptureIntent(
            context.project_id, context.stage_id, context.capture_id, context.request_id,
            lease.source_identity, 'a' * 64, ('facts', 'comments', 'history'), context.deadline_at,
        )
        archive.prepare(s.actor, intent)
        lease.attach_archive_sink(ArchivePageSink(
            intent, lambda page: archive.append_page(s.actor, intent, page),
        ))
        parent = access.enumerate(lease).members[0]
        before = s.inventory(), len(s.transport.requests), lease.usage
        error_type = AccessError if case == 'unconfigured' else ProjectError
        with pytest.raises(error_type) as denied:
            access.capture_dependency(
                lease, grant_id=granted.grant_id if case == 'unconfigured' else None,
                expected_revision=granted.revision, parent_marker=parent, target_stable_id='201',
            )
        assert denied.value.code == (
            'CAPABILITY_UNAVAILABLE' if case == 'unconfigured' else 'INPUT_GRANT_REQUIRED'
        )
        assert (s.inventory(), len(s.transport.requests), lease.usage) == before
        assert not target_requests(s)
    assert_closed(s)


@pytest.mark.xfail(reason='INPUT-E-2 EXP-10 current parent relation admission is not implemented')
def test_removed_current_parent_link_denies_target_despite_active_historical_grant(source):
    from project_management.app.api.supplemental_inputs import (
        DependencyRead, LinkedItemGrantRequest, SupplementalInputService,
    )

    s = prepare_source(source)
    authority = SupplementalInputService(s.api, s.pipeline_value.archive)
    granted = grant(s, authority, LinkedItemGrantRequest)
    assert s.parent_snapshot.dependencies_by_id['2001']['outwardIssue']['id'] == '201'
    s.issues[0]['fields']['issuelinks'] = []
    s.issues[0]['fields']['updated'] = '2026-11-02T01:00:00.000+0000'
    result = capture(s, authority, DependencyRead(granted.grant_id, granted.revision, '101', '201'))
    assert not result.complete and result.failure_code == 'INPUT_GRANT_RELATION_CHANGED'
    assert not target_requests(s)
    current_parent = s.pipeline_value.archive.read_snapshot(
        s.actor, s.project.id, s.stage.id, result.capture_id, s.key(s.stage, '101'),
    )
    assert current_parent.dependencies_by_id == {}
    assert authority.history(s.actor, s.project.id, granted.grant_id)[-1].state == 'active'
    with pytest.raises(ProjectError) as denied:
        read_evidence(s, authority, result, granted)
    assert denied.value.code == 'INPUT_DEPENDENCY_INCOMPLETE'
    assert_closed(s)
