"""Frozen ATTACH-H transport/replay/custody oracles, external HTTP boundary only."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from http.client import HTTPResponse as FramedResponse
from io import BytesIO
import json
import time
from types import SimpleNamespace

import pytest
from urllib3.exceptions import ProtocolError
from urllib3.response import HTTPResponse

from project_management.app.api import ProjectError
from project_management.app.api.capture_archive import ArchiveError
from project_management.tests.attachment_proposal_support import (
    ATTACHMENT_ID, CONTENT, PAYLOAD, assert_bytes, binary_requests, capture, grant,
    raw_read, read, revoke, setup_authority, source_factory,
)
from project_management.tests.provider_list_capture_proposal_support import assert_closed
from provider_sync.app.api.access_contracts import AccessError, CaptureLimits


pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.parametrize('case', ['complete', 'truncated'])
def test_installed_http_response_declared_length_setup(case):
    """HTTP parser setup only, not attachment-provider or socket-stack qualification."""
    body = PAYLOAD + b'outside-declared-body' if case == 'complete' else PAYLOAD[:-3]
    wire = BytesIO(b'HTTP/1.1 200 OK\r\nContent-Length: ' + str(len(PAYLOAD)).encode()
                   + b'\r\n\r\n' + body)
    framed = FramedResponse(SimpleNamespace(makefile=lambda *args: wire))
    framed.begin()
    response = HTTPResponse(
        body=framed, original_response=framed, headers=dict(framed.getheaders()),
        status=framed.status, preload_content=False, decode_content=False,
        enforce_content_length=True,
    )
    chunks = []
    try:
        if case == 'complete':
            while chunk := response.read(7):
                chunks.append(chunk)
            assert b''.join(chunks) == PAYLOAD
            assert response.length_remaining == 0
        else:
            with pytest.raises(ProtocolError):
                while chunk := response.read(7):
                    chunks.append(chunk)
            assert response.length_remaining == 3
            assert b''.join(chunks) != PAYLOAD
    finally:
        response.close()
        framed.close()
        wire.close()
    assert response.closed and wire.closed


@pytest.mark.xfail(reason='ATTACH-H4 missing direct binary subset', strict=False)
@pytest.mark.parametrize('encoding', [None, 'identity'])
def test_complete_identity_stream_retains_bytes_not_model_input(source_factory, encoding):
    from project_management.app.api.supplemental_inputs import AttachmentRead
    from project_management.app.domain.summary_input import build_initial_input

    s = source_factory()
    service, owner = setup_authority(s)
    granted = grant(s, service)
    if encoding:
        s.transport.headers['Content-Encoding'] = encoding
    result = capture(s, owner, granted)
    assert_bytes(s, service, granted, result)
    calls = binary_requests(s)
    assert len(calls) == 1
    url, headers, options = calls[0]
    assert url == CONTENT and headers['Accept-Encoding'] == 'identity'
    assert 'Range' not in headers and options['stream'] is True
    assert not options.get('allow_redirects', False)
    snapshot = s.pipeline_value.archive.read_snapshot(
        s.actor, s.project.id, s.stage.id, result.capture_id, s.key(s.stage, '101'),
    )
    assert snapshot.coverage.attachments.reason_code == 'BODY_NOT_REQUESTED'
    built = build_initial_input(s.project.id, s.stage, s.key(s.stage, '101'),
                                result.snapshots[0], snapshot, 'metrics.project_summary@4')
    value = json.loads(built.input_content)
    assert value['supplemental'] == []
    assert 'ATTACHMENT ORIGINAL' not in built.input_content
    assert {row['kind'] for row in value['evidence']} <= {'field', 'comment', 'history'}


@pytest.mark.xfail(reason='ATTACH-H4 missing bounded response qualification', strict=False)
@pytest.mark.parametrize('fault,code', [
    ('foreign-redirect', 'PROVIDER_REDIRECT_UNSUPPORTED'),
    ('same-origin-redirect', 'PROVIDER_REDIRECT_UNSUPPORTED'),
    ('coding', 'ATTACHMENT_ENCODING_UNSUPPORTED'),
    ('range-response', 'ATTACHMENT_RESPONSE_UNSUPPORTED'),
    ('html-error', 'PROVIDER_PERMISSION_DENIED'),
    ('size-lie', 'ATTACHMENT_SIZE_MISMATCH'),
    ('length-prefix', 'ATTACHMENT_SIZE_MISMATCH'),
    ('interrupted', 'PROVIDER_NETWORK_ERROR'),
    ('close-failure', 'PROVIDER_CLEANUP_FAILED'),
], ids=['foreign-redirect', 'same-origin-redirect', 'coding', 'range-response',
        'html-error', 'size-lie', 'length-prefix', 'interrupted', 'close-failure'])
def test_unsupported_or_incomplete_stream_never_publishes_blob(source_factory, fault, code):
    from project_management.app.api.supplemental_inputs import AttachmentRead

    s = source_factory()
    service, owner = setup_authority(s)
    granted = grant(s, service)
    if fault.endswith('redirect'):
        s.transport.status = 302
        s.transport.headers['Location'] = (
            'https://foreign.example.test/stolen' if fault.startswith('foreign') else
            'https://tracker.example.test/jira/login'
        )
    elif fault == 'coding':
        s.transport.headers['Content-Encoding'] = 'gzip'
    elif fault == 'range-response':
        s.transport.status = 206
    elif fault == 'html-error':
        s.transport.status = 403
        s.transport.body = b'<html>Sign in</html>'
        s.transport.headers['Content-Type'] = 'text/html'
    elif fault == 'size-lie':
        s.transport.body = PAYLOAD + b'extra'
    elif fault == 'length-prefix':
        # Adversarial unframed SPI delivers extra BODY bytes despite its header.
        # Real HTTP framing can hide excess socket bytes; no promise to detect those.
        s.transport.body = PAYLOAD + b'hidden trailer'
        s.transport.headers['Content-Length'] = str(len(PAYLOAD))
    elif fault == 'interrupted':
        s.transport.interrupt = True
    else:
        s.transport.fail_close = True
    result = capture(s, owner, granted)
    assert not result.complete and result.failure_code == code
    with pytest.raises(ProjectError) as denied:
        read(s, service, granted, result)
    assert denied.value.code == 'INPUT_ATTACHMENT_INCOMPLETE'
    assert len(binary_requests(s)) == 1
    assert all(url.startswith('https://tracker.example.test/jira/') for url, _, _ in s.transport.sent)
    assert all('/login' not in url for url, _, _ in s.transport.sent)
    assert_closed(s)


@pytest.mark.xfail(reason='ATTACH-H3 missing exact URI and metadata binding', strict=False)
@pytest.mark.parametrize('fault', ['foreign-uri', 'outside-context', 'metadata-size'])
def test_changed_current_metadata_never_authorizes_a_different_resource(source_factory, fault):
    from project_management.app.api.supplemental_inputs import AttachmentRead

    s = source_factory()
    service, owner = setup_authority(s)
    granted = grant(s, service)
    row = s.issues[0]['fields']['attachment'][0]
    if fault == 'foreign-uri':
        row['content'] = 'https://foreign.example.test/10000'
    elif fault == 'outside-context':
        row['content'] = 'https://tracker.example.test/other-app/10000'
    else:
        row['size'] += 1
    result = capture(s, owner, granted)
    assert not result.complete and result.failure_code == 'INPUT_GRANT_RELATION_CHANGED'
    assert not binary_requests(s)
    assert all(url.startswith('https://tracker.example.test/jira/') for url, _, _ in s.transport.sent)


@pytest.mark.xfail(reason='ATTACH-H5 missing inherited binary budgets', strict=False)
@pytest.mark.parametrize('limit', ['requests', 'response-bytes', 'total-bytes', 'deadline'])
def test_attachment_spends_only_original_lease_budget(source_factory, limit):
    from project_management.app.api.supplemental_inputs import AttachmentRead

    s = source_factory(b'z' * 20000 if limit in ('response-bytes', 'total-bytes') else PAYLOAD)
    service, owner = setup_authority(s)
    granted = grant(s, service)
    baseline_requests = len(s.transport.sent)
    context = s.capture_context(s.stage)
    if limit == 'requests':
        context = replace(context, limits=CaptureLimits(max_requests=baseline_requests))
    elif limit == 'response-bytes':
        context = replace(context, limits=CaptureLimits(
            max_response_bytes=8192, max_download_bytes=262144,
        ))
    elif limit == 'total-bytes':
        context = replace(context, limits=CaptureLimits(
            max_response_bytes=65536, max_download_bytes=8192,
        ))
    else:
        # Set at the HTTP boundary after Git setup, not a timer around expensive setup.
        context = replace(context, deadline_at=datetime.now(UTC) + timedelta(seconds=30))
        s.transport.on_binary = lambda: time.sleep(
            max(0, (context.deadline_at - datetime.now(UTC)).total_seconds()) + 0.02
        )
    prior = len(s.transport.sent)
    response_start, spent_before_binary = len(s.transport.responses), []
    if limit in ('response-bytes', 'total-bytes'):
        def observe_json_debit():
            spent = sum(response.raw.tell() for response in s.transport.responses[response_start:])
            remaining = context.limits.max_download_bytes - spent
            assert spent > 0
            if limit == 'total-bytes':
                assert 0 < remaining < len(s.transport.body) < context.limits.max_response_bytes
            else:
                assert context.limits.max_response_bytes < len(s.transport.body) < remaining
            spent_before_binary.append((spent, remaining))

        s.transport.on_binary = observe_json_debit
    result = capture(s, owner, granted, context)
    assert not result.complete
    allowed = {
        'requests': {'CAPTURE_REQUEST_LIMIT'},
        'response-bytes': {'CAPTURE_RESPONSE_LIMIT'},
        'total-bytes': {'CAPTURE_DOWNLOAD_LIMIT'},
        'deadline': {'CAPTURE_DEADLINE_EXPIRED', 'ARCHIVE_DEADLINE_EXPIRED'},
    }
    assert result.failure_code in allowed[limit]
    assert len(s.transport.sent) - prior <= context.limits.max_requests
    manifest = s.pipeline_value.archive.read_capture(s.actor, s.project.id, s.stage.id, result.capture_id)
    assert manifest.intent.deadline_at == context.deadline_at
    assert manifest.intent.request_id == context.request_id
    assert sum(page.size_bytes for page in manifest.pages) <= context.limits.max_download_bytes
    if limit in ('response-bytes', 'total-bytes'):
        assert len(binary_requests(s)) == 1 and len(spent_before_binary) == 1
        expected_prefix = (spent_before_binary[0][1] if limit == 'total-bytes'
                           else context.limits.max_response_bytes)
        assert manifest.pages[-1].size_bytes == expected_prefix
        if limit == 'total-bytes':
            assert sum(page.size_bytes for page in manifest.pages) == context.limits.max_download_bytes
    with pytest.raises(ProjectError):
        read(s, service, granted, result)
    assert_closed(s)


@pytest.mark.xfail(reason='ATTACH-H5 missing original-key replay', strict=False)
def test_lost_caller_result_replays_without_get_or_new_budget(source_factory):
    from project_management.app.api.supplemental_inputs import AttachmentRead

    s = source_factory()
    service, owner = setup_authority(s)
    granted = grant(s, service)
    context = s.capture_context(s.stage)
    first = capture(s, owner, granted, context)
    assert_bytes(s, service, granted, first)
    # Simulate the caller losing the returned receipt, not an invented accepted artifact.
    before = len(s.transport.sent), s.inventory()
    service, owner = setup_authority(s)
    second = capture(s, owner, granted, context)
    assert second == first and (len(s.transport.sent), s.inventory()) == before
    with pytest.raises(ArchiveError) as changed:
        capture(s, owner, granted, replace(context, deadline_at=context.deadline_at + timedelta(seconds=1)))
    assert changed.value.code == 'ARCHIVE_CAPTURE_CONFLICT'
    assert len(s.transport.sent) == before[0]
    revoke(s, service, granted)
    with pytest.raises(ProjectError) as denied:
        capture(s, owner, granted, context)
    assert denied.value.code == 'INPUT_GRANT_REVOKED'
    assert len(s.transport.sent) == before[0]


@pytest.mark.xfail(reason='ATTACH-H6 missing raw-page authority composition', strict=False)
def test_unconfigured_or_disabled_raw_reader_cannot_bypass_grant(source_factory):
    from project_management.app.api.supplemental_inputs import AttachmentRead

    s = source_factory()
    service, owner = setup_authority(s)
    granted = grant(s, service)
    result = capture(s, owner, granted)
    evidence = assert_bytes(s, service, granted, result)
    unconfigured = s.pipeline().archive
    with pytest.raises(ProjectError) as denied:
        unconfigured.read_page(s.actor, s.project.id, s.stage.id, result.capture_id, evidence.raw_page.page_id)
    assert denied.value.code == 'INPUT_GRANT_REQUIRED'
    s.records[0]['enabled'] = False
    for operation in (lambda: read(s, service, granted, result),
                      lambda: raw_read(s, result, evidence.raw_page.page_id)):
        with pytest.raises(ProjectError) as denied:
            operation()
        assert denied.value.code == 'SOURCE_UNAVAILABLE'


@pytest.mark.xfail(reason='ATTACH-H4 missing visible binary storage quota refusal', strict=False)
def test_storage_quota_cannot_publish_complete_attachment(source_factory):
    from project_management.app.api.supplemental_inputs import AttachmentRead

    s = source_factory(b'z' * 20000)
    archive = s.pipeline_value.archive
    archive.config = replace(archive.config, limits=replace(archive.config.limits, max_object_bytes=8192))
    service, owner = setup_authority(s)
    granted = grant(s, service)
    context = s.capture_context(s.stage)
    try:
        result = capture(s, owner, granted, context)
    except ArchiveError as denied:
        assert denied.code == 'ARCHIVE_QUOTA_EXCEEDED'
    else:
        assert not result.complete and result.failure_code == 'ARCHIVE_QUOTA_EXCEEDED'
        with pytest.raises(ProjectError) as denied:
            read(s, service, granted, result)
        assert denied.value.code == 'INPUT_ATTACHMENT_INCOMPLETE'
    assert_closed(s)
