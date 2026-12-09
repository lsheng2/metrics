"""Existing producer proof only, not passing ATTACH-H binary acceptance."""

import json

import pytest

from project_management.tests.attachment_proposal_support import (
    ATTACHMENT_ID, PAYLOAD, binary_requests, metadata, source_factory,
)


@pytest.mark.django_db(transaction=True)
def test_real_jira_parent_attachment_metadata_reaches_pm_archive(source_factory):
    s = source_factory()
    archive = s.pipeline_value.archive
    snapshot = s.parent_snapshot
    assert snapshot.identity.stable_id == '101'
    assert snapshot.facts['attachment'] == [metadata()]
    assert snapshot.attachments_by_id == {ATTACHMENT_ID: metadata()}
    assert snapshot.coverage.attachments.reason_code == 'BODY_NOT_REQUESTED'
    pages = [archive.read_page(s.actor, s.project.id, s.stage.id, s.original.capture_id, page_id)
             for page_id in snapshot.raw_page_ids]
    assert json.dumps(s.issues[0], ensure_ascii=False).encode('utf-8') in pages
    assert all(PAYLOAD not in page for page in pages)
    assert not binary_requests(s)
    assert archive.source_chain(s.actor, s.project.id, s.stage.id, s.key(s.stage, '101')).items
    assert s.original.commit_id and len(s.original.manifest_sha256) == 64
