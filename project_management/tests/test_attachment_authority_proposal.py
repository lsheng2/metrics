"""Frozen ATTACH-H authority/workflow oracles; proposal, not implemented behavior."""

from dataclasses import replace
from io import StringIO
import json

from django.core.management import CommandError, call_command
import pytest

from project_management.app.api import ProjectActor, ProjectError
from project_management.app.api.capture_archive import ArchiveError, CaptureIntent
from project_management.models import ProjectAuditEvent
from project_management.tests.attachment_proposal_support import (
    ATTACHMENT_ID, PAYLOAD, assert_bytes, binary_requests, capture, cli, corrupt_index,
    grant, raw_read, read, revoke, revision, selection, setup_authority, source_factory,
)
from project_management.tests.provider_list_approval_proposal_support import uid
from project_management.tests.supplemental_input_proposal_support import configured_access
from provider_sync.app.api.access import ArchivePageSink
from provider_sync.app.api.access_contracts import AccessError


pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.xfail(reason='ATTACH-H1 missing attachment workflow', strict=False)
def test_owned_local_workflow_exact_bytes_replay_and_revoke(source_factory):
    from project_management.app.api.supplemental_inputs import AttachmentGrantRequest
    from project_management.management.commands.project_inputs import Command

    s = source_factory()
    service, owner = setup_authority(s)
    command = Command(supplemental_service=service, capture_service=owner)
    common = ['--project-id', s.project.id, '--stage-id', s.stage.id]
    listed = cli(command, 'list-attachments', *common, '--evidence-capture-id', s.original.capture_id,
                 '--parent-id', '101')
    assert [row['attachment_id'] for row in listed] == [ATTACHMENT_ID]
    args = ['grant-attachment', *common, '--request-id', uid(),
            '--evidence-capture-id', s.original.capture_id, '--parent-id', '101',
            '--attachment-id', ATTACHMENT_ID, '--expected-project-revision', revision(s)]
    first = cli(command, *args)
    assert cli(command, *args) == first
    granted = service.attachment_history(s.actor, s.project.id, first['grant_id'])[-1]
    context = s.capture_context(s.stage)
    capture_args = ['capture-attachment', *common, '--grant-id', granted.grant_id,
                    '--expected-revision', 1, '--parent-id', '101', '--attachment-id', ATTACHMENT_ID,
                    '--capture-id', context.capture_id, '--request-id', context.request_id,
                    '--deadline-at', context.deadline_at.isoformat(),
                    '--expected-stage-hash', s.stage.definition_hash, '--execute-local']
    receipt_wire = cli(command, *capture_args)
    assert receipt_wire['complete'] is True
    before = len(s.transport.sent)
    assert cli(command, *capture_args) == receipt_wire
    assert len(s.transport.sent) == before
    target = s.root / 'chosen-output.bin'
    read_args = ['read-attachment-file', *common, '--capture-id', context.capture_id,
                 '--grant-id', granted.grant_id, '--expected-revision', 1, '--output', target]
    output = cli(command, *read_args)
    assert target.read_bytes() == PAYLOAD and output['size_bytes'] == len(PAYLOAD)
    with pytest.raises(CommandError):
        call_command(command, *map(str, read_args), stdout=StringIO(), stderr=StringIO())
    assert not (s.root.parent / 'not-a-path.bin').exists()
    cli(command, 'revoke-attachment', '--project-id', s.project.id, '--grant-id', granted.grant_id,
        '--request-id', uid(), '--expected-revision', 1, '--expected-project-revision', revision(s))
    assert cli(command, *args)['state'] == 'revoked'
    target.unlink()  # User-selected local output is not recalled by revocation.
    with pytest.raises(CommandError) as denied:
        call_command(command, *map(str, read_args), stdout=StringIO(), stderr=StringIO())
    assert json.loads(str(denied.value))['error']['code'] == 'INPUT_GRANT_REVOKED'
    assert not target.exists()
    for kind in ('input_attachment_granted', 'input_attachment_revoked'):
        assert ProjectAuditEvent.objects.filter(project_id=s.project.id, kind=kind).count() == 1
    assert len(binary_requests(s)) == 1


