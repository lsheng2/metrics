"""Read-only ordinary consumers on the restored catalog; never a source fallback."""
from contextlib import contextmanager
from pathlib import Path
import json


from bug_metrics.app.api.provider_profile_registry import ProjectProviderProfileRegistry
from project_management.app.api import ApiForProjectManagement, ProjectActor
from project_management.app.api import reports
from project_management.app.api.ai_profiles import load_task_contract
from project_management.app.api.capture_archive import ArchiveLimits, ArchiveStorageConfig
from project_management.app.api.factories import build_capture_archive_service
from project_management.app.domain.protection import ProtectionError
from project_management.out.dashboard_scope_catalog import DashboardScopeCatalog
from project_management.storage.protection_read_scope import require_scope


@contextmanager
def restored_catalog(path, actor, project_id, archive_root):
    scope = require_scope(actor, project_id, archive_root)
    if scope.root / 'catalog.sqlite3' != path:
        raise ProtectionError('PROTECTION_NOT_AUTHORIZED')
    yield
    require_scope(actor, project_id, archive_root)


class _BudgetGit:
    def __init__(self, original, budget):
        self.original, self.budget = original, budget

    def __getattr__(self, name):
        return getattr(self.original, name)

    def run(self, args, **kwargs):
        remaining = self.budget.remaining()
        kwargs['timeout'] = min(remaining, kwargs.get('timeout') or remaining)
        result = self.original.run(args, **kwargs)
        self.budget.check()
        return result


class _BudgetRepositories:
    def __init__(self, original, budget):
        self.original, self.budget = original, budget

    def open(self, *args, **kwargs):
        self.budget.check()
        repository = self.original.open(*args, **kwargs)
        repository.git = _BudgetGit(repository.git, self.budget)
        return repository


def readback(root, request, manifest, files, budget, *, custody):
    actor, project_id = ProjectActor(request['actor_subject']), request['project_id']
    marker = manifest['archive']['root']
    limit = budget.limits
    bounds = ArchiveLimits(limit.max_bytes, limit.max_files, limit.max_bytes, limit.max_files,
                           limit.max_bytes, limit.max_files, limit.max_bytes, limit.max_bytes)
    empty = ProjectProviderProfileRegistry.from_records([])
    with restored_catalog(root / 'catalog.sqlite3', actor, project_id, root / 'archive'):
        api = ApiForProjectManagement(DashboardScopeCatalog(registry_loader=lambda: empty))
        detail = api.get_project(actor, project_id)
        if detail.project.id != project_id:
            raise ProtectionError('PROTECTION_READBACK_INVALID')
        archive = build_capture_archive_service(
            project_api=api, config=ArchiveStorageConfig(root / 'archive', marker['author_name'],
                                                        marker['author_email'], bounds))
        archive.repository_factory = _BudgetRepositories(archive.repository_factory, budget)
        contract = load_task_contract('metrics.project_summary')
        service = reports.ReportDraftService(
            archive, reports.ReportSourceReader(archive, contract), reports.ReportRenderer())
        _templates(actor, project_id, budget)
        for stage in detail.stages:
            budget.check()
            prefix = f'projects/{project_id}/stages/{stage.id}/'
            if not any(path.startswith(prefix) for path in files):
                continue
            _stage_reads(actor, project_id, stage.id, prefix, files, archive, service, contract, budget, custody)
        _imports(actor, project_id, archive, api, empty, budget)


def _templates(actor, project_id, budget):
    from project_management.models_report_templates import ReportTemplateRevisionRecord
    templates = reports.ReportTemplateService()
    for row in ReportTemplateRevisionRecord.objects.filter(template__project_id=project_id):
        budget.check()
        observed = templates.get(actor, project_id, str(row.template_id), revision=row.revision)
        if observed.revision_hash != row.payload_hash:
            raise ProtectionError('PROTECTION_READBACK_INVALID')


def _imports(actor, project_id, archive, api, registry, budget):
    from hashlib import sha256
    from project_management.models_history_import import ProjectHistoryImportCommand
    from project_management.app.api.history_import import HistoryImportService
    owner = HistoryImportService(api, archive, source_bindings=(), profile_registry=registry)
    for row in ProjectHistoryImportCommand.objects.filter(project_id=project_id):
        budget.check()
        stage_id = str(row.stage_id)
        receipt = owner.get(actor, project_id, stage_id, row.import_id)
        if receipt.verification != 'historical_only' or receipt.commit_id != row.commit_id:
            raise ProtectionError('PROTECTION_READBACK_INVALID')
        plan, _ = owner.repository.plan(actor, project_id, stage_id, row.plan_id)
        for item_id in sorted({item['issue_id'] for item in plan.readable_sources}):
            budget.check()
            item = owner.item(actor, project_id, stage_id, row.import_id, item_id)
            if item.verification != 'historical_only':
                raise ProtectionError('PROTECTION_READBACK_INVALID')
            for reference in item.files:
                budget.check()
                value = owner.read_file(actor, project_id, stage_id, row.import_id, reference.file_id)
                if len(value) != reference.size_bytes or sha256(value).hexdigest() != reference.sha256:
                    raise ProtectionError('PROTECTION_READBACK_INVALID')


def _stage_reads(actor, project_id, stage_id, prefix, files, archive, service, contract, budget, custody):
    from project_management.models_input_grants import ProjectInputGrant
    has_grants = ProjectInputGrant.objects.filter(project_id=project_id, stage_id=stage_id).exists()
    capture_ids = []
    for name in files:
        if name.startswith(prefix + 'archive/captures/') and name.endswith('/manifest.json'):
            capture_id = name.split('/')[-2]
            budget.check()
            captured = archive.read_capture(actor, project_id, stage_id, capture_id)
            if captured.intent.capture_id != capture_id:
                raise ProtectionError('PROTECTION_READBACK_INVALID')
            capture_ids.append(capture_id)
            if has_grants:
                custody(archive, actor, project_id, stage_id, captured, budget)
            if not has_grants:
                for page in captured.pages:
                    budget.check()
                    raw = archive.read_page(actor, project_id, stage_id, capture_id, page.page_id)
                    expected = files[prefix + 'objects/sha256/' + page.sha256 + '/payload']
                    if raw != expected:
                        raise ProtectionError('PROTECTION_READBACK_INVALID')
    # Supplemental families receive custody audit, never an attempted permission bypass.
    accepted = any(name.startswith(prefix + 'archive/accepted_summaries/') for name in files)
    if accepted and not has_grants and capture_ids:
        newest = archive.list_captures(actor, project_id, stage_id, limit=1).items[0]
        budget.check()
        archive.read_report_material(actor, project_id, stage_id, reports.ReportSelection(
            capture_id=newest.capture_id), contract=contract)
    draft_ids = {name.split('/runtime/report-drafts/')[1].split('/')[0] for name in files
                 if name.startswith(prefix + 'runtime/report-drafts/') and name.endswith('/intent.json')}
    for draft_id in sorted(draft_ids):
        budget.check()
        service.get(actor, project_id, stage_id, draft_id)
    for publication in archive.list_report_publications(actor, project_id, stage_id):
        budget.check()
        publication_id = publication.manifest.publication_id
        value = service.read_artifact(actor, project_id, stage_id, publication_id, 'plain_text')
        if value != files[prefix + 'archive/report_publications/' + publication_id + '/report.txt']:
            raise ProtectionError('PROTECTION_READBACK_INVALID')
