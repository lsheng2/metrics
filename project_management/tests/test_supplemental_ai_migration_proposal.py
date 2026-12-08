"""Cheap definition/build guards and one pending immutable-history replay."""

from dataclasses import replace
import hashlib
import json
from pathlib import Path
import uuid

import pytest

from project_management.app.api.ai_profiles import load_task_contract
from project_management.app.domain.summary_delta import build_analysis_input
from project_management.tests.summary_fixtures import SummaryScenario
from project_management.tests.supplemental_ai_schema_support import baseline_contract, V3_DIGEST


def test_v3_definition_bytes_remain_exact_and_explicitly_loadable():
    path = Path(__file__).resolve().parents[1] / 'ai_profiles/project_summary.json'
    # Windows checkout bytes are also bound in the preparation receipt.
    assert hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest() == (
        '8fb9bf31f2acd22f16091142347eda7f27057d20b2fb07a2d23b195e9d74c2e9'
    )
    assert baseline_contract().definition_hash == V3_DIGEST
    assert baseline_contract().profile_ref == 'metrics.project_summary@3'


@pytest.mark.xfail(reason='INPUT-G-2 default v4 initial/delta construction pending', strict=False)
def test_default_v4_initial_and_delta_build_empty_selection_without_v3_fallback():
    contract = load_task_contract('metrics.project_summary')
    assert contract.profile_ref == 'metrics.project_summary@4'
    scenario = SummaryScenario()
    scenario.setUp()
    initial = scenario.prepared()
    reference, snapshot = scenario.summary_source()
    second = replace(reference, capture_id=str(uuid.uuid4()), sequence=2,
                     previous_capture_id=reference.capture_id)
    delta = build_analysis_input(
        scenario.project.id, scenario.stage, initial.source_key,
        (reference, second), (snapshot, snapshot), contract.profile_ref,
    )
    for prepared in (initial, delta):
        value = json.loads(prepared.input_content)
        assert value['profile_revision'] == contract.profile_ref
        assert value['supplemental'] == []
        assert value['evidence'] and value['binding']['stable_id']
        assert scenario.attempt(prepared).request.profile_version == '4'
    # Explicit historic builder callers retain their old wire shape.
    scenario.contract = baseline_contract()
    historical = json.loads(scenario.prepared().input_content)
    assert historical['profile_revision'] == 'metrics.project_summary@3'
    assert 'supplemental' not in historical


@pytest.mark.xfail(reason='INPUT-G-2 persisted-v3 replay under default v4 pending', strict=False)
def test_default_v4_replays_immutable_v3_history_without_rewriting_it():
    assert load_task_contract('metrics.project_summary').profile_ref == 'metrics.project_summary@4'
    from project_management.tests.summary_legacy_fixture import legacy_summary_archive
    from project_management.tests.test_summary_legacy_proposal import replay_original_history

    with legacy_summary_archive() as (scenario, root, archive, fixture):
        assert scenario.contract.profile_ref == 'metrics.project_summary@4'
        replay_original_history(scenario, root, archive, fixture)
        for summary_id in fixture['summary_ids']:
            assert archive.read_analysis_trust(
                scenario.actor, scenario.project.id, scenario.stage.id, summary_id,
            ) == 'system_validated'
