"""Public-reader immutable transport scope; real Git producers and acceptance."""
from collections import Counter
from contextlib import contextmanager
from dataclasses import replace
import hashlib
import json
import uuid

import pytest

from project_management.app.api.ai_profiles import load_fragment_recipe
from project_management.app.api.reports import ReportSelection, ReportSourceReader
from project_management.app.domain.capture_values import content_hash
from project_management.app.domain.summary_fragment_contracts import FragmentBudget
from project_management.storage.git import GitRunner
from project_management.tests.report_source_fixtures import ReportSourceScenario
from project_management.tests.summary_fragment_support import FragmentPort, drive, prepare


def filesystem_inventory(root):
    return {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in root.rglob('*') if path.is_file()}


class GitReads:
    """Observe only transport; batch-check metadata is not a body fetch."""
    def __init__(self):
        self.calls = []
        self.bodies = Counter()
        self.expressions_by_oid = {}

    def observe(self, monkeypatch):
        original = GitRunner.run

        def run(runner, arguments, **kwargs):
            result = original(runner, arguments, **kwargs)
            self.calls.append(tuple(arguments))
            if arguments[0] == 'show':
                self.bodies[arguments[1]] += 1
            elif arguments[0] == 'cat-file' and arguments[1].startswith('--batch-check='):
                expressions = kwargs['input_data'].decode().splitlines()
                for expression, line in zip(expressions, result.stdout.splitlines(), strict=True):
                    self.expressions_by_oid.setdefault(line.split()[0].decode(), set()).add(expression)
            elif arguments == ['cat-file', '--batch']:
                for oid in kwargs['input_data'].decode().splitlines():
                    for expression in self.expressions_by_oid[oid]:
                        self.bodies[expression] += 1
            return result

        monkeypatch.setattr(GitRunner, 'run', run)


@pytest.mark.parametrize('kind', ['fragment', 'legacy'])
def test_public_reader_fetches_manifest_transport_body_once(monkeypatch, request, kind):
    case = ReportSourceScenario()
    case.setUp()
    with case.archive_service() as (root, archive):
        captured = case.capture_summary_source(archive)
        port = None
        if kind == 'fragment':
            port = FragmentPort(root)
            service, attempt = prepare(case, archive, port, captured.source_key, load_fragment_recipe(),
                                       FragmentBudget(max_starts=17, max_total_tokens=None))
            port.attempt = attempt
            accepted = drive(case, service, attempt)
            port_calls = list(port.calls)
        else:
            attempt, accepted = case.accept_summary(archive, captured.source_key)
        head = case.archive_head(root)
        files = case.archive_files(root)
        inventory = filesystem_inventory(root)
        selected_paths = (
            f'captures/{captured.capture_id}/manifest.json',
            f'accepted_summaries/{content_hash(captured.source_key)}/00000001.json',
            f'analysis_attempts/{attempt.attempt_id}/intent.json',
        )
        reads = GitReads()
        capture_lists = []

        def observe_listing(view):
            original = view.list_files

            def listed(prefix, commit='main'):
                if prefix == 'captures':
                    capture_lists.append(commit)
                return original(prefix, commit)

            view.list_files = listed

        with monkeypatch.context() as observer:
            reads.observe(observer)
            ReadScopes(opened=observe_listing).observe(observer)
            snapshot = ReportSourceReader(archive, case.contract).read(
                case.actor, case.project.id, case.stage.id,
                ReportSelection(captured.capture_id, purpose='standup'),
            )
        counts = {path: reads.bodies[f'{head}:{path}'] for path in selected_paths}
        request.node.user_properties.extend([
            ('git_categories', json.dumps(dict(Counter(call[0] for call in reads.calls)))),
            ('selected_body_fetches', json.dumps(counts, sort_keys=True)),
            ('git_call_count', len(reads.calls)),
            ('body_fetch_count', sum(reads.bodies.values())),
        ])
        assert case.archive_head(root) == head
        assert case.archive_files(root) == files
        assert filesystem_inventory(root) == inventory
        assert snapshot.source_commit == head
        assert snapshot.capture_id == captured.capture_id
        assert snapshot.coverage['accepted_count'] == 1 and snapshot.coverage['pending_count'] == 0
        assert len(snapshot.rows) == 1
        row = snapshot.rows[0]
        assert row.source_key == captured.source_key and row.source_hash == captured.source_hash
        assert (row.title, row.status, row.pending_reason) == ('Intermittent validation failure', 'Fixed', None)
        assert row.what == accepted.candidate['what']
        assert (row.summary_ref.summary_id, row.summary_ref.revision) == (accepted.summary_id, 1)
        assert row.summary_ref.input_hash == accepted.input_hash
        if port is not None:
            assert row.summary_ref.result_hash == accepted.merge_result.output_sha256
            assert row.summary_ref.projection_sha256 == accepted.projection_sha256
            assert port.calls == port_calls
        # Only manifest transport is shared. Accepted/intent replay owns its
        # original independent reads and is deliberately not cached here.
        assert counts[selected_paths[0]] == 1, counts
        assert capture_lists == [head]
        assert all(count >= 1 for count in counts.values())


