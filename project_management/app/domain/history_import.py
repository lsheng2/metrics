"""Historical audit values; none of these values grants current source authority."""

from dataclasses import dataclass
from pathlib import Path
from .contracts import ProjectError


class HistoryImportError(ProjectError):
    """Stable import codes without changing unrelated ProjectError consumers."""

    def __init__(self, code):
        self.code = code
        self.message = code
        Exception.__init__(self, code)


@dataclass(frozen=True, slots=True)
class HistorySourceBinding:
    source_id: str
    root: Path
    source_workspace_id: str


@dataclass(frozen=True, slots=True)
class HistoryImportSelection:
    source_id: str
    source_commit: str
    capture_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class HistoricalFile:
    file_id: str
    source_kind: str
    source_commit: str | None
    source_path: str
    sha256: str
    size_bytes: int
    content_type: str
    role: str
    issue_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class HistoryImportPlan:
    schema_version: int
    plan_id: str
    plan_hash: str
    actor_subject: str
    project_id: str
    stage_id: str
    project_revision: int
    stage_definition_hash: str
    target_binding_hash: str
    target_capture_id: str
    target_archive_head: str
    membership_hash: str
    source: HistoryImportSelection
    source_head: str
    source_root_identity_hash: str
    source_metadata_hashes: dict
    source_manifest_hashes: dict
    capture_times: dict
    dependency_capture_ids: tuple[str, ...]
    issue_ids: tuple[str, ...]
    eligible_ids: tuple[str, ...]
    rejected_ids: tuple[str, ...]
    files: tuple[HistoricalFile, ...]
    readable_sources: tuple[dict, ...]
    summaries: tuple[dict, ...]
    english_baseline_required_issue_ids: tuple[str, ...]
    created_at: str
    expires_at: str
    can_import: bool
    verification: str = 'historical_only'


@dataclass(frozen=True, slots=True)
class HistoryImportReceipt:
    schema_version: int
    import_id: str
    request_id: str
    plan_id: str
    plan_hash: str
    project_id: str
    stage_id: str
    source: HistoryImportSelection
    commit_id: str
    parent_commit_id: str
    original_capture_times: dict
    imported_at: str
    accepted_at: str
    deadline_at: str
    english_baseline_required_issue_ids: tuple[str, ...]
    verification: str = 'historical_only'


@dataclass(frozen=True, slots=True)
class HistoryImportPage:
    items: tuple[HistoryImportReceipt, ...]
    next_cursor: str | None


@dataclass(frozen=True, slots=True)
class HistoricalSource:
    source_commit: str
    source_ref: str
    snapshot: dict


@dataclass(frozen=True, slots=True)
class HistoricalSummary:
    source_result_commit: str
    source_path: str
    body: dict
    verification: str = 'historical_only'


@dataclass(frozen=True, slots=True)
class HistoricalItem:
    project_id: str
    stage_id: str
    import_id: str
    item_id: str
    verification: str
    source_workspace_id: str
    source_commit: str
    imported_at: str
    sources: tuple[HistoricalSource, ...]
    summaries: tuple[HistoricalSummary, ...]
    files: tuple[HistoricalFile, ...]
