"""Real http.client/urllib3 framing beneath the selected requests session."""

from http.client import HTTPResponse as FramedResponse
from io import BytesIO
from types import SimpleNamespace
import requests
import pytest
from urllib3.response import HTTPResponse

from provider_sync.app.spi.capture import AttachmentBinaryTarget
from provider_sync.out.capture_reader import BoundCaptureReader


@pytest.mark.parametrize('headers,body,size,error', [
    (b'Content-Length: 0\r\n', b'', 0, None),
    (b'Transfer-Encoding: chunked\r\n', b'3\r\nraw\r\n2\r\n!!\r\n0\r\n\r\n', 5, None),
    (b'Content-Length: 8\r\n', b'raw', 8, 'PROVIDER_NETWORK_ERROR'),
    (b'Transfer-Encoding: chunked\r\n', b'3\r\nraw\r\n2\r\n!', 5, 'PROVIDER_NETWORK_ERROR'),
    (b'', b'raw!!', 5, 'ATTACHMENT_RESPONSE_UNSUPPORTED'),
], ids=['empty', 'chunked', 'truncated-length', 'truncated-chunked', 'close-delimited'])
def test_framed_binary_body(headers, body, size, error):
    stream = BytesIO(b'HTTP/1.1 200 OK\r\n' + headers + b'\r\n' + body)
    framed = FramedResponse(SimpleNamespace(makefile=lambda *args: stream))
    framed.begin()
    raw = HTTPResponse(body=framed, original_response=framed, headers=dict(framed.getheaders()),
                       status=framed.status, preload_content=False, decode_content=False,
                       enforce_content_length=True)

    class Adapter(requests.adapters.BaseAdapter):
        def send(self, request, **options):
            response = requests.Response()
            response.status_code, response.url, response.request = 200, request.url, request
            response.headers.update(dict(framed.getheaders()))
            response.raw = raw
            return response

        def close(self):
            raw.close()

    session = requests.Session()
    session.mount('https://', Adapter())
    reader = BoundCaptureReader(info=SimpleNamespace(endpoint=SimpleNamespace(
        provider_id='jira', base_url='https://tracker.example.test/jira')), session=session)
    target = AttachmentBinaryTarget('101', '10000', 'https://tracker.example.test/jira/10000',
                                    size, 'application/octet-stream', 'a' * 64, 'grant', 1)
    try:
        result = reader.read_binary(target, timeout=5, max_bytes=32)
        assert result.error_code == error
        if error is None:
            assert result.body == (b'' if size == 0 else b'raw!!') and not result.partial
    finally:
        reader.close()
        framed.close()
        stream.close()
    assert raw.closed and stream.closed
