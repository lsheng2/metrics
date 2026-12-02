from dataclasses import replace
from datetime import UTC, datetime, timedelta
import json

import pytest

from project_management.app.domain.task_run_codec import result_from_record, snapshot_from_record
from project_management.tests.summary_legacy_fixture import legacy_summary_archive


def replay_original_history(scenario, root, archive, fixture):
    repository = scenario.archive_path(root)
    paths = scenario.git_text(repository, 'ls-tree', '-r', '--name-only', 'main').splitlines()
    accepted_paths = sorted(path for path in paths if path.startswith('accepted_summaries/'))
    assert len(accepted_paths) == 2
    before = {path: scenario.git_text(repository, 'rev-parse', f'main:{path}') for path in paths}
    for path, attempt_id, summary_id in zip(
        accepted_paths, fixture['attempt_ids'], fixture['summary_ids'], strict=True,
    ):
        record = json.loads(scenario.git_text(repository, 'show', f'main:{path}'))
        payload = record['payload']
        replay = archive.accept_analysis(
            scenario.actor, scenario.project.id, scenario.stage.id, attempt_id,
            snapshot_from_record(payload['snapshot']),
            result_from_record(payload['summary']['run_result']), scenario.contract,
        )
        assert replay.summary_id == summary_id
    assert scenario.git_text(repository, 'rev-parse', 'main') == fixture['git_head']
    assert {path: scenario.git_text(repository, 'rev-parse', f'main:{path}') for path in paths} == before


def test_prechange_two_revision_history_remains_readable_and_replayable():
    with legacy_summary_archive() as (scenario, root, archive, fixture):
        replay_original_history(scenario, root, archive, fixture)


@pytest.mark.xfail(reason='SUMMARY-7: pending acceptance-owner freeze')
def test_prechange_automatic_baselines_are_not_retroactively_human_adopted():
    with legacy_summary_archive() as (scenario, root, archive, fixture):
        replay_original_history(scenario, root, archive, fixture)
        for summary_id in fixture['summary_ids']:
            assert archive.read_analysis_trust(
                scenario.actor, scenario.project.id, scenario.stage.id, summary_id,
            ) == 'system_validated'
        original = archive.read_analysis_attempt(
            scenario.actor, scenario.project.id, scenario.stage.id, fixture['attempt_ids'][-1],
        )
        _, source = scenario.summary_source()
        scenario.capture_source(archive, replace(source, facts=dict(source.facts, status='In Analysis')))
        prepared = archive.prepare_analysis(
            scenario.actor, scenario.project.id, scenario.stage.id, original.source_key,
            scenario.contract, scenario.principal(), datetime.now(UTC) + timedelta(minutes=5),
        ).attempt.prepared
        assert prepared.expected_revision == 2
        assert prepared.base_summary_id is None
