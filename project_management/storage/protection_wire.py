"""Strict bounded wire representation shared by protected records and CLI."""
from dataclasses import fields, is_dataclass
from datetime import UTC, datetime
from hashlib import sha256
import json
from pathlib import Path
import re

from project_management.app.domain.protection import ProtectionError, ProtectionReceipt


def encode(value):
    if is_dataclass(value):
        return {field.name: encode(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, Path):
        if not value.is_absolute():
            raise ProtectionError('PROTECTION_INVALID')
        return str(value)
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ProtectionError('PROTECTION_INVALID')
        return value.astimezone(UTC).strftime('%Y-%m-%dT%H:%M:%S.%fZ')
    if isinstance(value, (tuple, list)):
        return [encode(item) for item in value]
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    return value


def raw(value):
    return json.dumps(encode(value), sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode()


def digest(value):
    return sha256(raw(value)).hexdigest()


def identifier(value, *, hashed=False):
    pattern = r'[a-f0-9]{64}' if hashed else r'[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}'
    if type(value) is not str or re.fullmatch(pattern, value) is None:
        raise ProtectionError('PROTECTION_INVALID')
    return value


def receipt_from(value):
    if type(value) is not dict or set(value) != {field.name for field in fields(ProtectionReceipt)}:
        raise ProtectionError('PROTECTION_RECORD_INVALID')
    data = dict(value)
    if (any(type(data[name]) is not str for name in ('deadline_at', 'capsule_path', 'state'))
            or data['error_code'] is not None and type(data['error_code']) is not str
            or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}Z', data['deadline_at'])):
        raise ProtectionError('PROTECTION_RECORD_INVALID')
    try:
        data['deadline_at'] = datetime.fromisoformat(data['deadline_at'])
        data['capsule_path'] = Path(data['capsule_path'])
    except (TypeError, ValueError):
        raise ProtectionError('PROTECTION_RECORD_INVALID')
    identifier(data['command_id'])
    identifier(data['request_hash'], hashed=True)
    if data['manifest_sha256'] is not None:
        identifier(data['manifest_sha256'], hashed=True)
    if not data['capsule_path'].is_absolute() or '..' in data['capsule_path'].parts or data['state'] not in (
        'prepared', 'copying', 'copied', 'verified', 'partial', 'unknown', 'failed',
    ):
        raise ProtectionError('PROTECTION_RECORD_INVALID')
    return ProtectionReceipt(**data)
