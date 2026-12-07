from project_management.app.domain.provider_lists import (
    ApprovalProjection, ApprovedIdentity, FrozenListMetadata, FrozenListPopulation,
    ListDiagnostic, ListParserPolicy, SafeListProfile, SelectedRawRow,
    SpreadsheetListPreview, WorkbookInspection, WorkbookSelection,
)
from project_management.out.provider_lists import ProjectFrozenListReader
from project_management.container import (
    ProjectListInputService,
    build_project_list_input_service as _build_project_list_input_service,
)


def build_project_list_input_service(*, registry_loader, resolver_factory, identity_resolver=None):
    return _build_project_list_input_service(
        registry_loader=registry_loader, resolver_factory=resolver_factory,
        identity_resolver=identity_resolver,
    )


def build_frozen_list_reader():
    return ProjectFrozenListReader()


__all__ = [
    'ApprovalProjection', 'ApprovedIdentity', 'FrozenListMetadata', 'FrozenListPopulation',
    'ListDiagnostic', 'ListParserPolicy', 'SafeListProfile', 'SelectedRawRow',
    'SpreadsheetListPreview', 'WorkbookInspection', 'WorkbookSelection',
    'ProjectListInputService', 'ProjectFrozenListReader',
    'build_project_list_input_service', 'build_frozen_list_reader',
]
