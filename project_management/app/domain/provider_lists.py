from dataclasses import dataclass
from datetime import datetime

from .spreadsheet import SpreadsheetBounds


@dataclass(frozen=True, slots=True)
class WorkbookSelection:
    sheet: str
    column: str
    first_row: int = 2


@dataclass(frozen=True, slots=True)
class SafeListProfile:
    profile_id: str
    provider_id: str
    endpoint_url: str
    endpoint_id: str
    enabled: bool
    decoder_revision: str


@dataclass(frozen=True, slots=True)
class ListParserPolicy:
    parser_revision: str
    openpyxl_version: str
    bounds: SpreadsheetBounds
    max_items: int
    schema_version: int = 1


@dataclass(frozen=True, slots=True)
class SelectedRawRow:
    row: int
    cell: str
    raw_value: str | int | float
    token: str


@dataclass(frozen=True, slots=True)
class ListDiagnostic:
    row: int
    cell: str
    code: str
    severity: str
    value: str
    value_truncated: bool
    duplicate_of: int | None


@dataclass(frozen=True, slots=True)
class ApprovedIdentity:
    provider_id: str
    endpoint_id: str
    stable_id: str
    display_key: str | None
    row: int
    cell: str


@dataclass(frozen=True, slots=True)
class ApprovalProjection:
    project_id: str
    profile: SafeListProfile
    principal_id: str | None
    workbook_sha256: str
    workbook_size: int
    parser_policy: ListParserPolicy
    selection: WorkbookSelection
    selected_rows: tuple[SelectedRawRow, ...]
    diagnostics: tuple[ListDiagnostic, ...]
    identities: tuple[ApprovedIdentity, ...]
    schema_version: int = 1


@dataclass(frozen=True, slots=True)
class WorkbookInspection:
    project_id: str
    profile: SafeListProfile
    source_sha256: str
    file_bytes: int
    sheets: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SpreadsheetListPreview:
    inspection: WorkbookInspection
    selection: WorkbookSelection
    selected_rows: tuple[SelectedRawRow, ...]
    diagnostics: tuple[ListDiagnostic, ...]
    candidate_identities: tuple[ApprovedIdentity, ...]
    resolution_observation: object | None
    approval_projection: ApprovalProjection | None
    approval_hash: str | None
    population_hash: str | None
    can_confirm: bool


@dataclass(frozen=True, slots=True)
class FrozenListMetadata:
    frozen_list_id: str
    project_id: str
    stage_id: str
    stage_key: str
    stage_name: str
    profile: SafeListProfile
    principal_id: str | None
    approval_hash: str
    population_hash: str
    selection: WorkbookSelection
    parser_policy: ListParserPolicy
    source_sha256: str
    file_bytes: int
    count: int
    created_at: datetime


@dataclass(frozen=True, slots=True)
class FrozenListPopulation:
    metadata: FrozenListMetadata
    identities: tuple[ApprovedIdentity, ...]
