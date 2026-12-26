"""A verified schema3 attempt load reuses only its own prefix listing."""
from collections import Counter
from contextlib import contextmanager
from dataclasses import replace
import hashlib
import json
import uuid

import pytest

from project_management.app.api.ai_profiles import load_fragment_recipe
from project_management.app.domain.capture_values import canonical_bytes, content_hash, decode_json
from project_management.app.domain.contracts import ProjectActor, ProjectError
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_fragment_contracts import FragmentBudget
from project_management.storage.git import GitRunner
from project_management.tests.summary_fragment_support import FragmentPort, arguments, prepare, scenario


@contextmanager
def prepared_fragment(*, dispatched=False):
    case = scenario()
    with case.archive_service() as (root, archive):
        key = case.capture_source(archive)
        port = FragmentPort(root)
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(), FragmentBudget())
        port.attempt = attempt
        if dispatched:
            _, claimed = archive.claim_fragment_dispatch(*arguments(case), attempt.attempt_id, case.principal())
            assert claimed
        repository = archive._read_repository(*arguments(case))
        yield case, root, archive, repository, service, port, attempt


def inventory(root):
    return {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in root.rglob('*') if path.is_file()}


class GitCalls:
    def __init__(self, attempt_id):
        self.prefix = f'analysis_attempts/{attempt_id}'
        self.calls = []

    def observe(self, monkeypatch):
        original = GitRunner.run

        def run(runner, arguments, **kwargs):
            result = original(runner, arguments, **kwargs)
            self.calls.append(tuple(arguments))
            return result

        monkeypatch.setattr(GitRunner, 'run', run)

    def listing_count(self):
        return sum(call[:3] == ('ls-tree', '-r', '--name-only') and call[-1] == self.prefix
                   for call in self.calls)

    def categories(self):
        return dict(Counter(call[0] for call in self.calls))


@pytest.mark.parametrize('dispatched', [False, True])
def test_public_read_cancel_read_uses_one_fresh_listing_per_attempt_load(monkeypatch, request, dispatched):
    with prepared_fragment(dispatched=dispatched) as (case, root, archive, repo, _, port, attempt):
        args = (*arguments(case), attempt.attempt_id)
        expected = replace(attempt, dispatched=dispatched)
        intent_path = f'analysis_attempts/{attempt.attempt_id}/intent.json'
        intent = repo.read_file(intent_path)
        before, initial_head, calls = inventory(root), repo.head(), list(port.calls)
        counts = {}
        with monkeypatch.context() as observer:
            trace = GitCalls(attempt.attempt_id)
            trace.observe(observer)
            first = archive.read_analysis_attempt(*args)
        assert first == expected
        assert inventory(root) == before and repo.head() == initial_head and port.calls == calls
        counts['uncanceled'] = trace.listing_count()
        request.node.user_properties.append(('uncanceled_git_categories', json.dumps(trace.categories())))

        with monkeypatch.context() as observer:
            cancellation = GitCalls(attempt.attempt_id)
            cancellation.observe(observer)
            canceled = archive.request_analysis_cancel(*args)
        assert canceled == replace(expected, cancel_requested=True)
        assert repo.head() != initial_head and repo.read_file(intent_path) == intent
        # A successful cancel append must be followed by a genuine fresh load.
        published = next(i for i, call in enumerate(cancellation.calls) if call[0] == 'update-ref')
        after_publish = cancellation.calls[published + 1:]
        assert ('show', 'main:' + intent_path) in after_publish
        assert ('show', f'main:analysis_attempts/{attempt.attempt_id}/cancel.json') in after_publish
        cancel = decode_json(repo.read_file(f'analysis_attempts/{attempt.attempt_id}/cancel.json'))
        assert cancel['attempt_id'] == attempt.attempt_id
        assert cancel['payload']['intent_hash'] == content_hash(decode_json(intent))
        counts['cancel_loads'] = cancellation.listing_count()
        request.node.user_properties.append(('cancel_git_categories', json.dumps(cancellation.categories())))

        before, head = inventory(root), repo.head()
        with monkeypatch.context() as observer:
            trace = GitCalls(attempt.attempt_id)
            trace.observe(observer)
            fresh = archive.read_analysis_attempt(*args)
        assert fresh == canceled
        assert (fresh.plan, fresh.principal, fresh.deadline_at) == (attempt.plan, attempt.principal, attempt.deadline_at)
        assert inventory(root) == before and repo.head() == head and port.calls == calls
        counts['canceled'] = trace.listing_count()
        request.node.user_properties.extend([
            ('canceled_git_categories', json.dumps(trace.categories())), ('prefix_listings', json.dumps(counts)),
        ])
        assert counts == {'uncanceled': 1, 'cancel_loads': 2, 'canceled': 1}


