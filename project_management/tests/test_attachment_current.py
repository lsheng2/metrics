"""Current authority joins actual retained source observations, not caller hashes."""

from dataclasses import replace

import pytest

from project_management.app.api import ProjectError
from project_management.app.api.supplemental_inputs import SupplementalInputService
from project_management.tests.attachment_proposal_support import (
    ATTACHMENT_ID, binary_requests, grant, source_factory,
)

pytestmark = pytest.mark.django_db(transaction=True)


def test_new_primary_capture_removal_denies_old_grant_and_old_evidence(source_factory):
    s = source_factory()
    service = SupplementalInputService(s.api, s.pipeline_value.archive)
    granted = grant(s, service)
    args = dict(grant_id=granted.grant_id, expected_revision=1,
                parent_source_key=s.key(s.stage, '101'), attachment_id=ATTACHMENT_ID,
                metadata_sha256=granted.metadata_sha256)
    service.require_current_attachment(s.actor, s.project.id, s.stage.id, **args)
    s.issues[0]['fields']['attachment'] = []
    newer = s.pipeline_value.capture.capture(s.capture_context(s.stage))
    assert newer.complete
    with pytest.raises(ProjectError) as current:
        service.require_current_attachment(s.actor, s.project.id, s.stage.id, **args)
    assert current.value.code == 'INPUT_GRANT_RELATION_CHANGED'
    with pytest.raises(ProjectError) as stale:
        service.list_attachments(s.actor, s.project.id, s.stage.id,
                                 evidence_capture_id=s.original.capture_id, parent_stable_id='101')
    assert stale.value.code == 'INPUT_GRANT_RELATION_CHANGED'
    assert service.list_attachments(s.actor, s.project.id, s.stage.id,
                                    evidence_capture_id=newer.capture_id, parent_stable_id='101') == ()
    assert not binary_requests(s)


def test_current_local_principal_resolution_is_not_historical_grant_permission(source_factory):
    from project_management.app.domain.capture_values import canonical_bytes, content_hash, decode_json

    s = source_factory()
    service = SupplementalInputService(s.api, s.pipeline_value.archive)
    granted = grant(s, service)
    archive = s.pipeline_value.archive
    # A changed local identity record is retained through the real archive Git boundary.
    repository = archive.repository_factory.open(archive.config, s.project, s.stage, s.actor.subject)
    path = 'source_resolution/first.json'
    record = decode_json(repository.read_file(path))
    record['definition']['principal_id'] = 'different-local-principal'
    record['resolution_hash'] = content_hash(record['definition'])
    (repository.archive / path).write_bytes(canonical_bytes(record))
    repository.git.run(['add', '--', path])
    repository.git.run(['commit', '-m', 'Synthetic changed retained principal'])
    for key in (s.key(s.stage, '101'), replace(s.key(s.stage, '101'), principal_id='different-local-principal')):
        with pytest.raises(ProjectError) as denied:
            service.require_current_attachment(
                s.actor, s.project.id, s.stage.id, grant_id=granted.grant_id, expected_revision=1,
                parent_source_key=key, attachment_id=ATTACHMENT_ID, metadata_sha256=granted.metadata_sha256,
            )
        assert denied.value.code in {'SOURCE_CHANGED', 'INPUT_GRANT_SCOPE_MISMATCH'}
    assert not binary_requests(s)
