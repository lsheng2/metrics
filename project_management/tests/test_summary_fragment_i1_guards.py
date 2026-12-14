"""I1's deliberately closed entrances and affected persistence consumer."""
from datetime import UTC, datetime, timedelta

import pytest

from project_management.app.api.ai_profiles import load_fragment_recipe
from project_management.app.domain.capture_values import canonical_bytes, decode_json
from project_management.app.domain.report_contracts import FragmentSummaryReference
from project_management.app.domain.report_draft_values import summary_ref_from_mapping
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_fragment_contracts import FragmentBudget
from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.summary_fragment_support import arguments, capture_large, FragmentPort, scenario
from project_management.tests.supplemental_input_proposal_support import source  # noqa: F401


@pytest.mark.parametrize('selection', ['supplemental_uses', 'merge_supplemental_uses'])
def test_malformed_fragment_selection_is_refused_before_any_journal_or_runtime_start(selection):
    case = scenario()
    with case.archive_service() as (root, archive):
        key = capture_large(case, archive)
        port = FragmentPort(root)
        service = SummaryAnalysisService(archive, case.contract, port)
        repository = archive._read_repository(*arguments(case))
        before = repository.head()
        from project_management.app.domain.summary_use import SummaryUseError

        with pytest.raises(SummaryUseError) as denied:
            service.prepare(*arguments(case), key, principal=case.principal(),
                            deadline_at=datetime.now(UTC) + timedelta(seconds=240),
                            recipe=load_fragment_recipe(), budget=FragmentBudget(), **{selection: (object(),)})
        assert denied.value.code == 'INPUT_MODEL_USE_SCOPE_MISMATCH'
        assert port.starts == [] and port.results == {}
        assert repository.head() == before
        assert repository.list_files('analysis_attempts') == ()


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('change', ['disabled', 'different-endpoint', 'canonical-equivalent-endpoint'])
def test_frozen_list_current_admission_does_not_mutate_or_block_owned_offline_material(source, change):
    metadata = source.reader_api.metadata(source.actor, source.project.id, source.stage.selection.frozen_list_id)
    calls = len(source.transport.requests), len(source.credentials), len(source.loads)
    if change == 'disabled':
        source.records[0]['enabled'] = False
    else:
        source.records[0]['connection_settings']['base_url'] = (
            'https://other.example.test/jira' if change == 'different-endpoint'
            else 'https://TRACKER.example.test/jira/'
        )
    detail = source.api.get_project(source.actor, source.project.id)
    actual = next(row for row in detail.stages if row.id == source.stage.id)
    assert actual.source_status == ('current' if change == 'canonical-equivalent-endpoint' else 'unavailable')
    assert actual.descriptor == source.stage.descriptor
    assert source.reader_api.metadata(source.actor, source.project.id, source.stage.selection.frozen_list_id) == metadata
    assert (len(source.transport.requests), len(source.credentials), len(source.loads)) == calls


def test_isolated_django_integration_check():
    from django.core.management import call_command

    call_command('check')


def test_legacy_attempt_exposes_original_deadline_without_changing_request():
    case = scenario()
    with case.archive_service() as (_, archive):
        key = case.capture_source(archive)
        deadline = datetime.now(UTC) + timedelta(seconds=240)
        attempt = SummaryAnalysisService(archive, case.contract, None).prepare(
            *arguments(case), key, principal=case.principal(), deadline_at=deadline,
        ).attempt
        assert attempt.deadline_at == attempt.request.deadline_at == deadline


def test_fragment_report_reference_roundtrip_preserves_both_distinct_hashes():
    reference = FragmentSummaryReference(
        '00000000-0000-4000-8000-000000000001', 1, '00000000-0000-4000-8000-000000000002',
        'a' * 64, 'b' * 64, 'c' * 64, 'd' * 40, 'e' * 64,
    )
    restored = summary_ref_from_mapping(decode_json(canonical_bytes(reference)))
    assert restored == reference
    assert restored.output_sha256 == 'c' * 64
    assert restored.projection_sha256 == 'e' * 64
