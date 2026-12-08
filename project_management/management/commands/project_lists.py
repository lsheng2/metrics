from dataclasses import asdict, replace
from datetime import datetime, timedelta
import json
from uuid import uuid4

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.core.serializers.json import DjangoJSONEncoder

from bug_metrics.app.api.provider_connections import create_provider_connection_resolver
from bug_metrics.app.api.provider_profile_registry import ProjectProviderProfileRegistry
from project_management.app.api import ProjectActor, ProjectError
from project_management.app.api.provider_lists import (
    ProjectListInputService, WorkbookSelection, build_project_list_input_service,
)
from project_management.app.api.spreadsheet import SpreadsheetBounds, SpreadsheetError
from project_management.management._list_file import load_local_bytes
from provider_sync.app.api.access_contracts import AccessError, CaptureLimits, ProviderRequestContext


def _error(code, message):
    return CommandError(json.dumps({
        'schema_version': 1, 'result': None, 'error': {'code': code, 'message': message},
    }), returncode=1)


def _syntax_error(message):
    # argparse messages may contain a source path or an unknown secret-bearing flag.
    error = ProjectError('INVALID_SELECTION')
    raise _error(error.code, error.message) from None


class _Parser(CommandParser):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **{**kwargs, 'allow_abbrev': False})

    def error(self, message):
        _syntax_error(message)


class Command(BaseCommand):
    help = 'Inspect, preview and confirm an immutable list from a local workbook.'

    def __init__(self, *args, list_service: ProjectListInputService | None = None,
                 limits: CaptureLimits = CaptureLimits(), **kwargs):
        super().__init__(*args, **kwargs)
        self.list_service = list_service
        self.limits = limits

    def create_parser(self, *args, **kwargs):
        parser = super().create_parser(*args, **kwargs)
        parser.allow_abbrev = False
        parser.error = _syntax_error
        return parser

    def add_arguments(self, parser):
        commands = parser.add_subparsers(dest='operation', required=True, parser_class=_Parser)
        for name in ('inspect', 'preview', 'confirm-stage'):
            command = commands.add_parser(name)
            for flag in ('project-id', 'profile-id', 'file'):
                command.add_argument('--' + flag, required=True)
            for flag in ('max-requests', 'max-download-bytes', 'max-response-bytes', 'max-items'):
                command.add_argument('--' + flag, type=int)
            if name == 'inspect':
                continue
            command.add_argument('--sheet', required=True)
            command.add_argument('--column', required=True)
            command.add_argument('--first-row', type=int, default=1)
            command.add_argument('--source-sha256', required=name == 'confirm-stage')
            command.add_argument('--online-resolve', action='store_true')
            command.add_argument('--deadline-at')
            if name == 'confirm-stage':
                for flag in ('key', 'name', 'approval-hash'):
                    command.add_argument('--' + flag, required=True)

    def handle(self, *args, **options):
        try:
            result = self._execute(options)
        except (ProjectError, AccessError) as error:
            raise _error(error.code, error.message) from None
        except SpreadsheetError as error:
            raise _error(error.code, 'Workbook input could not be verified.') from None
        except (OSError, ValueError, TypeError, OverflowError):
            _syntax_error(None)
        self.stdout.write(json.dumps({
            'schema_version': 1, 'result': asdict(result), 'error': None,
        }, cls=DjangoJSONEncoder))

    def _lower_limits(self, options):
        changes = {}
        for option, field in (
            ('max_requests', 'max_requests'), ('max_download_bytes', 'max_download_bytes'),
            ('max_response_bytes', 'max_response_bytes'), ('max_items', 'max_members'),
        ):
            value = options.get(option)
            if value is not None:
                if type(value) is not int or not 0 < value <= getattr(self.limits, field):
                    raise ProjectError('INVALID_SELECTION')
                changes[field] = value
        return replace(self.limits, **changes)

    def _context(self, actor, options, limits):
        online, deadline = options.get('online_resolve', False), options.get('deadline_at')
        if online != bool(deadline):
            raise ProjectError('INVALID_SELECTION')
        if not online:
            return None
        parsed = datetime.fromisoformat(deadline)
        if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
            raise ProjectError('INVALID_SELECTION')
        # Parse syntax here; the public service admits new-source access after replay.
        return ProviderRequestContext(actor, options['project_id'], str(uuid4()), parsed, limits)

    def _execute(self, options):
        actor = ProjectActor('local_operator')
        limits = self._lower_limits(options)
        context = self._context(actor, options, limits)
        service = self.list_service
        if service is None:
            service = build_project_list_input_service(
                registry_loader=ProjectProviderProfileRegistry.load_default,
                resolver_factory=lambda registry: create_provider_connection_resolver(
                    profile_registry=registry),
            )
        bounds = SpreadsheetBounds()

        def load_bytes():
            return load_local_bytes(options['file'], max_bytes=bounds.input_bytes)

        args = (actor, options['project_id'], options['profile_id'], load_bytes)
        if options['operation'] == 'inspect':
            return service.inspect_workbook(*args, bounds=bounds)
        selection = WorkbookSelection(options['sheet'], options['column'], options['first_row'])
        shared = dict(selection=selection, online_resolution=context,
                      bounds=bounds, max_items=limits.max_members)
        if options['operation'] == 'preview':
            return service.preview_spreadsheet_list(
                *args, source_sha256=options['source_sha256'], **shared)
        return service.confirm_spreadsheet_stage(
            actor, options['project_id'], key=options['key'], name=options['name'],
            profile_id=options['profile_id'], load_bytes=load_bytes,
            expected_source_sha256=options['source_sha256'],
            expected_approval_hash=options['approval_hash'], **shared)
