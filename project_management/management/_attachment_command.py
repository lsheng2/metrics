"""Exact trusted-local command adapter; canonical capture DTOs, no alternate transport."""

from dataclasses import asdict
from datetime import datetime

from project_management.app.api import ProjectError
from project_management.app.api.project_capture import (
    AccessContext, CaptureLimits, build_project_capture_service,
)
from project_management.app.api.supplemental_inputs import AttachmentRead, build_supplemental_input_service
from project_management.management._attachment_file import write_attachment_file


def add_attachment_commands(commands):
    for name in ('capture-attachment', 'read-attachment-file'):
        command = commands.add_parser(name)
        for flag in ('project-id', 'stage-id', 'capture-id', 'grant-id'):
            command.add_argument('--' + flag, required=True)
        command.add_argument('--expected-revision', required=True, type=int)
        if name == 'capture-attachment':
            for flag in ('parent-id', 'attachment-id', 'request-id', 'deadline-at', 'expected-stage-hash'):
                command.add_argument('--' + flag, required=True)
            command.add_argument('--execute-local', action='store_true', required=True)
        else:
            command.add_argument('--output', required=True)


def attachment_command(command, actor, options):
    project_id, stage_id = options['project_id'], options['stage_id']
    if options['operation'] == 'capture-attachment':
        owner = command.capture_service or build_project_capture_service()
        detail = owner.project_api.get_project(actor, project_id)
        stage = next((row for row in detail.stages if row.id == stage_id), None)
        if stage is None or stage.definition_hash != options['expected_stage_hash']:
            raise ProjectError('SOURCE_CHANGED')
        context = AccessContext(actor, project_id, stage_id, options['capture_id'],
                                options['request_id'], datetime.fromisoformat(options['deadline_at']),
                                CaptureLimits())
        receipt = owner.capture(context, attachment_reads=(AttachmentRead(
            options['grant_id'], options['expected_revision'], options['parent_id'], options['attachment_id'],
        ),))
        return asdict(receipt)
    service = command.supplemental_service or build_supplemental_input_service()
    return write_attachment_file(
        service, actor, project_id, stage_id, options['capture_id'], grant_id=options['grant_id'],
        expected_revision=options['expected_revision'], output=options['output'],
    )