@pytest.mark.xfail(reason='ATTACH-H2 missing exact attachment admission', strict=False)
@pytest.mark.parametrize('fault', ['foreign-owner', 'missing-id', 'url-id', 'other-parent', 'hsd'])
def test_grant_requires_observed_primary_explicit_id(source_factory, fault):
    from project_management.app.api.supplemental_inputs import AttachmentGrantRequest

    s = source_factory()
    service, _ = setup_authority(s)
    actor, stage, parent, attachment = s.actor, s.stage, '101', ATTACHMENT_ID
    if fault == 'foreign-owner':
        actor = ProjectActor('foreign')
    elif fault == 'missing-id':
        attachment = '99999'
    elif fault == 'url-id':
        attachment = 'https://tracker.example.test/jira/attachments/10000'
    elif fault == 'other-parent':
        parent = '201'
    else:
        stage = s.approve(ids=('101',), profile='beta-hsd', key='unqualified')
    before = s.inventory(), len(s.credentials), len(s.transport.sent)
    with pytest.raises(ProjectError) as denied:
        service.grant_attachment(actor, s.project.id, stage.id, AttachmentGrantRequest(
            uid(), s.original.capture_id, parent, attachment,
        ), expected_project_revision=revision(s))
    expected = ('PROJECT_NOT_FOUND' if fault == 'foreign-owner' else
                'INPUT_PART_UNQUALIFIED' if fault == 'hsd' else 'INPUT_GRANT_TARGET_INVALID')
    assert denied.value.code == expected
    assert (s.inventory(), len(s.credentials), len(s.transport.sent)) == before


@pytest.mark.xfail(reason='ATTACH-H2 missing provider binary authority', strict=False)
@pytest.mark.parametrize('configured', [False, True])
def test_direct_provider_missing_authority_never_fetches(source_factory, configured):
    from project_management.app.api.supplemental_inputs import AttachmentGrantRequest

    s = source_factory()
    service, _ = setup_authority(s)
    granted = grant(s, service)
    access = configured_access(s, service if configured else None)
    context, archive = s.capture_context(s.stage), s.pipeline_value.archive
    with access.open_capture(context, online=True) as lease:
        intent = CaptureIntent(context.project_id, context.stage_id, context.capture_id,
                               context.request_id, lease.source_identity, 'a' * 64,
                               ('facts', 'comments', 'history'), context.deadline_at)
        archive.prepare(s.actor, intent)
        lease.attach_archive_sink(ArchivePageSink(intent, lambda p: archive.append_page(s.actor, intent, p)))
        parent = access.enumerate(lease).members[0]
        before = s.inventory(), len(s.transport.sent), lease.usage
        with pytest.raises((ProjectError, AccessError)) as denied:
            access.capture_attachment(lease, grant_id=None if configured else granted.grant_id,
                                      expected_revision=1, parent_marker=parent, attachment_id=ATTACHMENT_ID)
        assert denied.value.code == ('INPUT_GRANT_REQUIRED' if configured else 'CAPABILITY_UNAVAILABLE')
        assert (s.inventory(), len(s.transport.sent), lease.usage) == before


@pytest.mark.xfail(reason='ATTACH-H2 missing capture selection preflight', strict=False)
@pytest.mark.parametrize('fault', ['missing', 'revision', 'parent', 'attachment'])
def test_capture_selection_denial_does_zero_io(source_factory, fault):
    from project_management.app.api.supplemental_inputs import AttachmentRead

    s = source_factory()
    service, owner = setup_authority(s)
    granted = grant(s, service)
    selected = selection(granted)
    selected = replace(selected, **{
        'missing': {'grant_id': None},
        'revision': {'expected_revision': 0},
        'parent': {'parent_stable_id': '201'},
        'attachment': {'attachment_id': '20000'},
    }[fault])
    before = s.inventory(), len(s.credentials), len(s.transport.sent)
    with pytest.raises(ProjectError) as denied:
        owner.capture(s.capture_context(s.stage), attachment_reads=(selected,))
    assert denied.value.code == {
        'missing': 'INPUT_GRANT_REQUIRED', 'revision': 'INPUT_GRANT_REVISION_CONFLICT',
        'parent': 'INPUT_GRANT_SCOPE_MISMATCH', 'attachment': 'INPUT_GRANT_SCOPE_MISMATCH',
    }[fault]
    assert (s.inventory(), len(s.credentials), len(s.transport.sent)) == before


