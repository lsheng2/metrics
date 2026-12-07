import json
import os
from pathlib import Path
import subprocess
import sys

import pytest
from ai_host.tests.owned_capture import run_owned_capture


ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize('entry', [
    'workbench_serve_entry', 'publication_serve_entry', 'serve_signal_entry',
    'serve_stream_entry', 'serve_failure_entry', 'runtime_recovery_entry',
    'failed_shutdown_recovery_entry',
])
def test_serve_fixture_preludes_do_not_register_cleanup_before_capture(entry, tmp_path):
    script = """
import json, runpy, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from ai_host.tests import serve_test_entry
def at_bootstrap(**kwargs):
    from ai_host.exit_inventory import install_exit_capture
    capture = install_exit_capture()
    print(json.dumps({
        'preexisting_callbacks': capture.preexisting_callbacks,
        'preexisting_thread_callbacks': len(capture.preexisting_thread_callbacks),
    }))
    return 0
serve_test_entry.main = at_bootstrap
runpy.run_path(str(Path(sys.argv[1]) / 'ai_host/tests' / (sys.argv[2] + '.py')), run_name='__main__')
"""
    result = run_owned_capture(
        (sys.executable, '-I', '-c', script, str(ROOT), entry),
        cwd=ROOT, artifacts=tmp_path / 'process', timeout=12,
        environment=tuple((key, value) for key, value in os.environ.items()
                          if key.upper() in {'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP'}),
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        'preexisting_callbacks': 0, 'preexisting_thread_callbacks': 0,
    }


def build_inventory_probe(artifacts):
    def invoke(body, *args, mode='inventory'):
        if mode not in {'inventory', 'command-exit'}:
            raise ValueError('Unsupported inventory probe mode')
        payload = artifacts / 'payload.py'
        with payload.open('x', encoding='utf-8') as output:
            output.write(body)
        return run_owned_capture(
            (sys.executable, '-I', '-B', str(ROOT / 'ai_host/tests/exit_inventory_entry.py'),
             str(ROOT), *map(str, args), mode, str(payload)),
            cwd=ROOT, artifacts=artifacts / 'capture', timeout=12,
            environment=tuple((key, value) for key, value in os.environ.items()
                              if key.upper() in {'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP'}),
        )
    return invoke


@pytest.fixture
def probe(tmp_path_factory):
    return build_inventory_probe(tmp_path_factory.mktemp('inventory-probe'))


def test_inventory_rejects_unknown_callback_without_running_it(probe):
    result = probe("""
import atexit, json
calls = []
def unknown():
    calls.append(True)
atexit.register(unknown)
report, errors = collect_exit_inventory()
assert calls == []
print(json.dumps({'report': report, 'errors': errors}))
""")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert 'unknown_atexit_callback' in data['errors']
    assert any(row['callback'] == '__main__.unknown' for row in data['report']['atexit'])


def test_inventory_explicitly_removes_owned_temporary_directories(tmp_path, probe):
    result = probe("""
import json, logging, tempfile
from pathlib import Path
temporary = tempfile.TemporaryDirectory(dir=sys.argv[2])
path = Path(temporary.name)
(path / 'owned.txt').write_text('synthetic')
report, errors = collect_exit_inventory()
assert not path.exists()
print(json.dumps({'report': report, 'errors': errors}))
""", tmp_path)
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data['errors'] == []
    assert data['report']['event'] == 'serve_exit_inventory'
    assert any(row['callback'] == 'tempfile.TemporaryDirectory._cleanup'
               and row['cleanup'] == 'completed' for row in data['report']['finalizers'])


@pytest.mark.parametrize('resource', ['thread', 'finalizer', 'handler'])
def test_inventory_refuses_unknown_live_resource_ownership(resource, probe):
    result = probe("""
import json, logging, threading, weakref
stop = threading.Event()
thread = None
class Resource:
    pass
owner = Resource()
if sys.argv[2] == 'thread':
    thread = threading.Thread(target=stop.wait, name='looks-owned-but-is-not')
    thread.start()
elif sys.argv[2] == 'finalizer':
    finalizer = weakref.finalize(owner, lambda: None)
else:
    class UnknownHandler(logging.Handler):
        def emit(self, record):
            pass
    handler = UnknownHandler()
    logging.getLogger().addHandler(handler)
try:
    report, errors = collect_exit_inventory()
    print(json.dumps({'report': report, 'errors': errors}))
finally:
    stop.set()
    if thread:
        thread.join(1)
""", resource)
    assert result.returncode == 0, result.stderr
    expected = {
        'thread': 'unresolved_thread',
        'finalizer': 'unknown_finalizer',
        'handler': 'unknown_log_handler',
    }[resource]
    assert expected in json.loads(result.stdout)['errors']


