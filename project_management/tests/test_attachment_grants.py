"""H.I1 owner workflow; real producer/ORM, faults only at storage boundaries."""

from dataclasses import replace
from io import StringIO
import json

from django.core.management import call_command
import pytest

from project_management.app.api import ProjectActor, ProjectError
from project_management.models import ProjectAuditEvent
from project_management.tests.attachment_proposal_support import (
    ATTACHMENT_ID, CONTENT, binary_requests, revision, source_factory,
)
from project_management.tests.provider_list_approval_proposal_support import uid
from project_management.tests.test_input_grants import fail_audit

pytestmark = pytest.mark.django_db(transaction=True)


def test_real_metadata_default_commands_atomic_lineage_and_current_admission(
    source_factory, monkeypatch, settings,
):
    from project_management.app.api import supplemental_inputs as api

    assert hasattr(api, 'AttachmentGrantRequest'), 'H owner API is not implemented'
    s = source_factory()
    service = api.SupplementalInputService(s.api, s.pipeline_value.archive)
    settings.METRICS_PROJECT_ARCHIVE_ROOT = str(s.archive_root)
    settings.METRICS_PROJECT_ARCHIVE_AUTHOR_NAME = s.pipeline_value.archive.config.author_name
    settings.METRICS_PROJECT_ARCHIVE_AUTHOR_EMAIL = s.pipeline_value.archive.config.author_email

    def cli(*args):
        output = StringIO()
        call_command('project_inputs', *map(str, args), stdout=output)
        wire = output.getvalue()
        assert CONTENT not in wire and 'content_uri' not in wire
        return json.loads(wire)['result']

    common = ('--project-id', s.project.id, '--stage-id', s.stage.id,
              '--evidence-capture-id', s.original.capture_id, '--parent-id', '101')
    rows = cli('list-attachments', *common)
    assert rows == [dict(attachment_id='10000', filename='../not-a-path.bin',
                         size_bytes=39, mime_type='application/octet-stream')]
    request = api.AttachmentGrantRequest(uid(), s.original.capture_id, '101', ATTACHMENT_ID)
    before = revision(s)
    audits = ProjectAuditEvent.objects.count()
    with monkeypatch.context() as fault:
        fault.setattr(ProjectAuditEvent.objects, 'create', fail_audit)
        with pytest.raises(OSError):
            service.grant_attachment(s.actor, s.project.id, s.stage.id, request,
                                     expected_project_revision=before)
    assert revision(s) == before and ProjectAuditEvent.objects.count() == audits
    args = ('grant-attachment', *common, '--request-id', request.request_id,
            '--attachment-id', ATTACHMENT_ID, '--expected-project-revision', before)
    granted = cli(*args)
    assert cli(*args) == granted
    current = service.attachment_history(s.actor, s.project.id, granted['grant_id'])[-1]
    assert current.metadata.attachment_id == ATTACHMENT_ID
    assert not hasattr(current, '__dict__') and not hasattr(current.metadata, '__dict__')
    check = dict(grant_id=current.grant_id, expected_revision=1,
                 parent_source_key=s.key(s.stage, '101'), attachment_id=ATTACHMENT_ID,
                 metadata_sha256=current.metadata_sha256)
    service.require_current_attachment(s.actor, s.project.id, s.stage.id, **check)
    from project_management.app.api.project_capture import ProjectCaptureService
    from project_management.tests.supplemental_input_proposal_support import configured_access
    from provider_sync.app.api.access_contracts import AccessError
    owner = ProjectCaptureService(s.api, configured_access(s, service), s.pipeline_value.archive,
                                  supplemental_inputs=service)
    io_before = s.inventory(), len(s.credentials), len(s.transport.sent)
    with pytest.raises(AccessError) as pending:
        owner.capture(s.capture_context(s.stage),
                      attachment_reads=(api.AttachmentRead(current.grant_id, 1, '101', ATTACHMENT_ID),))
    assert pending.value.code == 'CAPABILITY_UNAVAILABLE'
    assert (s.inventory(), len(s.credentials), len(s.transport.sent)) == io_before
    s.records[0]['enabled'] = False
    with pytest.raises(ProjectError) as disabled:
        service.require_current_attachment(s.actor, s.project.id, s.stage.id, **check)
    assert disabled.value.code == 'SOURCE_UNAVAILABLE'
    s.records[0]['enabled'] = True
    for change, code in [
        ({'expected_revision': True}, 'INPUT_GRANT_REVISION_CONFLICT'),
        ({'metadata_sha256': '0' * 64}, 'INPUT_GRANT_SCOPE_MISMATCH'),
        ({'attachment_id': '10001'}, 'INPUT_GRANT_SCOPE_MISMATCH'),
    ]:
        with pytest.raises(ProjectError) as denied:
            service.require_current_attachment(s.actor, s.project.id, s.stage.id, **{**check, **change})
        assert denied.value.code == code
    with pytest.raises(ProjectError) as conflict:
        service.grant_attachment(s.actor, s.project.id, s.stage.id,
                                 replace(request, attachment_id='10001'),
                                 expected_project_revision=before)
    assert conflict.value.code == 'INPUT_GRANT_REVISION_CONFLICT'
    with pytest.raises(ProjectError) as foreign:
        service.attachment_history(ProjectActor('foreign'), s.project.id, current.grant_id)
    assert foreign.value.code == 'PROJECT_NOT_FOUND'
    # H custody must never satisfy the existing linked-item/model-use ID domain.
    with pytest.raises(ProjectError) as linked:
        service.repository.current(s.actor, s.project.id, current.grant_id)
    assert linked.value.code == 'INPUT_GRANT_REQUIRED'
    revoke_args = ('revoke-attachment', '--project-id', s.project.id,
                   '--grant-id', current.grant_id, '--request-id', uid(),
                   '--expected-revision', 1, '--expected-project-revision', revision(s))
    with monkeypatch.context() as fault:
        fault.setattr(ProjectAuditEvent.objects, 'create', fail_audit)
        with pytest.raises(OSError):
            service.revoke_attachment(s.actor, s.project.id, current.grant_id, request_id=uid(),
                                      expected_revision=1, expected_project_revision=revision(s))
    assert service.attachment_history(s.actor, s.project.id, current.grant_id) == (current,)
    revoked = cli(*revoke_args)
    assert cli(*revoke_args) == revoked and cli(*args) == revoked
    history = service.attachment_history(s.actor, s.project.id, current.grant_id)
    assert len(history) == 2 and history[-1].previous_revision_hash == current.revision_hash
    with pytest.raises(ProjectError) as renewal:
        service.grant_attachment(s.actor, s.project.id, s.stage.id,
                                 replace(request, request_id=uid()),
                                 expected_project_revision=revision(s))
    assert renewal.value.code == 'INPUT_GRANT_REVOKED'
    for kind in ('input_attachment_granted', 'input_attachment_revoked'):
        assert ProjectAuditEvent.objects.filter(project_id=s.project.id, kind=kind).count() == 1
    assert not binary_requests(s)
