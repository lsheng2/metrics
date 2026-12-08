"""Role/intent/source corruption at the real archive storage boundary."""

import pytest

from project_management.app.api import ProjectError
from project_management.app.api.capture_archive import ArchiveError
from project_management.app.api.supplemental_inputs import (
    DependencyRead, LinkedItemGrantRequest, SupplementalInputService,
)
from project_management.app.domain.capture_values import canonical_bytes, content_hash, decode_json
from project_management.storage.repository import CaptureArchiveRepository
from project_management.tests.supplemental_input_proposal_support import (
    source, prepare_source, grant, capture, read_evidence,
)


pytestmark = pytest.mark.django_db(transaction=True)


def test_supplemental_read_is_not_a_member_chain_and_rejects_storage_role_or_source_drift(source, monkeypatch):
    s = prepare_source(source)
    archive = s.pipeline_value.archive
    authority = SupplementalInputService(s.api, archive)
    granted = grant(s, authority, LinkedItemGrantRequest)
    receipt = capture(s, authority, DependencyRead(granted.grant_id, 1, '101', '201'))
    assert receipt.complete
    assert read_evidence(s, authority, receipt, granted).snapshot.facts['description'] == 'EXACT DEPENDENCY BODY'
    assert archive.source_chain(s.actor, s.project.id, s.stage.id, s.key(s.stage, '201')).items == ()
    with pytest.raises(ArchiveError):
        archive.read_snapshot(s.actor, s.project.id, s.stage.id, receipt.capture_id, s.key(s.stage, '201'))
    raw_read = CaptureArchiveRepository.read_file
    for fault in ('role', 'intent', 'parent', 'grant', 'admission', 'resolution'):
        def faulty_read(repository, path, *args, **kwargs):
            data = raw_read(repository, path, *args, **kwargs)
            if path == f'captures/{receipt.capture_id}/supplemental.json' and fault in ('role', 'intent', 'parent', 'grant'):
                value = decode_json(data)
                entry = value['snapshots'][granted.grant_id]
                entry[{'role': 'role', 'intent': 'intent_hash', 'parent': 'parent_source_hash',
                       'grant': 'grant_revision_hash'}[fault]] = 'main' if fault == 'role' else '0' * 64
                return canonical_bytes(value)
            if fault == 'admission' and path == f'captures/{receipt.capture_id}/admission.json':
                value = decode_json(data)
                value.pop('dependency_input_hash')
                return canonical_bytes(value)
            if fault == 'resolution' and path == 'source_resolution/first.json':
                value = decode_json(data)
                value['definition']['principal_id'] = 'another-principal'
                value['resolution_hash'] = content_hash(value['definition'])
                return canonical_bytes(value)
            return data

        with monkeypatch.context() as storage:
            storage.setattr(CaptureArchiveRepository, 'read_file', faulty_read)
            with pytest.raises((ArchiveError, ProjectError)) as denied:
                read_evidence(s, authority, receipt, granted)
            assert denied.value.code == ('SOURCE_CHANGED' if fault == 'resolution' else 'ARCHIVE_MANIFEST_INVALID')
