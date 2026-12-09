"""Permission values, separate from population and model-input eligibility."""

from dataclasses import dataclass
from typing import Protocol

from project_management.app.domain.captures import SnapshotInput, SourceChainKey
from project_management.app.domain.contracts import ProjectError


class InputGrantError(ProjectError):
    """Grant-specific ProjectError codes without widening unrelated owner errors."""

    def __init__(self, code):
        messages = {
            'INPUT_ATTACHMENT_INCOMPLETE': 'Attachment custody is incomplete.',
            'INPUT_ATTACHMENT_CAPTURE_UNCERTAIN': 'The original attachment capture remains unresolved.',
            'INPUT_ATTACHMENT_OUTPUT_UNSAFE': 'Attachment output path is unsafe.',
            'INPUT_ATTACHMENT_OUTPUT_EXISTS': 'Attachment output already exists.',
            'INPUT_GRANT_REQUIRED': 'An explicit input grant is required.',
            'INPUT_GRANT_SCOPE_MISMATCH': 'Input grant does not match the requested source.',
            'INPUT_GRANT_REVISION_CONFLICT': 'Input grant request or revision conflicts.',
            'INPUT_GRANT_REVOKED': 'Input grant has been revoked.',
            'INPUT_GRANT_TARGET_INVALID': 'Target is not an observed linked stable item.',
            'INPUT_PART_UNQUALIFIED': 'Supplemental input is not qualified for this provider.',
            'INPUT_DEPENDENCY_INCOMPLETE': 'Supplemental evidence is incomplete.',
            'INPUT_GRANT_RELATION_CHANGED': 'The current parent no longer links to this target.',
        }
        self.code, self.message = code, messages[code]
        Exception.__init__(self, self.message)


@dataclass(frozen=True, slots=True)
class LinkedItemGrantRequest:
    request_id: str
    evidence_capture_id: str
    parent_stable_id: str
    target_stable_id: str


@dataclass(frozen=True, slots=True)
class DependencyRead:
    grant_id: str | None
    expected_revision: int
    parent_stable_id: str
    target_stable_id: str


@dataclass(frozen=True, slots=True)
class InputGrant:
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
    target_stable_id: str
    evidence_capture_id: str
    parent_source_hash: str
    request_id: str
    previous_revision_hash: str | None
    revision_hash: str


@dataclass(frozen=True, slots=True)
class DependencyEvidence:
    grant_id: str
    grant_revision: int
    source_key: SourceChainKey
    snapshot: SnapshotInput


class InputGrantAuthority(Protocol):
    def require_current_dependency(self, actor, project_id, stage_id, *,
                                   grant_id, expected_revision,
                                   parent_source_key: SourceChainKey,
                                   target_stable_id: str) -> None: ...

    def require_current_attachment(self, actor, project_id, stage_id, *,
                                   grant_id, expected_revision,
                                   parent_source_key: SourceChainKey,
                                   attachment_id: str, metadata_sha256: str) -> None: ...

    def attachment_history(self, actor, project_id, grant_id) -> tuple: ...
