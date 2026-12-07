from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import uuid

import pytest

from project_management.app.domain.capture_values import canonical_bytes, content_hash, decode_json
from project_management.app.domain.captures import ArchiveError, ArchiveStorageConfig
from project_management.app.domain.contracts import ProjectError
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.tests.capture_archive_fixtures import ProjectApiStub
from project_management.tests.report_source_memory import MemoryCaptureArchiveService, MemoryRepositoryFactory
from project_management.tests.summary_fixtures import SummaryScenario
from project_management.tests.test_analysis_cancellation import WritableMemoryRepository


class ClockType(type):
    def __instancecheck__(cls, value):
        return isinstance(value, datetime)


class Clock(datetime, metaclass=ClockType):
    instant = datetime(2026, 10, 26, 9, tzinfo=UTC)

    @classmethod
    def now(cls, tz=None):
        return cls.instant


@contextmanager
def raises_code(error, code):
    with pytest.raises(error) as caught:
        yield
    assert caught.value.code == code


class CountingRepository(WritableMemoryRepository):
    def __init__(self, *args):
        super().__init__(*args)
        self.trace, self.events = [], []
        self.locked = False
        self.identity_valid = True
        self.append_failure = None

    def verify_identity(self):
        self.trace.append(('identity', '', self.locked))
        if not self.identity_valid:
            raise ArchiveError('ARCHIVE_IDENTITY_MISMATCH')
        return super().verify_identity()

    def read_file(self, path, commit='main'):
        self.trace.append(('read', path, self.locked))
        return super().read_file(path, commit)

    def list_files(self, prefix, commit='main'):
        self.trace.append(('list', prefix, self.locked))
        # The SPI does not promise ordering; observation numbering must sort.
        return tuple(reversed(super().list_files(prefix, commit)))

    def append_record(self, record_id, namespace, files, *, expected_head, record_fingerprint):
        self.trace.append(('append', next(iter(files)), self.locked))
        if self.append_failure == 'storage':
            raise ArchiveError('ARCHIVE_STORAGE_UNAVAILABLE')
        if self.append_failure == 'cas':
            self.commit = 'e' * 40
        result = super().append_record(record_id, namespace, files, expected_head=expected_head,
                                       record_fingerprint=record_fingerprint)
        self.events.append((record_id, namespace, dict(files), expected_head, record_fingerprint))
        return result


class PermissionApi(ProjectApiStub):
    deny_at = None

    def get_project(self, actor, project_id):
        if self.calls + 1 == self.deny_at:
            raise ProjectError('PROJECT_NOT_FOUND')
        return super().get_project(actor, project_id)


class LockedArchive(MemoryCaptureArchiveService):
    @contextmanager
    def _locks(self, project, stage):
        with super()._locks(project, stage):
            repository = self.repository_factory.repository
            repository.locked = True
            try:
                yield
            finally:
                repository.locked = False


