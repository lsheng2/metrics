"""Current consent and append-only lineage share the E Project authority lock."""

from dataclasses import asdict, replace
from uuid import UUID

from django.db import transaction
from django.db.models import F

from project_management.app.domain.capture_values import content_hash
from project_management.app.domain.contracts import ProjectError
from project_management.app.domain.summary_use import SummaryUseGrant, SummaryUseError
from project_management.models import Project
from project_management.models_summary_use import SummaryUse, SummaryUseRevision
from project_management.out.input_grants import OrmInputGrantRepository
from project_management.out.orm_repository import storage_errors


class OrmSummaryUseRepository:
    def __init__(self):
        self.grants = OrmInputGrantRepository()

    def replay(self, actor, project_id, request_id, command_hash):
        self.grants.owned(actor, project_id)
        row = SummaryUseRevision.objects.filter(
            project_id=project_id, request_id=request_id,
        ).select_related('use').first()
        if row is None:
            return None
        if row.command_hash != command_hash:
            raise SummaryUseError('INPUT_MODEL_USE_REVISION_CONFLICT')
        return SummaryUseGrant(**row.use.payload)

    def current(self, actor, project_id, use_id):
        self.grants.owned(actor, project_id)
        try:
            identity = UUID(str(use_id))
        except (ValueError, TypeError, AttributeError):
            raise SummaryUseError('INPUT_MODEL_USE_REQUIRED') from None
        row = SummaryUse.objects.filter(pk=identity).first()
        if row is None:
            raise SummaryUseError('INPUT_MODEL_USE_REQUIRED')
        if str(row.project_id) != str(project_id):
            raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
        return SummaryUseGrant(**row.payload)

    def historical(self, actor, project_id, use_id, revision):
        self.grants.owned(actor, project_id)
        row = SummaryUseRevision.objects.filter(
            project_id=project_id, use_id=use_id, revision=revision,
        ).first()
        if row is None:
            raise SummaryUseError('INPUT_MODEL_USE_REQUIRED')
        value = SummaryUseGrant(**row.payload)
        if (value.use_id != str(use_id) or value.revision != revision
                or value.owner_subject != actor.subject
                or value.revision_hash != content_hash(
                    {key: item for key, item in asdict(value).items() if key != 'revision_hash'})):
            raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')
        return value

    def _cas(self, actor, project_id, expected):
        project = self.grants.owned(actor, project_id)
        if type(expected) is not int or expected < 0 or not Project.objects.filter(
            pk=project.pk, owner_subject=actor.subject, revision=expected,
        ).update(revision=F('revision') + 1):
            raise SummaryUseError('INPUT_MODEL_USE_REVISION_CONFLICT')
        return project

    def _append(self, actor, project, value, command_hash, kind):
        value = replace(value, revision_hash=content_hash(
            {key: item for key, item in asdict(value).items() if key != 'revision_hash'},
        ))
        SummaryUse.objects.filter(pk=value.use_id).update(
            revision=value.revision, state=value.state, payload=asdict(value),
        )
        SummaryUseRevision.objects.create(
            project=project, use_id=value.use_id, revision=value.revision,
            request_id=value.request_id, command_hash=command_hash, payload=asdict(value),
        )
        self.grants.projects._audit(project, actor, kind, value.stage_id)
        return value

    def create(self, actor, value, command_hash, *, expected_project_revision, recheck):
        with storage_errors(), transaction.atomic():
            # Serialize before replay lookup so a waiting exact replay sees the winner.
            project = self.grants.owned(actor, value.project_id)
            Project.objects.filter(pk=project.pk).update(revision=F('revision'))
            replay = self.replay(actor, value.project_id, value.request_id, command_hash)
            if replay is not None:
                return replay
            project = self._cas(actor, value.project_id, expected_project_revision)
            if project.archived:
                raise ProjectError('PROJECT_ARCHIVED')
            recheck()
            existing = SummaryUse.objects.filter(
                grant_id=value.grant_id, profile_revision=value.profile_revision,
                profile_definition_sha256=value.profile_definition_sha256,
                model_provider=value.model_provider, model_name=value.model_name,
            ).first()
            if existing is not None:
                raise SummaryUseError('INPUT_MODEL_USE_REVOKED' if existing.state == 'revoked'
                                      else 'INPUT_MODEL_USE_REVISION_CONFLICT')
            SummaryUse.objects.create(
                id=value.use_id, project=project, grant_id=value.grant_id,
                profile_revision=value.profile_revision,
                profile_definition_sha256=value.profile_definition_sha256,
                model_provider=value.model_provider, model_name=value.model_name,
                revision=1, state='active', payload=asdict(value),
            )
            return self._append(actor, project, value, command_hash, 'input_summary_use_granted')

    def revoke(self, actor, project_id, use_id, *, request_id, command_hash,
               expected_revision, expected_project_revision):
        with storage_errors(), transaction.atomic():
            project = self.grants.owned(actor, project_id)
            Project.objects.filter(pk=project.pk).update(revision=F('revision'))
            replay = self.replay(actor, project_id, request_id, command_hash)
            if replay is not None:
                return replay
            project = self._cas(actor, project_id, expected_project_revision)
            current = self.current(actor, project_id, use_id)
            if current.state == 'revoked':
                raise SummaryUseError('INPUT_MODEL_USE_REVOKED')
            if type(expected_revision) is not int or expected_revision != current.revision:
                raise SummaryUseError('INPUT_MODEL_USE_REVISION_CONFLICT')
            value = replace(current, revision=current.revision + 1, state='revoked',
                            request_id=request_id, previous_revision_hash=current.revision_hash,
                            revision_hash='')
            return self._append(actor, project, value, command_hash, 'input_summary_use_revoked')
