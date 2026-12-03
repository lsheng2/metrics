"""Frozen entry-policy candidates, not bootstrap or Windows native qualification."""
from pathlib import Path
import runpy
import sys

import pytest

from ai_host.tests.entry_admission_support import ENTRY, wire_admission


pending = pytest.mark.xfail(reason='OWN-13 entry admission is not implemented')


@pending
@pytest.mark.parametrize('flag', [
    'isolated', 'ignore_environment', 'no_user_site', 'safe_path',
])
def test_nonisolated_start_is_refused_before_observer_creation(monkeypatch, flag):
    harness = wire_admission(monkeypatch)
    harness.facts[flag] = False
    with pytest.raises(harness.subject.EntryAdmissionError) as refused:
        harness.subject.admit_current_entry(ENTRY)
    assert refused.value.code == 'entry_not_isolated'
    assert harness.events == []


@pending
@pytest.mark.parametrize('drift', [
    'platform', 'python-version', 'executable', 'extra-pth', 'changed-pth',
    'missing-bootstrap', 'entry-bytes', 'unlisted-entry',
])
def test_bound_profile_drift_is_not_self_admitted(monkeypatch, drift):
    harness = wire_admission(monkeypatch)
    facts = harness.facts
    if drift == 'platform':
        facts['platform'] = 'linux'
    elif drift == 'python-version':
        facts['python_version'] = [3, 13, 7]
    elif drift == 'executable':
        facts['executable_sha256'] = '6' * 64
    elif drift == 'extra-pth':
        facts['bootstrap_files']['site-packages/extra.pth'] = '7' * 64
    elif drift == 'changed-pth':
        facts['bootstrap_files']['site-packages/pywin32.pth'] = '7' * 64
    elif drift == 'missing-bootstrap':
        del facts['bootstrap_files']['site-packages/win32/lib/pywin32_bootstrap.py']
    elif drift == 'entry-bytes':
        facts['entry_sha256'] = '8' * 64
    else:
        harness.profile['entry_files'] = {str(ENTRY.parent / 'other.py'): '5' * 64}
    with pytest.raises(harness.subject.EntryAdmissionError) as refused:
        harness.subject.admit_current_entry(ENTRY)
    assert refused.value.code == 'entry_profile_mismatch'
    assert harness.events == []


@pending
@pytest.mark.parametrize('unknown', ['incomplete', 'truthy-string', 'sitecustomize', 'usercustomize'])
def test_isolation_does_not_excuse_unverified_bootstrap(monkeypatch, unknown):
    harness = wire_admission(monkeypatch)
    if unknown == 'incomplete':
        harness.facts['bootstrap_complete'] = False
    elif unknown == 'truthy-string':
        harness.facts['bootstrap_complete'] = 'yes'
    else:
        harness.facts['customization_modules'] = [unknown]
    with pytest.raises(harness.subject.EntryAdmissionError) as refused:
        harness.subject.admit_current_entry(ENTRY)
    assert refused.value.code == 'entry_bootstrap_unknown'
    assert harness.events == []


@pending
@pytest.mark.parametrize('mode,code', [
    ('late', 'entry_not_fresh'),
    ('embedded', 'entry_not_direct'),
    ('different-original-entry', 'entry_not_direct'),
])
def test_late_or_embedded_calls_cannot_mint_entry_coverage(monkeypatch, mode, code):
    harness = wire_admission(monkeypatch)
    if mode == 'late':
        harness.facts['phase'] = 'application'
    elif mode == 'embedded':
        harness.facts['invocation'] = 'embedded'
    else:
        harness.facts['original_entry_file'] = str(ENTRY.parent / 'other.py')
    with pytest.raises(harness.subject.EntryAdmissionError) as refused:
        harness.subject.admit_current_entry(ENTRY)
    assert refused.value.code == code
    assert harness.events == []


@pending
@pytest.mark.parametrize('failure', ['absent', 'unreadable', 'empty', 'unsupported'])
def test_missing_profile_cannot_be_generated_from_current_facts(monkeypatch, failure):
    harness = wire_admission(monkeypatch)
    if failure == 'empty':
        harness.profile.clear()
    elif failure == 'unsupported':
        harness.profile['profile_id'] = 'unapproved-profile'
    else:
        def unavailable(entry_file):
            error = FileNotFoundError if failure == 'absent' else PermissionError
            raise error('synthetic profile unavailable')
        monkeypatch.setattr(harness.verifier, '_read_entry_profile', unavailable)
    with pytest.raises(harness.subject.EntryAdmissionError) as refused:
        harness.subject.admit_current_entry(ENTRY)
    assert refused.value.code == (
        'entry_profile_invalid' if failure in {'empty', 'unsupported'} else 'entry_profile_unavailable'
    )
    assert harness.events == []


@pending
def test_caller_assertion_is_not_an_entry_proof(monkeypatch):
    harness = wire_admission(monkeypatch)
    with pytest.raises(TypeError):
        harness.subject.admit_current_entry(ENTRY, no_children=True)
    assert harness.events == []


@pending
def test_unreadable_startup_facts_are_not_empty_success(monkeypatch):
    harness = wire_admission(monkeypatch)

    def unreadable(entry_file):
        raise PermissionError('synthetic bootstrap observation denied')

    monkeypatch.setattr(harness.verifier, '_read_current_entry_facts', unreadable)
    with pytest.raises(harness.subject.EntryAdmissionError) as refused:
        harness.subject.admit_current_entry(ENTRY)
    assert refused.value.code == 'entry_bootstrap_unknown'
    assert harness.events == []