def test_callback_module_name_spoofing_does_not_grant_cleanup_authority(probe):
    result = probe("""
import atexit, json, logging
def forged():
    raise AssertionError('forged callback executed')
forged.__module__ = 'logging'
forged.__qualname__ = 'shutdown'
atexit.register(forged)
report, errors = collect_exit_inventory()
atexit.unregister(forged)
print(json.dumps({'report': report, 'errors': errors}))
""")
    assert result.returncode == 0, result.stderr
    assert 'unknown_atexit_callback' in json.loads(result.stdout)['errors']


def test_inventory_reports_a_live_child_without_killing_or_adopting_it(probe):
    result = probe("""
import json, subprocess
child = subprocess.Popen(
    [sys.executable, '-I', '-c', 'import sys; sys.stdin.read()'], stdin=subprocess.PIPE,
)
try:
    report, errors = collect_exit_inventory()
    assert child.poll() is None
    assert any(row['pid'] == child.pid for row in report['children'])
    print(json.dumps({'report': report, 'errors': errors}))
finally:
    child.stdin.close()
    child.wait(timeout=3)
""")
    assert result.returncode == 0, result.stderr
    assert 'unresolved_child' in json.loads(result.stdout)['errors']


def test_serve_manage_entry_captures_callbacks_before_importing_django(tmp_path):
    script = """
import runpy, sys
from pathlib import Path
from types import ModuleType
sys.path.insert(0, sys.argv[1])
# This is a fresh-process ordering witness, not a bootstrap admission witness.
admission = ModuleType('ai_host.entry_admission')
def prepare_host_entry(entry):
    from ai_host.exit_inventory import get_exit_capture
    assert get_exit_capture() is not None
admission.prepare_host_entry = prepare_host_entry
sys.modules['ai_host.entry_admission'] = admission
class StopBeforeDjango:
    def find_spec(self, fullname, *args):
        if fullname == 'django':
            from ai_host.exit_inventory import get_exit_capture
            assert get_exit_capture() is not None
            print('captured-before-django', flush=True)
            raise RuntimeError('synthetic stop before Django')
sys.meta_path.insert(0, StopBeforeDjango())
sys.argv = ['manage.py', 'serve', '--port', '0']
try:
    runpy.run_path(str(Path(sys.path[0]) / 'manage.py'), run_name='__main__')
except RuntimeError:
    pass
"""
    result = run_owned_capture(
        (sys.executable, '-I', '-c', script, str(ROOT)),
        cwd=ROOT, artifacts=tmp_path / 'process', timeout=8,
        environment=tuple((key, value) for key, value in os.environ.items()
                          if key.upper() in {'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP'}),
    )
    assert result.returncode == 0, result.stderr
    assert 'captured-before-django' in result.stdout


@pytest.mark.parametrize('code', [0, 1, 3])
def test_every_ordinary_exit_records_inventory_and_performs_required_cleanup(tmp_path, code, probe):
    result = probe("""
import tempfile
from pathlib import Path
from django.conf import settings
settings.configure(
    INSTALLED_APPS=['django.contrib.auth', 'django.contrib.contenttypes', 'project_management'],
    DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}},
)
import django
django.setup()
from ai_host.management.commands.serve import Command
temporary = tempfile.TemporaryDirectory(dir=sys.argv[2])
(Path(temporary.name) / 'owned.txt').write_text('synthetic')
Command()._exit(int(sys.argv[3]))
""", tmp_path, code, mode='command-exit')
    assert result.returncode == code, result.stdout + result.stderr
    assert not tuple(tmp_path.iterdir())
    rows = [json.loads(line) for line in result.stdout.splitlines() if line.startswith('{')]
    inventory = next(row for row in rows if row.get('event') == 'serve_exit_inventory')
    assert inventory['errors'] == []


def test_inventory_failure_overrides_startup_failure_and_does_not_wait_for_foreign_thread(probe):
    result = probe("""
import threading
from django.conf import settings
settings.configure(
    INSTALLED_APPS=['django.contrib.auth', 'django.contrib.contenttypes', 'project_management'],
    DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}},
)
import django
django.setup()
from ai_host.management.commands.serve import Command
threading.Thread(target=lambda: threading.Event().wait(8), daemon=False).start()
Command()._exit(1)
""", mode='command-exit')
    assert result.returncode == 3, result.stderr
    assert 'unresolved_thread' in result.stdout
    assert 'serve cleanup failed.' in result.stdout


def test_late_registration_through_an_uncaptured_alias_cannot_pass(probe):
    result = probe("""
import json
from ai_host.exit_inventory import get_exit_capture
get_exit_capture().original_register(lambda: None)
report, errors = collect_exit_inventory()
print(json.dumps({'report': report, 'errors': errors}))
""")
    assert result.returncode == 0, result.stderr
    assert 'exit_capture_incomplete' in json.loads(result.stdout)['errors']


