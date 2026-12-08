from project_management.app.domain.contracts import (
    ProjectActor, ProjectDetail, ProjectError, ProjectSummary, ScopeDescriptor, ScopeSelection,
    StagePreview, StageSummary,
)
from project_management.app.domain.service import ProjectManagementService
from project_management.out.orm_repository import OrmProjectRepository
from project_management.app.domain.selection_codec import selection_from_json, selection_to_json
from project_management.app.domain.validation import supports_capture_query_kind


class ApiForProjectManagement(ProjectManagementService):
    def __init__(self, catalog):
        super().__init__(OrmProjectRepository(), catalog)


__all__ = ['ApiForProjectManagement', 'ProjectActor', 'ProjectDetail', 'ProjectError', 'ProjectSummary',
           'ScopeDescriptor', 'ScopeSelection', 'StagePreview', 'StageSummary',
           'selection_from_json', 'selection_to_json', 'supports_capture_query_kind']
