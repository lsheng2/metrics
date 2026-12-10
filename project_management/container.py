from pathlib import Path
from django.conf import settings

from project_management.app.api import ApiForProjectManagement, ProjectError
from project_management.app.api.capture_archive import ArchiveError, ArchiveLimits, ArchiveStorageConfig, CaptureArchiveService
from project_management.out.capture_archive import LocalArchiveRepositoryFactory
from project_management.out.dashboard_scope_catalog import DashboardScopeCatalog
from project_management.services.provider_list_input import ProjectListInputService
from project_management.services.input_grants import SupplementalInputService
from provider_sync.app.api.access_contracts import AccessError, validate_request_context
from provider_sync.app.api.list_identity import ProviderListIdentityResolver


def build_project_api() -> ApiForProjectManagement:
    return ApiForProjectManagement(DashboardScopeCatalog())


def build_protection_service(*, project_api, archive, identity, quiescence, control_root, owner_subject):
    from functools import partial
    from project_management.services.protection import ProtectionService
    from project_management.services.protection_readback import readback
    from project_management.services.protection_custody import audit_capture
    return ProtectionService(project_api=project_api, archive=archive, identity=identity,
                             quiescence=quiescence, control_root=control_root,
                             owner_subject=owner_subject, readback=partial(readback, custody=audit_capture))


def _validate_project_list_context(context, *, actor, project_id, profile):
    if context is None:
        return
    validate_request_context(context)
    if context.actor != actor or str(context.project_id) != str(project_id):
        raise ProjectError('INVALID_SELECTION')
    if profile.provider_id != 'jira':
        raise AccessError('PART_CONTRACT_UNQUALIFIED')


def build_project_list_input_service(*, registry_loader, resolver_factory, identity_resolver=None):
    if identity_resolver is None:
        identity_resolver = ProviderListIdentityResolver(
            ApiForProjectManagement(DashboardScopeCatalog(registry_loader=registry_loader)),
            registry_loader, resolver_factory,
        )
    return ProjectListInputService(
        registry_loader=registry_loader, resolver_factory=resolver_factory,
        identity_resolver=identity_resolver, context_validator=_validate_project_list_context,
    )


def archive_config_from_settings(source):
    root = getattr(source, 'METRICS_PROJECT_ARCHIVE_ROOT', '')
    if not isinstance(root, str) or not root:
        raise ArchiveError('ARCHIVE_ROOT_UNCONFIGURED')
    defaults = {
        'max_root_bytes': 50 * 1024**3, 'max_root_files': 1000000,
        'max_stage_bytes': 10 * 1024**3, 'max_stage_files': 200000,
        'max_capture_bytes': 256 * 1024**2, 'max_capture_files': 100000,
        'max_raw_page_bytes': 16 * 1024**2, 'max_object_bytes': 32 * 1024**2,
    }
    values = {key: getattr(source, 'METRICS_PROJECT_ARCHIVE_' + key.upper(), value)
              for key, value in defaults.items()}
    return ArchiveStorageConfig(
        Path(root), getattr(source, 'METRICS_PROJECT_ARCHIVE_AUTHOR_NAME', ''),
        getattr(source, 'METRICS_PROJECT_ARCHIVE_AUTHOR_EMAIL', ''), ArchiveLimits(**values),
    )


def build_capture_archive_service(config=None, project_api=None):
    api = project_api or build_project_api()
    archive = CaptureArchiveService(api, LocalArchiveRepositoryFactory(), config or archive_config_from_settings(settings))
    SupplementalInputService(api, archive)
    return archive


def build_supplemental_input_service():
    project_api = build_project_api()
    return SupplementalInputService(
        project_api, build_capture_archive_service(project_api=project_api),
    )


def build_history_import_service():
    from bug_metrics.app.api.provider_profile_registry import ProjectProviderProfileRegistry
    from project_management.app.api.history_import import HistoryImportService, HistorySourceBinding

    project_api = build_project_api()
    # Explicit trusted custody only; never discover old workspaces from the environment.
    bindings = tuple(HistorySourceBinding(
        row['source_id'], Path(row['root']), row['source_workspace_id'],
    ) for row in getattr(settings, 'METRICS_PROJECT_HISTORY_SOURCES', ()))
    return HistoryImportService(
        project_api, build_capture_archive_service(project_api=project_api),
        source_bindings=bindings, profile_registry=ProjectProviderProfileRegistry.load_default(),
    )
