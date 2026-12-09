from dataclasses import asdict
import json

from django.core.management.base import BaseCommand, CommandError, CommandParser

from project_management.app.api import ProjectActor, ProjectError
from project_management.app.api.capture_archive import ArchiveError
from project_management.app.api.project_capture import AccessError, ConnectionError
from project_management.app.api.supplemental_inputs import (
    AttachmentGrantRequest, LinkedItemGrantRequest, SummaryUseGrantRequest, build_supplemental_input_service,
)
from project_management.management._attachment_command import add_attachment_commands, attachment_command


def _error(code, message):
    return CommandError(json.dumps({
        'schema_version': 1, 'result': None, 'error': {'code': code, 'message': message},
    }), returncode=1)


def _syntax_error(message):
    error = ProjectError('INVALID_SELECTION')
    raise _error(error.code, error.message) from None


class _Parser(CommandParser):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **{**kwargs, 'allow_abbrev': False})

    def error(self, message):
        _syntax_error(message)


class Command(BaseCommand):
    help = 'Manage observed inputs and explicitly selected local attachment custody.'

    def __init__(self, *args, supplemental_service=None, capture_service=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.supplemental_service = supplemental_service
        self.capture_service = capture_service

    def create_parser(self, *args, **kwargs):
        parser = super().create_parser(*args, **kwargs)
        parser.allow_abbrev = False
        parser.error = _syntax_error
        return parser

    def add_arguments(self, parser):
        commands = parser.add_subparsers(dest='operation', required=True, parser_class=_Parser)
        add_attachment_commands(commands)
        for name in ('grant-linked-item', 'revoke', 'grant-summary-use', 'revoke-summary-use',
                     'list-attachments', 'grant-attachment', 'revoke-attachment'):
            command = commands.add_parser(name)
            command.add_argument('--project-id', required=True)
            if name == 'list-attachments':
                for flag in ('stage-id', 'evidence-capture-id', 'parent-id'):
                    command.add_argument('--' + flag, required=True)
                continue
            command.add_argument('--request-id', required=True)
            command.add_argument('--expected-project-revision', required=True, type=int)
            if name in ('grant-linked-item', 'grant-attachment'):
                target = 'target-id' if name == 'grant-linked-item' else 'attachment-id'
                for flag in ('stage-id', 'evidence-capture-id', 'parent-id', target):
                    command.add_argument('--' + flag, required=True)
            elif name == 'grant-summary-use':
                for flag in ('stage-id', 'grant-id', 'profile-revision', 'profile-definition-sha256',
                             'model-provider', 'model-name'):
                    command.add_argument('--' + flag, required=True)
                command.add_argument('--expected-grant-revision', required=True, type=int)
            else:
                command.add_argument('--use-id' if name == 'revoke-summary-use' else '--grant-id', required=True)
                command.add_argument('--expected-revision', required=True, type=int)

    def handle(self, *args, **options):
        try:
            actor = ProjectActor('local_operator')
            if options['operation'] in ('capture-attachment', 'read-attachment-file'):
                wire = attachment_command(self, actor, options)
                self.stdout.write(json.dumps({'schema_version': 1, 'result': wire, 'error': None}))
                return
            service = self.supplemental_service
            if service is None:
                service = build_supplemental_input_service()
            shared = dict(expected_project_revision=options.get('expected_project_revision'))
            if options['operation'] == 'list-attachments':
                result = service.list_attachments(
                    actor, options['project_id'], options['stage_id'],
                    evidence_capture_id=options['evidence_capture_id'], parent_stable_id=options['parent_id'],
                )
            elif options['operation'] == 'grant-attachment':
                result = service.grant_attachment(
                    actor, options['project_id'], options['stage_id'],
                    AttachmentGrantRequest(options['request_id'], options['evidence_capture_id'],
                                           options['parent_id'], options['attachment_id']), **shared,
                )
            elif options['operation'] == 'revoke-attachment':
                result = service.revoke_attachment(
                    actor, options['project_id'], options['grant_id'], request_id=options['request_id'],
                    expected_revision=options['expected_revision'], **shared,
                )
            elif options['operation'] == 'grant-linked-item':
                result = service.grant_linked_item(
                    actor, options['project_id'], options['stage_id'],
                    LinkedItemGrantRequest(
                        options['request_id'], options['evidence_capture_id'],
                        options['parent_id'], options['target_id'],
                    ), **shared,
                )
            elif options['operation'] == 'grant-summary-use':
                result = service.grant_summary_use(
                    actor, options['project_id'], options['stage_id'],
                    SummaryUseGrantRequest(
                        options['request_id'], options['grant_id'], options['expected_grant_revision'],
                        options['profile_revision'], options['profile_definition_sha256'],
                        options['model_provider'], options['model_name'],
                    ), **shared,
                )
            elif options['operation'] == 'revoke-summary-use':
                result = service.revoke_summary_use(
                    actor, options['project_id'], options['use_id'], request_id=options['request_id'],
                    expected_revision=options['expected_revision'], **shared,
                )
            else:
                result = service.revoke(
                    actor, options['project_id'], options['grant_id'],
                    request_id=options['request_id'], expected_revision=options['expected_revision'],
                    **shared,
                )
        except (ProjectError, ArchiveError, AccessError, ConnectionError) as error:
            raise _error(error.code, error.message) from None
        except (OSError, ValueError, TypeError, OverflowError):
            _syntax_error(None)
        if options['operation'] == 'list-attachments':
            wire = [{key: value for key, value in asdict(row).items() if key != 'content_uri'}
                    for row in result]
        else:
            wire = asdict(result)
            if options['operation'] in ('grant-attachment', 'revoke-attachment'):
                wire.pop('metadata')
        self.stdout.write(json.dumps({'schema_version': 1, 'result': wire, 'error': None}))
