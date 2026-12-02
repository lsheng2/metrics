from project_management.app.api import ProjectActor, ProjectError
from project_management.app.api.summary_analysis import AnalysisError
from project_management.app.domain.capture_values import canonical_bytes, content_hash, decode_json
from project_management.tests.report_source_fixtures import ReportSourceScenario
import pytest


@pytest.fixture
def review_archive():
    from project_management.tests.test_report_source_reader import TestReportSourceReader

    scenario = TestReportSourceReader()
    scenario.setUp()
    archive, repository, _, paths = scenario.memory_reader_with_capture(return_paths=True)
    summary = decode_json(repository.files[paths['accepted']])['payload']['summary']
    arguments = scenario.actor, scenario.project.id, scenario.stage.id, summary['summary_id']
    return archive, repository, paths, summary, arguments


def test_review_exposes_verified_candidate_and_original_evidence_without_writes(review_archive):
    archive, repository, _, summary, arguments = review_archive
    before = dict(repository.files)
    review = archive.read_analysis_review(*arguments)
    assert review.trust_level == 'system_validated'
    assert review.summary_id == summary['summary_id']
    assert review.revision == 1
    assert review.candidate['verification'] == 'The supplied evidence does not confirm that the rerun passed.'
    assert review.candidate_sha256 == content_hash(summary['candidate'])
    assert {item['source_id'] for item in review.evidence if item['kind'] == 'comment'} == {'201', '202', '203'}
    review.candidate['verification'] = 'Caller mutation'
    review.evidence[0]['ref_id'] = 'Caller mutation'
    again = archive.read_analysis_review(*arguments)
    assert again.candidate == summary['candidate']
    assert all(item['ref_id'] != 'Caller mutation' for item in again.evidence)
    assert repository.files == before


def test_review_rejects_foreign_owner_before_opening_archive(review_archive):
    archive, repository, _, _, arguments = review_archive
    before = dict(repository.files)
    with pytest.raises(ProjectError):
        archive.read_analysis_review(ProjectActor('foreign-owner'), *arguments[1:])
    assert archive.repository_factory.opens == 0
    assert repository.files == before


def test_review_does_not_expose_tampered_candidate_as_validated(review_archive):
    archive, repository, paths, _, arguments = review_archive
    record = decode_json(repository.files[paths['accepted']])
    record['payload']['summary']['candidate']['verification'] = 'All verification passed.'
    repository.files[paths['accepted']] = canonical_bytes(record)
    with pytest.raises(AnalysisError):
        archive.read_analysis_review(*arguments)


def test_native_review_receipt_can_adopt_exact_content_without_rewriting_candidate():
    scenario = ReportSourceScenario()
    scenario.setUp()
    with scenario.archive_service() as (root, archive):
        source = scenario.capture_summary_source(archive)
        _, summary = scenario.accept_summary(archive, source.source_key)
        arguments = scenario.actor, scenario.project.id, scenario.stage.id, summary.summary_id
        path = f'accepted_summaries/{content_hash(source.source_key)}/00000001.json'
        original = scenario.git(scenario.archive_path(root), 'show', f'main:{path}')
        head = scenario.archive_head(root)
        review = archive.read_analysis_review(*arguments)
        assert scenario.archive_head(root) == head
        assert review.trust_level == 'system_validated'
        archive.adopt_analysis(
            *arguments, expected_revision=review.revision,
            expected_content_sha256=review.candidate_sha256,
        )
        assert archive.read_analysis_review(*arguments).trust_level == 'human_adopted'
        assert scenario.git(scenario.archive_path(root), 'show', f'main:{path}') == original
