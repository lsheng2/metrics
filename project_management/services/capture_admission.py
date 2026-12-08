from datetime import UTC, datetime

from project_management.app.domain.capture_values import canonical_bytes, decode_json, intent_from_mapping
from project_management.app.domain.captures import ArchiveError, CaptureIntent
from project_management.app.domain.contracts import ProjectError
from project_management.app.domain.validation import supports_capture_query_kind
from project_management.storage.paths import validate_uuid


class CaptureAdmission:
    def _stage_for_write(self, actor, project_id, stage_id):
        project, stage = self._stage_for_read(actor, project_id, stage_id)
        if project.archived:
            raise ProjectError('PROJECT_ARCHIVED')
        if stage.source_status != 'current':
            raise ProjectError('SOURCE_CHANGED')
        return project, stage

    def _stage_for_read(self, actor, project_id, stage_id):
        validate_uuid(project_id)
        validate_uuid(stage_id)
        detail = self.project_api.get_project(actor, project_id)
        for stage in detail.stages:
            if stage.id == stage_id:
                return detail.project, stage
        raise ProjectError('PROJECT_NOT_FOUND')

    def _require_capture_source(self, stage):
        if not supports_capture_query_kind(stage.descriptor.query_kind):
            raise ArchiveError('ARCHIVE_SOURCE_UNSUPPORTED')

    def _validate_intent_for_write(self, actor, intent: CaptureIntent):
        project, stage = self._validate_intent_owner(actor, intent)
        if project.archived:
            raise ProjectError('PROJECT_ARCHIVED')
        if stage.source_status != 'current':
            raise ProjectError('SOURCE_CHANGED')
        return project, stage

    def _validate_intent_owner(self, actor, intent: CaptureIntent):
        intent_from_mapping(decode_json(canonical_bytes(intent)))
        validate_uuid(intent.project_id)
        validate_uuid(intent.stage_id)
        validate_uuid(intent.capture_id)
        validate_uuid(intent.request_id)
        project, stage = self._stage_for_read(actor, intent.project_id, intent.stage_id)
        descriptor = stage.descriptor
        if (
            intent.source.provider_id != descriptor.provider_id
            or intent.source.endpoint_url != descriptor.endpoint
            or intent.source.rule_hash != stage.definition_hash
            or not intent.source.principal_id
            or not intent.source.endpoint_id
        ):
            raise ArchiveError('ARCHIVE_IDENTITY_MISMATCH')
        self._require_capture_source(stage)
        return project, stage

    def _validate_deadline(self, intent: CaptureIntent) -> None:
        if datetime.now(UTC) > intent.deadline_at.astimezone(UTC):
            raise ArchiveError('ARCHIVE_DEADLINE_EXPIRED')
