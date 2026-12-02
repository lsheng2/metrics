from dataclasses import replace
from datetime import UTC, datetime, timedelta
import json

import pytest

from project_management.app.api import ProjectActor, ProjectError
from project_management.app.domain.capture_values import content_hash
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.tests.summary_fixtures import SummaryScenario


@pytest.fixture
def scenario():
    value = SummaryScenario()
    value.setUp()
    return value


def prepare(scenario, archive, key):
    return archive.prepare_analysis(
        scenario.actor, scenario.project.id, scenario.stage.id, key,
        scenario.contract, scenario.principal(), datetime.now(UTC) + timedelta(minutes=5),
    ).attempt


def accept_candidate(scenario, archive, attempt, narrative=None):
    arguments = (scenario.actor, scenario.project.id, scenario.stage.id, attempt.attempt_id)
    assert archive.claim_analysis_dispatch(*arguments)
    output = scenario.output(attempt.prepared)
    output['base_summary_id'] = attempt.prepared.base_summary_id
    if narrative is not None:
        output['verification'] = narrative
    snapshot, result = scenario.responses(attempt, output)
    archive.record_analysis_observation(*arguments, {'snapshot': snapshot})
    return archive.accept_analysis(*arguments, snapshot, result, scenario.contract)


def accepted_blobs(scenario, root):
    repository = scenario.archive_path(root)
    paths = scenario.git_text(repository, 'ls-tree', '-r', '--name-only', 'main').splitlines()
    return {
        path: scenario.git_text(repository, 'rev-parse', f'main:{path}')
        for path in paths if path.startswith('accepted_summaries/')
    }


@pytest.mark.xfail(reason='SUMMARY-4: pending acceptance-owner freeze')
@pytest.mark.parametrize('narrative', [
    'Validation passed on build r8.',
    'No validation rerun is required.',
    'All builds and environments are verified.',
    'The requested validation rerun has been completed.',
], ids=['unsupported', 'contradictory', 'overgeneralized', 'plan-as-completion'])
def test_unadopted_narrative_never_becomes_trusted_baseline(scenario, narrative):
    with scenario.archive_service() as (_, archive):
        key = scenario.capture_source(archive)
        candidate = accept_candidate(scenario, archive, prepare(scenario, archive, key), narrative)
        _, source = scenario.summary_source()
        scenario.capture_source(archive, replace(source, facts=dict(source.facts, status='Reopened')))

        next_attempt = prepare(scenario, archive, key)

        assert next_attempt.prepared.base_summary_id is None
        assert next_attempt.prepared.expected_revision == candidate.revision
        wire = json.loads(next_attempt.request.input_json)
        assert wire == json.loads(next_attempt.prepared.input_content)
        assert wire['baseline']['summary_id'] is None
        assert wire['baseline']['text'] is None
        assert archive.read_analysis_trust(
            scenario.actor, scenario.project.id, scenario.stage.id, candidate.summary_id,
        ) == 'system_validated'
        if narrative == 'Validation passed on build r8.':
            second = accept_candidate(scenario, archive, next_attempt)
            assert second.revision == candidate.revision + 1


