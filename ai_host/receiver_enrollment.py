"""Explicit, pinned prior-owner evidence; never infer old identity from current settings."""

from dataclasses import fields, replace
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
from uuid import UUID, uuid4

import portalocker
from ai_base_runtime import StopResult
from ai_base_runtime.apps import TaskProfile

from ai_host.package import METRICS_APP
from ai_host.receiver_binding import ReceiverBindingError, _digest, _identity, _plain, _write
from project_management.app.api.ai_profiles import load_task_profile
from project_management.app.api.summary_analysis import AnalysisError

_CONTROL = {'receiver-binding.lock', 'receiver-binding.json', 'receiver-enrollment.json'}


def _invalid():
    raise ReceiverBindingError('RECEIVER_CONFIG_INVALID')


def _path(path):
    path = Path(path)
    if not path.is_absolute():
        _invalid()
    for part in (path, *path.parents):
        _plain(part)
    return path


def _root_hash(root):
    value = str(root.resolve())
    return _digest(value.casefold() if os.name == 'nt' else value)


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        _invalid()
    return result


def _proof(path, digest):
    try:
        path = _path(path)
        if not re.fullmatch('[a-f0-9]{64}', digest) or path.stat().st_size > 131072:
            _invalid()
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != digest:
            _invalid()
        return json.loads(raw, object_pairs_hook=_unique)
    except (OSError, ValueError, TypeError):
        _invalid()


def inventory(root):
    """Bounded whole-file inventory of a stopped SDK store or its independent backup."""
    root = _path(root)
    if not root.is_dir():
        _invalid()
    result, total = {}, 0
    for parent, directories, names in os.walk(root, followlinks=False):
        for name in directories:
            _plain(Path(parent) / name)
        for name in sorted(names):
            path = Path(parent) / name
            if path.parent == root and name in _CONTROL:
                continue
            _plain(path)
            size = path.stat().st_size
            total += size
            if not path.is_file() or len(result) >= 256 or total > 512 * 1024**2:
                _invalid()
            digest, read = sha256(), 0
            with path.open('rb') as stream:
                while chunk := stream.read(1024 * 1024):
                    read += len(chunk)
                    if read > size:
                        _invalid()
                    digest.update(chunk)
            if read != size:
                _invalid()
            result[path.relative_to(root).as_posix()] = {'bytes': size, 'sha256': digest.hexdigest()}
    if not result:
        _invalid()
    return result


def previous_configuration(host, launch_path, launch_sha256, *, runtime_version):
    value = _proof(launch_path, launch_sha256)
    try:
        if (set(value) != {'schema_version', 'kind', 'app_id', 'launch_id', 'root_sha256',
                          'receiver_sha256', 'profiles_sha256', 'runtime_version', 'profiles'}
                or type(value['schema_version']) is not int or value['schema_version'] != 1
                or value['kind'] != 'metrics.receiver.prior-launch'
                or value['app_id'] != 'metrics' or value['runtime_version'] != runtime_version
                or value['root_sha256'] != _root_hash(_path(host.config.state_dir))):
            _invalid()
        UUID(value['launch_id'])
        profiles = []
        for row in value['profiles']:
            if set(row) != {'id', 'version', 'definition_sha256'}:
                _invalid()
            profile = load_task_profile(row['id'], version=row['version'],
                                        definition_sha256=row['definition_sha256'])
            profiles.append(TaskProfile(
                id=profile.id, version=profile.version, definition_digest=profile.definition_sha256,
                instructions=profile.instructions, input_schema=profile.input_schema,
                output_schema=profile.output_schema, limits=profile.limits,
            ))
        if (len(profiles) != len(METRICS_APP.task_profiles)
                or {p.id for p in profiles} != {p.id for p in METRICS_APP.task_profiles}):
            _invalid()
        apps = (replace(METRICS_APP, task_profiles=tuple(profiles)),)
        if _identity(host, apps) != (value['receiver_sha256'], value['profiles_sha256']):
            _invalid()
        return apps, value
    except (KeyError, ValueError, TypeError, AnalysisError):
        _invalid()


def enroll_receiver_binding(host, apps, launch, launch_sha256, stop_path, stop_sha256, backup_root):
    stop = _proof(stop_path, stop_sha256)
    root, backup = _path(host.config.state_dir), _path(backup_root)
    try:
        if (backup.resolve().is_relative_to(root.resolve()) or root.resolve().is_relative_to(backup.resolve())
                or set(stop) != {'schema_version', 'kind', 'launch_id', 'launch_sha256', 'root_sha256',
                                 'stop_result', 'inventory'}
                or type(stop['schema_version']) is not int or stop['schema_version'] != 1
                or stop['kind'] != 'metrics.receiver.prior-stop'
                or stop['launch_id'] != launch['launch_id'] or stop['launch_sha256'] != launch_sha256
                or stop['root_sha256'] != launch['root_sha256'] or stop['root_sha256'] != _root_hash(root)
                or _identity(host, apps) != (launch['receiver_sha256'], launch['profiles_sha256'])):
            _invalid()
        result = stop['stop_result']
        if (set(result) != {f.name for f in fields(StopResult)} or result['completed'] is not True
                or result['persistent_state_flushed'] is not True or result['timed_out'] is not False
                or result['unclosed_resources'] != [] or result['error_codes'] != []
                or not isinstance(result['unfinished_run_ids'], list)
                or type(result['elapsed_seconds']) not in (int, float)
                or not math.isfinite(result['elapsed_seconds']) or result['elapsed_seconds'] < 0):
            _invalid()
        if not root.is_dir():
            _invalid()
        _plain(root / 'receiver-binding.lock')
        with portalocker.Lock(root / 'receiver-binding.lock', mode='a+b', timeout=0,
                              flags=portalocker.LOCK_EX | portalocker.LOCK_NB):
            for name in ('receiver-binding.json', 'receiver-enrollment.json'):
                _plain(root / name)
                if (root / name).exists():
                    _invalid()
            observed = inventory(root)
            if observed != stop['inventory'] or inventory(backup) != observed:
                _invalid()
            if any((root / path).samefile(backup / path) for path in observed):
                _invalid()
            record = {
                'schema_version': 1, 'root_sha256': launch['root_sha256'],
                'receiver_sha256': launch['receiver_sha256'], 'profiles_sha256': launch['profiles_sha256'],
                'epoch': 1, 'generation': uuid4().hex, 'state': 'active_dirty',
            }
            # Enrollment cannot start recovery or authorize a receiver/profile change.
            _write(root / 'receiver-binding.json', record)
            _write(root / 'receiver-enrollment.json', {
                'schema_version': 1, 'binding_generation': record['generation'],
                'prior_launch_sha256': launch_sha256, 'prior_stop_sha256': stop_sha256,
                'backup_inventory_sha256': _digest(observed),
            })
            return record
    except portalocker.exceptions.LockException:
        raise ReceiverBindingError('RECEIVER_BINDING_BUSY') from None
    except (KeyError, ValueError, TypeError, OSError):
        _invalid()
