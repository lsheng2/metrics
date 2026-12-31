"""Explicit ordinary-Run selection for the existing bounded fragment recipe."""
from dataclasses import dataclass

from project_management.app.domain.report_presentation import TemplateSelection
from project_management.app.domain.summary_fragment_contracts import FragmentBudget, RECIPE
from project_management.app.domain.task_runs import TaskRunBinding


@dataclass(frozen=True, slots=True)
class FragmentRunRequest:
    command_id: str
    expected_stage_hash: str
    template: TemplateSelection
    timezone: str
    recipe: str
    budget: FragmentBudget


@dataclass(frozen=True, slots=True)
class FragmentRunBinding:
    recipe: str
    fragment: TaskRunBinding
    merge: TaskRunBinding
    projection_schema_sha256: str

    def __post_init__(self):
        if (self.recipe != RECIPE or not isinstance(self.fragment, TaskRunBinding)
                or not isinstance(self.merge, TaskRunBinding)):
            raise ValueError('Invalid fragment run binding')
        if (self.fragment.principal != self.merge.principal
                or self.fragment.model_identity != self.merge.model_identity
                or self.fragment.runtime_version != self.merge.runtime_version):
            raise ValueError('Fragment profiles require the same execution identity')
        digest = self.projection_schema_sha256
        if type(digest) is not str or len(digest) != 64 or any(char not in '0123456789abcdef' for char in digest):
            raise ValueError('Invalid fragment projection identity')

    @property
    def principal(self):
        return self.fragment.principal
