"""Single transaction for current authority, immutable command lineage and audit."""

from dataclasses import asdict, replace
from uuid import UUID

from django.db import transaction
from django.db.models import F

from project_management.app.domain.capture_values import content_hash
from project_management.app.domain.contracts import ProjectError
from project_management.app.domain.input_grants import InputGrant, InputGrantError
from project_management.app.domain.validation import validate_actor
from project_management.models_input_grants import ProjectInputGrant, ProjectInputGrantRevision
from project_management.models import Project
from project_management.out.orm_repository import OrmProjectRepository, storage_errors


class OrmInputGrantRepository:
    kind = 'linked_item'
    granted_event = 'input_granted'
    revoked_event = 'input_revoked'

    def __init__(self):
        self.projects = OrmProjectRepository()

    def _decode(self, payload):
        return InputGrant(**payload)

    def _target(self, value):
        return value.target_stable_id

    def owned(self, actor, project_id):
        validate_actor(actor)
        return self.projects._owned(actor, project_id)

    def replay(self, actor, project_id, request_id, command_hash):
        with storage_errors():
            self.owned(actor, project_id)
            row = ProjectInputGrantRevision.objects.filter(
                project_id=project_id, kind=self.kind, request_id=request_id,
            ).select_related('grant').first()
            if row is None:
                return None
            if row.command_hash != command_hash:
                raise InputGrantError('INPUT_GRANT_REVISION_CONFLICT')
            return self._decode(row.grant.payload)

    def current(self, actor, project_id, grant_id):
        with storage_errors():
            self.owned(actor, project_id)
            try:
                identity = UUID(str(grant_id))
            except (ValueError, TypeError, AttributeError):
                raise InputGrantError('INPUT_GRANT_REQUIRED') from None
            row = ProjectInputGrant.objects.filter(pk=identity, kind=self.kind).first()
            if row is None:
                raise InputGrantError('INPUT_GRANT_REQUIRED')
            if str(row.project_id) != str(project_id):
                raise InputGrantError('INPUT_GRANT_SCOPE_MISMATCH')
            return self._decode(row.payload)

    def history(self, actor, project_id, grant_id):
        self.current(actor, project_id, grant_id)
        with storage_errors():
            return tuple(self._decode(row.payload) for row in
                         ProjectInputGrantRevision.objects.filter(grant_id=grant_id, kind=self.kind))

    def _cas(self, actor, project_id, expected):
        project = self.owned(actor, project_id)
        if type(expected) is not int or expected < 0:
            raise InputGrantError('INPUT_GRANT_REVISION_CONFLICT')
        changed = Project.objects.filter(
            pk=project.pk, owner_subject=actor.subject, revision=expected,
        ).update(revision=F('revision') + 1)
        if not changed:
            raise InputGrantError('INPUT_GRANT_REVISION_CONFLICT')
        return project

    def _append(self, actor, project, value, command_hash, kind):
        value = replace(value, revision_hash=content_hash(
            {key: item for key, item in asdict(value).items() if key != 'revision_hash'},
        ))
        ProjectInputGrant.objects.filter(pk=value.grant_id).update(
            revision=value.revision, state=value.state, payload=asdict(value),
        )
        ProjectInputGrantRevision.objects.create(
            project=project, grant_id=value.grant_id, kind=self.kind, revision=value.revision,
            request_id=value.request_id, command_hash=command_hash, payload=asdict(value),
        )
        self.projects._audit(project, actor, kind, value.stage_id)
        return value

    def create(self, actor, value, command_hash, *, expected_project_revision, recheck=None):
        with storage_errors(), transaction.atomic():
            replay = self.replay(actor, value.project_id, value.request_id, command_hash)
            if replay is not None:
                return replay
            project = self._cas(actor, value.project_id, expected_project_revision)
            if project.archived:
                raise ProjectError('PROJECT_ARCHIVED')
            if not project.stages.filter(pk=value.stage_id).exists():
                raise InputGrantError('INPUT_GRANT_SCOPE_MISMATCH')
            existing = ProjectInputGrant.objects.filter(
                project=project, stage_id=value.stage_id, kind=self.kind,
                parent_stable_id=value.parent_stable_id, target_stable_id=self._target(value),
            ).first()
            if existing is not None:
                raise InputGrantError('INPUT_GRANT_REVOKED' if existing.state == 'revoked'
                                      else 'INPUT_GRANT_REVISION_CONFLICT')
            if recheck is not None:
                recheck()
            ProjectInputGrant.objects.create(
                id=value.grant_id, project=project, stage_id=value.stage_id, kind=self.kind,
                parent_stable_id=value.parent_stable_id, target_stable_id=self._target(value),
                revision=1, state='active', payload=asdict(value),
            )
            return self._append(actor, project, value, command_hash, self.granted_event)

    def revoke(self, actor, project_id, grant_id, *, request_id, command_hash,
               expected_revision, expected_project_revision):
        with storage_errors(), transaction.atomic():
            replay = self.replay(actor, project_id, request_id, command_hash)
            if replay is not None:
                return replay
            project = self._cas(actor, project_id, expected_project_revision)
            current = self.current(actor, project_id, grant_id)
            if current.state == 'revoked':
                raise InputGrantError('INPUT_GRANT_REVOKED')
            if type(expected_revision) is not int or expected_revision != current.revision:
                raise InputGrantError('INPUT_GRANT_REVISION_CONFLICT')
            value = replace(
                current, revision=current.revision + 1, state='revoked', request_id=request_id,
                previous_revision_hash=current.revision_hash, revision_hash='',
            )
            return self._append(actor, project, value, command_hash, self.revoked_event)