def test_a_live_portalocker_resource_is_not_hidden_by_atexit_cleanup(tmp_path, probe):
    result = probe("""
import json, portalocker
from pathlib import Path
lock = portalocker.TemporaryFileLock(str(Path(sys.argv[2]) / 'owned.lock'))
lock.acquire()
try:
    report, errors = collect_exit_inventory()
    assert lock.fh is not None
    print(json.dumps({'report': report, 'errors': errors}))
finally:
    lock.release()
""", tmp_path)
    assert result.returncode == 0, result.stderr
    assert 'unreleased_file_lock' in json.loads(result.stdout)['errors']


def test_cleanup_failure_keeps_the_original_startup_diagnostic(probe):
    result = probe("""
from django.conf import settings
settings.configure(INSTALLED_APPS=['django.contrib.auth', 'django.contrib.contenttypes', 'project_management'],
                   DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}})
import django
django.setup()
from ai_host.management.commands.serve import Command
Command()._exit(3, message='serve startup failed (start_timeout).')
""", mode='command-exit')
    assert result.returncode == 3
    assert result.stdout.index('serve startup failed (start_timeout).') < result.stdout.index('serve cleanup failed.')


def test_stream_stop_observer_does_not_arm_a_python_frame_scan(tmp_path, probe):
    result = probe("""
import faulthandler, runpy
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from django.conf import settings
scope = runpy.run_path(str(Path(sys.argv[1]) / 'scripts/validation/run_report_authoring_tests.py'))
settings.configure(**scope['test_settings'](Path(sys.argv[2])))
import django
django.setup()
from ai_host import lifecycle
from ai_host.tests import serve_stream_entry
@dataclass(slots=True)
class Outcome:
    stopped: bool
outcome = Outcome(True)
budget = SimpleNamespace(started_at=1.0)
calls = []
def stop(**kwargs):
    calls.append(kwargs['budget'])
    return outcome
def reject_frame_scan(*args, **kwargs):
    raise AssertionError('qualification armed an asynchronous Python frame scan')
lifecycle.stop_owned_resources = stop
faulthandler.enable()
faulthandler.dump_traceback_later = reject_frame_scan
serve_stream_entry.prepare()
assert lifecycle.stop_owned_resources(budget=budget) is outcome
assert calls == [budget]
assert faulthandler.is_enabled()
print('stop-observed-without-frame-scan')
""", tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'stream_stop_finished' in result.stdout
    assert 'stop-observed-without-frame-scan' in result.stdout


def test_saved_openpyxl_workbook_needs_no_callback_on_ordinary_exit(tmp_path, probe):
    result = probe("""
import json
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from django.conf import settings
settings.configure(
    INSTALLED_APPS=['django.contrib.auth', 'django.contrib.contenttypes', 'project_management'],
    DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3',
                           'NAME': str(Path(sys.argv[2]) / 'catalog.sqlite3')}},
)
import django
django.setup()
from django.db import connection
with connection.cursor() as cursor:
    cursor.execute('SELECT 1')
    assert cursor.fetchone() == (1,)
from ai_host.exit_inventory import get_exit_capture
from ai_host.management.commands.serve import Command
from openpyxl import Workbook
from openpyxl.worksheet import _writer
created = []
original_create = _writer.create_temporary_file
def observe_create(*args, **kwargs):
    path = original_create(*args, **kwargs)
    assert path in _writer.ALL_TEMP_FILES and Path(path).is_file()
    created.append(path)
    return path
book = Workbook()
book.active.append(['synthetic workbook', 7])
try:
    _writer.create_temporary_file = observe_create
    with BytesIO() as output:
        book.save(output)
        with ZipFile(output) as package:
            assert b'synthetic workbook' in package.read('xl/worksheets/sheet1.xml')
finally:
    _writer.create_temporary_file = original_create
    book.close()
assert created and all(not Path(path).exists() for path in created)
assert type(_writer.ALL_TEMP_FILES) is list and _writer.ALL_TEMP_FILES == []
origins = [row[3] for row in get_exit_capture().callbacks if row[0] is _writer._openpyxl_shutdown]
assert origins == ['openpyxl.worksheet._writer']
print(json.dumps({'event': 'workbook_temp_lifecycle', 'created_and_removed': len(created),
                  'registry_empty': True, 'callback_origins': origins}), flush=True)
Command()._exit(0)
""", tmp_path, mode='command-exit')
    assert result.returncode == 0, result.stdout + result.stderr
    rows = [json.loads(line) for line in result.stdout.splitlines() if line.startswith('{')]
    witness = next(row for row in rows if row.get('event') == 'workbook_temp_lifecycle')
    assert witness['created_and_removed'] >= 1 and witness['registry_empty']
    inventory = next(row for row in rows if row.get('event') == 'serve_exit_inventory')
    assert inventory['errors'] == []
    assert next(row for row in inventory['atexit']
                if row['callback'] == 'openpyxl.worksheet._writer._openpyxl_shutdown') == {
                    'callback': 'openpyxl.worksheet._writer._openpyxl_shutdown',
                    'registrant': 'openpyxl.worksheet._writer', 'cleanup': 'not_required_empty',
                }
    cleanup = next(row for row in rows if row.get('event') == 'serve_exit_cleanup')
    assert cleanup['errors'] == []


@pytest.mark.parametrize('registry', ['live', 'stale', 'missing', 'none', 'tuple', 'dict', 'falsey-list'])
def test_openpyxl_registry_refusal_never_touches_registered_paths(registry, tmp_path, probe):
    result = probe("""
import json
from pathlib import Path
from openpyxl.worksheet import _writer
from ai_host.exit_inventory import collect_exit_inventory as inspect
kind = sys.argv[2]
path = Path(sys.argv[3]) / 'owned-synthetic.txt'
original = _writer.ALL_TEMP_FILES
assert type(original) is list and original == []
class FalseyList(list):
    def __bool__(self):
        return False
try:
    if kind != 'stale':
        path.write_bytes(b'synthetic-must-remain')
    if kind in {'live', 'stale'}:
        _writer.ALL_TEMP_FILES = [str(path)]
    elif kind == 'missing':
        del _writer.ALL_TEMP_FILES
    else:
        _writer.ALL_TEMP_FILES = {'none': None, 'tuple': (), 'dict': {},
                                  'falsey-list': FalseyList([str(path)])}[kind]
    inventory = inspect()
    assert all(callback is not _writer._openpyxl_shutdown for _, callback in inventory._callbacks)
    inventory.cleanup_callbacks()
    inventory.cleanup_finalizers()
    assert path.exists() == (kind != 'stale')
    if kind != 'stale':
        assert path.read_bytes() == b'synthetic-must-remain'
    print(json.dumps({'report': inventory.report, 'errors': inventory.errors,
                      'registered_path_untouched': True, 'callback_scheduled': False}))
finally:
    _writer.ALL_TEMP_FILES = original
    path.unlink(missing_ok=True)
""", registry, tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    data = json.loads(result.stdout)
    assert data['registered_path_untouched'] and not data['callback_scheduled']
    assert not tuple(tmp_path.iterdir())
    nonempty = registry in {'live', 'stale'}
    assert data['errors'] == ['openpyxl_temp_files_remaining' if nonempty else 'invalid_openpyxl_temp_registry']
    assert next(row for row in data['report']['atexit']
                if row['callback'] == 'openpyxl.worksheet._writer._openpyxl_shutdown')['cleanup'] == (
                    'blocked_by_temp_files' if nonempty else 'invalid_temp_registry')


@pytest.mark.parametrize('registration', ['impostor', 'origin', 'args', 'kwargs'])
def test_openpyxl_callback_still_requires_exact_identity_origin_and_no_arguments(registration, probe):
    result = probe("""
import atexit, json
from openpyxl.worksheet import _writer
from ai_host.exit_inventory import collect_exit_inventory as inspect
calls = []
extra = _writer._openpyxl_shutdown
kind = sys.argv[2]
assert type(_writer.ALL_TEMP_FILES) is list and _writer.ALL_TEMP_FILES == []
try:
    if kind == 'impostor':
        def extra():
            calls.append(True)
        extra.__module__ = 'openpyxl.worksheet._writer'
        extra.__qualname__ = '_openpyxl_shutdown'
        exec('atexit.register(extra)', {'__name__': _writer.__name__, 'atexit': atexit, 'extra': extra})
    elif kind == 'origin':
        atexit.register(extra)
    elif kind == 'args':
        exec('atexit.register(_openpyxl_shutdown, 1)', vars(_writer))
    else:
        exec('atexit.register(_openpyxl_shutdown, unexpected=True)', vars(_writer))
    inventory = inspect()
    assert all(callback is not extra for _, callback in inventory._callbacks)
    inventory.cleanup_callbacks()
    inventory.cleanup_finalizers()
    assert calls == []
    print(json.dumps({'report': inventory.report, 'errors': inventory.errors}))
finally:
    atexit.unregister(extra)
""", registration)
    assert result.returncode == 0, result.stdout + result.stderr
    data = json.loads(result.stdout)
    assert data['errors'] == ['unknown_atexit_callback']
    rows = [row for row in data['report']['atexit']
            if row['callback'] == 'openpyxl.worksheet._writer._openpyxl_shutdown']
    assert len(rows) == 2
    assert rows[0]['cleanup'] == 'not_required_empty'
    assert rows[1]['cleanup'] == 'unknown'
