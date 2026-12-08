import base64
from datetime import UTC, datetime, timedelta
import json

from django.core.management.base import BaseCommand, CommandError, CommandParser

from project_management.app.api import ProjectActor, ProjectError
from project_management.app.api.capture_archive import ArchiveError
from project_management.app.api.history_import import HistoryImportSelection
from project_management.app.domain.capture_values import json_value
from project_management.container import build_history_import_service


def failure(code):
    return CommandError(json.dumps({
        'schema_version': 1, 'result': None, 'error': {'code': code},
    }), returncode=1)


def syntax_error(_message):
    raise failure('IMPORT_SOURCE_INVALID') from None


class Parser(CommandParser):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **{**kwargs, 'allow_abbrev': False})

    def error(self, message):
        syntax_error(message)


def projection(action, value):
    payload = json_value(value)
    if action == 'preview':
        return {key: payload[key] for key in (
            'schema_version', 'plan_id', 'plan_hash', 'project_id', 'stage_id', 'can_import',
            'verification', 'eligible_ids', 'rejected_ids', 'english_baseline_required_issue_ids',
            'created_at', 'expires_at',
        )}
    if action == 'item':
        result = {key: payload[key] for key in (
            'project_id', 'stage_id', 'import_id', 'item_id', 'verification', 'imported_at',
        )}
        result['files'] = [{k: row[k] for k in ('file_id', 'sha256', 'size_bytes', 'content_type', 'role')}
                           for row in payload['files']]
        return result
    return payload


class Command(BaseCommand):
    help = 'Preview, import and inspect explicitly bound historical audit material.'

    def __init__(self, *args, history_service=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.history_service = history_service

    def create_parser(self, *args, **kwargs):
        parser = super().create_parser(*args, **kwargs)
        parser.allow_abbrev = False
        parser.error = syntax_error
        return parser

    def add_arguments(self, parser):
        commands = parser.add_subparsers(dest='operation', required=True, parser_class=Parser)
        for action in ('preview', 'apply', 'list', 'get', 'item', 'read-file'):
            command = commands.add_parser(action)
            for name in ('project-id', 'stage-id'):
                command.add_argument('--' + name, required=True)
            if action == 'preview':
                for name in ('source-id', 'source-commit'):
                    command.add_argument('--' + name, required=True)
                command.add_argument('--capture-id', action='append', required=True)
                command.add_argument('--expected-project-revision', required=True, type=int)
            elif action == 'apply':
                for name in ('plan-id', 'plan-hash', 'request-id'):
                    command.add_argument('--' + name, required=True)
            elif action == 'list':
                command.add_argument('--limit', type=int, default=50)
                command.add_argument('--after')
            else:
                command.add_argument('--import-id', required=True)
                if action in ('item', 'read-file'):
                    command.add_argument('--item-id' if action == 'item' else '--file-id', required=True)

    def handle(self, *args, **options):
        action = options['operation']
        try:
            owner = self.history_service or build_history_import_service()
            scope = (ProjectActor('local_operator'), options['project_id'], options['stage_id'])
            if action == 'preview':
                result = owner.preview(
                    *scope, HistoryImportSelection(options['source_id'], options['source_commit'],
                                                   tuple(options['capture_id'])),
                    expected_project_revision=options['expected_project_revision'],
                )
            elif action == 'apply':
                result = owner.apply(
                    *scope, options['plan_id'], expected_plan_hash=options['plan_hash'],
                    request_id=options['request_id'], deadline_at=datetime.now(UTC) + timedelta(seconds=120),
                )
            elif action == 'list':
                result = owner.list(*scope, limit=options['limit'], after=options['after'])
            elif action == 'get':
                result = owner.get(*scope, options['import_id'])
            elif action == 'item':
                result = owner.item(*scope, options['import_id'], options['item_id'])
            else:
                raw = owner.read_file(*scope, options['import_id'], options['file_id'])
                result = {'base64': base64.b64encode(raw).decode('ascii')}
        except (ProjectError, ArchiveError) as error:
            raise failure(error.code) from None
        except (OSError, ValueError, TypeError, KeyError):
            raise failure('IMPORT_SOURCE_INVALID') from None
        self.stdout.write(json.dumps({
            'schema_version': 1, 'result': projection(action, result), 'error': None,
        }, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False))
