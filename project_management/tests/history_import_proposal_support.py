"""Real target API/ORM/archive setup, lazy until missing API admission succeeds."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from project_management.app.api import ProjectActor
from project_management.models import Project
from project_management.tests.provider_list_capture_proposal_support import CaptureScenario, assert_closed
from project_management.tests.provider_list_approval_proposal_support import rows, uid
from project_management.tests.history_import_source_support import NativeSource, digest, git, tree


@pytest.fixture
def target(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    s.stage = s.approve(ids=('101',))
    s.pipeline_value = s.pipeline()
    return s


def prepare(s, *, segments=False, language='zh-CN', mutation=None, current_summary=False):
    s.current = s.pipeline_value.capture.capture(s.capture_context(s.stage))
    assert s.current.complete and not s.current.failure_code
    assert_closed(s)
    s.donor = NativeSource(s.root / 'native-source', segments=segments, language=language, mutation=mutation)
    if current_summary:
        seed_current_summary(s)
    s.before = authoritative(s)
    s.source_before = tree(s.donor.root)
    s.provider_before = list(s.transport.requests)
    return s


def authoritative(s):
    a = s.pipeline_value.archive
    capture = a.read_capture(s.actor, s.project.id, s.stage.id, s.current.capture_id)
    chain = a.source_chain(s.actor, s.project.id, s.stage.id, s.key(s.stage, '101'))
    repo = s.archive_root / 'projects' / s.project.id / 'stages' / s.stage.id / 'archive'
    # Exact current namespaces, not HEAD: an import may append a separate historical record.
    current_paths = git(repo, 'ls-tree', '-r', 'HEAD', '--', 'captures', 'accepted_summaries',
                        'analysis_adoptions', 'report_publications', 'source_resolution')
    current_rows = {name: values for name, values in rows().items() if name not in (
        'project_management.ProjectHistoryImportPlan', 'project_management.ProjectHistoryImportCommand',
    )}
    review = (a.read_analysis_review(s.actor, s.project.id, s.stage.id, s.accepted.summary_id)
              if hasattr(s, 'accepted') else None)
    return current_rows, capture, chain, current_paths, review


def seed_current_summary(s):
    from project_management.app.api.ai_profiles import load_task_contract
    from project_management.app.api.summary_analysis import SummaryAnalysisService
    from project_management.tests.provider_list_capture_proposal_support import SummaryPort

    contract = load_task_contract('metrics.project_summary')
    port = SummaryPort(contract)  # Only the external task-run SPI, not acceptance/storage.
    owner = SummaryAnalysisService(s.pipeline_value.archive, contract, port)
    args = s.actor, s.project.id, s.stage.id
    prepared = owner.prepare(*args, s.key(s.stage, '101'), principal=s.principal_value(),
                             deadline_at=datetime.now(UTC) + timedelta(minutes=3))
    result = owner.advance(*args, prepared.attempt.attempt_id, principal=s.principal_value())
    assert result.state == 'accepted' and result.accepted is not None
    s.accepted = result.accepted


def unchanged(s):
    assert authoritative(s) == s.before
    assert tree(s.donor.root) == s.source_before
    assert s.transport.requests == s.provider_before


def service(api, s, *, with_source=True):
    # Only filesystem access is supplied; parsing, authorization and import are real.
    sources = (api.HistorySourceBinding('synthetic-source', s.donor.root, 'synthetic'),) if with_source else ()
    return api.HistoryImportService(s.api, s.pipeline_value.archive, source_bindings=sources,
                                   profile_registry=s.registry())


def selection(api, s, **changes):
    values = dict(source_id='synthetic-source', source_commit=s.donor.head, capture_ids=('run-3',))
    values.update(changes)
    return api.HistoryImportSelection(**values)


def preview(api, s, owner=None, **changes):
    return (owner or service(api, s)).preview(
        s.actor, s.project.id, s.stage.id, selection(api, s, **changes),
        expected_project_revision=Project.objects.get(pk=s.project.id).revision,
    )


def apply(s, owner, plan, *, request_id=None, plan_hash=None, actor=None):
    return owner.apply(actor or s.actor, s.project.id, s.stage.id, plan.plan_id,
                       expected_plan_hash=plan_hash or plan.plan_hash,
                       request_id=request_id or uid(),
                       deadline_at=datetime.now(UTC) + timedelta(minutes=2))


def assert_item(owner, s, receipt):
    item = owner.item(s.actor, s.project.id, s.stage.id, receipt.import_id, '101')
    assert item.verification == 'historical_only'
    assert [row.snapshot['capture_id'] for row in item.sources] == ['capture-1', 'capture-2', 'capture-3']
    assert [[v['body'] for v in row.snapshot['comments']] for row in item.sources] == [['A'], ['A', 'B'], ['A', 'B', 'C']]
    assert [row.snapshot['source_hash'] for row in item.sources] == [v['source_hash'] for v in s.donor.sources]
    assert item.summaries[0].body['what'] == '启动失败'
    assert item.summaries[0].body['generated_at'] == '2026-10-23T00:01:00+00:00'
    assert {(ref.source_commit, ref.source_path) for ref in item.files if ref.source_kind == 'git_blob'} == set(s.donor.expected_files)
    assert len([ref for ref in item.files if ref.source_kind == 'artifact']) == 1
    for reference in item.files:
        raw = owner.read_file(s.actor, s.project.id, s.stage.id, receipt.import_id, reference.file_id)
        expected = s.donor.report if reference.source_kind == 'artifact' else s.donor.expected_files[
            (reference.source_commit, reference.source_path)]
        assert raw == expected
        assert reference.sha256 == digest(expected) and reference.size_bytes == len(expected)
    return item