class ReadScopes:
    def __init__(self, *, opened=None, closed=None):
        self.views = []
        self.opened, self.closed = opened, closed

    def observe(self, monkeypatch):
        from project_management.storage.repository import CaptureArchiveRepository

        original = CaptureArchiveRepository.open_read_view

        @contextmanager
        def open_view(repository):
            with original(repository) as view:
                self.views.append(view)
                if self.opened is not None:
                    self.opened(view)
                yield view
            if self.closed is not None:
                self.closed(repository)

        monkeypatch.setattr(CaptureArchiveRepository, 'open_read_view', open_view)


def read(case, archive, capture_id):
    return ReportSourceReader(archive, case.contract).read(
        case.actor, case.project.id, case.stage.id, ReportSelection(capture_id),
    )


def assert_closed(view, path):
    from project_management.app.domain.captures import ArchiveError

    with pytest.raises(ArchiveError) as denied:
        view.read_file(path)
    assert denied.value.code == 'ARCHIVE_STORAGE_UNAVAILABLE'
    assert view._closed


def test_public_reader_closes_each_scope_and_next_read_sees_new_capture(monkeypatch):
    case = ReportSourceScenario()
    case.setUp()
    with case.archive_service() as (_, archive):
        captured = case.capture_summary_source(archive)
        scopes = ReadScopes()
        with monkeypatch.context() as observer:
            scopes.observe(observer)
            first = read(case, archive, captured.capture_id)
        assert len(scopes.views) == 1
        assert first.rows[0].pending_reason == 'summary_pending'
        assert_closed(scopes.views[0], f'captures/{captured.capture_id}/manifest.json')
        changed = replace(captured.snapshot, facts=dict(captured.snapshot.facts, status='Reopened'))
        following = case.capture_summary_source(archive, snapshot=changed)
        with monkeypatch.context() as observer:
            scopes.observe(observer)
            second = read(case, archive, following.capture_id)
        assert len(scopes.views) == 2 and scopes.views[0] is not scopes.views[1]
        assert second.source_commit != first.source_commit
        assert second.capture_id == following.capture_id
        assert second.rows[0].status == 'Reopened'
        assert_closed(scopes.views[1], f'captures/{following.capture_id}/manifest.json')


def test_public_reader_closes_scope_on_invalid_material(monkeypatch):
    from project_management.app.domain.report_contracts import ReportSourceError

    case = ReportSourceScenario()
    case.setUp()
    with case.archive_service() as (root, archive):
        captured = case.capture_summary_source(archive)
        before = filesystem_inventory(root)
        scopes = ReadScopes()
        scopes.observe(monkeypatch)
        with pytest.raises(ReportSourceError) as denied:
            read(case, archive, str(uuid.uuid4()))
        assert denied.value.code == 'REPORT_SOURCE_CHANGED'
        assert len(scopes.views) == 1
        assert_closed(scopes.views[0], f'captures/{captured.capture_id}/manifest.json')
        assert filesystem_inventory(root) == before


