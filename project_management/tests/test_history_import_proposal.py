"""MIG-11 proposal, deliberately not in the active acceptance manifest."""

from dataclasses import replace
from io import StringIO
import json

from django.core.management import call_command
import pytest

from project_management.app.api import ProjectActor, ProjectError
from project_management.models import Project, ProjectStage
from project_management.tests.history_import_proposal_support import (
    target, prepare, service, selection, preview, apply, assert_item, unchanged, authoritative,
)
from project_management.tests.history_import_source_support import tree, git
from project_management.tests.provider_list_approval_proposal_support import uid

pytestmark = pytest.mark.django_db


@pytest.mark.xfail(reason='IMPORT-F-1 EXP-1 future history import API')
def test_owned_preview_apply_list_item_and_exact_originals(target):
    from project_management.app.api import history_import as api

    s = prepare(target)
    owner = service(api, s)
    before = tree(s.archive_root)
    plan = preview(api, s, owner)
    assert plan.can_import and plan.verification == 'historical_only'
    assert plan.dependency_capture_ids == ('run-1', 'run-2')
    assert plan.english_baseline_required_issue_ids == ('101',)
    assert tree(s.archive_root) == before
    receipt = apply(s, owner, plan)
    assert receipt.verification == 'historical_only'
    assert receipt.original_capture_times == {
        f'run-{n}': source['fetched_at'] for n, source in enumerate(s.donor.sources, 1)
    }
    page = owner.list(s.actor, s.project.id, s.stage.id, limit=1)
    assert [r.import_id for r in page.items] == [receipt.import_id] and page.next_cursor is None
    assert owner.get(s.actor, s.project.id, s.stage.id, receipt.import_id) == receipt
    assert_item(owner, s, receipt)
    unchanged(s)


@pytest.mark.xfail(reason='IMPORT-F-1 EXP-2 future historical language separation')
@pytest.mark.parametrize('language', ['en', 'zh-CN'])
def test_historical_language_never_adopts_current_summary(target, language):
    from project_management.app.api import history_import as api

    s = prepare(target, language=language, current_summary=True)
    owner = service(api, s)
    plan = preview(api, s, owner)
    receipt = apply(s, owner, plan)
    item = assert_item(owner, s, receipt)
    assert item.summaries[0].body['content_language'] == language
    assert plan.english_baseline_required_issue_ids == (() if language == 'en' else ('101',))
    assert all(row.verification == 'historical_only' for row in item.summaries)
    assert s.before[4].summary_id == s.accepted.summary_id
    unchanged(s)


@pytest.mark.xfail(reason='IMPORT-F-2 EXP-3 future apply authority')
@pytest.mark.parametrize('drift', ['owner', 'stage', 'source-head', 'profile', 'plan-hash', 'project-revision'])
def test_apply_refuses_drift_without_current_mutation(target, drift):
    from project_management.app.api import history_import as api

    s = prepare(target)
    owner = service(api, s)
    plan = preview(api, s, owner)
    actor, plan_hash = s.actor, plan.plan_hash
    if drift == 'owner':
        actor = ProjectActor('foreign-owner')
    elif drift == 'stage':
        ProjectStage.objects.filter(pk=s.stage.id).update(definition_hash='f' * 64)
    elif drift == 'source-head':
        s.donor.commit({'new-provenance.json': b'{}'})
    elif drift == 'profile':
        s.records[0]['enabled'] = False
        owner = service(api, s)
    elif drift == 'plan-hash':
        plan_hash = 'f' * 64
    else:
        Project.objects.filter(pk=s.project.id).update(revision=99)
    before, source_before = tree(s.archive_root), tree(s.donor.root)
    with pytest.raises(ProjectError) as rejected:
        apply(s, owner, plan, actor=actor, plan_hash=plan_hash)
    assert rejected.value.code == ('PROJECT_NOT_FOUND' if drift == 'owner' else 'IMPORT_PLAN_CHANGED')
    assert tree(s.archive_root) == before and tree(s.donor.root) == source_before
    assert s.transport.requests == s.provider_before


