"""Summary command parsing and empty-selection default composition."""

from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from io import StringIO
import json
import uuid

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings
import pytest

from project_management.tests.supplemental_ai_proposal_support import capture_example, source  # noqa: F401


@pytest.mark.parametrize('selection', [
    [], ['--without-supplemental', '--use-id', 'one', '--use-revision', '1'],
    ['--use-id', 'one'], ['--without-supplemental', '--use-revision', '1'],
    ['--use-id', 'one', '--use-revision', '0'],
    ['--without-supplemental', '--wait-seconds', '0'],
    ['--without-supplemental', '--wait-seconds', '61'],
])
def test_invalid_summary_selection_never_opens_runtime_or_queries_archive(monkeypatch, selection):
    from project_management.app.api import task_runtime

    @contextmanager
    def forbidden():
        pytest.fail('Invalid selection reached runtime startup')
        yield

    monkeypatch.setattr(task_runtime, '_LOCAL_FACTORY', forbidden)
    args = [
        '--project-id', str(uuid.uuid4()), '--stage-id', str(uuid.uuid4()), '--execute-local',
        '--expected-stage-hash', 'a' * 64, '--capture-id', str(uuid.uuid4()), '--stable-id', '101',
        '--deadline-at', (datetime.now(UTC) + timedelta(seconds=240)).isoformat(),
        '--wait-seconds', '5', *selection,
    ]
    with pytest.raises(CommandError) as denied:
        call_command('project_run', 'summary-start', *args, stdout=StringIO())
    assert json.loads(str(denied.value))['error']['code'] == 'RUN_INVALID'


@pytest.mark.django_db(transaction=True)
def test_without_supplemental_uses_default_command_composition_and_original_attempt(source, monkeypatch):
    from project_management.app.api import task_runtime
    from project_management.app.api.ai_profiles import load_task_contract
    from project_management.tests.provider_list_capture_proposal_support import SummaryPort
    from project_management.tests.test_supplemental_ai_host_proposal import cli

    example = capture_example(source)
    s = example.scenario
    port = SummaryPort(load_task_contract('metrics.project_summary'))

    @contextmanager
    def external():
        yield task_runtime.LocalTaskRunPort(port, lambda *args: s.principal_value())

    monkeypatch.setattr(task_runtime, '_LOCAL_FACTORY', external)
    with override_settings(
        METRICS_PROJECT_RUN_ENABLED=True, METRICS_PROJECT_ARCHIVE_ROOT=str(s.archive_root),
        METRICS_PROJECT_ARCHIVE_AUTHOR_NAME='D Oracle', METRICS_PROJECT_ARCHIVE_AUTHOR_EMAIL='d-oracle@example.test',
    ):
        args = ('--project-id', s.project.id, '--stage-id', s.stage.id, '--execute-local',
                '--wait-seconds', '5')
        start = cli(
            'project_run', 'summary-start', *args, '--expected-stage-hash', s.stage.definition_hash,
            '--capture-id', example.receipt.capture_id, '--stable-id', '101', '--without-supplemental',
            '--deadline-at', (datetime.now(UTC) + timedelta(seconds=240)).isoformat(),
        )
        assert start['state'] == 'accepted'
        assert cli('project_run', 'summary-observe', *args, '--attempt-id', start['attempt_id']) == start
        attempt = s.pipeline_value.archive.read_analysis_attempt(
            s.actor, s.project.id, s.stage.id, start['attempt_id'],
        )
        assert json.loads(attempt.request.input_json)['supplemental'] == []
        assert 'EXACT DEPENDENCY BODY' not in attempt.request.input_json
        assert len([call for call in port.calls if call[0] == 'start']) == 1


def test_promoted_profile_refuses_an_original_unclaimed_v3_intent(monkeypatch):
    from project_management.app.api.ai_profiles import CURRENT_PROFILE_VERSIONS
    from project_management.app.api.summary_analysis import AnalysisError
    from project_management.tests.summary_fixtures import SummaryScenario
    from project_management.tests.supplemental_ai_schema_support import baseline_contract

    scenario = SummaryScenario()
    scenario.setUp()
    with scenario.archive_service() as (root, archive):
        key = scenario.capture_source(archive)
        monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, 'metrics.project_summary', '3')
        prepared = archive.prepare_analysis(
            scenario.actor, scenario.project.id, scenario.stage.id, key, baseline_contract(),
            scenario.principal(), datetime.now(UTC) + timedelta(seconds=240),
        )
        before = scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main')
        monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, 'metrics.project_summary', '4')
        with pytest.raises(AnalysisError) as denied:
            archive.claim_analysis_dispatch(
                scenario.actor, scenario.project.id, scenario.stage.id, prepared.attempt.attempt_id,
            )
        assert denied.value.code == 'ANALYSIS_CONTRACT_INVALID'
        assert scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main') == before
