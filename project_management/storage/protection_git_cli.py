"""Bounded read-only Git validation over an already pinned physical namespace."""
from hashlib import sha1
from pathlib import Path
import re

from project_management.app.domain.captures import ArchiveError
from project_management.app.domain.protection import ProtectionError
from project_management.storage.git import GitRunner
from project_management.storage.protection_native import git_read_address


def invalid():
    raise ProtectionError('PROTECTION_ARCHIVE_INVALID')


def validate_pack_files(files, prefix, max_objects):
    packs = {}
    for name, value in files.items():
        if not name.startswith(prefix + 'objects/pack/'):
            continue
        match = re.fullmatch(r'pack-([a-f0-9]{40})\.(pack|idx|rev)', name.rsplit('/', 1)[-1])
        if match is None:
            invalid()
        packs.setdefault(match[1], {})[match[2]] = value
    for digest, members in packs.items():
        if not {'pack', 'idx'} <= members.keys():
            invalid()
        pack, index = members['pack'], members['idx']
        if (len(pack) < 32 or pack[:4] != b'PACK' or int.from_bytes(pack[4:8], 'big') not in (2, 3)
                or pack[-20:].hex() != digest or sha1(pack[:-20]).digest() != pack[-20:]
                or len(index) < 1072 or index[:8] != b'\xfftOc\x00\x00\x00\x02'
                or sha1(index[:-20]).digest() != index[-20:] or index[-40:-20] != pack[-20:]):
            invalid()
        count = int.from_bytes(pack[8:12], 'big')
        if count > max_objects or count != int.from_bytes(index[1028:1032], 'big'):
            raise ProtectionError('PROTECTION_LIMIT_EXCEEDED')
        if 'rev' in members:
            reverse = members['rev']
            if (len(reverse) != 12 + 4 * count + 40 or reverse[:12] != b'RIDX\x00\x00\x00\x01\x00\x00\x00\x01'
                    or reverse[-40:-20] != pack[-20:] or sha1(reverse[:-20]).digest() != reverse[-20:]
                    or {int.from_bytes(reverse[i:i + 4], 'big') for i in range(12, 12 + 4 * count, 4)}
                    != set(range(count))):
                invalid()


class GitMaterial:
    def __init__(self, root, hooks, *, check, max_bytes, max_objects, inspection):
        self.runner = GitRunner(root, hooks)
        self.check, self.max_bytes, self.max_objects = check, max_bytes, max_objects
        self.rows = {}
        self.inspection = inspection

    def run(self, args, *, input_data=None, output_limit=65536):
        self.check()
        budget = getattr(self.check, '__self__', None)
        if budget is None or not hasattr(budget, 'remaining'):
            raise ProtectionError('PROTECTION_INVALID')
        try:
            with git_read_address(self.runner.root) as spelling:
                # Git's getcwd can expand an 8.3 cwd past MAX_PATH before it reads config.
                # The drive ancestor is already pinned; explicit repo/worktree paths retain scope.
                runner = GitRunner(Path(spelling.anchor), self.runner.hooks)
                result = runner.run(['--git-dir=' + str(spelling / '.git'), '--work-tree=' + str(spelling), *args],
                                    input_data=input_data, output_limit=output_limit,
                                    timeout=min(30, budget.remaining()))
        except ArchiveError:
            invalid()
        self.check()
        return result.stdout

    def inspect(self):
        output = self.run(
            ['cat-file', '--batch-all-objects', '--batch-check=%(objectname) %(objecttype) %(objectsize)'],
            output_limit=self.max_objects * 128,
        )
        total = 0
        for line in output.splitlines():
            match = re.fullmatch(rb'([a-f0-9]{40}) (commit|tree|blob|tag) (0|[1-9][0-9]*)', line)
            if match is None:
                invalid()
            oid, kind, count = match.groups()
            size = int(count)
            total += size
            self.inspection['bytes'] += size
            self.inspection['objects'] += 1
            if (self.inspection['bytes'] > self.max_bytes or self.inspection['objects'] > self.max_objects
                    or total > self.max_bytes or len(self.rows) >= self.max_objects):
                raise ProtectionError('PROTECTION_LIMIT_EXCEEDED')
            key = oid.decode('ascii')
            if key in self.rows:
                invalid()
            self.rows[key] = (kind.decode('ascii'), size)
        head = self.run(['rev-parse', '--verify', 'refs/heads/main']).decode('ascii').strip()
        if self.rows.get(head, (None,))[0] != 'commit':
            invalid()
        # Bounds are admitted before Git decompresses/checks complete objects.
        self.run(['fsck', '--full', '--strict', '--no-reflogs'], output_limit=max(65536, self.max_objects * 160))
        return head

    def objects(self):
        batch, size = [], 0
        for oid, (kind, count) in self.rows.items():
            if batch and (size + count > 16 * 1024**2 or len(batch) >= 256):
                yield from self._fetch(batch, size)
                batch, size = [], 0
            batch.append((oid, kind, count))
            size += count
        if batch:
            yield from self._fetch(batch, size)

    def _fetch(self, batch, size):
        data = self.run(['cat-file', '--batch'], input_data=''.join(row[0] + '\n' for row in batch).encode(),
                        output_limit=size + len(batch) * 128)
        position = 0
        for oid, kind, count in batch:
            header = f'{oid} {kind} {count}\n'.encode()
            if data[position:position + len(header)] != header:
                invalid()
            position += len(header)
            value = data[position:position + count]
            if (len(value) != count or data[position + count:position + count + 1] != b'\n'
                    or sha1(f'{kind} {count}'.encode() + b'\0' + value).hexdigest() != oid):
                invalid()
            position += count + 1
            yield oid, kind.encode(), value
        if position != len(data):
            invalid()
