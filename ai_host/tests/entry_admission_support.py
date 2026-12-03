"""Synthetic OS/bootstrap observations; never evidence for the installed profile."""
from copy import deepcopy
from importlib import import_module
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace


ENTRY = Path(__file__).resolve().parents[2] / 'manage.py'
PROFILE = {
    'schema_version': 1,
    'profile_id': 'windows-isolated-serve-v1',
    'platform': 'win32',
    'python_version': [3, 13, 10],
    'executable_sha256': '1' * 64,
    'bootstrap_files': {
        'pyvenv.cfg': '2' * 64,
        'site-packages/pywin32.pth': '3' * 64,
        'site-packages/win32/lib/pywin32_bootstrap.py': '4' * 64,
    },
    'entry_files': {str(ENTRY): '5' * 64},
}
FACTS = {
    'platform': 'win32',
    'python_version': [3, 13, 10],
    'executable_sha256': '1' * 64,
    'isolated': True,
    'ignore_environment': True,
    'no_user_site': True,
    'safe_path': True,
    'bootstrap_files': deepcopy(PROFILE['bootstrap_files']),
    'bootstrap_complete': True,
    'customization_modules': [],
    'entry_file': str(ENTRY),
    'entry_sha256': '5' * 64,
    'original_entry_file': str(ENTRY),
    'invocation': 'direct-file',
    'phase': 'entry-prelude',
}


def wire_admission(monkeypatch):
    def forbidden_process_action(*args, **kwargs):
        raise AssertionError('Entry policy tests must not launch or exit a native process')

    monkeypatch.setattr(subprocess, 'Popen', forbidden_process_action)
    for name in ('_exit', 'execv', 'execve', 'spawnv', 'spawnve', 'startfile'):
        if hasattr(os, name):
            monkeypatch.setattr(os, name, forbidden_process_action)
    subject = import_module('ai_host.entry_admission')
    verifier = import_module('service_lifecycle_engine._host_entry')
    native = import_module('service_lifecycle_engine._owned_win32')
    monkeypatch.setattr(native, '_kernel', lambda: SimpleNamespace(
        SetConsoleCtrlHandler=lambda callback, ignore: True,
    ))
    profile, facts = deepcopy(PROFILE), deepcopy(FACTS)
    events = []
    observer = object()

    def read_profile(entry_file):
        assert Path(entry_file) == ENTRY
        return deepcopy(profile)

    def read_facts(entry_file):
        assert Path(entry_file) == ENTRY
        return deepcopy(facts)

    def enter_observer(verified_entry):
        events.append('observer-created')
        return observer

    monkeypatch.setattr(subject, '_admitted_entry', None)
    monkeypatch.setattr(verifier, '_admission_state', 'new')
    monkeypatch.setattr(verifier, '_read_entry_profile', read_profile)
    monkeypatch.setattr(verifier, '_read_current_entry_facts', read_facts)
    monkeypatch.setattr(verifier, '_enter_host_observer', enter_observer)
    return SimpleNamespace(
        subject=subject, verifier=verifier, profile=profile, facts=facts, events=events, observer=observer,
    )
