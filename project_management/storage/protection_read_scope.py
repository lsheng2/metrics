"""Private, expiring read authority installed only by a held protection owner."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from hashlib import sha256
import sqlite3
from threading import get_ident
from urllib.parse import parse_qs, unquote, urlsplit

from django.db import connections
from django.db.backends.sqlite3.base import DatabaseWrapper
import pywintypes

from project_management.app.domain.protection import ProtectionError
from project_management.storage.protection_native import NativeTree
from project_management.storage.readonly_catalog import is_readonly_catalog
from project_management.storage.read_port import using_read_port
from project_management.app.domain.captures import ArchiveError


_LIVE = ContextVar('project_protection_read_scope', default=None)


def _deny():
    raise ProtectionError('PROTECTION_NOT_AUTHORIZED')


def _declared_catalog(connection, expected):
    name = connection.settings_dict['NAME']
    if (connection.vendor != 'sqlite' or not isinstance(name, str)
            or connection.settings_dict.get('OPTIONS', {}).get('uri') is not True):
        _deny()
    uri = urlsplit(name)
    if uri.scheme != 'file' or uri.netloc or parse_qs(uri.query).get('mode') != ['ro']:
        _deny()
    value = unquote(uri.path)
    if len(value) >= 3 and value[0] == '/' and value[2] == ':':
        value = value[1:]
    if Path(value) != expected:
        _deny()


def _actual_catalog(connection, path, identity):
    _declared_catalog(connection, path)
    connection.ensure_connection()
    native = connection.connection
    if not isinstance(native, sqlite3.Connection):
        _deny()
    databases = native.execute('PRAGMA database_list').fetchall()
    if any(row[1] not in ('main', 'temp') for row in databases):
        _deny()
    if native.execute('SELECT 1 FROM sqlite_temp_master LIMIT 1').fetchone() is not None:
        _deny()
    main = [row for row in databases if row[1] == 'main']
    if len(main) != 1 or not main[0][2]:
        _deny()
    actual = Path(main[0][2])
    # The settings label is only a preflight; the opened SQLite main file is authoritative.
    with NativeTree(actual.parent) as tree, tree.metadata(actual.name) as opened:
        if opened.identity != identity:
            _deny()


@dataclass(slots=True)
class _ReadScope:
    actor: str
    project_id: str
    command_id: str
    control_root: Path
    root: Path
    identities: dict
    budget: object
    validate_owner: object
    receipt: object
    material: object
    request: dict
    catalog_metadata: dict
    archive_bytes: dict
    thread: int
    active: bool = False

    def check(self, actor, project_id, archive_root=None):
        if (not self.active or self.thread != get_ident() or actor.subject != self.actor
                or str(project_id) != self.project_id):
            _deny()
        self.budget.check()
        self.validate_owner()
        if archive_root is not None and Path(archive_root) != self.root / 'archive':
            _deny()
        with NativeTree(self.root) as tree:
            if tree.owner.identity != self.identities['target']:
                _deny()
            if tree._pin(self.root / 'archive').identity != self.identities['archive']:
                _deny()
        _actual_catalog(connections['default'], self.root / 'catalog.sqlite3', self.identities['catalog'])
        self.budget.check()


def current_scope():
    frame = _LIVE.get()
    return frame if frame is not None and frame.active and frame.thread == get_ident() else None


def require_scope(actor, project_id, archive_root=None):
    frame = current_scope()
    if frame is None:
        _deny()
    try:
        frame.check(actor, project_id, archive_root)
    except ProtectionError:
        raise
    except (OSError, pywintypes.error, sqlite3.Error, ValueError, TypeError, KeyError):
        _deny()
    return frame


class _ScopedFileReadPort:
    def __init__(self, scope, members):
        self.scope, self.members = scope, members

    def read(self, path, *, limit, expected_size):
        frame = self.scope
        if current_scope() is not frame:
            _deny()
        from project_management.app.domain.contracts import ProjectActor
        frame.check(ProjectActor(frame.actor), frame.project_id, frame.root / 'archive')
        try:
            key = path.relative_to(frame.root).as_posix()
        except ValueError:
            _deny()
        member = self.members.get(key)
        expected_hash = frame.material['member_sha256'].get(key)
        if member is None or expected_hash is None:
            _deny()
        member._validate(False)
        size = member.size
        if type(limit) is not int or limit < 0 or size > limit:
            raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
        if expected_size is not None and size != expected_size:
            raise ArchiveError('ARCHIVE_RAW_PAGE_INTEGRITY_FAILED')
        # Admission uses the held file's actual size, not a caller's estimate.
        # Once reserved, IO/hash failures and retrying stores never refund it.
        frame.budget.reserve_read(size)
        data = member.read(limit=size, check=frame.budget.check)
        if len(data) != size or sha256(data).hexdigest() != expected_hash:
            raise ArchiveError('ARCHIVE_RAW_PAGE_INTEGRITY_FAILED')
        frame.budget.check()
        return data


class _ScopedGit:
    def __init__(self, original, scope):
        self.original, self.scope = original, scope

    def __getattr__(self, name):
        return getattr(self.original, name)

    def run(self, args, **kwargs):
        if current_scope() is not self.scope:
            _deny()
        remaining = self.scope.budget.remaining()
        available = self.scope.budget.limits.max_bytes - self.scope.budget.bytes
        if available <= 0 or self.scope.budget.files >= self.scope.budget.limits.max_files:
            raise ProtectionError('PROTECTION_LIMIT_EXCEEDED')
        kwargs['output_limit'] = min(available, kwargs.get('output_limit') or self.original.output_limit)
        kwargs['timeout'] = min(remaining, kwargs.get('timeout') or remaining)
        result = self.original.run(args, **kwargs)
        self.scope.budget.charge(result.stdout + result.stderr)
        self.scope.budget.check()
        return result


def bound_read_repository(repository):
    frame = current_scope()
    if frame is not None:
        from project_management.app.domain.contracts import ProjectActor
        require_scope(ProjectActor(repository.owner_subject), repository.project.id, repository.root)
        repository.git = _ScopedGit(repository.git, frame)
    return repository


@contextmanager
def _install_scope(*, actor, project_id, command_id, control_root, root, identities,
                   budget, validate_owner, receipt, material, request, catalog_metadata, archive_bytes, read_members):
    if current_scope() is not None:
        _deny()
    validate_owner()
    previous = connections['default']
    settings = dict(ENGINE='django.db.backends.sqlite3', NAME=(root / 'catalog.sqlite3').as_uri() + '?mode=ro',
                    OPTIONS={'uri': True}, TIME_ZONE=None, AUTOCOMMIT=True, ATOMIC_REQUESTS=False,
                    CONN_MAX_AGE=0, CONN_HEALTH_CHECKS=False, USER='', PASSWORD='', HOST='', PORT='',
                    TEST={'NAME': None})
    isolated = DatabaseWrapper(settings, alias='default')
    frame = _ReadScope(actor.subject, str(project_id), command_id, control_root, root, identities, budget,
                       validate_owner, receipt, material, request, catalog_metadata, archive_bytes, get_ident())
    token = None
    connections['default'] = isolated
    try:
        _actual_catalog(isolated, root / 'catalog.sqlite3', identities['catalog'])
        isolated.connection.execute('PRAGMA query_only=ON')
        frame.active = True
        token = _LIVE.set(frame)
        frame.check(actor, project_id, root / 'archive')
        with using_read_port(_ScopedFileReadPort(frame, read_members)):
            yield frame
        frame.check(actor, project_id, root / 'archive')
    finally:
        frame.active = False
        if token is not None:
            _LIVE.reset(token)
        try:
            isolated.close()
        finally:
            connections['default'] = previous