@pytest.mark.xfail(reason='IMPORT-F-2 EXP-4 future selection admission')
@pytest.mark.parametrize('bad', ['wildcard', 'path', 'workspace', 'unknown-capture'])
def test_rejects_unbound_source_selection(target, bad):
    from project_management.app.api import history_import as api

    s = prepare(target)
    change = {'wildcard': {'capture_ids': ('*',)}, 'path': {'source_id': '../archive'},
              'workspace': {'source_id': 'old-principal'}, 'unknown-capture': {'capture_ids': ('run-99',)}}[bad]
    before = tree(s.archive_root)
    with pytest.raises(ProjectError) as rejected:
        preview(api, s, **change)
    assert rejected.value.code == 'IMPORT_SOURCE_INVALID'
    assert tree(s.archive_root) == before
    unchanged(s)


@pytest.mark.xfail(reason='IMPORT-F-3 EXP-5 future target-only offline reads')
def test_fresh_service_reads_and_retries_after_actual_source_loss(target):
    from project_management.app.api import history_import as api

    s = prepare(target)
    owner = service(api, s)
    plan = preview(api, s, owner)
    key = uid()
    receipt = apply(s, owner, plan, request_id=key)
    old_root = s.donor.root
    offline = old_root.with_name('offline-source')
    old_root.rename(offline)
    before = tree(s.archive_root)
    fresh = service(api, s, with_source=False)
    assert apply(s, fresh, plan, request_id=key) == receipt
    assert fresh.get(s.actor, s.project.id, s.stage.id, receipt.import_id) == receipt
    assert fresh.list(s.actor, s.project.id, s.stage.id).items == (receipt,)
    assert_item(fresh, s, receipt)
    assert tree(s.archive_root) == before and tree(offline) == s.source_before
    assert authoritative(s) == s.before and s.transport.requests == s.provider_before
    with pytest.raises(ProjectError, match='IMPORT_CONFLICT'):
        apply(s, fresh, plan, request_id=key, plan_hash='f' * 64)


@pytest.mark.xfail(reason='IMPORT-F-3 EXP-6 future owner-gated query family')
@pytest.mark.parametrize('operation', ['list', 'get', 'item', 'read_file', 'retry'])
def test_all_retained_consumers_recheck_owner(target, operation):
    from project_management.app.api import history_import as api

    s = prepare(target)
    owner = service(api, s)
    plan, key = preview(api, s, owner), uid()
    receipt = apply(s, owner, plan, request_id=key)
    item = assert_item(owner, s, receipt)
    actor = ProjectActor('other-owner')
    args = (actor, s.project.id, s.stage.id)
    with pytest.raises(ProjectError) as rejected:
        if operation == 'retry':
            apply(s, owner, plan, actor=actor, request_id=key)
        else:
            extra = {'list': (), 'get': (receipt.import_id,),
                     'item': (receipt.import_id, '101'),
                     'read_file': (receipt.import_id, item.files[0].file_id)}[operation]
            getattr(owner, operation)(*args, *extra)
    assert rejected.value.code == 'PROJECT_NOT_FOUND'
    unchanged(s)


@pytest.mark.xfail(reason='IMPORT-F-1 EXP-7 future trusted CLI composition')
def test_cli_preview_apply_and_query_use_real_service(target):
    from project_management.app.api import history_import as api
    from project_management.management.commands.project_history import Command

    s = prepare(target)
    owner = service(api, s)
    command = Command(history_service=owner)
    common = ['--project-id', s.project.id, '--stage-id', s.stage.id]

    def invoke(action, *args):
        out = StringIO()
        call_command(command, action, *common, *args, stdout=out)
        text = out.getvalue()
        assert str(s.donor.root) not in text and 'synthetic-only-token' not in text
        value = json.loads(text)
        assert value['schema_version'] == 1 and value['error'] is None
        return value['result']

    plan = invoke('preview', '--source-id', 'synthetic-source', '--source-commit', s.donor.head,
                  '--capture-id', 'run-3', '--expected-project-revision', str(Project.objects.get(pk=s.project.id).revision))
    receipt = invoke('apply', '--plan-id', plan['plan_id'], '--plan-hash', plan['plan_hash'], '--request-id', uid())
    assert invoke('list')['items'][0]['import_id'] == receipt['import_id']
    assert invoke('get', '--import-id', receipt['import_id']) == receipt
    assert invoke('item', '--import-id', receipt['import_id'], '--item-id', '101')['verification'] == 'historical_only'
    unchanged(s)