@pytest.mark.parametrize('mutation', ['head', 'project', 'stage'])
def test_public_reader_rechecks_raw_authority_after_view_closes(monkeypatch, mutation):
    from project_management.app.domain.report_contracts import ReportSourceError

    case = ReportSourceScenario()
    case.setUp()
    with case.archive_service() as (_, archive):
        captured = case.capture_summary_source(archive)
        changes = []

        def change(repository):
            if mutation == 'head':
                receipt = repository.append_record(
                    'scope-race', 'bootstrap', {'bootstrap/scope-race.json': b'{"race":true}'},
                    expected_head=repository.head(), record_fingerprint='a' * 64,
                )
                changes.append(receipt.commit_id)
            elif mutation == 'project':
                archive.project_api.project = replace(case.project, name='Changed project')
                changes.append('project')
            else:
                archive.project_api.stage = replace(case.stage, name='Changed stage')
                changes.append('stage')

        scopes = ReadScopes(closed=change)
        scopes.observe(monkeypatch)
        with pytest.raises(ReportSourceError) as denied:
            read(case, archive, captured.capture_id)
        assert denied.value.code == 'REPORT_SOURCE_CHANGED'
        assert len(changes) == len(scopes.views) == 1
        assert_closed(scopes.views[0], f'captures/{captured.capture_id}/manifest.json')


def test_public_reader_cached_manifest_still_expires_in_original_scope(monkeypatch):
    from project_management.app.domain.report_contracts import ReportSourceError

    case = ReportSourceScenario()
    case.setUp()
    with case.archive_service() as (root, archive):
        captured = case.capture_summary_source(archive)
        path = f'captures/{captured.capture_id}/manifest.json'
        before = filesystem_inventory(root)
        cached = []

        def expire_after_first_fetch(view):
            original = view.read_files
            now = [view.clock()]
            view.clock = lambda: now[0]

            def read_files(requests):
                result = original(requests)
                if not cached:
                    assert (view.head_commit, path) in view._files
                    cached.append(path)
                    now[0] = view.deadline + 1
                    # A same-phase cache hit must expire too; this adds no
                    # production fallback or second scope.
                    return original(requests)
                return result

            view.read_files = read_files

        scopes = ReadScopes(opened=expire_after_first_fetch)
        scopes.observe(monkeypatch)
        with pytest.raises(ReportSourceError) as denied:
            read(case, archive, captured.capture_id)
        assert denied.value.code == 'REPORT_SOURCE_CHANGED'
        assert cached == [path] and len(scopes.views) == 1
        assert scopes.views[0].initial_budget == 10
        assert_closed(scopes.views[0], path)
        assert filesystem_inventory(root) == before


def test_public_reader_manifest_transport_expiry_never_retries(monkeypatch):
    from project_management.app.domain.report_contracts import ReportSourceError

    case = ReportSourceScenario()
    case.setUp()
    with case.archive_service() as (root, archive):
        captured = case.capture_summary_source(archive)
        before = filesystem_inventory(root)

        def expire(view):
            view.clock = lambda: view.deadline + 1

        scopes = ReadScopes(opened=expire)
        scopes.observe(monkeypatch)
        with pytest.raises(ReportSourceError) as denied:
            read(case, archive, captured.capture_id)
        assert denied.value.code == 'REPORT_SOURCE_CHANGED'
        assert len(scopes.views) == 1 and scopes.views[0].bytes_read == 0
        assert_closed(scopes.views[0], f'captures/{captured.capture_id}/manifest.json')
        assert filesystem_inventory(root) == before


@pytest.mark.parametrize('bound', ['bytes', 'objects'])
def test_public_reader_uses_one_manifest_transport_budget(monkeypatch, bound):
    from project_management.app.domain.report_contracts import ReportSourceError

    case = ReportSourceScenario()
    case.setUp()
    with case.archive_service() as (root, archive):
        first = case.capture_summary_source(archive)
        captured = case.capture_summary_source(archive, snapshot=first.snapshot)
        repository = archive._read_repository(case.actor, case.project.id, case.stage.id)
        manifest_path = f'captures/{captured.capture_id}/manifest.json'
        paths = (f'captures/{first.capture_id}/manifest.json', manifest_path)
        sizes = [len(repository.read_file(path)) for path in paths]
        byte_limit = max(sizes)
        assert sum(sizes) > byte_limit
        before = filesystem_inventory(root)

        def constrain(view):
            if bound == 'bytes':
                view.max_bytes = byte_limit
            else:
                view.max_objects = 1

        scopes = ReadScopes(opened=constrain)
        scopes.observe(monkeypatch)
        with pytest.raises(ReportSourceError) as denied:
            read(case, archive, captured.capture_id)
        assert denied.value.code == 'REPORT_SOURCE_CHANGED'
        assert len(scopes.views) == 1
        assert scopes.views[0].bytes_read == 0
        assert_closed(scopes.views[0], manifest_path)
        assert filesystem_inventory(root) == before
