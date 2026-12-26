"""Manifest transport owns a clock, not replay, dependency IO or SQL authority."""
from contextlib import contextmanager

import pytest

from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_profile
from project_management.app.api.reports import ReportError, ReportSelection, ReportSourceReader
from project_management.storage.repository import CaptureArchiveRepository
from project_management.tests.supplemental_ai_proposal_support import capture_example, source  # noqa: F401
from project_management.tests.summary_fragment_support import drive
from project_management.tests.test_summary_fragment_authority_proposal import (
    FRAGMENT_PROFILE, MERGE_PROFILE, UncitedSupplementalFragmentPort, actor_arguments, setup, use_for,
)


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('purpose', ['standup', 'historical_export'])
def test_manifest_view_is_closed_before_independent_replay_and_current_authority(source, monkeypatch, purpose):
    from project_management.services import archive_reads, summary_dependencies

    example = capture_example(source)
    fragment = use_for(example, load_task_profile(FRAGMENT_PROFILE))
    merge = use_for(example, load_task_profile(MERGE_PROFILE))
    case, archive, service, port, attempt = setup(
        example, load_fragment_recipe(), fragment, merge, port_type=UncitedSupplementalFragmentPort,
    )
    accepted = drive(case, service, attempt)
    assert not any(ref.startswith('supplemental:') for ref in accepted.candidate['evidence'])
    args = actor_arguments(example)
    repository = archive._read_repository(*args)
    head, inventory, calls = repository.head(), source.inventory(), list(port.calls)
    views, phases = [], []
    open_view = CaptureArchiveRepository.open_read_view

    @contextmanager
    def observed_scope(repository):
        with open_view(repository) as view:
            views.append(view)
            yield view

    # These observers always execute the real parser, retained resolution and
    # authority boundary. Only the first transport view's test clock advances.
    decode = archive_reads.manifest_from_bytes

    def observed_decode(raw):
        phases.append(('decode', views[0]._closed))
        return decode(raw)

    historical = summary_dependencies.historical_supplemental

    def observed_dependency(*args, **kwargs):
        transport = views[0]
        phases.append(('dependency', transport._closed))
        transport.clock = lambda: transport.deadline + 1
        return historical(*args, **kwargs)

    boundary = archive._summary_boundary

    @contextmanager
    def observed_authority(*args, **kwargs):
        phases.append(('authority', views[0]._closed))
        with boundary(*args, **kwargs):
            yield

    monkeypatch.setattr(CaptureArchiveRepository, 'open_read_view', observed_scope)
    monkeypatch.setattr(archive_reads, 'manifest_from_bytes', observed_decode)
    monkeypatch.setattr(summary_dependencies, 'historical_supplemental', observed_dependency)
    monkeypatch.setattr(archive, '_summary_boundary', observed_authority)
    reader = ReportSourceReader(archive, service.contract)
    if purpose == 'historical_export':
        with pytest.raises(ReportError) as denied:
            reader.read(*args, ReportSelection(example.receipt.capture_id, purpose=purpose))
        assert denied.value.code == 'REPORT_SUPPLEMENTAL_USE_UNSUPPORTED'
    else:
        snapshot = reader.read(*args, ReportSelection(example.receipt.capture_id, purpose=purpose))
        assert snapshot.source_commit == head
        assert snapshot.rows[0].summary_ref.summary_id == accepted.summary_id
        assert snapshot.rows[0].what == accepted.candidate['what']
    assert {'decode', 'dependency', 'authority'} <= {name for name, _ in phases}
    assert all(closed for _, closed in phases), phases
    assert all(view._closed for view in views)
    assert views[0].initial_budget == 10
    assert repository.head() == head and source.inventory() == inventory
    assert port.calls == calls
