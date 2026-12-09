"""Remaining custody owners: permission, cross-capture alias and receipt recovery."""

import json
import pytest

from project_management.app.api.capture_archive import ArchiveError
from project_management.tests.attachment_proposal_support import (
    METADATA_PATH, assert_bytes, binary_requests, capture, grant, read, setup_authority, source_factory,
)

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.parametrize('status,code', [(403, 'PROVIDER_PERMISSION_DENIED'), (404, 'PROVIDER_HTTP_ERROR')])
def test_attachment_metadata_permission_failure_never_downloads(source_factory, status, code):
    s = source_factory()
    service, owner = setup_authority(s)
    granted = grant(s, service)
    respond = s.transport.responder
    s.transport.responder = lambda path, params: (
        (status, {'errorMessages': ['Synthetic metadata refusal']})
        if path == METADATA_PATH else respond(path, params)
    )
    result = capture(s, owner, granted)
    assert not result.complete and result.failure_code == code
    assert not binary_requests(s)


def test_binary_hash_cannot_be_aliased_into_an_older_ordinary_capture(source_factory):
    s = source_factory()
    service, owner = setup_authority(s)
    granted = grant(s, service)
    result = capture(s, owner, granted)
    evidence = assert_bytes(s, service, granted, result)
    archive = s.pipeline_value.archive
    repository = archive.repository_factory.open(archive.config, s.project, s.stage, s.actor.subject)
    prefix = f'captures/{s.original.capture_id}'
    value = json.loads(repository.read_file(prefix + '/manifest.json'))
    alias = dict(page_id='f' * 64, sha256=evidence.raw_page.sha256,
                 size_bytes=evidence.raw_page.size_bytes, content_type='application/json',
                 request_fingerprint='synthetic-aliased-json')
    value['pages'].append(alias)
    path = prefix + '/manifest.json'
    (repository.archive / path).write_text(json.dumps(value), encoding='utf-8')
    repository.git.run(['add', '--', path])
    repository.git.run(['commit', '-m', 'Synthetic binary page alias in ordinary capture'])
    with pytest.raises(ArchiveError) as denied:
        archive.read_page(s.actor, s.project.id, s.stage.id, s.original.capture_id, alias['page_id'])
    assert denied.value.code == 'ARCHIVE_MANIFEST_INVALID'
    # The legitimate binary context stays readable; this is not global hash revocation.
    assert read(s, service, granted, result).payload == evidence.payload


def test_missing_local_receipt_recovers_but_corrupt_receipt_is_not_repaired(source_factory):
    from project_management.app.domain.summary_delta import build_analysis_input

    s = source_factory()
    service, owner = setup_authority(s)
    granted = grant(s, service)
    context = s.capture_context(s.stage)
    result = capture(s, owner, granted, context)
    archive = s.pipeline_value.archive
    key = s.key(s.stage, '101')
    chain = archive.source_chain(s.actor, s.project.id, s.stage.id, key).items
    snapshots = tuple(archive.read_snapshot(s.actor, s.project.id, s.stage.id, row.capture_id, key)
                      for row in chain)
    prepared = build_analysis_input(s.project.id, s.stage, key, chain, snapshots, 'metrics.project_summary@4')
    summary = json.loads(prepared.input_content)
    assert len(chain) == 2 and summary['supplemental'] == []
    assert 'ATTACHMENT ORIGINAL' not in prepared.input_content
    assert {row['kind'] for row in summary['evidence']} <= {'field', 'comment', 'history'}
    repository = archive.repository_factory.open(archive.config, s.project, s.stage, s.actor.subject)
    path = repository.runtime / 'pending' / context.capture_id / 'receipt.json'
    original, before = path.read_bytes(), (len(s.transport.sent), repository.head())
    path.unlink()
    service, owner = setup_authority(s)
    assert capture(s, owner, granted, context) == result
    assert path.read_bytes() == original
    assert (len(s.transport.sent), repository.head()) == before
    broken = json.loads(original)
    broken['manifest_sha256'] = '0' * 64
    path.write_text(json.dumps(broken), encoding='utf-8')
    corrupted = path.read_bytes()
    with pytest.raises(ArchiveError) as denied:
        capture(s, owner, granted, context)
    assert denied.value.code == 'ARCHIVE_MANIFEST_INVALID'
    assert path.read_bytes() == corrupted and (len(s.transport.sent), repository.head()) == before


def test_missing_role_and_rehashed_metadata_do_not_replace_original_authority(source_factory):
    from copy import deepcopy
    from project_management.app.domain.capture_values import content_hash

    s = source_factory()
    service, owner = setup_authority(s)
    granted = grant(s, service)
    result = capture(s, owner, granted)
    evidence = assert_bytes(s, service, granted, result)
    archive = s.pipeline_value.archive
    repository = archive.repository_factory.open(archive.config, s.project, s.stage, s.actor.subject)
    path = f'captures/{result.capture_id}/attachments.json'
    original = json.loads(repository.read_file(path))
    for fault in ('missing-role', 'rehashed-metadata'):
        value = deepcopy(original)
        if fault == 'missing-role':
            value.pop('role')
        else:
            entry = value['entries'][0]
            entry['metadata']['filename'] = 'forged-metadata.bin'
            entry['metadata_sha256'] = content_hash(entry['metadata'])
            entry['entry_sha256'] = content_hash({k: v for k, v in entry.items() if k != 'entry_sha256'})
        (repository.archive / path).write_text(json.dumps(value), encoding='utf-8')
        repository.git.run(['add', '--', path])
        repository.git.run(['commit', '-m', 'Synthetic attachment authority substitution'])
        for operation in (
            lambda: read(s, service, granted, result),
            lambda: archive.read_page(s.actor, s.project.id, s.stage.id, result.capture_id, evidence.raw_page.page_id),
        ):
            with pytest.raises(ArchiveError) as denied:
                operation()
            assert denied.value.code == 'ARCHIVE_MANIFEST_INVALID'
