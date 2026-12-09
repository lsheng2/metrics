"""Summary-only local installation consent; not endpoint or editorial authority."""

from dataclasses import dataclass

from project_management.app.domain.contracts import ProjectError


class SummaryUseError(ProjectError):
    def __init__(self, code):
        messages = {
            'INPUT_MODEL_USE_REQUIRED': 'Explicit summary use consent is required.',
            'INPUT_MODEL_USE_REVOKED': 'Summary use consent has been revoked.',
            'INPUT_MODEL_USE_SCOPE_MISMATCH': 'Summary use scope does not match.',
            'INPUT_MODEL_USE_REVISION_CONFLICT': 'Summary use request or revision conflicts.',
        }
        self.code, self.message = code, messages[code]
        Exception.__init__(self, self.message)


@dataclass(frozen=True, slots=True)
class SummaryUseGrantRequest:
    request_id: str
    grant_id: str
    expected_grant_revision: int
    profile_revision: str
    profile_definition_sha256: str
    model_provider: str
    model_name: str


@dataclass(frozen=True, slots=True)
class SummaryUseSelection:
    use_id: str
    expected_revision: int
    capture_id: str


@dataclass(frozen=True, slots=True)
class SummaryUseGrant:
    use_id: str
    revision: int
    state: str
    grant_id: str
    grant_revision: int
    project_id: str
    stage_id: str
    owner_subject: str
    profile_revision: str
    profile_definition_sha256: str
    model_provider: str
    model_name: str
    request_id: str
    previous_revision_hash: str | None
    revision_hash: str
