import io
import json
import logging
import subprocess
import threading
import traceback
from types import SimpleNamespace

import pytest

from project_management.app.domain.captures import ArchiveError
from project_management.storage import git


SECRET = 'synthetic-private-content'


class SinkFailure(Exception):
    pass


class FaultStream(io.BytesIO):
    def __init__(self, value=b'', *, read_error=False, write_error=False, close_error=False, closed_event=None):
        super().__init__(value)
        self.read_error, self.write_error, self.close_error = read_error, write_error, close_error
        self.closed_event = closed_event

    def read(self, size=-1):
        if self.read_error:
            raise OSError(SECRET)
        return super().read(size)

    def write(self, data):
        if self.write_error:
            raise OSError(SECRET)
        return super().write(data)

    def close(self):
        super().close()
        if self.closed_event is not None:
            self.closed_event.set()
        if self.close_error:
            raise OSError(SECRET)


def install_child(monkeypatch, failure):
    children = []

    class Child:
        pid = 12345

        def __init__(self, *args, **kwargs):
            if failure == 'spawn':
                raise OSError(SECRET)
            self.drained = threading.Event()
            self.returncode = None if failure in {'deadline', 'deadline_cap', 'combined', 'cleanup'} else (7 if failure == 'exit' else 0)
            self.stdin = FaultStream(write_error=failure in {'stdin', 'combined'}, close_error=failure == 'close')
            self.stdout = FaultStream(SECRET.encode(), read_error=failure in {'stdout', 'combined'},
                                      closed_event=self.drained if failure == 'deadline_cap' else None)
            self.stderr = FaultStream(SECRET.encode(), read_error=failure == 'stderr')
            self.killed = False
            children.append(self)

        def poll(self):
            if failure == 'deadline_cap':
                assert self.drained.wait(1), 'Controlled stdout must exceed its cap before polling'
            return self.returncode

        def wait(self, timeout):
            if self.returncode is None or failure == 'cleanup':
                raise subprocess.TimeoutExpired('controlled-child', timeout)
            return self.returncode

        def kill(self):
            self.killed = True
            self.returncode = -9

    monkeypatch.setattr(git.subprocess, 'Popen', Child)
    if failure == 'join':
        thread_type = threading.Thread

        class JoinIncomplete:
            def __init__(self, *args, **kwargs):
                self.thread = thread_type(*args, **kwargs)

            def start(self):
                self.thread.start()

            def join(self, timeout):
                self.thread.join(timeout)
                assert not self.thread.is_alive()

            def is_alive(self):
                return True

        monkeypatch.setattr(git.threading, 'Thread', JoinIncomplete)
    return children


def diagnostic(error):
    notes = getattr(error, '__notes__', ())
    payloads = [note.removeprefix('archive_git_failure ') for note in notes
                if note.startswith('archive_git_failure ')]
    assert len(payloads) == 1, 'Storage failure must retain its sanitized diagnostic even without a log sink'
    assert SECRET not in ''.join(notes)
    assert len(payloads[0]) < 4096
    return json.loads(payloads[0])


@pytest.mark.parametrize(('failure', 'flags'), [
    ('spawn', {'spawn_failed'}),
    ('deadline', {'process_deadline'}),
    ('stdin', {'stdin_write_failed'}),
    ('close', {'stdin_close_failed'}),
    ('stdout', {'stdout_read_failed'}),
    ('stderr', {'stderr_read_failed'}),
    ('join', {'pipe_join_incomplete'}),
    ('exit', {'nonzero_exit'}),
    ('combined', {'process_deadline', 'stdin_write_failed', 'stdout_read_failed'}),
    ('cleanup', {'process_deadline', 'process_cleanup_failed'}),
])
def test_failure_retains_all_native_states_without_exposing_content(tmp_path, monkeypatch, caplog, failure, flags):
    children = install_child(monkeypatch, failure)
    runner = git.GitRunner(tmp_path / SECRET, tmp_path / SECRET)
    with pytest.raises(ArchiveError) as error:
        runner.run(['cat-file', '--batch', SECRET], input_data=SECRET.encode(),
                   extra_env={'SYNTHETIC_SECRET': SECRET}, timeout=0.005)
    assert error.value.code == 'ARCHIVE_STORAGE_UNAVAILABLE'
    assert str(error.value) == 'Archive storage is unavailable.'
    record = diagnostic(error.value)
    assert flags <= set(record['failures'])
    assert record['operation'] == 'cat-file'
    assert record['budget_seconds'] == 0.005
    assert SECRET not in caplog.text
    assert str(tmp_path) not in caplog.text
    assert record['source_identity'] and record['interpreter_identity'] and record['binary_identity']
    if children:
        assert record['pid'] == children[0].pid
        assert all(record[name] >= 0 for name in (
            'spawn_seconds', 'wait_seconds', 'process_cleanup_seconds', 'pipe_join_seconds',
        ))
    if failure in {'deadline', 'combined'}:
        assert children[0].killed and children[0].poll() is not None
    if failure == 'combined':
        assert record['pipes']['stdin']['finished']
        assert record['pipes']['stdout']['finished']


