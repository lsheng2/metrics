from dataclasses import dataclass
from datetime import datetime
from typing import Mapping

from project_management.app.domain.ai_profiles import TaskProfileDefinition
from project_management.app.domain.captures import SourceChainKey
from project_management.app.domain.summary_contracts import AnalysisError, PreparedAnalysis
from project_management.app.domain.task_run_observations import submit_was_rejected
from project_management.app.domain.task_runs import TaskPrincipal, TaskRunRequest, TaskRunSnapshot, TaskRunResult, TaskRunError


RECIPE = 'summary_fragments_v1'
MAX_LOGICAL_BYTES = 1048576
MAX_TASK_BYTES = 65536


@dataclass(frozen=True, slots=True)
class FragmentRecipe:
    fragment: TaskProfileDefinition
    merge: TaskProfileDefinition
    projection_schema_json: str
    projection_schema_sha256: str
    name: str = RECIPE


@dataclass(frozen=True, slots=True)
class FragmentBudget:
    max_starts: int = 17
    max_total_tokens: int | None = None

    def __post_init__(self):
        if (type(self.max_starts) is not int or not 1 <= self.max_starts <= 17
                or self.max_total_tokens is not None
                and (type(self.max_total_tokens) is not int or self.max_total_tokens <= 0)):
            raise AnalysisError('ANALYSIS_INVALID')


@dataclass(frozen=True, slots=True)
class PlannedFragment:
    client_run_key: str
    input_json: str
    input_sha256: str


@dataclass(frozen=True, slots=True)
class FragmentPlan:
    canonical_json: str
    plan_digest: str
    logical_input_sha256: str
    merge_key: str
    fragments: tuple[PlannedFragment, ...]
    deadline_at: datetime


@dataclass(frozen=True, slots=True)
class FragmentAnalysisAttempt:
    attempt_id: str
    project_id: str
    stage_id: str
    source_key: SourceChainKey
    principal: TaskPrincipal
    prepared: PreparedAnalysis
    plan: FragmentPlan
    deadline_at: datetime
    budget: FragmentBudget
    recipe: str = RECIPE
    dispatched: bool = False
    cancel_requested: bool = False


@dataclass(frozen=True, slots=True)
class FragmentRunError:
    operation: str
    code: str
    runtime_code: str | None
    retry: str

    def __post_init__(self):
        if self.operation not in {'submit', 'lookup', 'get', 'result', 'cancel', 'observe'}:
            raise ValueError('Invalid fragment observation operation')
        TaskRunError(self.code, runtime_code=self.runtime_code, retry=self.retry)

    @property
    def rejected(self):
        return submit_was_rejected({'operation': self.operation, 'code': self.runtime_code or self.code})


@dataclass(frozen=True, slots=True)
class FragmentReceipt:
    request: TaskRunRequest
    snapshot: TaskRunSnapshot
    result: TaskRunResult


@dataclass(frozen=True, slots=True)
class FragmentAcceptedSummary:
    summary_id: str
    revision: int
    target_capture_id: str
    source_hash: str
    input_hash: str
    plan_digest: str
    candidate: Mapping
    projection_sha256: str
    projection_schema_sha256: str
    inherited_lineage: tuple
    child_receipts: tuple[FragmentReceipt, ...]
    merge_result: TaskRunResult
    recipe: str = RECIPE


@dataclass(frozen=True, slots=True)
class ValidatedClaim:
    claim_id: str
    fragment_key: str
    ordinal: int
    kind: str
    value: object
    citations: tuple


@dataclass(frozen=True, slots=True)
class SummaryProjection:
    candidate: Mapping
    projection_sha256: str
    projection_schema_sha256: str
    inherited_lineage: tuple
