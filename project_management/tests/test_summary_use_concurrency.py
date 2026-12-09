from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier

from django.db import connection, connections
import pytest

from project_management.app.api import ProjectError
from project_management.models import ProjectAuditEvent
from project_management.models_summary_use import SummaryUse, SummaryUseRevision
from project_management.tests.test_input_grants import owned
from project_management.tests.test_summary_use_grants import command, create
from project_management.tests.provider_list_approval_proposal_support import uid
from project_management.tests.supplemental_input_proposal_support import source, revision


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('same_key', [True, False])
def test_concurrent_consent_commands_keep_one_authority_and_audit(owned, same_key):
    s, _, grant = owned
    first = command(grant)
    requests = (first, first if same_key else replace(first, request_id=uid()))
    before = revision(s)
    ready = Barrier(2)

    def execute(request):
        try:
            ready.wait(timeout=10)
            try:
                return create(owned, request, before)
            except ProjectError as error:
                return error.code
        finally:
            native = connection.connection
            try:
                if native is not None:
                    native.close()
            finally:
                connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as workers:
        pending = [workers.submit(execute, request) for request in requests]
        results = [item.result(timeout=30) for item in pending]
    accepted = [item for item in results if not isinstance(item, str)]
    if not accepted:
        assert results == ['PROJECT_BUSY', 'PROJECT_BUSY']
        accepted.append(create(owned, first, before))
    winner = accepted[0]
    assert all(item == winner for item in accepted)
    for request, result in zip(requests, results):
        if isinstance(result, str):
            assert result in ('PROJECT_BUSY', 'INPUT_MODEL_USE_REVISION_CONFLICT')
            if request.request_id == winner.request_id:
                assert create(owned, request, before) == winner
            else:
                with pytest.raises(ProjectError) as denied:
                    create(owned, request, before)
                assert denied.value.code == 'INPUT_MODEL_USE_REVISION_CONFLICT'
    assert SummaryUse.objects.count() == SummaryUseRevision.objects.count() == 1
    assert revision(s) == before + 1
    assert ProjectAuditEvent.objects.filter(kind='input_summary_use_granted').count() == 1
