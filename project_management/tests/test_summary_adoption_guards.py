from concurrent.futures import ThreadPoolExecutor
from threading import Event, get_ident
import uuid

import pytest

from project_management.app.api import ProjectActor, ProjectError
from project_management.app.domain.capture_values import content_hash
from project_management.app.domain.captures import ArchiveError
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.storage.repository import CaptureArchiveRepository
from project_management.tests.summary_fixtures import SummaryScenario
from project_management.tests.test_summary_trust_proposal import accept_candidate, prepare


@pytest.fixture
def scenario():
    value = SummaryScenario()
    value.setUp()
    return value


def test_existing_adoption_does_not_bypass_owner_or_exact_replay_binding(scenario):
    with scenario.archive_service() as (root, archive):
        key = scenario.capture_source(archive)
        candidate = accept_candidate(scenario, archive, prepare(scenario, archive, key))
        arguments = (scenario.actor, scenario.project.id, scenario.stage.id, candidate.summary_id)
        digest = content_hash(candidate.candidate)
        archive.adopt_analysis(*arguments, expected_revision=candidate.revision, expected_content_sha256=digest)
        head = scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main')
        for actor, revision, content, exception, code in (
            (ProjectActor('foreign-owner'), candidate.revision, digest, ProjectError, 'PROJECT_NOT_FOUND'),
            (scenario.actor, candidate.revision + 1, digest, AnalysisError, 'ANALYSIS_ACCEPTANCE_CONFLICT'),
            (scenario.actor, True, digest, AnalysisError, 'ANALYSIS_ACCEPTANCE_CONFLICT'),
            (scenario.actor, candidate.revision, '0' * 64, AnalysisError, 'ANALYSIS_ACCEPTANCE_CONFLICT'),
        ):
            with pytest.raises(exception) as rejected:
                archive.adopt_analysis(
                    actor, *arguments[1:], expected_revision=revision, expected_content_sha256=content,
                )
            assert rejected.value.code == code
            assert scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main') == head
        assert archive.read_analysis_trust(*arguments) == 'human_adopted'
        with pytest.raises(ProjectError):
            archive.read_analysis_trust(ProjectActor('foreign-owner'), *arguments[1:])


@pytest.mark.parametrize('operation', ['prepare', 'accept'])
def test_adoption_cannot_interleave_inside_candidate_write_fence(scenario, monkeypatch, operation):
    with scenario.archive_service() as (root, archive):
        key = scenario.capture_source(archive)
        attempt = prepare(scenario, archive, key)
        arguments = (scenario.actor, scenario.project.id, scenario.stage.id, attempt.attempt_id)
        assert archive.claim_analysis_dispatch(*arguments)
        snapshot, result = scenario.responses(attempt)
        archive.record_analysis_observation(*arguments, {'snapshot': snapshot})
        candidate = scenario.contract.validate_result(attempt.prepared, attempt.request, snapshot, result)
        summary_id = str(uuid.uuid5(uuid.UUID(attempt.attempt_id), 'accepted'))
        if operation == 'prepare':
            archive.accept_analysis(*arguments, snapshot, result, scenario.contract)
        entered, release = Event(), Event()
        main_thread = get_ident()
        original = CaptureArchiveRepository.verify_identity

        def verify_and_pause(repository):
            original(repository)
            if get_ident() != main_thread:
                entered.set()
                assert release.wait(20), 'test did not release its owned writer'

        monkeypatch.setattr(CaptureArchiveRepository, 'verify_identity', verify_and_pause)
        head = scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main')
        with ThreadPoolExecutor(max_workers=1) as executor:
            if operation == 'prepare':
                pending = executor.submit(prepare, scenario, archive, key)
            else:
                pending = executor.submit(archive.accept_analysis, *arguments, snapshot, result, scenario.contract)
            try:
                assert entered.wait(20), 'writer did not reach the storage boundary'
                with pytest.raises(ArchiveError) as rejected:
                    archive.adopt_analysis(
                        scenario.actor, scenario.project.id, scenario.stage.id, summary_id,
                        expected_revision=1, expected_content_sha256=content_hash(candidate),
                    )
                assert rejected.value.code == 'ARCHIVE_BUSY'
                assert scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main') == head
            finally:
                release.set()
            pending.result(timeout=30)
        archive.adopt_analysis(
            scenario.actor, scenario.project.id, scenario.stage.id, summary_id,
            expected_revision=1, expected_content_sha256=content_hash(candidate),
        )
        head = scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main')
        replay = archive.accept_analysis(*arguments, snapshot, result, scenario.contract)
        assert replay.summary_id == summary_id
        assert scenario.git_text(scenario.archive_path(root), 'rev-parse', 'main') == head
