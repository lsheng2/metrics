"""Observation writes decode one closed attempt batch without reusing it after append."""
from contextlib import contextmanager
from dataclasses import replace
import json

import pytest

from project_management.app.domain.capture_values import canonical_bytes, content_hash, decode_json
from project_management.app.domain.captures import ArchiveError
from project_management.app.domain.contracts import ProjectActor, ProjectError
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.storage.repository import CaptureArchiveRepository
from project_management.app.domain.task_runs import TaskResultSummary
from project_management.tests.test_fragment_attempt_listing_reuse import prepared_fragment, GitCalls, inventory


@contextmanager
def outstanding_fragment():
    with prepared_fragment() as (case, root, archive, repo, service, port, attempt):
        from project_management.tests.summary_fragment_support import arguments

        args = (*arguments(case), attempt.attempt_id, case.principal())
        child, claimed = archive.claim_fragment_dispatch(*args)
        assert claimed
        succeeded = port.start(case.principal(), child)
        running = replace(succeeded, status='running', result=TaskResultSummary(
            output_sha256=None, output_schema_sha256=None, usage=None))
        archive.record_fragment_observation(*args, child, running)
        yield case, root, archive, repo, port, attempt, args, child, succeeded


def attempt_bytes(repo, attempt_id):
    prefix = f'analysis_attempts/{attempt_id}'
    return {path: repo.read_file(path) for path in repo.list_files(prefix)}


@pytest.mark.parametrize('canceled', [False, True])
def test_observation_writes_and_replays_from_one_fresh_attempt_batch(monkeypatch, request, canceled):
    """Catches scalar intent/list duplication, lost observations, and stale replay after a write."""
    with outstanding_fragment() as (_, root, archive, repo, port, attempt, args, child, succeeded):
        if canceled:
            archive.request_analysis_cancel(*args[:-1])
        before, head, calls = attempt_bytes(repo, attempt.attempt_id), repo.head(), list(port.calls)
        with monkeypatch.context() as observer:
            trace = GitCalls(attempt.attempt_id)
            trace.observe(observer)
            archive.record_fragment_observation(*args, child, succeeded)
        after = attempt_bytes(repo, attempt.attempt_id)
        new_path = f'analysis_attempts/{attempt.attempt_id}/runs/{child.client_run_key}/observations/00000002.json'
        assert set(after) - set(before) == {new_path}
        assert all(after[path] == data for path, data in before.items())
        value = decode_json(after[new_path])
        assert value['schema_version'] == 3 and value['attempt_id'] == attempt.attempt_id
        assert value['kind'] == 'fragment_observation'
        assert value['payload'] == {'request_hash': content_hash(child),
                                    'snapshot': decode_json(canonical_bytes(succeeded))}
        assert repo.head() != head and child.deadline_at == attempt.deadline_at and port.calls == calls
        immutable, head = inventory(root), repo.head()
        with monkeypatch.context() as observer:
            replay = GitCalls(attempt.attempt_id)
            replay.observe(observer)
            archive.record_fragment_observation(*args, child, succeeded)
        assert inventory(root) == immutable and repo.head() == head and port.calls == calls
        request.node.user_properties.extend([
            ('write_git_categories', json.dumps(trace.categories())),
            ('replay_git_categories', json.dumps(replay.categories())),
        ])
        for measured in (trace, replay):
            assert sum(cmd[0] == 'log' and '--raw' in cmd for cmd in measured.calls) == 1
            assert sum(cmd[0] == 'cat-file' for cmd in measured.calls) == 2
            duplicate = [cmd for cmd in measured.calls if cmd == (
                'show', f'main:analysis_attempts/{attempt.attempt_id}/intent.json')]
            assert (len(duplicate), measured.listing_count()) == (0, 0)


def corrupt_record(repo, path, mutate):
    value = decode_json(repo.read_file(path))
    mutate(value)
    (repo.archive / path).write_bytes(canonical_bytes(value))
    repo.git.run(['add', '--', path])
    repo.git.run(['commit', '-m', 'Synthetic observation material integrity fault'])


