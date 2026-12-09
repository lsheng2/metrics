"""Binary debit and retention on the original capture session, never a new budget."""

import hashlib

from project_management.app.api.capture_archive import AttachmentPageInput, RawPageInput
from provider_sync.app.api.access_contracts import AccessError
from provider_sync.app.spi.capture import CapturedBinary, RawBinaryResponse


def get_binary(self, target, *, item, page_key):
    if self._closed:
        raise AccessError('CAPTURE_CLOSED')
    if (getattr(self, '_binary_target', None) is not target or self._sink is None
            or self._sink.append_binary is None or item.stable_id != target.parent_stable_id):
        raise AccessError('CAPABILITY_UNAVAILABLE')
    remaining = self.remaining_seconds()
    self._authorize_request()
    limits = self.context.limits
    if self._requests >= limits.max_requests:
        raise AccessError('CAPTURE_REQUEST_LIMIT')
    room = limits.max_download_bytes - self._bytes
    if room <= 0:
        raise AccessError('CAPTURE_DOWNLOAD_LIMIT')
    if not page_key or page_key in self._page_keys:
        raise AccessError('CAPTURE_PAGE_CONFLICT')
    maximum = min(room, limits.max_response_bytes)
    request_hash = hashlib.sha256(target.content_uri.encode('utf-8')).hexdigest()
    self._page_keys.add(page_key)
    self._requests += 1
    response = self.reader.read_binary(target, timeout=min(self.timeout_seconds, remaining), max_bytes=maximum)
    if not isinstance(response, RawBinaryResponse) or type(response.body) is not bytes:
        raise AccessError('PROVIDER_RESPONSE_INVALID')
    body = response.body[:maximum]
    self._bytes += len(body)
    error = response.error_code
    if len(response.body) > maximum or error == 'CAPTURE_RESPONSE_LIMIT':
        error = 'CAPTURE_DOWNLOAD_LIMIT' if room <= limits.max_response_bytes else 'CAPTURE_RESPONSE_LIMIT'
    if error is None and (response.partial or response.status_code != 200
                          or response.final_url != target.content_uri):
        error = 'ATTACHMENT_RESPONSE_UNSUPPORTED'
    if error is None and len(body) != target.size_bytes:
        error = 'ATTACHMENT_SIZE_MISMATCH'
    denied_error = None
    try:
        self.remaining_seconds()
        self._authorize_request()
    except Exception as denied:
        denied_error = denied
        error = getattr(denied, 'code', 'SOURCE_CHANGED')
    raw = RawPageInput(page_key, item, response.content_type, body, request_hash, error is not None, error)
    ref = self._sink.append_binary(AttachmentPageInput(
        raw, target.grant_id, target.grant_revision, target.attachment_id, target.metadata_sha256,
    ))
    self._page_ids[page_key] = ref.page_id
    if denied_error is not None:
        raise denied_error
    if error is not None:
        raise AccessError(error)
    return CapturedBinary(ref.page_id, page_key, request_hash, ref.sha256, ref.size_bytes, ref.content_type)
