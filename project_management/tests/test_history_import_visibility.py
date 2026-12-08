import pytest

from project_management.app.api import ProjectError
from project_management.app.api import history_import as api
from project_management.tests.history_import_f2_support import MixedSource
from project_management.tests.history_import_proposal_support import prepare, service, preview, apply, unchanged
from project_management.tests.history_import_source_support import snapshot, tree
from project_management.tests.provider_list_capture_proposal_support import CaptureScenario


@pytest.mark.django_db
def test_hidden_material_never_leaks_through_retained_files_or_mixed_item(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    s.stage = s.approve(ids=('101', '102'))
    s.pipeline_value = s.pipeline()
    prepare(s)
    s.donor = MixedSource(tmp_path / 'mixed-source')
    selected = s.donor.head
    s.donor.add_capture(snapshot(4, s.donor.contract['rule_hash']), absent=True)
    s.source_before = tree(s.donor.root)
    owner = service(api, s)
    plan = preview(api, s, owner, source_commit=selected)
    assert {r['issue_id'] for r in plan.readable_sources} == {'102'}
    receipt = apply(s, owner, plan)
    dangerous = [f for f in plan.files if f.source_kind == 'artifact'
                 or '101/' in f.source_path or '/analysis/' in f.source_path
                 or 'model-inputs/' in f.source_path]
    assert any(f.source_kind == 'artifact' for f in dangerous)
    assert any('model-inputs/' in f.source_path for f in dangerous)
    leaked = []
    for file in dangerous:
        try:
            owner.read_file(s.actor, s.project.id, s.stage.id, receipt.import_id, file.file_id)
        except ProjectError as error:
            assert error.code == 'IMPORT_SOURCE_UNAUTHORIZED'
        else:
            leaked.append(file.source_path)
    item = owner.item(s.actor, s.project.id, s.stage.id, receipt.import_id, '102')
    exposed = {f.file_id for f in item.files} & {f.file_id for f in dangerous}
    assert not leaked and not exposed, (leaked, exposed)
    assert any(f.source_path.startswith('raw/issues/102/') for f in item.files)
    unchanged(s)


@pytest.mark.django_db
def test_source_root_replacement_during_copy_never_publishes(tmp_path, monkeypatch):
    from project_management.storage.objects import ObjectStore
    from project_management.tests.history_import_proposal_support import authoritative

    s = CaptureScenario(tmp_path, monkeypatch)
    s.stage = s.approve(ids=('101',))
    s.pipeline_value = s.pipeline()
    prepare(s)
    owner = service(api, s)
    plan = preview(api, s, owner)
    repo = s.pipeline_value.archive.repository_factory.open(
        s.pipeline_value.archive.config, s.project, s.stage, s.actor.subject)
    head = repo.head()
    original_put = ObjectStore.put
    copied = []
    def replace_root(store, *args, **kwargs):
        ref = original_put(store, *args, **kwargs)
        copied.append(ref)
        if len(copied) == 1:
            s.donor.root.rename(s.donor.root.with_name('offline-original'))
            for path in ('archive/.git', 'artifacts'):
                (s.donor.root / path).mkdir(parents=True, exist_ok=True)
        return ref
    monkeypatch.setattr(ObjectStore, 'put', replace_root)
    with pytest.raises(ProjectError, match='IMPORT_PLAN_CHANGED'):
        apply(s, owner, plan)
    assert len(copied) == 1 and repo.head() == head
    assert owner.list(s.actor, s.project.id, s.stage.id).items == ()
    assert authoritative(s) == s.before and s.transport.requests == s.provider_before