@pytest.mark.parametrize('damage,code', [
    ('intent-kind', 'ANALYSIS_INVALID'), ('stored-principal', 'ANALYSIS_INVALID'),
    ('cancel-hash', 'ANALYSIS_INVALID'), ('cancel-time', 'ANALYSIS_INVALID'),
    ('cancel-attempt', 'ANALYSIS_INVALID'), ('request-hash', 'ANALYSIS_RESULT_INVALID'),
    ('observation-gap', 'ANALYSIS_RESULT_INVALID'), ('wrong-owner', 'PROJECT_NOT_FOUND'),
    ('wrong-principal-and-child', 'ANALYSIS_PRINCIPAL_MISMATCH'),
])
def test_observation_rejects_bad_material_before_replay_or_mutation(monkeypatch, damage, code):
    """Catches bypassed bindings, principal checked after child replay, and bad ordinal acceptance."""
    with outstanding_fragment() as (_, root, archive, repo, port, attempt, args, child, succeeded):
        prefix = f'analysis_attempts/{attempt.attempt_id}'
        if damage.startswith('cancel-'):
            archive.request_analysis_cancel(*args[:-1])
            field, value = {'cancel-hash': ('intent_hash', '0' * 64),
                            'cancel-time': ('requested_at', 'invalid-time'),
                            'cancel-attempt': ('attempt_id', '00000000-0000-4000-8000-000000000099')}[damage]
            corrupt_record(repo, prefix + '/cancel.json',
                           lambda row: (row if field == 'attempt_id' else row['payload']).__setitem__(field, value))
        elif damage == 'intent-kind':
            corrupt_record(repo, prefix + '/intent.json', lambda row: row.__setitem__('kind', 'dispatch'))
        elif damage == 'stored-principal':
            corrupt_record(repo, prefix + '/intent.json',
                           lambda row: row['payload']['principal'].__setitem__('subject', 'foreign-owner'))
        elif damage in {'request-hash', 'wrong-principal-and-child'}:
            corrupt_record(repo, prefix + f'/runs/{child.client_run_key}/request.json',
                           lambda row: row['payload'].__setitem__('intent_hash', '0' * 64))
            if damage == 'wrong-principal-and-child':
                args = (*args[:-1], replace(args[-1], runtime_subject='another-runtime-subject'))
        elif damage == 'observation-gap':
            old_path = prefix + f'/runs/{child.client_run_key}/observations/00000001.json'
            new_path = old_path.replace('00000001.json', '00000002.json')
            repo.git.run(['mv', old_path, new_path])
            repo.git.run(['commit', '-m', 'Synthetic observation ordinal fault'])
        else:
            args = (ProjectActor('foreign-owner'), *args[1:])
        before, head, calls = inventory(root), repo.head(), list(port.calls)
        with monkeypatch.context() as observer:
            trace = GitCalls(attempt.attempt_id)
            trace.observe(observer)
            with pytest.raises((ProjectError, AnalysisError)) as denied:
                archive.record_fragment_observation(*args, child, succeeded)
        assert denied.value.code == code
        assert inventory(root) == before and repo.head() == head and port.calls == calls
        if damage == 'wrong-owner':
            assert trace.calls == []


def test_observation_batch_closes_before_decoding_and_keeps_original_cas(monkeypatch):
    """Catches replay while a view is live or rebasing append onto a post-read HEAD."""
    with outstanding_fragment() as (_, root, archive, repo, port, attempt, args, child, succeeded):
        original_view = CaptureArchiveRepository.open_read_view
        original_append = CaptureArchiveRepository.append_record
        decode = archive._decode_analysis_envelope
        state = {'open': False, 'decoded': 0}
        raced = []
        before, calls = attempt_bytes(repo, attempt.attempt_id), list(port.calls)

        @contextmanager
        def race_after_close(repository):
            with original_view(repository) as view:
                state['open'] = True
                yield view
            state['open'] = False
            if not raced:
                payload = {'probe': 'observation-head-race'}
                receipt = original_append(
                    repository, 'observation-head-race', 'bootstrap',
                    {'bootstrap/observation-head-race.json': canonical_bytes(payload)},
                    expected_head=repository.head(), record_fingerprint=content_hash(payload),
                )
                raced.append(receipt.commit_id)

        def decode_after_close(data, kind):
            assert not state['open']
            state['decoded'] += 1
            return decode(data, kind)

        with monkeypatch.context() as observer:
            observer.setattr(CaptureArchiveRepository, 'open_read_view', race_after_close)
            observer.setattr(archive, '_decode_analysis_envelope', decode_after_close)
            with pytest.raises(ArchiveError) as denied:
                archive.record_fragment_observation(*args, child, succeeded)
        assert denied.value.code == 'ARCHIVE_CHAIN_CONFLICT'
        assert len(raced) == 1 and repo.head() == raced[0] and state['decoded'] >= 3
        assert attempt_bytes(repo, attempt.attempt_id) == before and port.calls == calls
