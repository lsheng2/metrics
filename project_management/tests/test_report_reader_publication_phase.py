"""Real publication revalidation consumes the shared manifest transport phase."""
from project_management.app.api import reports
from project_management.app.domain.capture_values import content_hash
from project_management.storage.repository import CaptureArchiveRepository
from project_management.tests.report_draft_fixtures import FixedClock, draft_command
from project_management.tests.report_render_fixtures import daily_template
from project_management.tests.report_source_fixtures import ReportSourceScenario
from project_management.tests.test_report_reader_scoped_view import ReadScopes


class HeadRaceReader:
    """Return actual material, then schedule one owned unrelated Git append."""
    def __init__(self, reader, append):
        self.reader, self.append = reader, append
        self.armed = False
        self.direct_reads = []

    def __getattr__(self, name):
        return getattr(self.reader, name)

    def read(self, *args, **kwargs):
        material = self.reader.read(*args, **kwargs)
        if self.armed:
            self.armed = False
            self.append()
        return material

    def read_from_repository(self, actor, project, stage, repository, selection, head):
        material = self.reader.read_from_repository(actor, project, stage, repository, selection, head)
        self.direct_reads.append((head, material))
        return material


def test_real_publication_rechecks_new_head_after_manifest_transport_closes(monkeypatch):
    case = ReportSourceScenario()
    case.setUp()
    with case.archive_service() as (root, archive):
        captured = case.capture_summary_source(archive)
        _, accepted = case.accept_summary(archive, captured.source_key)
        args = case.actor, case.project.id, case.stage.id
        repository = archive._read_repository(*args)
        accepted_path = f'accepted_summaries/{content_hash(captured.source_key)}/00000001.json'
        accepted_bytes = repository.read_file(accepted_path)
        initial_head = repository.head()
        raced_heads = []

        def append_unrelated():
            receipt = repository.append_record(
                'phase-head-race', 'bootstrap', {'bootstrap/phase-head-race.json': b'{"synthetic":true}'},
                expected_head=repository.head(), record_fingerprint='c' * 64,
            )
            raced_heads.append(receipt.commit_id)

        reader = HeadRaceReader(reports.ReportSourceReader(archive, case.contract), append_unrelated)
        drafts = reports.ReportDraftService(archive, reader, reports.ReportRenderer(), clock=FixedClock())
        draft = drafts.create(*args, command_id=draft_command(29801),
                              selection=reports.ReportSelection(captured.capture_id), template=daily_template())
        scopes, publication_appends = ReadScopes(), []
        original_append = CaptureArchiveRepository.append_record

        def observed_append(repo, record_id, namespace, files, **kwargs):
            if namespace == 'report_publications':
                assert scopes.views and all(view._closed for view in scopes.views)
                publication_appends.append(kwargs['expected_head'])
            return original_append(repo, record_id, namespace, files, **kwargs)

        scopes.observe(monkeypatch)
        monkeypatch.setattr(CaptureArchiveRepository, 'append_record', observed_append)
        reader.armed = True
        publication = drafts.finalize_and_commit(
            *args, draft.draft_id, command_id=draft_command(29802), expected_revision=draft.revision,
        )
        assert len(raced_heads) == len(reader.direct_reads) == 1
        head, material = reader.direct_reads[0]
        assert head == material.source_commit == raced_heads[0] != initial_head
        assert material.rows[0].summary_ref.summary_id == accepted.summary_id
        assert material.rows[0].what == accepted.candidate['what']
        assert publication_appends == raced_heads
        assert repository.parent_for_commit(publication.commit_id) == raced_heads[0]
        assert repository.head() == publication.commit_id
        assert publication.manifest.draft_revision_hash == draft.revision_hash
        assert repository.read_file(accepted_path) == accepted_bytes
        assert all(view._closed for view in scopes.views)
