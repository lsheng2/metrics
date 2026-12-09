"""Implementation-owned explicit-v4 builder and history witnesses."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
import json

import pytest

from project_management.app.api.ai_profiles import load_task_contract, load_task_profile
from project_management.app.domain.summary_delta import build_analysis_input
from project_management.app.domain.summary_input import build_initial_input
from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.provider_list_capture_proposal_support import SummaryPort
from project_management.tests.summary_fixtures import SummaryScenario


def exact_contract(version):
    digests = {
        '3': '328c72f3e47dbf647e792d680c0d088c353d6e5fdf050f0d275e1aa0e5814fd6',
        '4': '8e5c9ab8b85e0a6c1e68d1239e936befe66ebf3848cb8acabf2bdc83552563e4',
    }
    profile = load_task_profile('metrics.project_summary', version=version,
                                definition_sha256=digests[version])
    return load_task_contract(
        profile.id, version=version, definition_sha256=profile.definition_sha256,
        output_schema_sha256=profile.output_schema_sha256,
    )


@pytest.mark.parametrize('length', [1, 2])
def test_explicit_v4_empty_selection_preserves_v3_primary_bytes(length):
    scenario = SummaryScenario()
    scenario.setUp()
    first, snapshot = scenario.summary_source()
    second = replace(first, capture_id='71000000-0000-4000-8000-000000000002',
                     sequence=2, previous_capture_id=first.capture_id)
    chain = (first, second)[:length]
    sources = (snapshot, snapshot)[:length]
    args = (scenario.project.id, scenario.stage, scenario.source_key(scenario.intent()), chain, sources)
    previous = build_analysis_input(*args, 'metrics.project_summary@3')
    prepared = build_analysis_input(*args, 'metrics.project_summary@4', expected_revision=7)
    value = json.loads(prepared.input_content)
    assert value.get('supplemental') == []
    exact_contract('4').validate_input(value)
    assert prepared.expected_revision == 7
    assert 'supplemental' not in json.loads(previous.input_content)
    value.pop('supplemental')
    value['profile_revision'] = 'metrics.project_summary@3'
    assert value == json.loads(previous.input_content)
    equivalent = build_analysis_input(*args, 'metrics.project_summary@4', expected_revision=8)
    assert equivalent.input_content == prepared.input_content
    assert equivalent.input_hash == prepared.input_hash
    if length == 1:
        initial = build_initial_input(*args[:3], first, snapshot, 'metrics.project_summary@4')
        assert initial.input_content == prepared.input_content


def test_explicit_v4_same_capture_preserves_v3_replay_and_adopted_history(monkeypatch):
    from project_management.app.api.ai_profiles import CURRENT_PROFILE_VERSIONS
    scenario = SummaryScenario()
    scenario.setUp()
    with scenario.archive_service() as (root, archive):
        key = scenario.capture_source(archive)
        args = (scenario.actor, scenario.project.id, scenario.stage.id)
        old_contract, new_contract = exact_contract('3'), exact_contract('4')
        old_port, new_port = SummaryPort(old_contract), SummaryPort(new_contract)
        old_service = SummaryAnalysisService(archive, old_contract, old_port)
        new_service = SummaryAnalysisService(archive, new_contract, new_port)

        def prepare(service):
            return service.prepare(*args, key, principal=scenario.principal(),
                                   deadline_at=datetime.now(UTC) + timedelta(seconds=240))

        def accept(service, preparation):
            return service.advance(*args, preparation.attempt.attempt_id,
                                   principal=scenario.principal()).accepted

        monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, 'metrics.project_summary', '3')
        original = prepare(old_service)
        before = accept(old_service, original)
        archive.adopt_analysis(
            *args, before.summary_id, expected_revision=before.revision,
            expected_content_sha256=_candidate_hash(before),
        )
        monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, 'metrics.project_summary', '4')
        next_preparation = prepare(new_service)
        assert next_preparation.kind == 'ready'
        value = json.loads(next_preparation.attempt.request.input_json)
        assert value['supplemental'] == []
        assert value['baseline']['summary_id'] is None
        after = accept(new_service, next_preparation)
        assert after.revision == 2
        assert after.target_capture_id == before.target_capture_id
        assert archive.read_analysis_review(*args, before.summary_id).trust_level == 'human_adopted'
        assert archive.read_analysis_review(*args, after.summary_id).trust_level == 'system_validated'
        request = original.attempt.request
        snapshot = old_port.lookup(scenario.principal(), request)
        result = old_port.result(scenario.principal(), request, snapshot.run_id)
        head = scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main')
        assert archive.accept_analysis(
            *args, original.attempt.attempt_id, snapshot, result, new_contract,
        ).summary_id == before.summary_id
        assert prepare(new_service).accepted.summary_id == after.summary_id
        assert scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main') == head
        assert archive.read_analysis_attempt(*args, original.attempt.attempt_id).request == request
        assert len([call for call in old_port.calls + new_port.calls if call[0] == 'start']) == 2


def _candidate_hash(summary):
    from project_management.app.domain.capture_values import content_hash
    return content_hash(summary.candidate)
