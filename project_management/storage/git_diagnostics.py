from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field
from functools import lru_cache
import hashlib
import json
import logging
from pathlib import Path
import sys
from typing import NoReturn
from uuid import uuid4

from project_management.app.domain.captures import ArchiveError


_LOGGER = logging.getLogger(__name__)
_VIEW = ContextVar('archive_git_read_view', default=None)
_OPERATIONS = frozenset({
    'init', 'config', 'rev-parse', 'log', 'cat-file', 'hash-object', 'commit-tree',
    'update-index', 'update-ref', 'read-tree', 'write-tree', 'ls-tree', 'status',
    'diff', 'show', 'for-each-ref', 'check-attr', '--version',
})


@dataclass(frozen=True, slots=True)
class ReadBudget:
    correlation_id: str
    initial_budget_seconds: float
    remaining_seconds: float


@contextmanager
def read_budget(value):
    token = _VIEW.set(value)
    try:
        yield
    finally:
        _VIEW.reset(token)


@dataclass(slots=True)
class PipeState:
    started: bool = False
    finished: bool = False
    io_failed: bool = False
    close_failed: bool = False
    limit_exceeded: bool = False
    alive: bool = False


@dataclass(slots=True)
class GitEvidence:
    operation: str
    budget_seconds: float
    correlation_id: str = field(default_factory=lambda: uuid4().hex)
    view: ReadBudget | None = field(default_factory=_VIEW.get)
    pid: int | None = None
    returncode: int | None = None
    creation_flags: int = 0
    spawn_seconds: float = 0
    wait_seconds: float = 0
    process_cleanup_seconds: float = 0
    pipe_join_seconds: float = 0
    failures: list[str] = field(default_factory=list)
    pipes: dict[str, PipeState] = field(default_factory=lambda: {
        name: PipeState() for name in ('stdin', 'stdout', 'stderr')
    })


def operation_category(arguments):
    return arguments[0] if arguments and arguments[0] in _OPERATIONS else 'other'


@lru_cache(maxsize=32)
def _digest(path, modified, size):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _identity(path):
    if path is None:
        return {'status': 'unavailable'}
    try:
        location = Path(path)
        stat = location.stat()
        return {'sha256': _digest(str(location), stat.st_mtime_ns, stat.st_size)}
    except OSError as error:
        return {'status': 'unavailable', 'errno': error.errno}


def fail(evidence: GitEvidence, executable, code='ARCHIVE_STORAGE_UNAVAILABLE') -> NoReturn:
    record = asdict(evidence)
    record.update(
        source_identity={name: _identity(Path(__file__).with_name(name))
                         for name in ('git.py', 'git_diagnostics.py', 'archive_read_view.py')},
        interpreter_identity={
            'implementation': sys.implementation.name, 'version': list(sys.version_info[:3]),
            'executable': _identity(sys.executable),
        },
        binary_identity=_identity(executable),
        process_tree='not_sampled',
    )
    payload = 'archive_git_failure ' + json.dumps(record, sort_keys=True, separators=(',', ':'))
    error = ArchiveError(code)
    error.add_note(payload)
    try:
        # Standard handlers may format the active exception themselves on sink failure.
        raise error from None
    except ArchiveError:
        try:
            _LOGGER.error('%s', payload)
        except Exception:
            # Isolate only the logging call; keep its failure explicit, not successful.
            # BaseException process interruptions still propagate.
            error.add_note('archive_git_diagnostics_emission_failed')
        raise
