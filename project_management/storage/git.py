from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time

from project_management.app.domain.captures import ArchiveError
from project_management.storage.git_diagnostics import GitEvidence, PipeState, fail, operation_category


ATTRIBUTES = b'* -text -filter\n'
OPTIONS = {
    'core.autocrlf': 'false',
    'core.fsmonitor': 'false',
    'core.untrackedCache': 'false',
    'core.attributesFile': os.devnull,
    'commit.gpgSign': 'false',
    'gc.auto': '0',
    'maintenance.auto': 'false',
    'core.longpaths': 'true',
    'advice.detachedHead': 'false',
}


@dataclass(frozen=True, slots=True)
class GitResult:
    returncode: int
    stdout: bytes
    stderr: bytes = b''


def git_environment(extra: dict[str, str] | None = None) -> dict[str, str]:
    environment = {key: value for key, value in os.environ.items() if not key.upper().startswith('GIT_')}
    environment.update({
        'GIT_CONFIG_NOSYSTEM': '1',
        'GIT_CONFIG_GLOBAL': os.devnull,
        'GIT_TERMINAL_PROMPT': '0',
        'GIT_NO_REPLACE_OBJECTS': '1',
        'LC_ALL': 'C',
    })
    if extra:
        environment.update(extra)
    return environment


class GitRunner:
    def __init__(self, root: Path, hooks: Path, *, timeout: float = 30, output_limit: int = 16 * 1024 * 1024):
        self.root = root
        self.hooks = hooks
        self.timeout = timeout
        self.output_limit = output_limit
        self.executable = shutil.which('git')
        if self.executable is None:
            raise ArchiveError('ARCHIVE_STORAGE_UNAVAILABLE')

    def run(
        self,
        arguments: list[str],
        *,
        check: bool = True,
        input_data: bytes | None = None,
        extra_env: dict[str, str] | None = None,
        output_limit: int | None = None,
        output_limit_code: str = 'ARCHIVE_STORAGE_UNAVAILABLE',
        timeout: float | None = None,
    ) -> GitResult:
        effective_output_limit = self.output_limit if output_limit is None else output_limit
        evidence = GitEvidence(
            operation_category(arguments), self.timeout if timeout is None else min(self.timeout, timeout),
            creation_flags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
        )
        command = [self.executable, '-C', str(self.root)]
        for key, value in {**OPTIONS, 'core.hooksPath': str(self.hooks)}.items():
            command.extend(['-c', f'{key}={value}'])
        started = time.monotonic()
        try:
            process = subprocess.Popen(
                [*command, *arguments],
                env=git_environment(extra_env),
                stdin=subprocess.PIPE if input_data is not None else subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                creationflags=evidence.creation_flags,
            )
        except OSError:
            evidence.spawn_seconds = time.monotonic() - started
            evidence.failures.append('spawn_failed')
            fail(evidence, self.executable)
        evidence.spawn_seconds = time.monotonic() - started
        evidence.pid = process.pid
        outputs = [bytearray(), bytearray()]
        exceeded = threading.Event()
        names = ['stdout', 'stderr']
        threads = [
            threading.Thread(target=self._drain, args=(
                stream, destination, exceeded, effective_output_limit, evidence.pipes[name],
            ), daemon=True)
            for name, stream, destination in zip(names, (process.stdout, process.stderr), outputs)
        ]
        if input_data is not None:
            names.append('stdin')
            threads.append(threading.Thread(
                target=self._send, args=(process.stdin, input_data, evidence.pipes['stdin']), daemon=True,
            ))
        for thread in threads:
            thread.start()
        try:
            self._wait(process, exceeded, timeout, evidence)
        except (OSError, subprocess.TimeoutExpired):
            evidence.failures.append('process_wait_or_cleanup_failed')
        finally:
            started = time.monotonic()
            for name, thread in zip(names, threads):
                thread.join(timeout=5)
                evidence.pipes[name].alive = thread.is_alive()
            evidence.pipe_join_seconds = time.monotonic() - started
        evidence.returncode = process.returncode
        for name, state in evidence.pipes.items():
            if state.io_failed:
                evidence.failures.append(f'{name}_{"write" if name == "stdin" else "read"}_failed')
            if state.close_failed:
                evidence.failures.append(f'{name}_close_failed')
        if any(state.alive for state in evidence.pipes.values()):
            evidence.failures.append('pipe_join_incomplete')
        if exceeded.is_set():
            evidence.failures.append('output_limit_exceeded')
        if process.returncode:
            evidence.failures.append('nonzero_exit')
        if any(item != 'nonzero_exit' for item in evidence.failures):
            fail(evidence, self.executable, output_limit_code if exceeded.is_set() else 'ARCHIVE_STORAGE_UNAVAILABLE')
        if check and process.returncode:
            fail(evidence, self.executable)
        return GitResult(process.returncode, bytes(outputs[0]), bytes(outputs[1]))

    def _send(self, stream, data, state: PipeState):
        state.started = True
        try:
            stream.write(data)
        except OSError:
            state.io_failed = True
        finally:
            try:
                stream.close()
            except OSError:
                state.close_failed = True
            state.finished = True

    def _drain(self, stream, destination: bytearray, exceeded: threading.Event,
               output_limit: int, state: PipeState) -> None:
        state.started = True
        try:
            while chunk := stream.read(65536):
                if len(destination) + len(chunk) > output_limit:
                    exceeded.set()
                    state.limit_exceeded = True
                    return
                destination.extend(chunk)
        except OSError:
            state.io_failed = True
        finally:
            try:
                stream.close()
            except OSError:
                state.close_failed = True
            state.finished = True

    def _wait(self, process, exceeded: threading.Event, timeout, evidence: GitEvidence) -> bool:
        started = time.monotonic()
        deadline = time.monotonic() + (self.timeout if timeout is None else min(self.timeout, timeout))
        timed_out = False
        cleanup_started = None
        try:
            while process.poll() is None:
                timed_out = time.monotonic() >= deadline
                if exceeded.is_set() or timed_out:
                    cleanup_started = time.monotonic()
                    evidence.wait_seconds = cleanup_started - started
                    process.kill()
                    break
                try:
                    process.wait(timeout=min(0.01, max(0, deadline - time.monotonic())))
                except subprocess.TimeoutExpired:
                    pass
            if cleanup_started is None:
                cleanup_started = time.monotonic()
                evidence.wait_seconds = cleanup_started - started
            process.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            evidence.failures.append('process_wait_failed' if cleanup_started is None else 'process_cleanup_failed')
            raise
        finally:
            if timed_out:
                evidence.failures.append('process_deadline')
            if cleanup_started is None:
                cleanup_started = time.monotonic()
                evidence.wait_seconds = cleanup_started - started
            try:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                if 'process_cleanup_failed' not in evidence.failures:
                    evidence.failures.append('process_cleanup_failed')
                raise
            finally:
                evidence.process_cleanup_seconds = time.monotonic() - cleanup_started
        return timed_out