@pending
def test_eligible_entry_admits_once_and_reuses_original_scope(monkeypatch):
    harness = wire_admission(monkeypatch)
    first = harness.subject.admit_current_entry(ENTRY)
    harness.facts['phase'] = 'application'
    second = harness.subject.admit_current_entry(ENTRY)
    assert first is harness.observer
    assert second is first
    assert harness.events == ['observer-created']


@pending
def test_existing_scope_does_not_admit_a_different_entry(monkeypatch):
    harness = wire_admission(monkeypatch)
    original = harness.subject.admit_current_entry(ENTRY)
    with pytest.raises(harness.subject.EntryAdmissionError) as refused:
        harness.subject.admit_current_entry(ENTRY.parent / 'other.py')
    assert refused.value.code == 'entry_identity_changed'
    assert original is harness.observer
    assert harness.events == ['observer-created']


@pending
def test_failed_native_admission_has_no_fallback(monkeypatch):
    harness = wire_admission(monkeypatch)
    fault = PermissionError('synthetic native admission denied')

    def refuse(verified_entry):
        harness.events.append('admission-attempt')
        raise fault

    monkeypatch.setattr(harness.verifier, '_enter_host_observer', refuse)
    with pytest.raises(harness.subject.EntryAdmissionError) as refused:
        harness.subject.admit_current_entry(ENTRY)
    assert refused.value.code == 'entry_observation_failed'
    assert refused.value.__cause__ is fault
    assert harness.events == ['admission-attempt']


def manage_module():
    return runpy.run_path(str(ENTRY), run_name='ownership_contract_import')


@pending
def test_manage_refusal_precedes_django_import_and_has_no_dispatch(monkeypatch):
    from ai_host import exit_inventory
    from django.core import management

    harness = wire_admission(monkeypatch)
    events = []

    def reject(entry_file):
        assert Path(entry_file).resolve() == ENTRY
        events.append('admission')
        raise harness.subject.EntryAdmissionError('entry_not_isolated')

    def dispatch(argv):
        events.append('dispatch')

    monkeypatch.setattr(harness.subject, 'admit_current_entry', reject)
    monkeypatch.setattr(exit_inventory, 'install_exit_capture', lambda: events.append('capture'))
    monkeypatch.setattr(management, 'execute_from_command_line', dispatch)
    monkeypatch.setattr(sys, 'argv', [str(ENTRY), 'serve', '--port', '0'])
    scope = manage_module()
    import builtins
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name == 'django' or name.startswith('django.'):
            events.append('django-import')
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, '__import__', guarded_import)
    with pytest.raises(SystemExit) as refused:
        scope['main']()
    assert refused.value.code == 3
    assert events == ['capture', 'admission']


@pending
def test_manage_preserves_explicit_business_deadline_arguments(monkeypatch):
    from ai_host import exit_inventory
    from django.core import management

    harness = wire_admission(monkeypatch)
    events, calls = [], []
    arguments = [str(ENTRY), 'serve', '--drain-timeout-seconds', '47', '--port', '0']
    monkeypatch.setattr(exit_inventory, 'install_exit_capture', lambda: events.append('capture'))

    def admit(entry_file):
        assert Path(entry_file).resolve() == ENTRY
        events.append('admission')
        return harness.observer

    def dispatch(argv):
        events.append('dispatch')
        calls.append(list(argv))

    monkeypatch.setattr(harness.subject, 'admit_current_entry', admit)
    monkeypatch.setattr(management, 'execute_from_command_line', dispatch)
    monkeypatch.setattr(sys, 'argv', arguments[:])
    manage_module()['main']()
    assert events == ['capture', 'admission', 'dispatch']
    assert calls == [arguments]


@pending
def test_manage_uses_its_own_project_path_not_working_directory(monkeypatch, tmp_path):
    from ai_host import exit_inventory
    from django.core import management

    harness = wire_admission(monkeypatch)
    monkeypatch.setattr(exit_inventory, 'install_exit_capture', lambda: None)
    monkeypatch.setattr(harness.subject, 'admit_current_entry', lambda entry_file: harness.observer)
    seen = []
    monkeypatch.setattr(management, 'execute_from_command_line', lambda argv: seen.append(sys.path[0]))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, 'path', [str(tmp_path), *[
        item for item in sys.path if Path(item or '.').resolve() != ENTRY.parent
    ]])
    monkeypatch.setattr(sys, 'argv', [str(ENTRY), 'serve'])
    manage_module()['main']()
    assert seen == [str(ENTRY.parent)]


@pending
def test_nonserve_management_does_not_allocate_host_observation(monkeypatch):
    from ai_host import exit_inventory
    from django.core import management

    harness = wire_admission(monkeypatch)
    events = []
    monkeypatch.setattr(exit_inventory, 'install_exit_capture', lambda: events.append('capture'))
    monkeypatch.setattr(harness.subject, 'admit_current_entry', lambda entry_file: events.append('admission'))
    monkeypatch.setattr(management, 'execute_from_command_line', lambda argv: events.append(tuple(argv)))
    monkeypatch.setattr(sys, 'argv', [str(ENTRY), 'check'])
    manage_module()['main']()
    assert events == [(str(ENTRY), 'check')]
