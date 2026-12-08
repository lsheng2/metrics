from dataclasses import asdict
from uuid import UUID, uuid4

from django.db import transaction
from django.db.models import F

from project_management.app.domain.capture_values import content_hash, sha256_bytes
from project_management.app.domain.contracts import ProjectError, ScopeSelection
from project_management.app.domain.provider_lists import FrozenListMetadata, FrozenListPopulation
from project_management.app.domain.provider_list_values import (
    bounded_metadata, list_descriptor, projection_from_json,
)
from project_management.app.domain.selection_codec import selection_to_json
from project_management.app.domain.validation import validate_actor
from project_management.models import Project, ProjectFrozenList, ProjectStage
from project_management.out.orm_repository import OrmProjectRepository, storage_errors


class ProjectFrozenListReader:
    def __init__(self):
        self.projects = OrmProjectRepository()

    def _read(self, actor, project_id, frozen_list_id):
        validate_actor(actor)
        self.projects._owned(actor, project_id)
        try:
            identity = UUID(str(frozen_list_id))
        except (ValueError, TypeError, AttributeError):
            raise ProjectError('FROZEN_LIST_NOT_FOUND') from None
        try:
            row = ProjectFrozenList.objects.defer('workbook_bytes').select_related('stage').get(
                pk=identity, project_id=project_id)
        except ProjectFrozenList.DoesNotExist:
            raise ProjectError('FROZEN_LIST_NOT_FOUND') from None
        projection = projection_from_json(row.approval_json)
        descriptor = list_descriptor(
            str(row.id), projection.profile, row.approval_hash, row.population_hash, len(projection.identities),
        )
        if (projection.project_id != str(row.project_id)
                or row.stage.project_id != row.project_id
                or content_hash(projection) != row.approval_hash
                or content_hash(projection.identities) != row.population_hash
                or row.stage.selection_json != selection_to_json(
                    ScopeSelection(projection.profile.profile_id, frozen_list_id=str(row.id)))
                or row.stage.descriptor_json != asdict(descriptor)
                or row.stage.definition_hash != descriptor.definition_hash()):
            raise ProjectError('FROZEN_LIST_INVALID')
        metadata = FrozenListMetadata(
            str(row.id), str(row.project_id), str(row.stage_id), row.stage.key, row.stage.name,
            projection.profile, projection.principal_id, row.approval_hash, row.population_hash,
            projection.selection, projection.parser_policy, projection.workbook_sha256,
            projection.workbook_size, len(projection.identities), row.created_at,
        )
        return row, FrozenListPopulation(metadata, projection.identities)

    def metadata(self, actor, project_id, frozen_list_id):
        with storage_errors():
            return self._read(actor, project_id, frozen_list_id)[1].metadata

    def read_population(self, actor, project_id, frozen_list_id):
        with storage_errors():
            return self._read(actor, project_id, frozen_list_id)[1]

    def read_artifact(self, actor, project_id, frozen_list_id):
        with storage_errors():
            row, population = self._read(actor, project_id, frozen_list_id)
            data = row.workbook_bytes
            metadata = population.metadata
            if (data is None or len(data) != metadata.file_bytes
                    or sha256_bytes(bytes(data)) != metadata.source_sha256):
                raise ProjectError('SOURCE_ARTIFACT_CORRUPT')
            return bytes(data)


class OrmProjectListRepository:
    def __init__(self):
        self.projects = OrmProjectRepository()
        self.reader = ProjectFrozenListReader()

    def owned(self, actor, project_id):
        validate_actor(actor)
        with storage_errors():
            return self.projects._owned(actor, project_id)

    def existing(self, actor, project_id, key, *, name, profile_id, selection,
                 expected_source_sha256, expected_approval_hash):
        project = self.owned(actor, project_id)
        stage = project.stages.filter(key=key).first()
        if stage is None:
            return None
        frozen_id = stage.selection_json.get('frozen_list_id')
        if frozen_id is None:
            raise ProjectError('STAGE_RULE_IMMUTABLE')
        metadata = self.reader.metadata(actor, project_id, frozen_id)
        if (metadata.stage_id != str(stage.id) or metadata.stage_name != name
                or metadata.profile.profile_id != profile_id or metadata.selection != selection
                or metadata.source_sha256 != expected_source_sha256
                or metadata.approval_hash != expected_approval_hash):
            raise ProjectError('STAGE_RULE_IMMUTABLE')
        return self.projects._stage(stage)

    def confirm(self, actor, project_id, *, key, name, preview, data, recheck):
        projection = preview.approval_projection
        with storage_errors(), transaction.atomic():
            project = self.projects._lock_owned(actor, project_id)
            existing = self.existing(
                actor, project_id, key, name=name, profile_id=projection.profile.profile_id,
                selection=projection.selection, expected_source_sha256=projection.workbook_sha256,
                expected_approval_hash=preview.approval_hash,
            )
            if existing is not None:
                Project.objects.filter(pk=project.pk).update(revision=F('revision') - 1)
                return existing
            if project.archived:
                raise ProjectError('PROJECT_ARCHIVED')
            if project.stages.count() >= 100:
                raise ProjectError('PROJECT_LIMIT')
            bounded_metadata(projection)
            identity = str(uuid4())
            selection = ScopeSelection(projection.profile.profile_id, frozen_list_id=identity)
            descriptor = list_descriptor(
                identity, projection.profile, preview.approval_hash, preview.population_hash, len(projection.identities),
            )
            stage = ProjectStage.objects.create(
                project=project, key=key, name=name, selection_json=selection_to_json(selection),
                descriptor_json=asdict(descriptor), definition_hash=descriptor.definition_hash(),
            )
            ProjectFrozenList.objects.create(
                id=identity, project=project, stage=stage, approval_json=asdict(projection),
                approval_hash=preview.approval_hash, population_hash=preview.population_hash,
                workbook_bytes=data,
            )
            recheck()
            self.projects._audit(project, actor, 'stage_created', stage.id)
            return self.projects._stage(stage)
