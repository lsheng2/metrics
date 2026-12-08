"""Read-only, bounded native Git access. No donor runtime or source repair."""

from datetime import UTC, datetime, timedelta
import os
from pathlib import Path

from project_management.app.domain.history_import_values import (
    content_hash, decode_json, digest, require, sha256_bytes,
)
from project_management.storage.git import GitRunner
from project_management.storage.paths import inspect_components, read_bytes, safe_relative_path


class NativeSourceIO:
    def __init__(self, binding, *, deadline=None, max_bytes=256 * 1024**2):
        self.binding = binding
        self.root = Path(binding.root).absolute()
        self.archive = self.root / 'archive'
        self.deadline = deadline or datetime.now(UTC) + timedelta(seconds=120)
        self.max_bytes = max_bytes
        self.seen = {}
        self.total = 0
        self.roots = self.identities()
        require(not (self.archive / '.git' / 'objects' / 'info' / 'alternates').exists())
        self.git = GitRunner(self.archive, Path(os.devnull), timeout=15)
        self.head = self.run(['rev-parse', '--verify', 'HEAD']).decode('ascii').strip()
        digest(self.head, 40)
        self.metadata = {p: sha256_bytes(read_bytes(self.archive, p))
                         for p in ('bootstrap.json', 'workspace.lock.json')}
        self.identity_hash = content_hash([self.roots, self.head, self.metadata])

    def check_deadline(self):
        require(datetime.now(UTC) < self.deadline, 'IMPORT_LIMIT')

    def identities(self):
        result = []
        for path in (self.root, self.archive, self.archive / '.git', self.root / 'artifacts'):
            inspect_components(path)
            info = path.stat(follow_symlinks=False)
            require(path.is_dir())
            result.append([str(path), info.st_dev, info.st_ino])
        return result

    def run(self, args):
        self.check_deadline()
        result = self.git.run(args, check=False,
                              extra_env={'GIT_NO_LAZY_FETCH': '1'},
                              timeout=max(.001, (self.deadline - datetime.now(UTC)).total_seconds()))
        require(result.returncode == 0)
        self.check_deadline()
        return result.stdout

    def unchanged(self):
        self.check_deadline()
        require(self.identities() == self.roots, 'IMPORT_PLAN_CHANGED')
        require(self.run(['rev-parse', '--verify', 'HEAD']).decode().strip() == self.head, 'IMPORT_PLAN_CHANGED')
        require({p: sha256_bytes(read_bytes(self.archive, p)) for p in self.metadata} == self.metadata,
                'IMPORT_PLAN_CHANGED')

    def blob(self, commit, path):
        digest(commit, 40)
        safe_relative_path(path)
        entry = self.run(['ls-tree', '-z', commit, '--', path])
        require(entry.count(b'\0') == 1)
        metadata, found = entry[:-1].split(b'\t')
        require(found.decode('utf-8') == path and metadata.startswith(b'100644 blob '))
        raw = self.run(['show', f'{commit}:{path}'])
        return self.account((commit, path), raw)

    def account(self, key, raw):
        previous = self.seen.get(key)
        signature = (len(raw), sha256_bytes(raw))
        require(previous is None or previous == signature)
        if previous is None:
            self.total += len(raw)
            self.seen[key] = signature
            require(len(self.seen) <= 100000 and self.total <= self.max_bytes, 'IMPORT_LIMIT')
        return raw

    def artifact(self, reference):
        digest(reference['sha256'])
        require(reference['artifact_id'] == reference['sha256'])
        require(reference['relative_path'] == reference['sha256'] + '/payload')
        raw = read_bytes(self.root / 'artifacts', reference['relative_path'], limit=32 * 1024**2)
        require(len(raw) == reference['size_bytes'] and sha256_bytes(raw) == reference['sha256'])
        return self.account((None, reference['relative_path']), raw)

    def checkpoints(self):
        rows = self.run(['log', '--reverse', '--format=%H', '--max-count=4097', self.head]).decode().splitlines()
        require(len(rows) <= 4096, 'IMPORT_LIMIT')
        result, seen = [], set()
        for commit in rows:
            paths = self.run(['diff-tree', '--root', '--no-commit-id', '--name-only', '-r', commit, '--', 'runs'])
            for path in paths.decode('utf-8').splitlines():
                if path.endswith(('/capture.json', '/result.json')):
                    require(path not in seen)
                    seen.add(path)
                    result.append((commit, path, decode_json(self.blob(commit, path))))
        return result
