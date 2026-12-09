"""H2 joined owner proof; no command activation or fake accepted bytes."""

import pytest
from dataclasses import replace
from datetime import timedelta
from project_management.app.api import ProjectError
from project_management.app.api.capture_archive import ArchiveError
from project_management.tests.attachment_proposal_support import (
    assert_bytes, binary_requests, capture, grant, raw_read, read, revoke,
    setup_authority, source_factory,
)

pytestmark = pytest.mark.django_db(transaction=True)


def test_real_binary_custody_replay_and_both_revoked_read_paths(source_factory):
    from project_management.app.api.supplemental_inputs import SupplementalInputService
    assert hasattr(SupplementalInputService, 'read_attachment'), 'binary custody is not implemented'
    s = source_factory()
    service, owner = setup_authority(s)
    granted = grant(s, service)
    context = s.capture_context(s.stage)
    result = capture(s, owner, granted, context)
    evidence = assert_bytes(s, service, granted, result)
    before = s.inventory(), len(s.transport.sent)
    assert capture(s, owner, granted, context) == result
    assert (s.inventory(), len(s.transport.sent)) == before
    archive = s.pipeline_value.archive
    repository = archive.repository_factory.open(archive.config, s.project, s.stage, s.actor.subject)
    (repository.archive / 'replay-check.txt').write_bytes(b'Synthetic later archive material')
    repository.git.run(['add', '--', 'replay-check.txt'])
    repository.git.run(['commit', '-m', 'Synthetic later archive commit'])
    before = s.inventory(), len(s.transport.sent)
    assert capture(s, owner, granted, context) == result
    assert (s.inventory(), len(s.transport.sent)) == before
    revoke(s, service, granted)
    for operation in (
        lambda: read(s, service, granted, result),
        lambda: raw_read(s, result, evidence.raw_page.page_id),
        lambda: capture(s, owner, granted, context),
    ):
        with pytest.raises(ProjectError) as denied:
            operation()
        assert denied.value.code == 'INPUT_GRANT_REVOKED'
    assert len(binary_requests(s)) == 1


def test_unresolved_body_attempt_is_persisted_and_never_redownloaded(source_factory):
    s = source_factory()
    service, owner = setup_authority(s)
    granted = grant(s, service)
    context = s.capture_context(s.stage)

    def lost_response():
        raise RuntimeError('Synthetic lost caller after body request was admitted')

    s.transport.on_binary = lost_response
    with pytest.raises(RuntimeError, match='Synthetic lost caller'):
        capture(s, owner, granted, context)
    assert len(binary_requests(s)) == 1
    before = s.inventory(), len(s.transport.sent), len(s.credentials)
    service, owner = setup_authority(s)
    with pytest.raises(ProjectError) as uncertain:
        capture(s, owner, granted, context)
    assert uncertain.value.code == 'INPUT_ATTACHMENT_CAPTURE_UNCERTAIN'
    with pytest.raises(ArchiveError) as conflict:
        capture(s, owner, granted, replace(context, deadline_at=context.deadline_at + timedelta(seconds=1)))
    assert conflict.value.code == 'ARCHIVE_CAPTURE_CONFLICT'
    assert (s.inventory(), len(s.transport.sent), len(s.credentials)) == before


def test_post_body_relation_loss_masks_older_successful_bytes(source_factory):
    s = source_factory()
    service, owner = setup_authority(s)
    granted = grant(s, service)
    old = capture(s, owner, granted)
    evidence = assert_bytes(s, service, granted, old)

    def removed():
        s.issues[0]['fields']['attachment'] = []

    s.transport.on_read = removed
    current = capture(s, owner, granted)
    assert not current.complete and current.failure_code == 'INPUT_GRANT_RELATION_CHANGED'
    for operation in (lambda: read(s, service, granted, old),
                      lambda: raw_read(s, old, evidence.raw_page.page_id)):
        with pytest.raises(ProjectError) as denied:
            operation()
        assert denied.value.code == 'INPUT_GRANT_RELATION_CHANGED'


def test_session_cleanup_failure_never_publishes_complete_bytes(source_factory, monkeypatch):
    s = source_factory()
    service, owner = setup_authority(s)
    granted = grant(s, service)
    close = s.transport.close

    def failed_close():
        close()
        raise OSError('Synthetic selected HTTP session adapter close failure')

    monkeypatch.setattr(s.transport, 'close', failed_close)
    result = capture(s, owner, granted)
    assert not result.complete and result.failure_code == 'PROVIDER_CLEANUP_FAILED'
    with pytest.raises(ProjectError) as denied:
        read(s, service, granted, result)
    assert denied.value.code == 'INPUT_ATTACHMENT_INCOMPLETE'
    assert len(binary_requests(s)) == 1
