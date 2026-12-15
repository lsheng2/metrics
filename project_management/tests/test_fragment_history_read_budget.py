"""Independent historical batches must not acquire a new aggregate read quota."""
from dataclasses import replace
from unittest.mock import patch

import pytest

from project_management.app.api.ai_profiles import load_fragment_recipe
from project_management.app.domain.summary_fragment_contracts import FragmentBudget
from project_management.storage.archive_read_view import GitArchiveReadView
from project_management.storage.repository import CaptureArchiveRepository
from project_management.tests.summary_fragment_support import FragmentPort, arguments, prepare, scenario


def accept_one(case, archive, root, source):
    key = case.capture_source(archive, source)
    port = FragmentPort(root)
    _, attempt = prepare(case, archive, port, key, load_fragment_recipe(),
                         FragmentBudget(max_starts=17, max_total_tokens=None))
    port.attempt = attempt
    for _ in range(len(attempt.plan.fragments) + 1):
        request, claimed = archive.claim_fragment_dispatch(*arguments(case), attempt.attempt_id, case.principal())
        assert claimed
        snapshot = port.start(case.principal(), request)
        archive.record_fragment_observation(*arguments(case), attempt.attempt_id, case.principal(), request, snapshot)
        result = port.result(case.principal(), request, snapshot.run_id)
        archive.record_fragment_receipt(*arguments(case), attempt.attempt_id, case.principal(), request, snapshot, result)
    accepted = archive.accept_fragment_analysis(*arguments(case), attempt.attempt_id, case.principal())
    return key, attempt, accepted


@pytest.mark.parametrize('bound', ['objects', 'bytes'])
def test_prior_attempt_batches_keep_their_independent_limits(bound):
    case = scenario()
    with case.archive_service() as (root, archive):
        _, source = case.summary_source()
        histories = []
        for number in range(2):
            changed = replace(source, facts=dict(source.facts, summary=f'Intermittent validation failure history-{number}'))
            key, attempt, accepted = accept_one(case, archive, root, changed)
            histories.append(attempt)
            assert accepted.revision == number + 1
        changed = replace(source, facts=dict(source.facts, summary='Intermittent validation failure current'))
        key = case.capture_source(archive, changed)
        port = FragmentPort(root)
        _, current = prepare(case, archive, port, key, load_fragment_recipe(),
                             FragmentBudget(max_starts=17, max_total_tokens=None))
        repository = archive._read_repository(*arguments(case))
        batches = [repository.list_files(f'analysis_attempts/{attempt.attempt_id}') for attempt in histories]
        assert [len(batch) for batch in batches] == [7, 7]
        if bound == 'objects':
            # Each seven-object attempt fits; both plus current/source/accepted
            # material do not fit a newly shared fifteen-object accounting scope.
            limits = {'max_objects': 15}
        else:
            sizes = [sum(len(repository.read_file(path)) for path in batch) for batch in batches]
            paths = repository.git.run(['ls-tree', '-r', '--name-only', 'refs/heads/main']).stdout.decode().splitlines()
            non_attempt = sum(len(repository.read_file(path)) for path in paths
                              if not path.startswith('analysis_attempts/'))
            limits = {'max_bytes': non_attempt + max(sizes) + 1}
            assert max(sizes) < limits['max_bytes']

        def independent_view(repo):
            return GitArchiveReadView(repo, **limits)

        with patch.object(CaptureArchiveRepository, 'open_read_view', independent_view):
            request, claimed = archive.claim_fragment_dispatch(*arguments(case), current.attempt_id, case.principal())
        assert claimed
        assert request.client_run_key == current.plan.fragments[0].client_run_key
        assert request.deadline_at == current.deadline_at
        assert len(archive._analysis_accepted_history(repository, key)) == 2