@pytest.mark.parametrize('reuse_paths', [False, True])
def test_verified_material_keeps_three_tuple_and_only_exposes_paths_when_requested(monkeypatch, request, reuse_paths):
    with prepared_fragment() as (case, root, archive, repo, _, port, attempt):
        args = (*arguments(case), attempt.attempt_id)
        prefix = f'analysis_attempts/{attempt.attempt_id}'
        intent_bytes = repo.read_file(prefix + '/intent.json')
        calls, counts = list(port.calls), []
        for canceled in (False, True):
            if canceled:
                archive.request_analysis_cancel(*args)
            paths = repo.list_files(prefix)
            before, head = inventory(root), repo.head()
            with monkeypatch.context() as observer:
                trace = GitCalls(attempt.attempt_id)
                trace.observe(observer)
                material = archive._analysis_attempt_material(repo, attempt.attempt_id, reuse_paths=reuse_paths)
            assert isinstance(material, tuple) and len(material) == 3
            assert material[0] == replace(attempt, cancel_requested=canceled)
            assert canonical_bytes(material[1]) == intent_bytes
            assert material[2] == (paths if reuse_paths else None)
            assert repo.head() == head and inventory(root) == before and port.calls == calls
            counts.append(trace.listing_count())
        request.node.user_properties.append(('prefix_listings', json.dumps(counts)))
        assert counts == [1, 1]


@pytest.mark.parametrize('damage', [
    'cancel-hash', 'cancel-attempt', 'cancel-time', 'intent-kind', 'stored-principal',
    'wrong-owner', 'wrong-principal',
])
def test_corrupt_or_foreign_attempt_is_rejected_without_mutating_or_trusting_listing(monkeypatch, damage):
    with prepared_fragment() as (case, root, archive, repo, service, port, attempt):
        args = (*arguments(case), attempt.attempt_id)
        prefix = f'analysis_attempts/{attempt.attempt_id}'
        if damage.startswith('cancel-'):
            archive.request_analysis_cancel(*args)
            path = prefix + '/cancel.json'
            value = json.loads(repo.read_file(path))
            if damage == 'cancel-hash':
                value['payload']['intent_hash'] = '0' * 64
            elif damage == 'cancel-attempt':
                value['attempt_id'] = str(uuid.uuid4())
            else:
                value['payload']['requested_at'] = 'invalid-time'
        elif damage in {'intent-kind', 'stored-principal'}:
            path = prefix + '/intent.json'
            value = json.loads(repo.read_file(path))
            if damage == 'intent-kind':
                value['kind'] = 'dispatch'
            else:
                value['payload']['principal']['subject'] = 'foreign-owner'
        if damage not in {'wrong-owner', 'wrong-principal'}:
            # Deliberately corrupt an owned real Git object; no business validator
            # or repository read method is replaced.
            (repo.archive / path).write_bytes(canonical_bytes(value))
            repo.git.run(['add', '--', path])
            repo.git.run(['commit', '-m', 'Synthetic fragment attempt integrity fault'])
        before, head, calls = inventory(root), repo.head(), list(port.calls)
        with monkeypatch.context() as observer:
            trace = GitCalls(attempt.attempt_id)
            trace.observe(observer)
            if damage == 'wrong-owner':
                with pytest.raises(ProjectError) as denied:
                    archive.read_analysis_attempt(ProjectActor('foreign-owner'), *args[1:])
                assert denied.value.code == 'PROJECT_NOT_FOUND'
            elif damage == 'wrong-principal':
                with pytest.raises(AnalysisError) as denied:
                    service.recover(*args, principal=replace(case.principal(), subject='foreign-owner'))
                assert denied.value.code == 'ANALYSIS_PRINCIPAL_MISMATCH'
            else:
                with pytest.raises(AnalysisError) as denied:
                    archive.read_analysis_attempt(*args)
                assert denied.value.code == 'ANALYSIS_INVALID'
        if not damage.startswith('cancel-'):
            assert trace.listing_count() == 0
        assert inventory(root) == before and repo.head() == head and port.calls == calls
