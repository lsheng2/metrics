"""Fragment packing must fit the admitted runtime encoding, not just source UTF-8."""
from datetime import datetime, timezone
import json

import pytest
from ai_base_runtime.contracts import canonical_json

from project_management.app.api.ai_profiles import load_fragment_recipe
from project_management.app.domain.capture_values import canonical_bytes, content_hash
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_fragment_contracts import RECIPE
from project_management.app.domain.summary_fragment_plan import build_fragment_plan, restore_fragment_input
from project_management.app.domain.task_runs import TaskPrincipal


PROJECT = '11111111-1111-1111-1111-111111111111'
STAGE = '22222222-2222-2222-2222-222222222222'
CAPTURE = '33333333-3333-3333-3333-333333333333'
PARENT = '44444444-4444-4444-4444-444444444444'


def logical_input(description, *, principal_id='synthetic-owner'):
    facts = {'summary': 'Synthetic input boundary', 'description': description, 'status': 'Open'}
    value = {
        'recipe': RECIPE,
        'binding': {'project_id': PROJECT, 'stage_id': STAGE, 'provider': 'jira',
                    'site': 'https://tracker.example.test', 'stable_id': '101',
                    'rule_hash': 'a' * 64, 'principal_id': principal_id},
        'target_capture_id': CAPTURE,
        'baseline': {'summary_id': None, 'accepted_revision': 0, 'capture_id': None, 'text': None},
        'required_parts': ['facts', 'comments', 'history'],
        'coverage': {'facts': 'complete', 'comments': 'complete', 'history': 'complete'},
        'delta': {'from_capture_id': None, 'to_capture_id': CAPTURE,
                  'added_ids': [], 'updated_ids': [], 'deleted_ids': []},
        'evidence': [{'ref_id': 'fields', 'kind': 'field', 'source_id': 'fields',
                      'json_pointer': '/fields', 'value': facts, 'source_hash': content_hash(facts),
                      'capture_id': CAPTURE}],
        'supplemental': [],
    }
    return canonical_bytes(value).decode('utf-8')


def plan_for(raw):
    return build_fragment_plan(
        raw, recipe=load_fragment_recipe(), parent_key=PARENT,
        principal=TaskPrincipal(subject='synthetic-owner', runtime_subject='synthetic-runtime',
                                display_name='Synthetic', anonymous=False),
        deadline_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
    )


@pytest.mark.parametrize(('prefix', 'principal_id'), [
    ('ASCII', 'synthetic-owner'),
    ('é', 'synthetic-owner'),
    ('🙂', 'synthetic-owner'),
    ('ASCII', 'synthetic-owner-é'),
])
def test_planned_children_fit_native_canonical_limit_without_losing_source(prefix, principal_id):
    raw = logical_input(prefix + 'A' * 70000, principal_id=principal_id)
    plan = plan_for(raw)
    assert restore_fragment_input(plan.canonical_json) == raw
    assert 2 <= len(plan.fragments) <= 16
    source_sizes = [len(fragment.input_json.encode('utf-8')) for fragment in plan.fragments]
    native_sizes = [len(canonical_json(json.loads(fragment.input_json))) for fragment in plan.fragments]
    assert all(size <= 65536 for size in source_sizes), source_sizes
    assert all(size <= 65536 for size in native_sizes), native_sizes


def test_native_escape_expansion_that_needs_more_than_sixteen_children_refuses_at_planning():
    raw = logical_input('🙂' * 180000)
    assert len(raw.encode('utf-8')) < 1048576
    with pytest.raises(AnalysisError) as refused:
        plan_for(raw)
    assert refused.value.code == 'ANALYSIS_INPUT_LIMIT'


def test_new_merge_dispatch_refuses_native_oversize_before_writing_a_request():
    from dataclasses import replace
    from datetime import timedelta

    from project_management.app.api.summary_analysis import SummaryAnalysisService
    from project_management.app.domain.summary_fragment_contracts import FragmentBudget
    from project_management.services.summary_fragment_records import child_request
    from project_management.tests.summary_fragment_support import (
        FragmentPort, citation_for, response_pair, scenario,
    )

    case = scenario()
    with case.archive_service() as (root, archive):
        _, source = case.summary_source()
        comments = dict(source.comments_by_id)
        comments['202'] = {**comments['202'], 'body': 'é' * 5350}
        key = case.capture_source(archive, replace(source, comments_by_id=comments))
        port = FragmentPort(root)
        service = SummaryAnalysisService(archive, case.contract, port)
        prepared = service.prepare(
            case.actor, case.project.id, case.stage.id, key, principal=case.principal(),
            deadline_at=datetime.now(timezone.utc) + timedelta(seconds=240),
            recipe=load_fragment_recipe(), budget=FragmentBudget(),
        )
        attempt = prepared.attempt
        assert len(attempt.plan.fragments) == 1
        request, claimed = archive.claim_fragment_dispatch(
            case.actor, case.project.id, case.stage.id, attempt.attempt_id, case.principal(),
        )
        assert claimed
        assert len(canonical_json(json.loads(request.input_json))) <= 65536
        citation = citation_for(json.loads(request.input_json), 'é' * 5350)
        assert citation is not None
        output = {
            'plan_digest': attempt.plan.plan_digest, 'fragment_key': request.client_run_key,
            'claims': [{'kind': 'blocker', 'value': None, 'citations': [citation]} for _ in range(2)],
        }
        assert len(canonical_json(output)) <= 65536
        observed, result = response_pair(request, output)
        archive.record_fragment_observation(
            case.actor, case.project.id, case.stage.id, attempt.attempt_id, case.principal(), request, observed,
        )
        archive.record_fragment_receipt(
            case.actor, case.project.id, case.stage.id, attempt.attempt_id, case.principal(),
            request, observed, result,
        )
        receipts = archive.read_analysis_receipts(case.actor, case.project.id, case.stage.id, attempt.attempt_id)
        assert len(receipts) == 1 and receipts[0].result.usage == result.usage
        merge = child_request(attempt, 1, receipts)
        assert len(merge.input_json.encode('utf-8')) <= 65536
        assert len(canonical_json(json.loads(merge.input_json))) > 65536
        head = archive._read_repository(case.actor, case.project.id, case.stage.id).head()
        with pytest.raises(AnalysisError) as refused:
            archive.claim_fragment_dispatch(
                case.actor, case.project.id, case.stage.id, attempt.attempt_id, case.principal(),
            )
        assert refused.value.code == 'ANALYSIS_INPUT_LIMIT'
        assert archive._read_repository(case.actor, case.project.id, case.stage.id).head() == head
        assert archive.read_analysis_receipts(case.actor, case.project.id, case.stage.id, attempt.attempt_id) == receipts
