"""Child batches pin reads; fragment appends retain the prevalidation CAS head."""
from contextlib import contextmanager
from unittest.mock import patch

import pytest

from project_management.app.api.ai_profiles import load_fragment_recipe
from project_management.app.domain.capture_values import canonical_bytes, content_hash
from project_management.app.domain.captures import ArchiveError
from project_management.app.domain.summary_fragment_contracts import FragmentBudget
from project_management.services.report_sources import PinnedReadRepository
from project_management.services.summary_fragment_records import read_runs
from project_management.storage.git import GitRunner
from project_management.storage.repository import CaptureArchiveRepository
from project_management.tests.summary_fragment_support import (
    FragmentPort, arguments, capture_large, prepare, scenario,
)


@contextmanager
def first_fragment_receipt():
    case = scenario()
    with case.archive_service() as (root, archive):
        key = capture_large(case, archive)
        port = FragmentPort(root)
        _, attempt = prepare(case, archive, port, key, load_fragment_recipe(),
                             FragmentBudget(max_starts=17, max_total_tokens=None))
        port.attempt = attempt
        request, claimed = archive.claim_fragment_dispatch(*arguments(case), attempt.attempt_id, case.principal())
        assert claimed
        snapshot = port.start(case.principal(), request)
        archive.record_fragment_observation(*arguments(case), attempt.attempt_id, case.principal(), request, snapshot)
        result = port.result(case.principal(), request, snapshot.run_id)
        archive.record_fragment_receipt(*arguments(case), attempt.attempt_id, case.principal(), request, snapshot, result)
        yield case, archive, attempt, request, snapshot, result


def test_progress_reads_attempt_once_and_next_phase_sees_new_append():
    with first_fragment_receipt() as (case, archive, attempt, request, snapshot, result):
        calls = []
        original = GitRunner.run

        def observed(runner, command, **kwargs):
            calls.append(tuple(command))
            return original(runner, command, **kwargs)

        with patch.object(GitRunner, 'run', observed):
            loaded, receipts, active, accepted = archive._fragment_progress(
                *arguments(case), attempt.attempt_id, case.principal(),
            )
        assert loaded.attempt_id == attempt.attempt_id
        assert len(receipts) == 1
        assert receipts[0].request == request and receipts[0].snapshot == snapshot
        assert receipts[0].result == result
        assert active is None and accepted is None
        # A pinned phase gets its head and tree from one bounded history read,
        # not a new process for each already-retained request/observation/receipt.
        assert sum(command[0] == 'log' and '--raw' in command for command in calls) == 1
        assert not [command for command in calls if command[0] == 'rev-parse' and 'refs/heads/main' in command]
        assert sum(command[0] == 'cat-file' for command in calls) == 2

        following, claimed = archive.claim_fragment_dispatch(*arguments(case), attempt.attempt_id, case.principal())
        assert claimed and following.client_run_key == attempt.plan.fragments[1].client_run_key
        _, retained, active, accepted = archive._fragment_progress(*arguments(case), attempt.attempt_id, case.principal())
        assert len(retained) == 1 and active == (following, None) and accepted is None
        assert following.deadline_at == attempt.deadline_at


def test_existing_pinned_reader_replays_original_receipt_after_new_append():
    with first_fragment_receipt() as (case, archive, attempt, request, snapshot, result):
        repository = archive._read_repository(*arguments(case))
        pinned = PinnedReadRepository(archive, repository, repository.head())
        receipts, active = read_runs(archive, pinned, attempt)
        assert active is None and len(receipts) == 1
        assert receipts[0].request == request and receipts[0].snapshot == snapshot
        assert receipts[0].result == result

        following, claimed = archive.claim_fragment_dispatch(*arguments(case), attempt.attempt_id, case.principal())
        assert claimed and following.client_run_key == attempt.plan.fragments[1].client_run_key
        assert repository.head() != pinned.head()
        assert read_runs(archive, pinned, attempt) == (receipts, None)
        assert read_runs(archive, repository, attempt) == (receipts, (following, None))


def test_claim_cannot_rebase_validation_after_a_read_phase_head_change():
    with first_fragment_receipt() as (case, archive, attempt, *_):
        original_view = CaptureArchiveRepository.open_read_view
        original_append = CaptureArchiveRepository.append_record
        raced = []

        @contextmanager
        def competing_append_after_read(repository):
            with original_view(repository) as view:
                validated_head = view.head()
                yield view
            if not raced:
                payload = {'probe': 'competing-head'}
                receipt = original_append(
                    repository, 'read-phase-race', 'bootstrap',
                    {'bootstrap/read-phase-race.json': canonical_bytes(payload)},
                    expected_head=repository.head(), record_fingerprint=content_hash(payload),
                )
                raced.append((validated_head, receipt.commit_id))

        with patch.object(CaptureArchiveRepository, 'open_read_view', competing_append_after_read):
            with pytest.raises(ArchiveError) as denied:
                archive.claim_fragment_dispatch(*arguments(case), attempt.attempt_id, case.principal())
        assert denied.value.code == 'ARCHIVE_CHAIN_CONFLICT'
        assert len(raced) == 1 and raced[0][0] != raced[0][1]
        repository = archive._read_repository(*arguments(case))
        assert repository.head() == raced[0][1]
        next_path = f'analysis_attempts/{attempt.attempt_id}/runs/{attempt.plan.fragments[1].client_run_key}/request.json'
        assert next_path not in repository.list_files(f'analysis_attempts/{attempt.attempt_id}')