class TestSummaryJournalReadReuse(SummaryScenario):
    def setup_method(self):
        self.setUp()
        self.project = replace(self.project, id=str(uuid.UUID(int=1)), created_at=Clock.instant)
        self.stage = replace(self.stage, id=str(uuid.UUID(int=2)), created_at=Clock.instant)

    def intent(self, **kwargs):
        return replace(super().intent(**kwargs), capture_id=str(uuid.UUID(int=3)),
                       request_id=str(uuid.UUID(int=4)))

    @contextmanager
    def memory(self, *, dispatched=False, observations=0):
        with TemporaryDirectory() as temporary, patch(
                'project_management.services.summary_journal.datetime', Clock):
            root = Path(temporary) / 'archive'
            root.mkdir()
            repository = CountingRepository(self.project, self.stage, {}, root)
            archive = LockedArchive(
                PermissionApi(self.project, self.stage), MemoryRepositoryFactory(repository),
                ArchiveStorageConfig(root, 'Archive Test', 'archive@example.test', self.limits()),
            )
            key = self.capture_source(archive)
            attempt = archive.prepare_analysis(
                self.actor, self.project.id, self.stage.id, key, self.contract,
                self.principal(), Clock.instant + timedelta(minutes=5),
            ).attempt
            args = (self.actor, self.project.id, self.stage.id, attempt.attempt_id)
            if dispatched:
                assert archive.claim_analysis_dispatch(*args)
            for index in range(observations):
                archive.record_analysis_observation(*args, {'state': 'unknown', 'index': index})
            attempt = archive.read_analysis_attempt(*args)
            repository.trace.clear()
            repository.events.clear()
            archive.project_api.calls = 0
            yield archive, repository, attempt, args

    def counts(self, repository, attempt):
        prefix = f'analysis_attempts/{attempt.attempt_id}'
        return {
            'listings': sum(kind == 'list' and path.startswith(prefix) for kind, path, _ in repository.trace),
            'intent_reads': sum(kind == 'read' and path == prefix + '/intent.json'
                                for kind, path, _ in repository.trace),
            'appends': sum(kind == 'append' for kind, _, _ in repository.trace),
        }

    def corrupt(self, repository, path, value):
        repository.files[path] = canonical_bytes(value)
        repository.commits[path] = repository.commit

    @pytest.mark.parametrize('operation,expected_counts', [
        ('claim', (2, 1, 1)), ('cancel', (3, 2, 1)),
        ('observation', (2, 1, 1)), ('settlement', (4, 1, 1)),
    ])
    def test_event_bytes_state_and_call_local_read_budget(self, operation, expected_counts, record_testsuite_property):
        with self.memory(dispatched=operation in {'observation', 'settlement'},
                         observations=16 if operation == 'settlement' else 0) as (archive, repo, attempt, args):
            prefix = f'analysis_attempts/{attempt.attempt_id}'
            before, head = dict(repo.files), repo.head()
            intent = decode_json(before[prefix + '/intent.json'])
            if operation == 'claim':
                result = archive.claim_analysis_dispatch(*args)
                kind, path, name = 'dispatch', prefix + '/dispatch.json', 'dispatch'
                payload = {'intent_hash': content_hash(intent), 'claimed_at': Clock.instant.isoformat()}
                assert result is True
            elif operation == 'cancel':
                result = archive.request_analysis_cancel(*args)
                kind, path, name = 'cancel', prefix + '/cancel.json', 'cancel'
                payload = {'intent_hash': content_hash(intent), 'requested_at': Clock.instant.isoformat()}
                assert result == replace(attempt, cancel_requested=True)
            elif operation == 'observation':
                payload = {'state': 'unknown', 'code': 'synthetic'}
                assert archive.record_analysis_observation(*args, payload) is None
                kind, path, name = 'observation', prefix + '/observations/00000001.json', 'observation:00000001'
            else:
                snapshot, _ = self.responses(attempt)
                payload = {'snapshot': snapshot}
                assert archive._record_analysis_settlement(*args, payload, self.contract) is None
                kind, path, name = 'settlement', prefix + '/settlement.json', 'settlement'
            envelope = {'schema_version': 2, 'kind': kind, 'attempt_id': attempt.attempt_id, 'payload': payload}
            expected = (str(uuid.uuid5(uuid.UUID(attempt.attempt_id), name)), 'analysis_attempts',
                        {path: canonical_bytes(envelope)}, head, content_hash(envelope))
            assert repo.events == [expected]
            assert repo.files == {**before, path: canonical_bytes(envelope)}
            assert repo.head() != head
            assert all(locked for _, _, locked in repo.trace)
            counts = self.counts(repo, attempt)
            record_testsuite_property(f'spi_counts.{operation}', json.dumps(counts, sort_keys=True))
            record_testsuite_property(f'event_sha256.{operation}', hashlib.sha256(repo.files[path]).hexdigest())
            if operation == 'cancel':
                append_index = next(i for i, row in enumerate(repo.trace) if row[0] == 'append')
                assert ('read', prefix + '/intent.json', True) in repo.trace[append_index + 1:]
                assert ('read', prefix + '/cancel.json', True) in repo.trace[append_index + 1:]
            fresh = archive.read_analysis_attempt(*args)
            assert fresh.dispatched == (operation != 'cancel')
            assert fresh.cancel_requested == (operation == 'cancel')
            if operation in {'observation', 'settlement'}:
                assert archive.read_analysis_observations(*args)[-1] == decode_json(canonical_bytes(payload))
            assert tuple(counts.values()) == expected_counts

    def test_each_operation_revalidates_and_observes_external_cancel(self):
        with self.memory(dispatched=True) as (archive, repo, attempt, args):
            assert archive.claim_analysis_dispatch(*args) is False
            prefix = f'analysis_attempts/{attempt.attempt_id}'
            intent = decode_json(repo.files[prefix + '/intent.json'])
            self.corrupt(repo, prefix + '/cancel.json', {
                'schema_version': 2, 'kind': 'cancel', 'attempt_id': attempt.attempt_id,
                'payload': {'intent_hash': content_hash(intent), 'requested_at': Clock.instant.isoformat()},
            })
            repo.trace.clear()
            before = dict(repo.files)
            with raises_code(AnalysisError, 'ANALYSIS_CANCELED'):
                archive.claim_analysis_dispatch(*args)
            assert repo.files == before and not repo.events
            assert self.counts(repo, attempt) == {'listings': 1, 'intent_reads': 1, 'appends': 0}
            assert repo.trace[0][0] == 'identity'

    @pytest.mark.parametrize('fence', ['before-lock', 'after-lock', 'identity'])
    def test_between_operation_permission_and_identity_changes_are_not_cached(self, fence):
        with self.memory(dispatched=True) as (archive, repo, attempt, args):
            assert archive.claim_analysis_dispatch(*args) is False
            repo.trace.clear()
            archive.project_api.calls = 0
            if fence == 'identity':
                repo.identity_valid = False
                error = ArchiveError
            else:
                archive.project_api.deny_at = 1 if fence == 'before-lock' else 2
                error = ProjectError
            before = dict(repo.files)
            with pytest.raises(error):
                archive.record_analysis_observation(*args, {'state': 'unknown'})
            assert repo.files == before and not repo.events
            assert not any(kind in {'read', 'list', 'append'} for kind, _, _ in repo.trace)

    @pytest.mark.parametrize('damage', [
        'intent-kind', 'intent-attempt', 'principal', 'input-hash', 'project', 'attempt',
        'source-key', 'request-hash', 'cancel-hash', 'cancel-attempt', 'cancel-date',
        'dispatch-hash', 'dispatch-attempt', 'observation-gap', 'observation-file',
    ])
    def test_damaged_material_is_rejected_again_without_append(self, damage):
        with self.memory(dispatched=True) as (archive, repo, attempt, args):
            assert archive.claim_analysis_dispatch(*args) is False
            prefix = f'analysis_attempts/{attempt.attempt_id}'
            path = prefix + '/intent.json'
            value = decode_json(repo.files[path])
            if damage.startswith('cancel-'):
                path = prefix + '/cancel.json'
                value = {'schema_version': 2, 'kind': 'cancel', 'attempt_id': attempt.attempt_id,
                         'payload': {'intent_hash': content_hash(value), 'requested_at': Clock.instant.isoformat()}}
                if damage == 'cancel-hash':
                    value['payload']['intent_hash'] = '0' * 64
                elif damage == 'cancel-attempt':
                    value['attempt_id'] = str(uuid.UUID(int=99))
                else:
                    value['payload']['requested_at'] = 'not-a-date'
            elif damage.startswith('dispatch-'):
                path = prefix + '/dispatch.json'
                value = decode_json(repo.files[path])
                if damage == 'dispatch-hash':
                    value['payload']['intent_hash'] = '0' * 64
                else:
                    value['attempt_id'] = str(uuid.UUID(int=99))
            elif damage.startswith('observation-'):
                path = prefix + ('/observations/00000002.json' if damage == 'observation-gap' else '/observations')
                value = {'schema_version': 2, 'kind': 'observation', 'attempt_id': attempt.attempt_id, 'payload': {}}
            else:
                if damage == 'intent-kind':
                    value['kind'] = 'dispatch'
                elif damage == 'intent-attempt':
                    value['attempt_id'] = str(uuid.UUID(int=99))
                elif damage == 'principal':
                    value['payload']['principal']['subject'] = 'different-owner'
                elif damage == 'input-hash':
                    value['payload']['prepared']['input_hash'] = '0' * 64
                elif damage in {'project', 'attempt'}:
                    value['payload'][damage + '_id'] = str(uuid.UUID(int=99))
                elif damage == 'source-key':
                    value['payload']['source_key']['stable_id'] = 'different-item'
                else:
                    value['payload']['request']['input_sha256'] = '0' * 64
            self.corrupt(repo, path, value)
            before = dict(repo.files)
            repo.trace.clear()
            with pytest.raises(AnalysisError):
                archive.record_analysis_observation(*args, {'state': 'unknown'})
            assert repo.files == before and not repo.events
            assert not any(row[0] == 'append' for row in repo.trace)
            if damage not in {'cancel-hash', 'cancel-attempt', 'cancel-date', 'dispatch-hash',
                              'dispatch-attempt', 'observation-gap', 'observation-file'}:
                assert not any(row[0] == 'list' for row in repo.trace)

    def test_observation_sorting_limits_and_settlement_replay_conflict(self):
        with self.memory(dispatched=True, observations=16) as (archive, repo, attempt, args):
            assert [row['index'] for row in archive.read_analysis_observations(*args)] == list(range(16))
            before = dict(repo.files)
            with raises_code(AnalysisError, 'ANALYSIS_OBSERVATION_LIMIT'):
                archive.record_analysis_observation(*args, {'state': 'unknown'})
            assert repo.files == before and not repo.events
            snapshot, _ = self.responses(attempt)
            payload = {'snapshot': snapshot}
            archive._record_analysis_settlement(*args, payload, self.contract)
            settled, head = dict(repo.files), repo.head()
            assert archive._record_analysis_settlement(*args, payload, self.contract) is None
            with raises_code(AnalysisError, 'ANALYSIS_RESULT_INVALID'):
                archive._record_analysis_settlement(*args, dict(payload, changed=True), self.contract)
            assert repo.files == settled and repo.head() == head and len(repo.events) == 1
            assert archive.read_analysis_observations(*args)[-1] == decode_json(canonical_bytes(payload))

    @pytest.mark.parametrize('failure,code', [
        ('quota', 'ARCHIVE_QUOTA_EXCEEDED'), ('storage', 'ARCHIVE_STORAGE_UNAVAILABLE'),
        ('cas', 'ARCHIVE_CHAIN_CONFLICT'),
    ])
    def test_append_admission_and_cas_failures_preserve_journal(self, failure, code):
        with self.memory(dispatched=True) as (archive, repo, attempt, args):
            if failure == 'quota':
                (archive.config.root / 'quota-fill').write_bytes(b'filled')
                archive.config = replace(archive.config, limits=replace(archive.config.limits, max_root_bytes=1))
            else:
                repo.append_failure = failure
            before = dict(repo.files)
            with raises_code(ArchiveError, code):
                archive.record_analysis_observation(*args, {'state': 'unknown'})
            assert repo.files == before and not repo.events
            assert self.counts(repo, attempt)['appends'] == (0 if failure == 'quota' else 1)

    def test_nonlocked_read_attempt_and_observations_keep_their_read_contract(self):
        with self.memory(dispatched=True, observations=2) as (archive, repo, attempt, args):
            assert archive.read_analysis_attempt(*args) == attempt
            assert self.counts(repo, attempt) == {'listings': 2, 'intent_reads': 1, 'appends': 0}
            assert not any(locked for _, _, locked in repo.trace)
            repo.trace.clear()
            assert archive.read_analysis_observations(*args) == (
                {'state': 'unknown', 'index': 0}, {'state': 'unknown', 'index': 1},
            )
            assert self.counts(repo, attempt) == {'listings': 4, 'intent_reads': 1, 'appends': 0}


