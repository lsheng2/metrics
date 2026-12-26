"""The observation byte phase fails closed without falling back or appending."""
from contextlib import contextmanager
from dataclasses import replace

import pytest

from project_management.app.domain.captures import ArchiveError
from project_management.storage.archive_read_view import GitArchiveReadView
from project_management.storage.git import GitRunner
from project_management.storage.repository import CaptureArchiveRepository
from project_management.tests.test_fragment_attempt_listing_reuse import inventory
from project_management.tests.test_fragment_observation_material import outstanding_fragment


@pytest.mark.parametrize('fault,code', [
    ('missing-intent', 'ARCHIVE_MANIFEST_INVALID'),
    ('invalid-intent-json', 'ARCHIVE_MANIFEST_INVALID'),
    ('objects', 'ARCHIVE_QUOTA_EXCEEDED'), ('bytes', 'ARCHIVE_QUOTA_EXCEEDED'),
    ('expired', 'ARCHIVE_STORAGE_UNAVAILABLE'), ('storage', 'ARCHIVE_STORAGE_UNAVAILABLE'),
    ('wrong-principal-storage', 'ARCHIVE_STORAGE_UNAVAILABLE'),
])
def test_observation_read_failure_closes_the_only_batch_without_mutation(monkeypatch, fault, code):
    """Catches view leaks, fallback/budget renewal, and append/model calls after read failure."""
    with outstanding_fragment() as (_, root, archive, repo, port, attempt, args, child, succeeded):
        intent = f'analysis_attempts/{attempt.attempt_id}/intent.json'
        retained_intent = repo.read_file(intent)
        assert retained_intent
        if fault == 'missing-intent':
            repo.git.run(['rm', '--', intent])
            repo.git.run(['commit', '-m', 'Synthetic missing observation intent'])
        elif fault == 'invalid-intent-json':
            (repo.archive / intent).write_bytes(b'{')
            repo.git.run(['add', '--', intent])
            repo.git.run(['commit', '-m', 'Synthetic malformed observation intent'])
        elif fault == 'wrong-principal-storage':
            args = (*args[:-1], replace(args[-1], runtime_subject='different-runtime-subject'))
        before, head, calls = inventory(root), repo.head(), list(port.calls)
        views, failed_reads = [], []
        original_run = GitRunner.run

        @contextmanager
        def bounded_view(repository):
            options, now = {}, [0.0]
            if fault == 'objects':
                options['max_objects'] = 1
            elif fault == 'bytes':
                options['max_bytes'] = 1
            elif fault == 'expired':
                options['clock'] = lambda: now[0]
            with GitArchiveReadView(repository, **options) as view:
                views.append(view)
                if fault == 'expired':
                    now[0] = 11.0
                yield view

        def storage_boundary(runner, command, **kwargs):
            if fault in {'storage', 'wrong-principal-storage'} and command[0] == 'cat-file':
                failed_reads.append(tuple(command))
                raise ArchiveError('ARCHIVE_STORAGE_UNAVAILABLE')
            return original_run(runner, command, **kwargs)

        with monkeypatch.context() as failure:
            failure.setattr(CaptureArchiveRepository, 'open_read_view', bounded_view)
            failure.setattr(GitRunner, 'run', storage_boundary)
            with pytest.raises(ArchiveError) as denied:
                archive.record_fragment_observation(*args, child, succeeded)
        assert denied.value.code == code
        assert len(views) == 1 and views[0]._closed
        assert not views[0]._files and not views[0]._blobs and not views[0]._validated
        if fault in {'storage', 'wrong-principal-storage'}:
            assert len(failed_reads) == 1
        assert inventory(root) == before and repo.head() == head and port.calls == calls