@pytest.mark.xfail(reason='SUMMARY-5: pending acceptance-owner freeze')
def test_adoption_selects_trusted_baseline_without_rewriting_candidate(scenario):
    with scenario.archive_service() as (root, archive):
        key = scenario.capture_source(archive)
        first = accept_candidate(scenario, archive, prepare(scenario, archive, key))
        original = content_hash(first.candidate)
        original_blobs = accepted_blobs(scenario, root)
        archive.adopt_analysis(
            scenario.actor, scenario.project.id, scenario.stage.id, first.summary_id,
            expected_revision=first.revision, expected_content_sha256=original,
        )
        head = scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main')
        archive.adopt_analysis(
            scenario.actor, scenario.project.id, scenario.stage.id, first.summary_id,
            expected_revision=first.revision, expected_content_sha256=original,
        )
        assert scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main') == head
        archive = type(archive)(archive.project_api, archive.repository_factory, archive.config)
        assert archive.read_analysis_trust(
            scenario.actor, scenario.project.id, scenario.stage.id, first.summary_id,
        ) == 'human_adopted'
        _, source = scenario.summary_source()
        scenario.capture_source(archive, replace(source, facts=dict(source.facts, status='Reopened')))
        second_attempt = prepare(scenario, archive, key)
        assert second_attempt.prepared.base_summary_id == first.summary_id
        second = accept_candidate(scenario, archive, second_attempt, 'Later unadopted narrative.')
        scenario.capture_source(archive, replace(source, facts=dict(source.facts, status='In Analysis')))

        third_attempt = prepare(scenario, archive, key)

        assert third_attempt.prepared.base_summary_id == first.summary_id
        assert third_attempt.prepared.expected_revision == second.revision
        wire = json.loads(third_attempt.request.input_json)
        assert wire == json.loads(third_attempt.prepared.input_content)
        assert wire['baseline']['summary_id'] == first.summary_id
        assert json.loads(wire['baseline']['text']) == first.candidate
        third = accept_candidate(scenario, archive, third_attempt)
        assert third.revision == 3
        archive.adopt_analysis(
            scenario.actor, scenario.project.id, scenario.stage.id, third.summary_id,
            expected_revision=third.revision, expected_content_sha256=content_hash(third.candidate),
        )
        head = scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main')
        archive = type(archive)(archive.project_api, archive.repository_factory, archive.config)
        archive.adopt_analysis(
            scenario.actor, scenario.project.id, scenario.stage.id, first.summary_id,
            expected_revision=first.revision, expected_content_sha256=original,
        )
        assert scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main') == head
        scenario.capture_source(archive, replace(source, facts=dict(source.facts, status='Closed')))
        fourth_attempt = prepare(scenario, archive, key)
        assert fourth_attempt.prepared.expected_revision == 3
        assert json.loads(fourth_attempt.request.input_json)['baseline']['summary_id'] == third.summary_id
        current_blobs = accepted_blobs(scenario, root)
        assert all(current_blobs[path] == blob for path, blob in original_blobs.items())


@pytest.mark.xfail(reason='SUMMARY-6: pending acceptance-owner freeze')
@pytest.mark.parametrize('mismatch', [
    'revision', 'expected_revision', 'content', 'capture', 'owner',
])
def test_adoption_rejects_stale_revision_or_content_without_advancing_trust(scenario, mismatch):
    with scenario.archive_service() as (root, archive):
        key = scenario.capture_source(archive)
        candidate = accept_candidate(scenario, archive, prepare(scenario, archive, key))
        _, source = scenario.summary_source()
        if mismatch in {'revision', 'capture'}:
            scenario.capture_source(archive, replace(source, facts=dict(source.facts, status='Reopened')))
        if mismatch == 'revision':
            newer = accept_candidate(scenario, archive, prepare(scenario, archive, key))
            assert newer.revision == candidate.revision + 1
        head = scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main')
        actor = ProjectActor('foreign-owner') if mismatch == 'owner' else scenario.actor
        with pytest.raises(ProjectError if mismatch == 'owner' else AnalysisError) as rejected:
            archive.adopt_analysis(
                actor, scenario.project.id, scenario.stage.id, candidate.summary_id,
                expected_revision=candidate.revision + (1 if mismatch == 'expected_revision' else 0),
                expected_content_sha256='0' * 64 if mismatch == 'content' else content_hash(candidate.candidate),
            )
        assert rejected.value.code == (
            'PROJECT_NOT_FOUND' if mismatch == 'owner' else 'ANALYSIS_ACCEPTANCE_CONFLICT'
        )
        if mismatch == 'owner':
            with pytest.raises(ProjectError):
                archive.read_analysis_trust(actor, scenario.project.id, scenario.stage.id, candidate.summary_id)
        assert scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main') == head
        scenario.capture_source(archive, replace(source, facts=dict(source.facts, status='In Analysis')))

        assert prepare(scenario, archive, key).prepared.base_summary_id is None
