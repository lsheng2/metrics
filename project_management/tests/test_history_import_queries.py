import base64
from io import StringIO
import json

from django.core.management import call_command
from django.core.management.base import CommandError
import pytest

from project_management.app.api import ProjectError
from project_management.app.api import history_import as api
from project_management.models import Project, ProjectHistoryImportCommand
from project_management.tests.history_import_proposal_support import (
    target, prepare, service, preview, apply, unchanged,
)
from project_management.tests.history_import_source_support import canonical, git, NativeSource


@pytest.mark.django_db
def test_cursor_is_bounded_and_bound_to_owned_head_and_real_receipts(target):
    s = prepare(target)
    owner = service(api, s)
    first = apply(s, owner, preview(api, s, owner), request_id='first')
    second = apply(s, owner, preview(api, s, owner), request_id='second')
    args = s.actor, s.project.id, s.stage.id
    page = owner.list(*args, limit=1)
    assert [r.import_id for r in page.items] == [second.import_id]
    assert page.next_cursor
    tail = owner.list(*args, limit=1, after=page.next_cursor)
    assert [r.import_id for r in tail.items] == [first.import_id] and tail.next_cursor is None
    cursor = json.loads(base64.urlsafe_b64decode(page.next_cursor))
    for changed in ({**cursor, 'scope': 'f' * 64}, {**cursor, 'last': 'f' * 64}):
        with pytest.raises(ProjectError, match='IMPORT_PLAN_CHANGED'):
            owner.list(*args, limit=1, after=base64.urlsafe_b64encode(canonical(changed)).decode())
    with pytest.raises(ProjectError, match='IMPORT_SOURCE_INVALID'):
        owner.list(*args, after='not/base64?')
    with pytest.raises(ProjectError, match='IMPORT_LIMIT'):
        owner.list(*args, after='x' * 1025)
    for limit in (0, 101, True):
        with pytest.raises(ProjectError, match='IMPORT_LIMIT'):
            owner.list(*args, limit=limit)
    repo = s.pipeline_value.archive.repository_factory.open(
        s.pipeline_value.archive.config, s.project, s.stage, s.actor.subject)
    git(repo.archive, 'commit', '--allow-empty', '-m', 'owned cursor head drift')
    with pytest.raises(ProjectError, match='IMPORT_PLAN_CHANGED'):
        owner.list(*args, limit=1, after=page.next_cursor)
    unchanged(s)


@pytest.mark.django_db
def test_default_cli_composition_uses_real_service_and_rechecks_profile(target, settings):
    s = prepare(target)
    settings.METRICS_PROJECT_ARCHIVE_ROOT = str(s.archive_root)
    settings.METRICS_PROJECT_ARCHIVE_AUTHOR_NAME = s.pipeline_value.archive.config.author_name
    settings.METRICS_PROJECT_ARCHIVE_AUTHOR_EMAIL = s.pipeline_value.archive.config.author_email
    settings.METRICS_PROJECT_HISTORY_SOURCES = [{
        'source_id': 'synthetic-source', 'root': str(s.donor.root), 'source_workspace_id': 'synthetic',
    }]
    common = ['--project-id', s.project.id, '--stage-id', s.stage.id]

    def invoke(action, *args):
        stream = StringIO()
        call_command('project_history', action, *common, *args, stdout=stream)
        text = stream.getvalue()
        assert str(s.donor.root) not in text and 'synthetic-only-token' not in text
        assert 'old-principal' not in text and 'https://' not in text
        value = json.loads(text)
        assert value['schema_version'] == 1 and value['error'] is None
        return value['result']

    plan = invoke('preview', '--source-id', 'synthetic-source', '--source-commit', s.donor.head,
                  '--capture-id', 'run-3', '--expected-project-revision', str(Project.objects.get(pk=s.project.id).revision))
    receipt = invoke('apply', '--plan-id', plan['plan_id'], '--plan-hash', plan['plan_hash'], '--request-id', 'default-cli')
    row = ProjectHistoryImportCommand.objects.get(request_id='default-cli')
    assert 0 < (row.deadline_at - row.accepted_at).total_seconds() <= 120
    assert invoke('get', '--import-id', receipt['import_id']) == receipt
    item = invoke('item', '--import-id', receipt['import_id'], '--item-id', '101')
    reference = next(f for f in item['files'] if f['content_type'] == 'text/plain')
    raw = invoke('read-file', '--import-id', receipt['import_id'], '--file-id', reference['file_id'])
    assert base64.b64decode(raw['base64']) == s.donor.report
    unchanged(s)
    s.records[0]['enabled'] = False
    with pytest.raises(CommandError, match='IMPORT_SOURCE_UNAUTHORIZED'):
        invoke('get', '--import-id', receipt['import_id'])


def test_native_inventory_obeys_actual_byte_quota(tmp_path):
    from project_management.history_import.native import NativeHistoryReader

    source = NativeSource(tmp_path / 'source')
    reader = NativeHistoryReader(
        api.HistorySourceBinding('owned', source.root, 'synthetic'),
        api.HistoryImportSelection('owned', source.head, ('run-3',)), max_bytes=8,
    )
    with pytest.raises(ProjectError, match='IMPORT_LIMIT'):
        reader.inspect()
