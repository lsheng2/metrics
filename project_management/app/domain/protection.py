"""Project protection values; receipts are references, never authorization."""
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import re
from typing import Literal


class ProtectionError(RuntimeError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True, slots=True)
class ProtectionLimits:
    max_bytes: int
    max_files: int
    timeout_seconds: int

    def __post_init__(self):
        for value, maximum in ((self.max_bytes, 512 * 1024**2),
                               (self.max_files, 10000), (self.timeout_seconds, 300)):
            if type(value) is not int or not 0 < value <= maximum:
                raise ProtectionError('PROTECTION_LIMIT_INVALID')


@dataclass(frozen=True, slots=True)
class ProtectionIdentity:
    source_commit: str
    runtime_version: str
    profiles_sha256: str

    def __post_init__(self):
        if (type(self.source_commit) is not str or re.fullmatch('[a-f0-9]{40}', self.source_commit) is None
                or type(self.profiles_sha256) is not str
                or re.fullmatch('[a-f0-9]{64}', self.profiles_sha256) is None
                or type(self.runtime_version) is not str or not 0 < len(self.runtime_version) <= 160
                or any(ord(char) < 33 for char in self.runtime_version)):
            raise ProtectionError('PROTECTION_IDENTITY_INVALID')


@dataclass(frozen=True, slots=True)
class TargetPreview:
    preview_hash: str
    canonical_path: Path
    purpose: Literal['backup', 'restore']
    project_id: str
    actor_subject: str
    backup_command_id: str | None


@dataclass(frozen=True, slots=True)
class TargetApproval:
    approval_hash: str
    canonical_path: Path
    purpose: Literal['backup', 'restore']
    project_id: str
    actor_subject: str
    backup_command_id: str | None


@dataclass(frozen=True, slots=True)
class ProtectionReceipt:
    command_id: str
    request_hash: str
    state: Literal['prepared', 'copying', 'copied', 'verified', 'partial', 'unknown', 'failed']
    capsule_path: Path
    manifest_sha256: str | None
    deadline_at: datetime
    error_code: str | None


@dataclass(frozen=True, slots=True)
class MetadataChange:
    path: str
    old_sha256: str
    new_sha256: str


@dataclass(frozen=True, slots=True)
class RestoreReceipt:
    command_id: str
    state: Literal['verified_inactive', 'partial', 'unknown', 'failed']
    root: Path
    catalog_path: Path
    archive_root: Path
    manifest_sha256: str
    activation_performed: Literal[False]
    changed_metadata: tuple[MetadataChange, ...]


@dataclass(frozen=True, slots=True)
class RetentionPreview:
    delete_allowed: Literal[False]
    candidates: tuple[str, ...]
    blockers: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class MaterialAudit:
    state: Literal['verified_custody']
    catalog_rows_sha256: str
    member_sha256: dict[str, str]
    current_authority: Literal[False]
