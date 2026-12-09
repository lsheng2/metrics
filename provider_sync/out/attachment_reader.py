"""Exact observed HTTPS resource; no redirects, decoding, resume or URL inference."""

import re
import time
from urllib.parse import urlsplit

import requests
from urllib3.exceptions import HTTPError

from provider_sync.app.api.access_contracts import AccessError
from provider_sync.app.spi.capture import AttachmentBinaryTarget, RawBinaryResponse


def validate_target(info, target):
    if not isinstance(target, AttachmentBinaryTarget):
        raise AccessError('ATTACHMENT_URI_UNSUPPORTED')
    try:
        base, uri = urlsplit(info.endpoint.base_url), urlsplit(target.content_uri)
        if (info.endpoint.provider_id != 'jira' or base.scheme != 'https' or uri.scheme != 'https'
                or uri.hostname != base.hostname or (uri.port or 443) != (base.port or 443)
                or uri.username is not None or uri.password is not None or uri.query or uri.fragment
                or any(c in target.content_uri for c in ('\\', '%'))
                or any(ord(c) <= 32 or ord(c) >= 127 for c in target.content_uri)
                or any(piece in ('.', '..', '') for piece in uri.path.split('/')[1:])
                or not uri.path.startswith(base.path.rstrip('/') + '/')):
            raise ValueError
    except (ValueError, TypeError, AttributeError):
        raise AccessError('ATTACHMENT_URI_UNSUPPORTED') from None


def read_binary(self, target, *, timeout, max_bytes):
    validate_target(self.info, target)
    if type(max_bytes) is not int or max_bytes <= 0 or timeout <= 0:
        raise AccessError('INVALID_ARGUMENTS')
    deadline, response = time.monotonic() + timeout, None
    body, error = bytearray(), None
    status, content_type, encoding, length, url = 0, 'application/octet-stream', None, None, target.content_uri
    try:
        response = self.session.get(url, headers={'Accept-Encoding': 'identity'},
                                    stream=True, timeout=timeout, allow_redirects=False)
        status, url = response.status_code, response.url
        content_type = response.headers.get('Content-Type', content_type)
        if not isinstance(content_type, str) or not content_type or len(content_type) > 256:
            content_type = 'application/octet-stream'
        encoding = response.headers.get('Content-Encoding')
        if status != 200:
            raise AccessError(
                'PROVIDER_REDIRECT_UNSUPPORTED' if 300 <= status < 400 else
                'PROVIDER_PERMISSION_DENIED' if status == 403 else
                'PROVIDER_AUTH_FAILED' if status == 401 else
                'ATTACHMENT_RESPONSE_UNSUPPORTED' if 200 <= status < 300 else 'PROVIDER_HTTP_ERROR',
            )
        if url != target.content_uri:
            raise AccessError('ATTACHMENT_URI_UNSUPPORTED')
        if encoding is not None and encoding.strip().lower() != 'identity':
            raise AccessError('ATTACHMENT_ENCODING_UNSUPPORTED')
        declared, transfer = response.headers.get('Content-Length'), response.headers.get('Transfer-Encoding')
        if transfer is not None:
            if (declared is not None or transfer.strip().lower() != 'chunked'
                    or not getattr(response.raw, 'chunked', False)):
                raise AccessError('ATTACHMENT_RESPONSE_UNSUPPORTED')
        elif type(declared) is str and re.fullmatch(r'[0-9]{1,16}', declared):
            length = int(declared)
        else:
            raise AccessError('ATTACHMENT_RESPONSE_UNSUPPORTED')
        while True:
            if time.monotonic() >= deadline:
                raise AccessError('CAPTURE_DEADLINE_EXPIRED')
            remaining = max_bytes - len(body)
            chunk = response.raw.read(min(65536, remaining) if remaining else 1, decode_content=False)
            if not chunk:
                break
            body.extend(chunk[:remaining])
            if len(chunk) > remaining:
                raise AccessError('CAPTURE_RESPONSE_LIMIT')
        if len(body) != target.size_bytes or (length is not None and len(body) != length):
            raise AccessError('ATTACHMENT_SIZE_MISMATCH')
    except AccessError as failure:
        error = failure.code
    except (requests.RequestException, HTTPError, OSError):
        error = 'PROVIDER_NETWORK_ERROR'
    finally:
        if response is not None:
            try:
                response.close()
            except Exception:
                error = 'PROVIDER_CLEANUP_FAILED'
    return RawBinaryResponse(status, content_type, bytes(body), error is not None,
                             error, encoding, length, url)
