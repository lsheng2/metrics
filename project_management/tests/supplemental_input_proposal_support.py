"""Only INPUT-E proposal setup; real owner/storage, external HTTP SPI fixtures."""

import pytest

from project_management.app.api.project_capture import ProjectCaptureService
from project_management.models import Project
from project_management.tests.provider_list_capture_proposal_support import CaptureScenario, assert_closed
from project_management.tests.provider_list_approval_proposal_support import uid
from provider_sync.app.api.access import ProviderAccessService
from provider_sync.tests.capture_gateway_fixtures import issue


@pytest.fixture
def source(tmp_path, monkeypatch):
    """Cheap isolated ORM/list setup; capture is lazy until the future API exists."""
    s = CaptureScenario(tmp_path, monkeypatch)
    s.stage = s.approve(ids=('101',))
    s.issues[0]['fields']['issuelinks'] = [{
        'id': '2001', 'type': {'id': '1', 'name': 'Relates'},
        'outwardIssue': {'id': '201', 'key': 'ALPHA-201'},
    }]
    s.issues.append(issue('201', description='EXACT DEPENDENCY BODY', issuelinks=[{
        'id': '3001', 'type': {'id': '1', 'name': 'Relates'},
        'outwardIssue': {'id': '301', 'key': 'ALPHA-301'},
    }]))
    s.pipeline_value = s.pipeline()
    return s


def prepare_source(s):
    """Real capture, also exercised by the independent current-summary regression."""
    s.original = s.pipeline_value.capture.capture(s.capture_context(s.stage))
    assert s.original.complete and s.original.failure_code is None
    s.manifest = s.pipeline_value.archive.read_capture(
        s.actor, s.project.id, s.stage.id, s.original.capture_id,
    )
    assert [item.stable_id for item in s.manifest.membership.items] == ['101']
    assert [row.identity.stable_id for row in s.manifest.snapshots] == ['101']
    s.parent_snapshot = s.pipeline_value.archive.read_snapshot(
        s.actor, s.project.id, s.stage.id, s.original.capture_id, s.key(s.stage, '101'),
    )
    assert s.parent_snapshot.coverage.dependencies.reason_code == 'BODY_NOT_REQUESTED'
    assert not target_requests(s)
    assert_closed(s)
    return s


def revision(s):
    return Project.objects.get(pk=s.project.id).revision


def target_requests(s, target='201'):
    return [row for row in s.transport.requests if f'/issue/{target}' in row[1]]


def request(s, request_type, **changes):
    values = dict(request_id=uid(), evidence_capture_id=s.original.capture_id,
                  parent_stable_id='101', target_stable_id='201')
    values.update(changes)
    return request_type(**values)


def grant(s, service, request_type):
    return service.grant_linked_item(
        s.actor, s.project.id, s.stage.id, request(s, request_type),
        expected_project_revision=revision(s),
    )


def configured_access(s, authority):
    """Trusted composition injects the real PM owner, never a per-call decision."""
    original = s.pipeline_value.access
    return ProviderAccessService(
        original.project_api, original.connection_resolver, original.adapter_registry,
        original.archive, clock=original.clock, reader_factory=original.reader_factory,
        profile_registry=original.profile_registry, grant_authority=authority,
    )


def capture(s, service, read, *, context=None):
    owner = ProjectCaptureService(
        s.api, configured_access(s, service), s.pipeline_value.archive, supplemental_inputs=service,
    )
    return owner.capture(context or s.capture_context(s.stage), dependency_reads=(read,))


def read_evidence(s, service, receipt, granted):
    return service.read_dependency(
        s.actor, s.project.id, s.stage.id, receipt.capture_id,
        grant_id=granted.grant_id, expected_revision=granted.revision,
    )
