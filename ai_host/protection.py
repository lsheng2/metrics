"""Non-starting protection composition. No MetricsHost, SDK start or secret load."""
from contextlib import contextmanager
from datetime import UTC, datetime
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

import portalocker
import pywintypes

from project_management.app.api.protection import ProtectionError, ProtectionIdentity, build_protection_service
from ai_host.receiver_binding import _digest, _read


def _profiles_digest():
    from ai_host.package import METRICS_APP
    app = METRICS_APP
    profiles = sorted((app.app_id, profile.id, profile.version, profile.definition_digest)
                      for profile in app.task_profiles)
    return _digest(([app.app_id], profiles))


class StoppedProtectionSource:
    def __init__(self, root):
        self.root = Path(root)
        self.active = None

    @contextmanager
    def acquire(self, actor, project_id, deadline_at):
        # PM owns the Windows path capability; exposed through its public owner SPI.
        from project_management.app.api.protection import hold_source_directory
        if actor.subject != 'local_operator' or self.active is not None:
            raise ProtectionError('PROTECTION_NOT_AUTHORIZED')
        if deadline_at.tzinfo is None or datetime.now(UTC) >= deadline_at:
            raise ProtectionError('PROTECTION_DEADLINE_EXCEEDED')
        try:
            with hold_source_directory(self.root) as tree:
                # Existing binding only: neither enrollment nor mkdir is a stop proof.
                with tree.metadata('receiver-binding.lock'):
                    with portalocker.Lock(self.root / 'receiver-binding.lock', mode='r+b', timeout=0,
                                          flags=portalocker.LOCK_EX | portalocker.LOCK_NB):
                        with tree.open_read('receiver-binding.json') as marker:
                            original = marker.read(4096)
                            value = json.loads(original)
                            root_hash = _digest(str(self.root).casefold())
                            if (set(value) != {'schema_version', 'root_sha256', 'receiver_sha256',
                                              'profiles_sha256', 'epoch', 'generation', 'state'}
                                    or value['schema_version'] != 1
                                    or value['root_sha256'] != root_hash
                                    or type(value['epoch']) is not int or value['epoch'] < 1
                                    or value['profiles_sha256'] != _profiles_digest()
                                    or re.fullmatch('[a-f0-9]{32}', value['generation']) is None
                                    or re.fullmatch('[a-f0-9]{64}', value['receiver_sha256']) is None
                                    or value['state'] != 'safe_transition'):
                                raise ProtectionError('PROTECTION_NOT_QUIESCENT')
                            self.active = (marker, original, deadline_at)
                            try:
                                yield self
                                self.check()
                            finally:
                                self.active = None
        except portalocker.exceptions.LockException:
            raise ProtectionError('PROTECTION_BUSY') from None
        except (OSError, pywintypes.error, ValueError, TypeError, KeyError):
            raise ProtectionError('PROTECTION_NOT_QUIESCENT') from None

    def check(self):
        if self.active is None:
            raise ProtectionError('PROTECTION_NOT_QUIESCENT')
        marker, original, deadline = self.active
        if datetime.now(UTC) >= deadline:
            raise ProtectionError('PROTECTION_DEADLINE_EXCEEDED')
        if marker.read(4096) != original:
            raise ProtectionError('PROTECTION_SOURCE_CHANGED')

    @property
    def binding(self):
        self.check()
        return json.loads(self.active[1])


def build_default_protection_service(*, mode):
    from django.conf import settings
    if getattr(settings, 'METRICS_PROJECT_PROTECTION_ENABLED', False) is not True:
        raise ProtectionError('PROTECTION_DISABLED')
    if mode not in ('source', 'offline'):
        raise ProtectionError('PROTECTION_INVALID')
    control = Path(getattr(settings, 'METRICS_PROJECT_PROTECTION_CONTROL_ROOT', ''))
    if not control.is_absolute():
        raise ProtectionError('PROTECTION_OWNER_UNAVAILABLE')
    arguments = dict(project_api=None, archive=None, identity=None, quiescence=None,
                     control_root=control, owner_subject='local_operator')
    if mode == 'source':
        commit = getattr(settings, 'METRICS_PROJECT_PROTECTION_SOURCE_COMMIT', '')
        checkout = Path(__file__).resolve().parents[1]
        try:
            actual = subprocess.check_output(
                ['git', '--no-replace-objects', 'rev-parse', '--verify', 'HEAD'], cwd=checkout,
                timeout=5, stderr=subprocess.DEVNULL,
            ).decode('ascii').strip()
        except (OSError, subprocess.SubprocessError, UnicodeError):
            raise ProtectionError('PROTECTION_SOURCE_CHANGED') from None
        if type(commit) is not str or re.fullmatch('[a-f0-9]{40}', commit) is None or commit != actual:
            raise ProtectionError('PROTECTION_SOURCE_CHANGED')
        from django.db import connections
        from project_management.app.api.factories import build_project_api, build_capture_archive_service
        connection = connections['default']
        name = str(connection.settings_dict['NAME'])
        if connection.vendor != 'sqlite' or not Path(name).is_absolute() or not Path(name).is_file():
            raise ProtectionError('PROTECTION_SOURCE_UNAVAILABLE')
        api = build_project_api()
        archive = build_capture_archive_service(project_api=api)
        pin = json.loads((Path(__file__).parent / 'runtime_artifact.json').read_bytes())
        from importlib.metadata import version
        installed = version('ai-base-runtime')
        if installed != pin['version']:
            raise ProtectionError('PROTECTION_SOURCE_CHANGED')
        arguments.update(
            project_api=api, archive=archive,
            identity=ProtectionIdentity(commit, installed, _profiles_digest()),
            quiescence=StoppedProtectionSource(Path(settings.METRICS_STATE_DIR) / 'ai-base'),
        )
    return build_protection_service(**arguments)
