from dataclasses import replace

import openpyxl

from bug_metrics.app.api.provider_connections import ConnectionError
from project_management.app.domain.capture_values import content_hash
from project_management.app.domain.contracts import ProjectError
from project_management.app.domain.provider_lists import (
    ApprovalProjection, ApprovedIdentity, ListDiagnostic, ListParserPolicy, SafeListProfile,
    SelectedRawRow, SpreadsheetListPreview, WorkbookInspection, WorkbookSelection,
)
from project_management.app.domain.provider_list_values import bounded_metadata
from project_management.app.domain.spreadsheet import SpreadsheetBounds
from project_management.app.domain.validation import PROFILE_KEY, validate_key_name
from project_management.app.spi.provider_lists import ListContextValidator, ListIdentityResolver
from project_management.out.provider_lists import OrmProjectListRepository
from project_management.out.spreadsheet import extract_workbook, inspect_workbook


class ProjectListInputService:
    def __init__(self, *, registry_loader, resolver_factory, identity_resolver: ListIdentityResolver,
                 context_validator: ListContextValidator):
        self.registry_loader = registry_loader
        self.resolver_factory = resolver_factory
        self.identity_resolver = identity_resolver
        self.context_validator = context_validator
        self.repository = OrmProjectListRepository()

    def _profile(self, profile_id):
        if type(profile_id) is not str or not PROFILE_KEY.fullmatch(profile_id):
            raise ProjectError('INVALID_SELECTION')
        registry = self.registry_loader()
        profile = registry.resolve_profile(profile_id).profile
        if profile is None or not profile.enabled:
            raise ProjectError('SOURCE_UNAVAILABLE')
        revisions = {'jira': 'jira-stable-id-v1', 'hsdes': 'hsdes-numeric-unverified-v1'}
        if profile.provider_id not in revisions:
            raise ProjectError('INVALID_SELECTION')
        try:
            info = self.resolver_factory(registry).describe_profile(
                profile_id, expected_provider_id=profile.provider_id)
        except ConnectionError:
            raise ProjectError('SOURCE_UNAVAILABLE') from None
        return SafeListProfile(profile_id, profile.provider_id, info.endpoint.base_url,
                               info.endpoint.endpoint_id, profile.enabled, revisions[profile.provider_id])

    def _admit(self, actor, project_id, profile_id):
        project = self.repository.owned(actor, project_id)
        if project.archived:
            raise ProjectError('PROJECT_ARCHIVED')
        return self._profile(profile_id)

    def inspect_workbook(self, actor, project_id, profile_id, load_bytes, *, bounds=SpreadsheetBounds()):
        profile = self._admit(actor, project_id, profile_id)
        return self._inspect(str(project_id), profile, load_bytes(), bounds)

    def _inspect(self, project_id, profile, data, bounds):
        inspection = inspect_workbook(data, limits=bounds)
        return WorkbookInspection(project_id, profile, inspection['source_sha256'],
                                  inspection['file_bytes'], inspection['sheets'])

    def preview_spreadsheet_list(self, actor, project_id, profile_id, load_bytes, *,
                                 selection, source_sha256=None, online_resolution=None,
                                 bounds=SpreadsheetBounds(), max_items=500):
        profile = self._admit(actor, project_id, profile_id)
        self._context(actor, project_id, profile, online_resolution)
        return self._preview(str(project_id), profile, load_bytes(), selection, source_sha256,
                             online_resolution, bounds, max_items)

    def _context(self, actor, project_id, profile, context):
        self.context_validator(context, actor=actor, project_id=project_id, profile=profile)

    def _preview(self, project_id, profile, data, selection, source_sha256, context, bounds, max_items):
        if not isinstance(selection, WorkbookSelection):
            raise ProjectError('INVALID_SELECTION')
        inspection = self._inspect(project_id, profile, data, bounds)
        if source_sha256 is not None and source_sha256 != inspection.source_sha256:
            raise ProjectError('SOURCE_CHANGED')
        parsed = extract_workbook(
            data, provider_id=profile.provider_id, sheet=selection.sheet, column=selection.column,
            first_row=selection.first_row, max_items=max_items, limits=bounds,
        )
        selection = WorkbookSelection(parsed['sheet'], parsed['column'], parsed['first_row'])
        rows = tuple(SelectedRawRow(**row) for row in parsed['selected_rows'])
        diagnostics = tuple(ListDiagnostic(**row) for row in parsed['diagnostics'])
        bounded_metadata((rows, diagnostics))
        if not parsed['can_confirm']:
            return SpreadsheetListPreview(inspection, selection, rows, diagnostics, (), None,
                                          None, None, None, False)
        tokens = parsed['tokens']
        observation = None
        if context is not None:
            observation = self.identity_resolver.resolve(
                context, profile_id=profile.profile_id, provider_id=profile.provider_id,
                expected_endpoint_url=profile.endpoint_url, identifiers=tokens, online=True,
            )
            if (observation.profile_id, observation.provider_id, observation.endpoint_id) != (
                    profile.profile_id, profile.provider_id, profile.endpoint_id):
                raise ProjectError('SOURCE_CHANGED')
        elif any(not token.isdecimal() for token in tokens):
            raise ProjectError('LIST_RESOLUTION_REQUIRED')
        first_rows = {}
        for row in rows:
            first_rows.setdefault(row.token, row)
        identities = tuple(
            ApprovedIdentity(
                profile.provider_id, profile.endpoint_id,
                observation.bindings[index].identity.stable_id if observation else token,
                observation.bindings[index].identity.display_key if observation else None,
                first_rows[token].row, first_rows[token].cell,
            ) for index, token in enumerate(tokens)
        )
        policy = ListParserPolicy('provider-list-parser-v1', openpyxl.__version__, bounds, max_items)
        projection = ApprovalProjection(
            project_id, profile, observation.principal.principal_id if observation else None,
            inspection.source_sha256, inspection.file_bytes, policy, selection, rows, diagnostics, identities,
        )
        bounded_metadata(projection)
        return SpreadsheetListPreview(inspection, selection, rows, diagnostics, identities, observation,
                                      projection, content_hash(projection), content_hash(identities), True)

    def confirm_spreadsheet_stage(self, actor, project_id, *, key, name, profile_id, load_bytes,
                                  selection, expected_source_sha256, expected_approval_hash,
                                  online_resolution=None, bounds=SpreadsheetBounds(), max_items=500):
        name = validate_key_name(key, name)
        if not isinstance(selection, WorkbookSelection) or not isinstance(selection.column, str):
            raise ProjectError('INVALID_SELECTION')
        selection = replace(selection, column=selection.column.upper())
        existing = self.repository.existing(
            actor, project_id, key, name=name, profile_id=profile_id, selection=selection,
            expected_source_sha256=expected_source_sha256, expected_approval_hash=expected_approval_hash,
        )
        if existing is not None:
            return existing
        profile = self._admit(actor, project_id, profile_id)
        self._context(actor, project_id, profile, online_resolution)
        data = load_bytes()
        preview = self._preview(str(project_id), profile, data, selection, None,
                                online_resolution, bounds, max_items)
        if not preview.can_confirm:
            raise ProjectError('INVALID_SELECTION')
        if (preview.inspection.source_sha256 != expected_source_sha256
                or preview.approval_hash != expected_approval_hash):
            raise ProjectError('SOURCE_CHANGED')

        def recheck():
            try:
                current = self._profile(profile_id)
            except ProjectError:
                raise ProjectError('SOURCE_CHANGED') from None
            if current != profile:
                raise ProjectError('SOURCE_CHANGED')

        return self.repository.confirm(actor, project_id, key=key, name=name,
                                       preview=preview, data=data, recheck=recheck)
