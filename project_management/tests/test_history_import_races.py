from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import connection, connections
import pytest

from project_management.app.api import ProjectError
from project_management.app.api import history_import as api
from project_management.models import ProjectHistoryImportCommand
from project_management.tests.history_import_proposal_support import (
    target, prepare, service, preview, apply, unchanged,
)
from project_management.tests.history_import_source_support import git


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('same_key', [True, False])
def test_concurrent_requests_publish_once_under_real_orm_and_archive_cas(target, same_key):
    s = prepare(target)
    owner = service(api, s)
    plan = preview(api, s, owner)
    start = Barrier(2)
    keys = ('duplicate-key', 'duplicate-key' if same_key else 'competing-key')

    def run(key):
        try:
            worker = service(api, s)
            start.wait(timeout=20)
            try:
                return apply(s, worker, plan, request_id=key)
            except ProjectError as error:
                return error.code
        finally:
            # Django deliberately leaves in-memory SQLite handles open. These
            # two thread-local native handles belong to this test's workers.
            native = connection.connection
            try:
                if native is not None:
                    native.close()
            finally:
                connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run, key) for key in keys]
        results = [f.result(timeout=150) for f in futures]
    receipts = [result for result in results if not isinstance(result, str)]
    if not receipts:
        # SQLite may reject both overlapping lock upgrades. Neither is success;
        # recovery must use an original key and the persisted original budget.
        assert results == ['IMPORT_STORAGE_UNAVAILABLE', 'IMPORT_STORAGE_UNAVAILABLE']
        receipts.append(apply(s, service(api, s), plan, request_id=keys[0]))
    assert len({receipt.import_id for receipt in receipts}) == 1
    winner = receipts[0]
    for key, result in zip(keys, results):
        if isinstance(result, str):
            assert result in ('IMPORT_STORAGE_UNAVAILABLE', 'IMPORT_PLAN_CHANGED'), results
            if same_key or key == winner.request_id:
                assert apply(s, service(api, s), plan, request_id=key) == winner
            else:
                with pytest.raises(ProjectError, match='IMPORT_PLAN_CHANGED'):
                    apply(s, service(api, s), plan, request_id=key)
    rows = ProjectHistoryImportCommand.objects.filter(commit_id__isnull=False)
    assert rows.count() == 1 and rows.get().import_id == winner.import_id
    repo = s.pipeline_value.archive.repository_factory.open(
        s.pipeline_value.archive.config, s.project, s.stage, s.actor.subject)
    assert int(git(repo.archive, 'rev-list', '--count', f'{plan.target_archive_head}..HEAD')) == 1
    assert [r.import_id for r in owner.list(s.actor, s.project.id, s.stage.id).items] == [winner.import_id]
    unchanged(s)
