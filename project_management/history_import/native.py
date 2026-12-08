"""Native import closure adapter, bounded to explicitly verified formats."""

from project_management.app.domain.captures import ArchiveError
from project_management.app.domain.history_import import HistoricalFile, HistoryImportError
from project_management.app.domain.history_import_values import (
    content_hash, decode_json, require, sha256_bytes, validate_selection,
)
from .native_capture import capture, validate_scope
from .native_result import result
from .source_io import NativeSourceIO


class NativeHistoryReader:
    def __init__(self, binding, selection, *, deadline=None, max_bytes=256 * 1024**2):
        self.binding, self.selection = binding, selection
        self.deadline, self.max_bytes = deadline, max_bytes
        self.files, self.raw = {}, {}
        self.readable, self.summaries = [], []
        self.snapshots, self.last_sources = {}, {}

    def inspect(self):
        try:
            return self._inspect()
        except (ArchiveError, OSError, KeyError, TypeError, ValueError, UnicodeError, RecursionError):
            raise HistoryImportError('IMPORT_SOURCE_INVALID') from None

    def _inspect(self):
        validate_selection(self.selection)
        require(self.binding.source_id == self.selection.source_id)
        self.io = NativeSourceIO(self.binding, deadline=self.deadline, max_bytes=self.max_bytes)
        self.contract = decode_json(self.io.blob(self.io.head, 'workspace.lock.json'))
        require(self.contract['schema_version'] == 1)
        require(self.contract['workspace_id'] == self.binding.source_workspace_id)
        identity = {k: v for k, v in self.contract.items()
                    if k not in ('rule_hash', 'approved_actor_id', 'approved_at')}
        require(content_hash(identity) == self.contract['rule_hash'])
        ancestors = self.io.run(['rev-list', '--max-count=4097', self.selection.source_commit]).decode().splitlines()
        require(len(ancestors) <= 4096, 'IMPORT_LIMIT')
        self.io.run(['merge-base', '--is-ancestor', self.selection.source_commit, self.io.head])
        rows = self.io.checkpoints()
        captures, previous, runs = [], None, set()
        for commit, path, value in rows:
            require(path == f"runs/{value['run_id']}/" + path.rsplit('/', 1)[-1])
            if not path.endswith('/capture.json'):
                continue
            validate_scope(value, self.contract)
            require(value['run_id'] not in runs and value['previous_capture_commit'] == previous)
            runs.add(value['run_id'])
            previous = commit
            captures.append((commit, path, value))
        require(bool(captures))
        self.visible = {row['issue_id'] for row in captures[-1][2]['scope']['members']}
        available = {m['run_id']: n for n, (c, _, m) in enumerate(captures) if c in ancestors}
        require(set(self.selection.capture_ids) <= set(available))
        prefix = captures[:max(available[c] for c in self.selection.capture_ids) + 1]
        for path in ('bootstrap.json', 'workspace.lock.json'):
            raw = self.io.blob(self.selection.source_commit, path)
            require(sha256_bytes(raw) == self.io.metadata[path])
            require(decode_json(raw)['workspace_id'] == self.binding.source_workspace_id)
            self.add(raw, self.selection.source_commit, path, role='manifest')
        captured = {}
        for commit, path, manifest in prefix:
            captured[commit] = (manifest, capture(self, commit, path, manifest))
        result_runs = set()
        for commit, path, manifest in rows:
            if not path.endswith('/result.json') or commit not in ancestors:
                continue
            if manifest['run_id'] in {m['run_id'] for _, _, m in prefix}:
                require(manifest['capture_commit'] in captured and manifest['run_id'] not in result_runs)
                result_runs.add(manifest['run_id'])
                result(self, commit, path, manifest, captured)
        self.io.unchanged()
        ids = tuple(sorted({r['issue_id'] for _, _, m in prefix for r in m['scope']['members']}))
        require(len(ids) <= 500, 'IMPORT_LIMIT')
        return {
            'source_head': self.io.head, 'source_root_identity_hash': self.io.identity_hash,
            'source_metadata_hashes': self.io.metadata,
            'source_manifest_hashes': {f'{f.source_commit}:{f.source_path}': f.sha256
                                       for f in self.files.values() if f.role == 'manifest'},
            'capture_times': {m['run_id']: m['scope']['resolved_at'] for _, _, m in prefix},
            'dependency_capture_ids': tuple(m['run_id'] for _, _, m in prefix
                                            if m['run_id'] not in self.selection.capture_ids),
            'issue_ids': ids,
            'files': tuple(self.files[k] for k in sorted(self.files)),
            'readable_sources': tuple(self.readable), 'summaries': tuple(self.summaries),
            'english_baseline_required_issue_ids': tuple(sorted({
                r['issue_id'] for r in self.summaries if r['content_language'] != 'en'})),
        }

    def add(self, raw, commit, path, *, role='provenance_only', issues=(),
            content_type='application/json', replace=False):
        kind = 'git_blob' if commit else 'artifact'
        digest = sha256_bytes(raw)
        key = (kind, commit or '', path)
        value = HistoricalFile(content_hash([kind, commit, path, digest]), kind, commit, path,
                               digest, len(raw), content_type, role, tuple(issues))
        old = self.files.get(key)
        require(old is None or old == value or replace and old.sha256 == digest)
        self.files[key], self.raw[value.file_id] = value, raw
        require(len(self.files) <= 4096 and sum(f.size_bytes for f in self.files.values()) <= self.max_bytes,
                'IMPORT_LIMIT')

    def read_file(self, reference):
        self.io.unchanged()
        require(reference in self.files.values())
        raw = (self.io.blob(reference.source_commit, reference.source_path) if reference.source_commit
               else self.io.artifact({
                   'artifact_id': reference.sha256, 'sha256': reference.sha256,
                   'relative_path': reference.source_path, 'size_bytes': reference.size_bytes,
               }))
        require(sha256_bytes(raw) == reference.sha256 and len(raw) == reference.size_bytes)
        self.io.unchanged()
        return raw
