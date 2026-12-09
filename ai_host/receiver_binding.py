"""Fence recipient changes before runtime initialization can recover queued input."""

from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
from threading import RLock
import time
from urllib.parse import urlsplit
from uuid import uuid4

import portalocker


class ReceiverBindingError(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


_OWNERS = {}
_OWNERS_LOCK = RLock()
_BINDING = 'receiver-binding.json'
_LOCK = 'receiver-binding.lock'


def _digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                             ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def _identity(host, apps):
    try:
        model = host.config.model
        receiver = None
        if model is not None:
            if any(type(value) is not str or not value.strip()
                   or any(ord(char) < 32 for char in value)
                   for value in (model.provider, model.name, model.base_url)):
                raise ValueError
            parsed = urlsplit(model.base_url)
            if (parsed.scheme not in ('http', 'https') or not parsed.hostname
                    or parsed.username is not None or parsed.password is not None
                    or '?' in model.base_url or '#' in model.base_url):
                raise ValueError
            receiver = (model.provider, model.name, parsed.scheme, parsed.hostname.lower(),
                        parsed.port or (443 if parsed.scheme == 'https' else 80), parsed.path)
        profiles = []
        for app in apps:
            if type(app.app_id) is not str or not app.app_id:
                raise ValueError
            for profile in app.task_profiles:
                if (not profile.id or not profile.version
                        or not re.fullmatch('[a-f0-9]{64}', profile.definition_digest)):
                    raise ValueError
                profiles.append((app.app_id, profile.id, profile.version, profile.definition_digest))
        if len(profiles) != len(set(row[:3] for row in profiles)):
            raise ValueError
        return _digest(receiver), _digest((sorted(app.app_id for app in apps), sorted(profiles)))
    except (AttributeError, TypeError, ValueError):
        raise ReceiverBindingError('RECEIVER_CONFIG_INVALID') from None


def _plain(path):
    if path.is_symlink() or path.is_junction():
        raise ReceiverBindingError('RECEIVER_CONFIG_INVALID')


def _read(path, root_hash):
    try:
        if path.stat().st_size > 4096:
            raise ValueError
        value = json.loads(path.read_text(encoding='utf-8'))
        if (set(value) != {'schema_version', 'root_sha256', 'receiver_sha256', 'profiles_sha256',
                          'epoch', 'generation', 'state'}
                or value['schema_version'] != 1 or value['root_sha256'] != root_hash
                or type(value['epoch']) is not int or value['epoch'] < 1
                or value['state'] not in ('active_dirty', 'safe_transition')
                or not re.fullmatch('[a-f0-9]{32}', value['generation'])
                or any(not re.fullmatch('[a-f0-9]{64}', value[name])
                       for name in ('receiver_sha256', 'profiles_sha256'))):
            raise ValueError
        return value
    except (OSError, ValueError, TypeError):
        raise ReceiverBindingError('RECEIVER_CONFIG_INVALID') from None


def _write(path, value):
    temporary = path.with_name(f'.{_BINDING}.{uuid4().hex}.tmp')
    try:
        with temporary.open('xb') as stream:
            stream.write(json.dumps(value, sort_keys=True, separators=(',', ':')).encode())
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _inventory(handle, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise ReceiverBindingError('RECEIVER_DRAIN_INCOMPLETE')
    value = handle.blocking.operations.outstanding_work(timeout=remaining)
    if (value.task_run_ids or value.chat_run_ids or value.admissions_in_flight
            or value.pending_cleanup or value.exposed_run_ids or time.monotonic() >= deadline):
        raise ReceiverBindingError('RECEIVER_DRAIN_INCOMPLETE')


class _GuardedRuntime:
    def __init__(self, settings, host, apps, start_timeout, runtime_factory):
        self.settings, self.host, self.apps = settings, host, tuple(apps)
        self.start_timeout, self.factory = start_timeout, runtime_factory
        self.context = self.handle = self.lock = None
        self.record = self.path = None
        self.transition_deadline = None

    @property
    def startup_failure(self):
        return None if self.context is None else self.context.startup_failure

    def __enter__(self):
        if self.lock is not None or self.context is not None:
            raise ReceiverBindingError('RECEIVER_BINDING_BUSY')
        identity = _identity(self.host, self.apps)
        root = Path(self.host.config.state_dir).absolute()
        for part in (root, *root.parents):
            _plain(part)
        root.mkdir(parents=True, exist_ok=True)
        self.path = root / _BINDING
        _plain(self.path)
        _plain(root / _LOCK)
        lock = portalocker.Lock(root / _LOCK, mode='a+b', timeout=0,
                               flags=portalocker.LOCK_EX | portalocker.LOCK_NB)
        try:
            lock.acquire()
        except portalocker.exceptions.LockException:
            raise ReceiverBindingError('RECEIVER_BINDING_BUSY') from None
        self.lock = lock
        try:
            root_hash = _digest(str(root.resolve()).casefold() if os.name == 'nt' else str(root.resolve()))
            previous = _read(self.path, root_hash) if self.path.exists() else None
            if previous is None and any(item.name != _LOCK for item in root.iterdir()):
                raise ReceiverBindingError('RECEIVER_BINDING_UNBOUND')
            if (previous is not None
                    and identity != (previous['receiver_sha256'], previous['profiles_sha256'])
                    and previous['state'] != 'safe_transition'):
                raise ReceiverBindingError('RECEIVER_TRANSITION_REQUIRED')
            self.record = dict(schema_version=1, root_sha256=root_hash,
                               receiver_sha256=identity[0], profiles_sha256=identity[1],
                               epoch=1 if previous is None else previous['epoch'] + 1,
                               generation=uuid4().hex, state='active_dirty')
            _write(self.path, self.record)
            factory = self.factory
            if factory is None:
                from ai_base_runtime import start_blocking
                factory = start_blocking
            self.context = factory(self.settings, self.host, self.apps, start_timeout=self.start_timeout)
            self.handle = self.context.__enter__()
            with _OWNERS_LOCK:
                _OWNERS[id(self.handle)] = self
            return self.handle
        except BaseException:
            self.lock.release()
            self.lock = None
            raise

    def __exit__(self, exc_type, exc, traceback):
        proof_error = None
        try:
            if exc_type is None and self.transition_deadline is not None:
                try:
                    _inventory(self.handle, self.transition_deadline)
                except Exception as error:
                    proof_error = error
            suppressed = self.context.__exit__(exc_type, exc, traceback)
            if proof_error is not None:
                raise proof_error
            if exc_type is None and self.transition_deadline is not None:
                stopped = self.handle.stop_result
                if (stopped is None or stopped.completed is not True
                        or stopped.persistent_state_flushed is not True or stopped.unclosed_resources):
                    raise ReceiverBindingError('RECEIVER_STOP_UNCONFIRMED')
                if (_read(self.path, self.record['root_sha256']) != self.record
                        or _identity(self.host, self.apps) !=
                        (self.record['receiver_sha256'], self.record['profiles_sha256'])):
                    raise ReceiverBindingError('RECEIVER_CONFIG_INVALID')
                _write(self.path, {**self.record, 'state': 'safe_transition'})
            return suppressed
        finally:
            with _OWNERS_LOCK:
                if _OWNERS.get(id(self.handle)) is self:
                    del _OWNERS[id(self.handle)]
            self.lock.release()
            self.lock = None


def guarded_runtime(settings, host, apps, *, start_timeout, runtime_factory=None):
    return _GuardedRuntime(settings, host, apps, start_timeout, runtime_factory)


def authorize_receiver_transition(handle, *, timeout):
    with _OWNERS_LOCK:
        owner = _OWNERS.get(id(handle))
    if owner is None or owner.handle is not handle:
        raise ReceiverBindingError('RECEIVER_DRAIN_INCOMPLETE')
    owner.transition_deadline = None
    if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
        raise ReceiverBindingError('RECEIVER_DRAIN_INCOMPLETE')
    deadline = time.monotonic() + timeout
    handle.blocking.operations.pause_admission(timeout=timeout)
    _inventory(handle, deadline)
    owner.transition_deadline = deadline
