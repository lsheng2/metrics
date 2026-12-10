from contextlib import contextmanager

from django.db import transaction
from django.db.models import F

from project_management.app.domain.capture_values import json_value
from project_management.app.domain.contracts import ProjectError
from project_management.app.domain.history_import_values import plan_from, require
from project_management.models import Project, ProjectHistoryImportCommand, ProjectHistoryImportPlan
from project_management.storage.readonly_catalog import is_readonly_catalog
from project_management.storage.protection_read_scope import require_scope
from project_management.app.domain.protection import ProtectionError
from project_management.app.domain.history_import import HistoryImportError


class HistoryImportRepository:
    def revision(self, actor, project_id):
        value = Project.objects.filter(pk=project_id, owner_subject=actor.subject).values_list('revision', flat=True).first()
        if value is None:
            raise ProjectError('PROJECT_NOT_FOUND')
        return value

    @contextmanager
    def authority(self, actor, project_id, *, revision=None):
        if is_readonly_catalog():
            try:
                require_scope(actor, project_id)
            except ProtectionError:
                raise HistoryImportError('IMPORT_SOURCE_UNAUTHORIZED') from None
        with transaction.atomic():
            rows = Project.objects.filter(pk=project_id, owner_subject=actor.subject)
            if not rows.exists():
                raise ProjectError('PROJECT_NOT_FOUND')
            if revision is not None:
                rows = rows.filter(revision=revision)
            if revision is not None or not is_readonly_catalog():
                require(rows.update(revision=F('revision')) == 1, 'IMPORT_PLAN_CHANGED')
            yield

    def store_plan(self, plan, binding):
        payload = json_value(plan)
        row, created = ProjectHistoryImportPlan.objects.get_or_create(
            pk=plan.plan_id, defaults={
                'project_id': plan.project_id, 'stage_id': plan.stage_id,
                'owner_subject': plan.actor_subject, 'payload': payload, 'binding': binding,
            },
        )
        require(created or row.payload == payload and row.binding == binding, 'IMPORT_PLAN_CHANGED')

    def plan(self, actor, project_id, stage_id, plan_id):
        row = ProjectHistoryImportPlan.objects.filter(
            pk=plan_id, project_id=project_id, stage_id=stage_id, owner_subject=actor.subject,
        ).first()
        require(row is not None, 'IMPORT_NOT_FOUND')
        plan = plan_from(row.payload)
        require((plan.actor_subject, plan.project_id, plan.stage_id) ==
                (actor.subject, str(project_id), str(stage_id)), 'IMPORT_PLAN_CHANGED')
        return plan, row.binding

    def command(self, actor, project_id, stage_id, request_id):
        return ProjectHistoryImportCommand.objects.filter(
            project_id=project_id, stage_id=stage_id, owner_subject=actor.subject, request_id=request_id,
        ).first()

    def accept(self, actor, plan, request_id, command_hash, import_id, now, deadline):
        with self.authority(actor, plan.project_id, revision=plan.project_revision):
            row, _ = ProjectHistoryImportCommand.objects.get_or_create(
                project_id=plan.project_id, stage_id=plan.stage_id,
                owner_subject=actor.subject, request_id=request_id,
                defaults={
                    'command_hash': command_hash, 'plan_id': plan.plan_id, 'import_id': import_id,
                    'accepted_at': now, 'deadline_at': deadline,
                },
            )
            require(row.command_hash == command_hash, 'IMPORT_CONFLICT')
            return row

    def reconcile(self, command, receipt):
        require(command.commit_id in (None, receipt.commit_id), 'IMPORT_SOURCE_INVALID')
        ProjectHistoryImportCommand.objects.filter(pk=command.pk).update(commit_id=receipt.commit_id)
