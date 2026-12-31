"""Current SQL authority must not become an immutable-Git cache entry."""
import hashlib

import pytest

from project_management.app.api.reports import ReportSelection, ReportSourceReader
from project_management.app.domain.capture_values import content_hash
from project_management.storage.git import GitRunner
from project_management.tests.supplemental_ai_proposal_support import advance, revoke_use, source  # noqa: F401
from project_management.tests.test_supplemental_summary_consumers import selected


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('window', ['during', 'between'])
def test_current_revocation_is_observed_without_caching_permission(source, monkeypatch, window):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    example, service, port, use, prepared = selected(source)
    accepted = advance(example, service, prepared).accepted
    case, archive = example.scenario, service.archive
    args = case.actor, case.project.id, case.stage.id
    selection = ReportSelection(example.receipt.capture_id)
    reader = ReportSourceReader(archive, service.contract)
    repository = archive._read_repository(*args)
    path = f'accepted_summaries/{content_hash(prepared.attempt.source_key)}/00000001.json'
    raw = repository.read_file(path)
    oid = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
    head, calls = repository.head(), list(port.calls)
    with CaptureQueriesContext(connection) as queries:
        original = reader.read(*args, selection)
    assert original.rows[0].summary_ref.summary_id == accepted.summary_id
    # This is intentionally NOT a zero-SQL-write assertion: the real no-change
    # UPDATE continues to acquire the same lock used by grant/revoke CAS.
    assert any(row['sql'].lstrip().upper().startswith('UPDATE ') for row in queries)
    revoked = []
    if window == 'between':
        revoked.append(revoke_use(example, use))
    else:
        original_run = GitRunner.run

        def revoke_after_accepted_body(runner, arguments, **kwargs):
            result = original_run(runner, arguments, **kwargs)
            selected_body = (arguments[0] == 'show' and arguments[1].endswith(':' + path)) or (
                arguments == ['cat-file', '--batch'] and oid.encode() + b'\n' in kwargs['input_data'])
            if selected_body and not revoked:
                revoked.append(None)
                revoked[0] = revoke_use(example, use)
            return result

        monkeypatch.setattr(GitRunner, 'run', revoke_after_accepted_body)
    current = reader.read(*args, selection)
    assert len(revoked) == 1
    row = current.rows[0]
    assert (row.pending_reason, row.summary_ref, row.what, row.evidence, row.status) == (
        'summary_authority_revoked', None, None, (), 'Open',
    )
    assert current.source_commit == head == repository.head()
    assert repository.read_file(path) == raw
    assert port.calls == calls