@pytest.mark.parametrize('sink_error', [OSError, ValueError, RuntimeError, TypeError, KeyError, SinkFailure])
@pytest.mark.parametrize('failure', ['exit', 'spawn'])
def test_logging_failure_cannot_replace_or_erase_storage_evidence(tmp_path, monkeypatch, sink_error, failure):
    install_child(monkeypatch, failure)

    def broken_sink(*args, **kwargs):
        raise sink_error(SECRET)

    monkeypatch.setattr(logging.Logger, 'handle', broken_sink)
    with pytest.raises(ArchiveError) as error:
        git.GitRunner(tmp_path, tmp_path).run(['cat-file', '--batch'], input_data=SECRET.encode())
    assert ('spawn_failed' if failure == 'spawn' else 'nonzero_exit') in diagnostic(error.value)['failures']
    assert 'archive_git_diagnostics_emission_failed' in error.value.__notes__
    assert SECRET not in ''.join(traceback.format_exception(error.value))


def test_deadline_and_output_cap_are_both_recorded_without_changing_quota_error(tmp_path, monkeypatch):
    children = install_child(monkeypatch, 'deadline_cap')
    with pytest.raises(ArchiveError) as error:
        git.GitRunner(tmp_path, tmp_path).run(
            ['cat-file', '--batch'], input_data=b'', timeout=0, output_limit=1,
            output_limit_code='ARCHIVE_QUOTA_EXCEEDED',
        )
    assert error.value.code == 'ARCHIVE_QUOTA_EXCEEDED'
    record = diagnostic(error.value)
    assert {'process_deadline', 'output_limit_exceeded'} <= set(record['failures'])
    assert record['pipes']['stdout']['limit_exceeded']
    assert children[0].killed and children[0].poll() is not None
    assert all(not state['alive'] for state in record['pipes'].values())


def test_standard_handler_failure_does_not_format_raw_spawn_context(tmp_path, monkeypatch, capsys):
    from project_management.storage import git_diagnostics

    install_child(monkeypatch, 'spawn')

    class BrokenLogStream:
        def write(self, text):
            raise OSError('synthetic sink failure')

        def flush(self):
            pass

    monkeypatch.setattr(logging, 'raiseExceptions', True)
    monkeypatch.setattr(git_diagnostics._LOGGER, 'handlers', [logging.StreamHandler(BrokenLogStream())])
    monkeypatch.setattr(git_diagnostics._LOGGER, 'propagate', False)
    with pytest.raises(ArchiveError) as error:
        git.GitRunner(tmp_path, tmp_path).run(['cat-file', '--batch'])
    assert 'spawn_failed' in diagnostic(error.value)['failures']
    emitted = capsys.readouterr().err
    assert 'Logging error' in emitted
    assert SECRET not in emitted


@pytest.mark.parametrize('failure', ['none', 'exit'])
def test_success_and_expected_nonzero_do_not_spawn_probes_or_log_content(tmp_path, monkeypatch, caplog, failure):
    children = install_child(monkeypatch, failure)
    result = git.GitRunner(tmp_path, tmp_path).run(['cat-file', '--batch'], check=False, input_data=b'')
    assert result.stdout == SECRET.encode()
    assert result.returncode == (7 if failure == 'exit' else 0)
    assert len(children) == 1
    assert 'archive_git_failure' not in caplog.text


@pytest.mark.parametrize('interruption', [KeyboardInterrupt, SystemExit])
def test_diagnostic_sink_does_not_suppress_process_interruption(tmp_path, monkeypatch, interruption):
    install_child(monkeypatch, 'exit')

    def interrupted_sink(*args, **kwargs):
        raise interruption()

    monkeypatch.setattr(logging.Logger, 'handle', interrupted_sink)
    with pytest.raises(interruption):
        git.GitRunner(tmp_path, tmp_path).run(['cat-file', '--batch'], input_data=b'')


def test_unknown_operation_is_redacted(tmp_path, monkeypatch, caplog):
    install_child(monkeypatch, 'exit')
    with pytest.raises(ArchiveError) as error:
        git.GitRunner(tmp_path, tmp_path).run([SECRET])
    assert diagnostic(error.value)['operation'] == 'other'
    assert SECRET not in caplog.text


def test_failed_read_view_correlation_does_not_leak_into_later_writer(tmp_path, monkeypatch):
    from project_management.storage.archive_read_view import GitArchiveReadView

    install_child(monkeypatch, 'spawn')
    runner = git.GitRunner(tmp_path, tmp_path)
    repository = SimpleNamespace(
        project=None, stage=None, owner_subject='test', root=tmp_path, stage_root=tmp_path,
        runtime=tmp_path, archive=tmp_path, objects=tmp_path, config=None, git=runner,
    )
    with pytest.raises(ArchiveError) as read_error:
        GitArchiveReadView(repository)
    view = diagnostic(read_error.value)['view']
    assert view['correlation_id']
    assert view['initial_budget_seconds'] == 10
    assert 0 < view['remaining_seconds'] <= 10
    with pytest.raises(ArchiveError) as write_error:
        runner.run(['hash-object', '-w', '--stdin'], input_data=SECRET.encode())
    assert diagnostic(write_error.value)['view'] is None
