"""Corrective tests for the two independently identified I1 boundary defects."""
from copy import deepcopy
from dataclasses import asdict
from datetime import UTC, datetime, timedelta

import pytest

from project_management.app.api.ai_profiles import load_fragment_recipe
from project_management.app.domain.capture_values import canonical_bytes, decode_json
from project_management.app.domain.report_contracts import ReportError, ReportSelection
from project_management.app.domain.report_continuity_context import validate_daily_authoring_context
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_fragment_contracts import FragmentBudget
from project_management.services.report_sources import ReportSourceReader
from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.report_user_workflow_fixtures import daily, source_for
from project_management.tests.summary_fragment_support import (
    FragmentPort, advance, arguments, assert_unchanged, capture_large, drive,
    immutable_files, prepare, reopen, scenario,
)


@pytest.mark.parametrize('consumer', ['fragment', 'legacy'])
@pytest.mark.parametrize('state', ['canceled-settled', 'superseded-undispatched', 'canceled-unknown'])
def test_pending_parent_classification_uses_original_execution_facts_after_reopen(consumer, state):
    case = scenario()
    with case.archive_service() as (root, archive):
        key = case.capture_source(archive)
        port = FragmentPort(root, lost_submit=state == 'canceled-unknown')
        service, original = prepare(case, archive, port, key, load_fragment_recipe(), FragmentBudget())
        port.attempt = original
        if state != 'superseded-undispatched':
            result = advance(case, service, original)
            assert result.state == ('unknown' if state == 'canceled-unknown' else 'running')
            assert len(port.starts) == 1
            canceled = service.cancel(*arguments(case), original.attempt_id, principal=case.principal())
            assert canceled.state == ('cancel_requested' if state == 'canceled-unknown' else 'canceled')
            if state == 'canceled-unknown':
                assert [request for name, request in port.calls if name == 'lookup'] == port.starts
            else:
                assert len(archive.read_analysis_receipts(*arguments(case), original.attempt_id)) == 1
        before = immutable_files(root, original.attempt_id)
        case.capture_source(archive)
        restored = reopen(archive)
        candidate = SummaryAnalysisService(restored, case.contract, port)
        options = {'recipe': load_fragment_recipe(), 'budget': FragmentBudget()} if consumer == 'fragment' else {}

        def prepare_successor():
            return candidate.prepare(*arguments(case), key, principal=case.principal(),
                                     deadline_at=datetime.now(UTC) + timedelta(seconds=240), **options)

        if state == 'canceled-unknown':
            with pytest.raises(AnalysisError) as refused:
                prepare_successor()
            assert refused.value.code == 'ANALYSIS_ATTEMPT_PENDING'
        else:
            successor = prepare_successor()
            assert successor.kind == 'ready'
            assert successor.attempt.attempt_id != original.attempt_id
            assert successor.attempt.prepared.expected_revision == 0
        assert len(port.starts) == (0 if state == 'superseded-undispatched' else 1)
        assert_unchanged(before)


def test_real_fragment_reader_daily_context_preserves_both_hashes_after_reopen():
    case = scenario()
    with case.archive_service() as (root, archive):
        key = capture_large(case, archive)
        port = FragmentPort(root)
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(), FragmentBudget())
        port.attempt = attempt
        accepted = drive(case, service, attempt)
        before = immutable_files(root, attempt.attempt_id)
        restored = reopen(archive)
        snapshot = ReportSourceReader(restored, case.contract).read(
            *arguments(case), ReportSelection(attempt.prepared.target_capture_id, purpose='standup'),
        )
        context = daily(snapshot, '2026-11-02')
        validated = validate_daily_authoring_context(decode_json(canonical_bytes(context)))
        reference = validated['current_observations'][0]['accepted_summary_ref']
        assert reference == asdict(snapshot.rows[0].summary_ref)
        assert reference['result_hash'] == accepted.merge_result.output_sha256
        assert reference['projection_sha256'] == accepted.projection_sha256
        assert reference['recipe'] == 'summary_fragments_v1'
        assert validate_daily_authoring_context(decode_json(canonical_bytes(validated))) == validated
        for fault in ('missing-projection', 'unknown-recipe', 'malformed-projection', 'extra-field'):
            invalid = deepcopy(validated)
            row = invalid['current_observations'][0]['accepted_summary_ref']
            if fault == 'missing-projection':
                row.pop('projection_sha256')
            elif fault == 'unknown-recipe':
                row['recipe'] = 'unknown'
            elif fault == 'malformed-projection':
                row['projection_sha256'] = 'not-a-hash'
            else:
                row['unbound'] = True
            with pytest.raises(ReportError) as refused:
                validate_daily_authoring_context(invalid)
            assert refused.value.code == 'REPORT_ARTIFACT_INVALID'
        assert_unchanged(before)


def test_legacy_daily_reference_roundtrip_keeps_exact_seven_field_shape():
    snapshot = source_for(summary=True)
    context = daily(snapshot, '2026-11-02')
    validated = validate_daily_authoring_context(decode_json(canonical_bytes(context)))
    reference = validated['current_observations'][0]['accepted_summary_ref']
    assert reference == asdict(snapshot.rows[0].summary_ref)
    assert set(reference) == {'summary_id', 'revision', 'target_capture_id', 'source_hash',
                              'input_hash', 'result_hash', 'owning_commit'}
    assert validate_daily_authoring_context(decode_json(canonical_bytes(validated))) == validated