@pytest.mark.xfail(reason='ATTACH-H3 missing current relation/source fences', strict=False)
@pytest.mark.parametrize('fault', ['removed', 'id-absent', 'principal', 'disabled'])
def test_current_relation_and_source_precede_binary_get(source_factory, fault):
    from project_management.app.api.supplemental_inputs import AttachmentRead

    s = source_factory()
    service, owner = setup_authority(s)
    granted = grant(s, service)
    if fault == 'removed':
        s.issues[0]['fields']['attachment'] = []
    elif fault == 'id-absent':
        s.issues[0]['fields']['attachment'][0].pop('id')
    elif fault == 'principal':
        s.principal = 'different-principal'
    else:
        s.records[0]['enabled'] = False
    if fault in ('removed', 'id-absent'):
        receipt = capture(s, owner, granted)
        assert not receipt.complete and receipt.failure_code == 'INPUT_GRANT_RELATION_CHANGED'
    else:
        with pytest.raises((ProjectError, AccessError)) as denied:
            capture(s, owner, granted)
        assert denied.value.code in {'SOURCE_CHANGED', 'SOURCE_UNAVAILABLE', 'INPUT_GRANT_SCOPE_MISMATCH'}
    assert not binary_requests(s)


@pytest.mark.xfail(reason='ATTACH-H3 missing in-flight and cached read fences', strict=False)
def test_revocation_during_body_denies_finalization_and_all_old_reads(source_factory):
    from project_management.app.api.supplemental_inputs import AttachmentRead

    s = source_factory()
    service, owner = setup_authority(s)
    granted = grant(s, service)
    old = capture(s, owner, granted)
    evidence = assert_bytes(s, service, granted, old)
    changed = []

    def revoke_once():
        if not changed:
            changed.append(revoke(s, service, granted))

    s.transport.on_read = revoke_once
    result = capture(s, owner, granted)
    assert changed and not result.complete and result.failure_code == 'INPUT_GRANT_REVOKED'
    for receipt in (old, result):
        with pytest.raises(ProjectError) as denied:
            read(s, service, granted, receipt)
        assert denied.value.code == 'INPUT_GRANT_REVOKED'
    with pytest.raises(ProjectError) as denied:
        raw_read(s, old, evidence.raw_page.page_id)
    assert denied.value.code == 'INPUT_GRANT_REVOKED'
    before = len(s.transport.sent)
    with pytest.raises(ProjectError):
        capture(s, owner, granted)
    assert len(s.transport.sent) == before


@pytest.mark.xfail(reason='ATTACH-H6 missing role and immutable provenance binding', strict=False)
@pytest.mark.parametrize('fault', ['rehashed-parent', 'unattributed', 'missing-entry'])
def test_rehashed_or_unattributed_index_cannot_authorize_raw_read(source_factory, fault):
    from project_management.app.api.supplemental_inputs import AttachmentRead
    from project_management.app.domain.capture_values import content_hash

    s = source_factory()
    service, owner = setup_authority(s)
    granted = grant(s, service)
    result = capture(s, owner, granted)
    evidence = assert_bytes(s, service, granted, result)

    def mutate(index):
        if fault == 'missing-entry':
            index['entries'] = []
        else:
            entry = index['entries'][0]
            entry['parent_stable_id' if fault == 'rehashed-parent' else 'grant_id'] = (
                '201' if fault == 'rehashed-parent' else None
            )
            entry['entry_sha256'] = content_hash({k: v for k, v in entry.items() if k != 'entry_sha256'})

    corrupt_index(s, result, mutate)
    for operation in (lambda: read(s, service, granted, result),
                      lambda: raw_read(s, result, evidence.raw_page.page_id)):
        with pytest.raises(ArchiveError) as denied:
            operation()
        assert denied.value.code == 'ARCHIVE_MANIFEST_INVALID'