class TestSummaryJournalQuotedPaths(SummaryScenario):
    """L1 real Git; select separately from the memory-only class above."""

    def setup_method(self):
        self.setUp()

    @pytest.mark.parametrize('location', ['sibling', 'observation'])
    def test_quoted_git_paths_preserve_direct_collector_refusal(self, location, record_testsuite_property):
        with self.archive_service() as (root, archive):
            source_key = self.capture_source(archive)
            attempt = archive.prepare_analysis(
                self.actor, self.project.id, self.stage.id, source_key, self.contract,
                self.principal(), datetime.now(UTC) + timedelta(minutes=5),
            ).attempt
            args = (self.actor, self.project.id, self.stage.id, attempt.attempt_id)
            assert archive.claim_analysis_dispatch(*args) is True
            repository = archive.repository_factory.open(
                archive.config, self.project, self.stage, self.actor.subject,
            )
            repository.verify_identity()
            prefix = f'analysis_attempts/{attempt.attempt_id}'
            directory = 'observations' if location == 'observation' else 'notes'
            relative = f'{prefix}/{directory}/é.json'
            path = self.archive_path(root) / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'{}')
            repository.git.run(['add', '--', relative])
            repository.git.run(['commit', '-m', 'Synthetic quoted-path corruption fixture'])
            head = repository.head()
            parent_rows = repository.list_files(prefix)
            observation_rows = repository.list_files(prefix + '/observations')
            quoted = f'"{prefix}/{directory}/' + r'\303\251.json"'
            assert quoted in parent_rows
            assert observation_rows == ((quoted,) if location == 'observation' else ())
            try:
                direct = archive._analysis_observation_paths(repository, attempt.attempt_id)
            except AnalysisError as error:
                direct = error.code
            assert direct == ('ANALYSIS_INVALID' if location == 'observation' else [])
            try:
                claimed = archive.claim_analysis_dispatch(*args)
            except AnalysisError as error:
                claimed = error.code
            after = repository.head()
            record_testsuite_property('quoted_git.' + location, json.dumps({
                'parent_rows': parent_rows, 'observation_rows': observation_rows,
                'direct_collector': direct, 'business_claim': claimed,
                'head_before': head, 'head_after': after,
            }, sort_keys=True))
            assert after == head
            assert claimed == ('ANALYSIS_INVALID' if location == 'observation' else False)
