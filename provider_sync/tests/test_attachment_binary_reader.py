"""Binary transport uses the real selected requests session, scripted HTTP only."""

from types import SimpleNamespace
import requests
import pytest

from provider_sync.out.capture_reader import BoundCaptureReader
from provider_sync.tests.capture_gateway_fixtures import FixtureHttpAdapter


@pytest.mark.parametrize('body,headers,error', [
    (b'\x00raw\xff', {}, None),
    (b'\x00raw\xffextra', {'Content-Length': '5'}, 'ATTACHMENT_SIZE_MISMATCH'),
    (b'\x00raw\xff', {'Content-Encoding': 'gzip'}, 'ATTACHMENT_ENCODING_UNSUPPORTED'),
    (b'\x00raw\xff', {'Transfer-Encoding': 'chunked'}, 'ATTACHMENT_RESPONSE_UNSUPPORTED'),
])
def test_complete_transport_body_not_header_prefix(body, headers, error):
    from provider_sync.app.spi import capture
    assert hasattr(capture, 'AttachmentBinaryTarget'), 'binary SPI is not implemented'
    adapter = FixtureHttpAdapter(lambda path, params: (200, body, headers))
    session = requests.Session()
    session.mount('https://', adapter)
    reader = BoundCaptureReader(
        info=SimpleNamespace(endpoint=SimpleNamespace(provider_id='jira',
                             base_url='https://tracker.example.test/jira')), session=session,
    )
    target = capture.AttachmentBinaryTarget('101', '10000',
        'https://tracker.example.test/jira/attachments/10000', 5, 'application/octet-stream',
        'a' * 64, 'test-grant', 1)
    try:
        result = reader.read_binary(target, timeout=5, max_bytes=32)
        assert result.error_code == error
        if error is None:
            assert result.body == b'\x00raw\xff' and not result.partial
    finally:
        reader.close()
    assert all(response.raw.closed for response in adapter.responses)


@pytest.mark.parametrize('uri', [
    'http://tracker.example.test/jira/attachments/10000',
    'https://other.example.test/jira/attachments/10000',
    'https://user@tracker.example.test/jira/attachments/10000',
    'https://tracker.example.test/jira-other/10000',
    'https://tracker.example.test/jira/../other/10000',
    'https://tracker.example.test/jira/%2f10000',
    'https://tracker.example.test/jira/10000?token=synthetic',
    'https://tracker.example.test/jira/10000#fragment',
])
def test_nonexact_uri_is_refused_before_http(uri):
    from provider_sync.app.api.access_contracts import AccessError
    from provider_sync.app.spi.capture import AttachmentBinaryTarget

    adapter = FixtureHttpAdapter(lambda *args: pytest.fail('No HTTP permitted'))
    session = requests.Session()
    session.mount('https://', adapter)
    reader = BoundCaptureReader(
        info=SimpleNamespace(endpoint=SimpleNamespace(provider_id='jira',
                             base_url='https://tracker.example.test/jira')), session=session,
    )
    try:
        with pytest.raises(AccessError) as denied:
            reader.read_binary(AttachmentBinaryTarget('101', '10000', uri, 5,
                               'application/octet-stream', 'a' * 64, 'grant', 1),
                               timeout=5, max_bytes=32)
        assert denied.value.code == 'ATTACHMENT_URI_UNSUPPORTED'
        assert adapter.requests == []
    finally:
        reader.close()
