"""Exact primary attachment custody, never linked-text or model consent."""

from collections.abc import Mapping
from dataclasses import dataclass
import re

from project_management.app.domain.captures import RawPageInput, RawPageRef, SourceChainKey
from project_management.app.domain.input_grants import InputGrantError


def explicit_id(value):
    return type(value) is str and re.fullmatch(r'[1-9][0-9]{0,63}', value) is not None


@dataclass(frozen=True, slots=True)
class AttachmentMetadata:
    attachment_id: str
    filename: str
    size_bytes: int
    mime_type: str
    content_uri: str


def observed_metadata(value):
    if (not isinstance(value, Mapping) or not explicit_id(value.get('id'))
            or type(value.get('size')) is not int or value['size'] < 0
            or any(type(value.get(name)) is not str or not value[name]
                   for name in ('filename', 'mimeType', 'content'))):
        raise InputGrantError('INPUT_GRANT_TARGET_INVALID')
    return AttachmentMetadata(value['id'], value['filename'], value['size'],
                              value['mimeType'], value['content'])


@dataclass(frozen=True, slots=True)
class AttachmentGrantRequest:
    request_id: str
    evidence_capture_id: str
    parent_stable_id: str
    attachment_id: str


@dataclass(frozen=True, slots=True)
class AttachmentRead:
    grant_id: str | None
    expected_revision: int
    parent_stable_id: str
    attachment_id: str


@dataclass(frozen=True, slots=True)
class AttachmentGrant:
    grant_id: str
    revision: int
    state: str
    project_id: str
    stage_id: str
    owner_subject: str
    profile_id: str
    provider_id: str
    endpoint_id: str
    principal_id: str
    stage_definition_hash: str
    parent_stable_id: str
    attachment_id: str
    evidence_capture_id: str
    parent_source_hash: str
    metadata: AttachmentMetadata
    metadata_sha256: str
    request_id: str
    previous_revision_hash: str | None
    revision_hash: str


@dataclass(frozen=True, slots=True)
class AttachmentEvidence:
    grant_id: str
    grant_revision: int
    capture_id: str
    parent_source_key: SourceChainKey
    metadata: AttachmentMetadata
    raw_page: RawPageRef
    payload: bytes


@dataclass(frozen=True, slots=True)
class AttachmentPageInput:
    raw: RawPageInput
    grant_id: str
    grant_revision: int
    attachment_id: str
    metadata_sha256: str
