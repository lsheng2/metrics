"""Closure, rollback and recovery are part of MIG-11, not optional later slices."""

import pytest

from project_management.app.api import ProjectError
from project_management.app.api.capture_archive import ArchiveError
from project_management.tests.history_import_proposal_support import (
    target, prepare, service, preview, apply, assert_item, unchanged, authoritative,
)
from project_management.tests.history_import_source_support import tree, git, digest
from project_management.tests.provider_list_approval_proposal_support import uid

pytestmark = pytest.mark.django_db


@pytest.mark.xfail(reason='IMPORT-F-2 EXP-8 future segmented closure validation')
@pytest.mark.parametrize('mutation', ['valid', 'missing', 'self', 'order', 'foreign', 'artifact'])
def test_segment_closure_is_logical_and_physical_not_just_manifest_hashes(target, mutation):
    from project_management.app.api import history_import as api

    s = prepare(target, segments=True, mutation=mutation if mutation not in ('valid', 'artifact') else None)
    if mutation == 'artifact':
        (s.donor.root / 'artifacts' / digest(s.donor.report) / 'payload').write_bytes(b'corrupt')
    source_before, before = tree(s.donor.root), tree(s.archive_root)
    owner = service(api, s)
    if mutation == 'valid':
        receipt = apply(s, owner, preview(api, s, owner))
        item = assert_item(owner, s, receipt)
        assert any('/segments/' in row.source_path for row in item.files)
        unchanged(s)
    else:
        with pytest.raises(ProjectError) as rejected:
            preview(api, s, owner)
        assert rejected.value.code == 'IMPORT_SOURCE_INVALID'
        assert tree(s.archive_root) == before and tree(s.donor.root) == source_before
        assert authoritative(s) == s.before


@pytest.mark.xfail(reason='IMPORT-F-3 EXP-9 future atomic archive publication and reconciliation')
@pytest.mark.parametrize('fault', ['object-copy', 'before-commit', 'after-commit'])
def test_partial_archive_failure_and_lost_response_replay(target, monkeypatch, fault):
    from project_management.app.api import history_import as api
    from project_management.storage.objects import ObjectStore
    from project_management.storage.repository import CaptureArchiveRepository

    s = prepare(target)
    owner = service(api, s)
    plan, key = preview(api, s, owner), uid()
    repository = s.pipeline_value.archive.repository_factory.open(
        s.pipeline_value.archive.config, s.project, s.stage, s.actor.subject)
    original_head = repository.head()
    calls = []
    with monkeypatch.context() as patch:
        if fault == 'object-copy':
            put = ObjectStore.put

            def failing_put(store, *args, **kwargs):
                result = put(store, *args, **kwargs)
                calls.append(result)
                if len(calls) == 2:
                    raise OSError('synthetic partial object write')
                return result

            patch.setattr(ObjectStore, 'put', failing_put)
        else:
            append = CaptureArchiveRepository.append_record

            def failing_append(repo, record_id, namespace, files, **kwargs):
                if namespace != 'history_imports':
                    return append(repo, record_id, namespace, files, **kwargs)
                calls.append(namespace)
                if fault == 'before-commit':
                    raise OSError('synthetic pre-commit failure')
                result = append(repo, record_id, namespace, files, **kwargs)
                raise OSError('synthetic committed response loss')

            patch.setattr(CaptureArchiveRepository, 'append_record', failing_append)
        with pytest.raises(ProjectError) as rejected:
            apply(s, owner, plan, request_id=key)
        assert rejected.value.code == 'IMPORT_STORAGE_UNAVAILABLE'
    assert calls, 'Fault must actually intersect the real archive write SPI'
    unchanged(s)
    committed = repository.head()
    if fault != 'after-commit':
        assert committed == original_head
        assert owner.list(s.actor, s.project.id, s.stage.id).items == ()
        receipt = apply(s, service(api, s), plan, request_id=key)
    else:
        assert committed != original_head
        offline = s.donor.root.with_name('offline-source')
        s.donor.root.rename(offline)
        receipt = apply(s, service(api, s, with_source=False), plan, request_id=key)
        assert repository.head() == committed
        assert tree(offline) == s.source_before
    fresh = service(api, s, with_source=fault != 'after-commit')
    before_retry = tree(s.archive_root)
    assert apply(s, fresh, plan, request_id=key) == receipt
    assert tree(s.archive_root) == before_retry
    assert_item(fresh, s, receipt)
    assert authoritative(s) == s.before and s.transport.requests == s.provider_before


@pytest.mark.xfail(reason='IMPORT-F-2 EXP-10 future source and target visibility barriers')
@pytest.mark.parametrize('barrier', ['source-later-head', 'target-definition', 'target-rollback', 'target-object-loss'])
def test_barriers_do_not_turn_retained_bytes_into_current_evidence(target, barrier):
    from project_management.app.api import history_import as api
    from project_management.models import ProjectStage

    s = prepare(target)
    if barrier == 'source-later-head':
        # Select the old commit after a later complete absence at the source HEAD.
        selected = s.donor.head
        s.donor.add_capture(s.donor.sources[-1], absent=True)
        owner = service(api, s)
        plan = preview(api, s, owner, source_commit=selected)
        assert plan.readable_sources == () and plan.summaries == ()
        assert any(row.role == 'provenance_only' for row in plan.files)
        return
    owner = service(api, s)
    plan = preview(api, s, owner)
    receipt = apply(s, owner, plan)
    item = assert_item(owner, s, receipt)
    if barrier == 'target-definition':
        ProjectStage.objects.filter(pk=s.stage.id).update(definition_hash='e' * 64)
        expected = 'IMPORT_SOURCE_UNAUTHORIZED'
    elif barrier == 'target-rollback':
        # Owned synthetic fault only: do not rewrite any real/user data archive.
        repository = s.pipeline_value.archive.repository_factory.open(
            s.pipeline_value.archive.config, s.project, s.stage, s.actor.subject)
        git(repository.archive, 'update-ref', 'refs/heads/main', receipt.parent_commit_id)
        expected = 'IMPORT_NOT_FOUND'
    else:
        reference = next(row for row in item.files if row.source_kind == 'artifact')
        path = (s.archive_root / 'projects' / s.project.id / 'stages' / s.stage.id /
                'objects' / 'sha256' / reference.sha256 / 'payload')
        path.unlink()
        expected = 'IMPORT_SOURCE_INVALID'
    before = tree(s.archive_root)
    with pytest.raises(ProjectError) as rejected:
        owner.item(s.actor, s.project.id, s.stage.id, receipt.import_id, '101')
    assert rejected.value.code == expected
    assert tree(s.archive_root) == before and tree(s.donor.root) == s.source_before
