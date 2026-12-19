from dataclasses import dataclass

from django.urls import reverse

from project_management.app.api import ProjectError
from project_management.app.api.project_runs import FragmentRunRequest, RunError, build_run_read_service, get_project_runtime
from project_management.app.api.report_queries import ReportOperationsRead
from ui_web.project_run_forms import ProjectRunRevisionForm, run_submit_form


def default_project_run_facade():
    runtime = get_project_runtime()
    if runtime is not None:
        return ProjectRunFacade(runtime.run_service.project_api, runtime.run_service, runtime_ready=True)
    try:
        service = build_run_read_service()
        return ProjectRunFacade(service.project_api, service, runtime_ready=False)
    except Exception:
        return ProjectRunFacade(None, None, runtime_ready=False)


@dataclass(frozen=True, slots=True)
class OperationStatusLinks:
    produced_revision_url: str | None
    latest_draft_url: str | None


class ProjectRunFacade:
    def __init__(self, project_api, run_service, *, runtime_ready):
        self.project_api = project_api
        self.run_service = run_service
        self.runtime_ready = runtime_ready

    def shares_archive(self, archive):
        if self.run_service is None or archive is None:
            return False
        left, right = self.run_service.archive.config, archive.config
        return (left.root.absolute(), left.author_name, left.author_email) == (
            right.root.absolute(), right.author_name, right.author_email,
        )

    def stage_context(self, actor, project_id, stage_id, *, operations_read=None):
        if self.project_api is None or self.run_service is None:
            return {
                'runtime_ready': False,
                'run_form': None,
                'operations': (),
                'run_unavailable': True,
            }
        detail, stage = self._project_stage(actor, project_id, stage_id)
        try:
            if isinstance(operations_read, ReportOperationsRead) and (
                    operations_read.project_id, operations_read.stage_id, operations_read.actor_subject,
                    operations_read.stage_hash) == (project_id, stage_id, actor.subject, stage.definition_hash):
                if operations_read.error_code:
                    raise RunError(operations_read.error_code)
                operations = operations_read.items
            else:
                operations = self.run_service.list(actor, project_id, stage_id, limit=10)
        except RunError:
            operations = ()
        return {
            'runtime_ready': self.runtime_ready,
            'run_form': run_submit_form(stage),
            'operations': operations,
            'run_unavailable': False,
        }

    def submit(self, actor, project_id, stage_id, form):
        return self._service().submit(actor, project_id, stage_id, form.request())

    def status_context(self, actor, project_id, stage_id, operation_id):
        detail, stage = self._project_stage(actor, project_id, stage_id)
        operation = self._service().get(actor, project_id, stage_id, operation_id)
        stored_request = self._service().operation_request(actor, project_id, stage_id, operation_id)[0]
        return {
            'fragment_mode': isinstance(stored_request, FragmentRunRequest),
            'detail': detail,
            'stage': stage,
            'operation': operation,
            'links': self._links(project_id, stage_id, operation),
            'cancel_form': ProjectRunRevisionForm(initial={'expected_revision': operation.revision}),
            'resume_form': ProjectRunRevisionForm(initial={'expected_revision': operation.revision}),
            'runtime_ready': self.runtime_ready,
            'can_recover_attempts': self.runtime_ready and operation.state in {
                'draft_ready', 'partial', 'canceled', 'failed',
            },
            'project_language_return_url': reverse('ui_web:project_run_status', kwargs={
                'project_id': project_id,
                'stage_id': stage_id,
                'operation_id': operation_id,
            }),
        }

    def cancel(self, actor, project_id, stage_id, operation_id, form):
        return self._service().cancel(
            actor,
            project_id,
            stage_id,
            operation_id,
            expected_revision=form.cleaned_data['expected_revision'],
        )

    def resume(self, actor, project_id, stage_id, operation_id, form):
        return self._service().resume(
            actor,
            project_id,
            stage_id,
            operation_id,
            expected_revision=form.cleaned_data['expected_revision'],
        )

    def submit_form(self, stage, data=None):
        return run_submit_form(stage, data)

    def recover_attempt(self, actor, project_id, stage_id, operation_id, attempt_id, form):
        if not self.runtime_ready:
            raise RunError('RUN_UNAVAILABLE')
        return self._service().recover_attempt(
            actor, project_id, stage_id, operation_id, attempt_id,
            expected_revision=form.cleaned_data['expected_revision'],
        )

    def revision_form(self, data=None):
        return ProjectRunRevisionForm(data)

    def _links(self, project_id, stage_id, operation):
        if operation.draft_id is None or operation.draft_revision is None:
            return OperationStatusLinks(None, None)
        render = reverse('ui_web:report_draft_render', kwargs={
            'project_id': project_id,
            'stage_id': stage_id,
            'draft_id': operation.draft_id,
        }) + f'?revision={operation.draft_revision}'
        latest = reverse('ui_web:report_draft_edit', kwargs={
            'project_id': project_id,
            'stage_id': stage_id,
            'draft_id': operation.draft_id,
        })
        return OperationStatusLinks(render, latest)

    def _project_stage(self, actor, project_id, stage_id):
        if self.project_api is None:
            raise RunError('RUN_UNAVAILABLE')
        detail = self.project_api.get_project(actor, project_id)
        for stage in detail.stages:
            if stage.id == stage_id:
                return detail, stage
        raise ProjectError('PROJECT_NOT_FOUND')

    def _service(self):
        if self.run_service is None:
            raise RunError('RUN_UNAVAILABLE')
        return self.run_service
