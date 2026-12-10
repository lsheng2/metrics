"""Manual, default-disabled local protection; restore remains inactive custody."""
import json
from pathlib import Path

import pywintypes
from django.core.management.base import BaseCommand, CommandError

from ai_host.protection import build_default_protection_service
from project_management.app.api import ProjectActor
from project_management.app.api.protection import ProtectionError, ProtectionLimits


class Command(BaseCommand):
    help = 'Owned project backup, inactive restore and nondeleting retention preview; no runtime start.'
    requires_system_checks = []
    requires_migrations_checks = False

    @staticmethod
    def _syntax_error(message):
        raise CommandError(json.dumps({
            'schema_version': 1, 'result': None, 'error': {'code': 'PROTECTION_INVALID'},
        }))

    def create_parser(self, *args, **kwargs):
        parser = super().create_parser(*args, **kwargs)
        parser.allow_abbrev = False
        parser.error = self._syntax_error
        return parser

    def add_arguments(self, parser):
        children = parser.add_subparsers(dest='action', required=True)
        for name in ('preview', 'approve', 'backup', 'verify', 'status', 'restore', 'retention-preview'):
            child = children.add_parser(name, allow_abbrev=False)
            child.error = self._syntax_error
            child.add_argument('--project', required=True)
            if name in ('preview', 'approve'):
                child.add_argument('--target', type=Path, required=True)
                child.add_argument('--purpose', choices=('backup', 'restore'), required=True)
                child.add_argument('--backup-command')
                if name == 'approve':
                    child.add_argument('--preview-hash', required=True)
            if name in ('backup', 'restore', 'status'):
                child.add_argument('--command-id', required=True)
            if name in ('backup', 'restore'):
                child.add_argument('--approval-hash', required=True)
                child.add_argument('--max-bytes', type=int, required=True)
                child.add_argument('--max-files', type=int, required=True)
                child.add_argument('--timeout-seconds', type=int, required=True)
            if name in ('verify', 'restore', 'retention-preview'):
                child.add_argument('--backup-command', required=True)

    def handle(self, *args, **options):
        try:
            action, project = options['action'], options['project']
            source = action == 'backup' or (
                action in ('preview', 'approve') and options['purpose'] == 'backup')
            service = build_default_protection_service(mode='source' if source else 'offline')
            actor = ProjectActor('local_operator')
            if action in ('preview', 'approve'):
                preview = service.preview_target(actor, project, path=options['target'],
                                                 purpose=options['purpose'],
                                                 backup_command_id=options.get('backup_command'))
                result = preview if action == 'preview' else service.approve_target(
                    actor, project, preview=preview, expected_hash=options['preview_hash'])
            elif action in ('backup', 'restore'):
                approval = service.resolve_approval(actor, project, approval_hash=options['approval_hash'],
                                                    purpose=action)
                bounds = ProtectionLimits(options['max_bytes'], options['max_files'], options['timeout_seconds'])
                arguments = dict(command_id=options['command_id'], approval=approval, limits=bounds)
                if action == 'restore':
                    arguments['receipt'] = service.status(actor, project, command_id=options['backup_command'])
                result = getattr(service, action)(actor, project, **arguments)
            elif action == 'status':
                result = service.status(actor, project, command_id=options['command_id'])
            else:
                receipt = service.status(actor, project, command_id=options['backup_command'])
                result = (service.retention_preview(actor, project, receipt=receipt) if action == 'retention-preview'
                          else service.verify(actor, project, receipt=receipt))
            self.stdout.write(json.dumps({'schema_version': 1, 'result': service.encode(result), 'error': None}))
        except (ProtectionError, OSError, pywintypes.error, ValueError, TypeError, KeyError) as error:
            code = error.code if isinstance(error, ProtectionError) else 'PROTECTION_UNAVAILABLE'
            raise CommandError(json.dumps({'schema_version': 1, 'result': None, 'error': {'code': code}})) from None
