"""Cheap ORM authority tests, without Git when rejection precedes source reads."""

from dataclasses import replace

import pytest

from project_management.app.api import ProjectError
from project_management.models import Project, ProjectAuditEvent
from project_management.tests.provider_list_approval_proposal_support import uid
from project_management.tests.supplemental_input_proposal_support import source, revision, configured_access

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def owned_attachment(source):
    from project_management.app.api.supplemental_inputs import (
        AttachmentGrant, AttachmentMetadata, SupplementalInputService,
    )
    from project_management.app.domain.capture_values import content_hash

    s = source
    service = SupplementalInputService(s.api, s.pipeline_value.archive)
    metadata = AttachmentMetadata('10000', '../data.bin', 3, 'application/octet-stream',
                                  'https://tracker.example.test/jira/attachments/10000')
    value = AttachmentGrant(
        uid(), 1, 'active', s.project.id, s.stage.id, s.actor.subject,
        'alpha-jira', 'jira', s.key(s.stage, '101').endpoint_id, s.principal,
        s.stage.definition_hash, '101', '10000', uid(), 'a' * 64,
        metadata, content_hash(metadata), uid(), None, '',
    )
    grant = service.attachment_repository.create(s.actor, value, 'b' * 64,
                                                 expected_project_revision=revision(s))
    return s, service, grant


@pytest.mark.parametrize('fault,code', [
    ('missing', 'INPUT_GRANT_REQUIRED'), ('revision', 'INPUT_GRANT_REVISION_CONFLICT'),
    ('bool', 'INPUT_GRANT_REVISION_CONFLICT'), ('parent', 'INPUT_GRANT_SCOPE_MISMATCH'),
    ('attachment', 'INPUT_GRANT_SCOPE_MISMATCH'), ('mixed', 'INPUT_GRANT_SCOPE_MISMATCH'),
    ('multiple', 'INPUT_GRANT_SCOPE_MISMATCH'),
])
def test_selection_denial_precedes_credentials_and_archive(owned_attachment, fault, code):
    from project_management.app.api.project_capture import ProjectCaptureService
    from project_management.app.api.supplemental_inputs import AttachmentRead

    s, service, grant = owned_attachment
    owner = ProjectCaptureService(s.api, configured_access(s, service), s.pipeline_value.archive,
                                  supplemental_inputs=service)
    read = AttachmentRead(grant.grant_id, 1, '101', '10000')
    changes = {
        'missing': {'grant_id': None}, 'revision': {'expected_revision': 0},
        'bool': {'expected_revision': True}, 'parent': {'parent_stable_id': '201'},
        'attachment': {'attachment_id': '10001'},
    }
    reads = (replace(read, **changes.get(fault, {})),)
    if fault == 'multiple':
        reads *= 2
    before = s.inventory(), revision(s), ProjectAuditEvent.objects.count()
    with pytest.raises(ProjectError) as denied:
        owner.capture(s.capture_context(s.stage), attachment_reads=reads,
                      dependency_reads=(object(),) if fault == 'mixed' else ())
    assert denied.value.code == code
    assert (s.inventory(), revision(s), ProjectAuditEvent.objects.count()) == before
    assert s.credentials == [] and s.transport.requests == []


def test_attachment_cas_and_strict_revision_leave_lineage_unchanged(owned_attachment):
    s, service, grant = owned_attachment
    before = revision(s)
    for expected in (True, before - 1):
        with pytest.raises(ProjectError) as denied:
            service.revoke_attachment(s.actor, s.project.id, grant.grant_id, request_id=uid(),
                                      expected_revision=1, expected_project_revision=expected)
        assert denied.value.code == 'INPUT_GRANT_REVISION_CONFLICT'
    Project.objects.filter(pk=s.project.id).update(revision=before + 1)
    with pytest.raises(ProjectError):
        service.revoke_attachment(s.actor, s.project.id, grant.grant_id, request_id=uid(),
                                  expected_revision=1, expected_project_revision=before)
    assert service.attachment_history(s.actor, s.project.id, grant.grant_id) == (grant,)
    assert not ProjectAuditEvent.objects.filter(kind='input_attachment_revoked').exists()


@pytest.mark.parametrize('operation', ['list', 'grant'])
def test_missing_evidence_is_not_ambient_latest_capture_authority(owned_attachment, operation):
    from project_management.app.api.supplemental_inputs import AttachmentGrantRequest

    s, service, _ = owned_attachment
    with pytest.raises(ProjectError) as denied:
        if operation == 'list':
            service.list_attachments(s.actor, s.project.id, s.stage.id,
                                     evidence_capture_id=None, parent_stable_id='101')
        else:
            service.grant_attachment(s.actor, s.project.id, s.stage.id,
                                     AttachmentGrantRequest(uid(), None, '101', '10000'),
                                     expected_project_revision=revision(s))
    assert denied.value.code == 'INPUT_GRANT_TARGET_INVALID'


def test_attachment_kind_does_not_collide_with_linked_item_or_authorize_summary(owned_attachment):
    from project_management.app.api.supplemental_inputs import InputGrant, SummaryUseGrantRequest
    from project_management.tests.test_summary_use_grants import DIGEST

    s, service, attachment = owned_attachment
    linked = InputGrant(
        uid(), 1, 'active', s.project.id, s.stage.id, s.actor.subject,
        'alpha-jira', 'jira', attachment.endpoint_id, s.principal, s.stage.definition_hash,
        '101', '10000', uid(), 'a' * 64, attachment.request_id, None, '',
    )
    linked = service.repository.create(s.actor, linked, 'b' * 64, expected_project_revision=revision(s))
    assert service.repository.replay(s.actor, s.project.id, attachment.request_id, 'b' * 64) == linked
    assert service.attachment_repository.replay(
        s.actor, s.project.id, attachment.request_id, 'b' * 64,
    ) == attachment
    before = revision(s), ProjectAuditEvent.objects.count()
    with pytest.raises(ProjectError) as denied:
        service.grant_summary_use(
            s.actor, s.project.id, s.stage.id,
            SummaryUseGrantRequest(uid(), attachment.grant_id, 1, 'metrics.project_summary@4',
                                   DIGEST, 'typed-test-port', 'scripted'),
            expected_project_revision=revision(s),
        )
    assert denied.value.code == 'INPUT_GRANT_REQUIRED'
    assert (revision(s), ProjectAuditEvent.objects.count()) == before
