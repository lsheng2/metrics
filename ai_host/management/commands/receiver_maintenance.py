"""Trusted local maintenance, not an automatic legacy-store enrollment path."""

import json
import math
import os
from pathlib import Path
import time

from django.core.management.base import BaseCommand, CommandError

from ai_base_runtime import RuntimeBusy, RuntimeFault
from ai_host.admission import RuntimeCandidateError, admit_runtime_candidate
from ai_host.host import MetricsHost
from ai_host.maintenance import wait_for_drained_work
from ai_host.local_runtime import require_runtime_cleanup
from ai_host.receiver_binding import ReceiverBindingError, authorize_receiver_transition, guarded_runtime
from ai_host.receiver_enrollment import enroll_receiver_binding, previous_configuration
from ai_host.settings import RUNTIME_START_SECONDS, TASK_EXECUTION_CEILING_SECONDS, build_runtime_settings
from project_management.app.api.task_runtime import LocalRuntimeCleanupError


class Command(BaseCommand):
    help = 'Enroll preserved prior receiver evidence or drain that exact receiver before promotion.'

    @staticmethod
    def _syntax_error(message):
        raise CommandError(json.dumps({
            'schema_version': 1, 'result': None,
            'error': {'code': 'RECEIVER_CONFIG_INVALID', 'message': 'Receiver maintenance refused.'},
        }), returncode=1)

    def create_parser(self, *args, **kwargs):
        parser = super().create_parser(*args, **kwargs)
        parser.allow_abbrev = False
        parser.error = self._syntax_error
        return parser

    def add_arguments(self, parser):
        commands = parser.add_subparsers(dest='operation', required=True)
        for operation in ('enroll', 'drain'):
            child = commands.add_parser(operation, allow_abbrev=False)
            child.error = self._syntax_error
            child.add_argument('--prior-launch', required=True, type=Path)
            child.add_argument('--prior-launch-sha256', required=True)
            if operation == 'enroll':
                child.add_argument('--prior-stop', required=True, type=Path)
                child.add_argument('--prior-stop-sha256', required=True)
                child.add_argument('--backup-root', required=True, type=Path)
            else:
                child.add_argument('--timeout-seconds', required=True, type=float)

    def handle(self, *args, **options):
        try:
            record = admit_runtime_candidate()
            host = MetricsHost()
            apps, launch = previous_configuration(
                host, options['prior_launch'], options['prior_launch_sha256'], runtime_version=record['version'],
            )
            if options['operation'] == 'enroll':
                binding = enroll_receiver_binding(
                    host, apps, launch, options['prior_launch_sha256'],
                    options['prior_stop'], options['prior_stop_sha256'], options['backup_root'],
                )
                result = {'state': binding['state'], 'generation': binding['generation']}
            else:
                seconds = options['timeout_seconds']
                if not math.isfinite(seconds) or not 0 < seconds <= TASK_EXECUTION_CEILING_SECONDS:
                    raise ReceiverBindingError('RECEIVER_DRAIN_INCOMPLETE')
                self._drain(host, apps, seconds)
                result = {'state': 'safe_transition'}
        except LocalRuntimeCleanupError:
            self.stdout.write(json.dumps({
                'schema_version': 1, 'result': None,
                'error': {'code': 'RUN_UNAVAILABLE', 'message': 'Receiver cleanup incomplete.'},
            }))
            self.stdout.flush()
            self.stderr.flush()
            os._exit(3)
        except (ReceiverBindingError, RuntimeBusy, RuntimeFault, RuntimeCandidateError, OSError) as error:
            code = ('RECEIVER_BINDING_BUSY' if isinstance(error, RuntimeBusy)
                    else getattr(error, 'code', 'RECEIVER_CONFIG_INVALID'))
            raise CommandError(json.dumps({
                'schema_version': 1, 'result': None, 'error': {'code': code, 'message': 'Receiver maintenance refused.'},
            }), returncode=1) from None
        self.stdout.write(json.dumps({'schema_version': 1, 'result': result, 'error': None}))

    def _drain(self, host, apps, seconds):
        deadline = time.monotonic() + seconds
        context = guarded_runtime(build_runtime_settings(), host, apps, start_timeout=RUNTIME_START_SECONDS)
        handle = None
        try:
            with context as handle:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ReceiverBindingError('RECEIVER_DRAIN_INCOMPLETE')
                handle.blocking.operations.pause_admission(timeout=remaining)
                if not wait_for_drained_work(handle.blocking.operations, None, deadline):
                    raise ReceiverBindingError('RECEIVER_DRAIN_INCOMPLETE')
                authorize_receiver_transition(handle, timeout=deadline - time.monotonic())
        finally:
            require_runtime_cleanup(context, handle)
