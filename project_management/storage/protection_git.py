"""Bounded, non-executing validation of the loose Git format emitted by PM."""
import configparser
from hashlib import sha1, sha256
import json
import re
import zlib

from project_management.app.domain.protection import ProtectionError
from project_management.storage.git import OPTIONS


def invalid():
    raise ProtectionError('PROTECTION_ARCHIVE_INVALID')


def validate_git(files, stage_prefix, marker, *, budget):
    prefix = stage_prefix + '/archive/'
    git = prefix + '.git/'
    config = configparser.RawConfigParser()
    try:
        config.read_string(files[git + 'config'].decode('utf-8'))
        actual = {section.lower() + '.' + key.lower(): json.loads(value)
                  for section in config.sections() for key, value in config[section].items()}
        expected = {key.lower(): value for key, value in OPTIONS.items()}
        expected.update({
            'core.repositoryformatversion': '0', 'core.filemode': 'false', 'core.bare': 'false',
            'core.logallrefupdates': 'true', 'core.symlinks': 'false', 'core.ignorecase': 'true',
            'core.hookspath': str(marker['canonical_root']) + '/' + stage_prefix + '/runtime/empty-hooks',
            'user.name': marker['author_name'], 'user.email': marker['author_email'],
        })
        # Paths use native separators in the existing writer's Git configuration.
        from pathlib import Path
        expected['core.hookspath'] = str(Path(marker['canonical_root']) / stage_prefix / 'runtime' / 'empty-hooks')
        if actual != expected or files[git + 'HEAD'] != b'ref: refs/heads/main\n':
            invalid()
        head = files[git + 'refs/heads/main'].decode('ascii').strip()
    except (KeyError, ValueError, UnicodeError, configparser.Error):
        invalid()
    objects = {}
    expanded = 0
    for path, data in files.items():
        if not path.startswith(git):
            continue
        relative = path[len(git):]
        if relative in ('HEAD', 'config', 'index', 'refs/heads/main',
                        'logs/HEAD', 'logs/refs/heads/main'):
            if relative == 'index' and (
                len(data) < 32 or data[:4] != b'DIRC'
                or int.from_bytes(data[4:8], 'big') not in (2, 3)
                or sha1(data[:-20]).digest() != data[-20:]
            ):
                invalid()
            continue
        match = re.fullmatch(r'objects/([a-f0-9]{2})/([a-f0-9]{38})', relative)
        if match is None:
            # PM disables GC and emits loose objects. Foreign packs/configuration refuse.
            invalid()
        identifier = ''.join(match.groups())
        decoder = zlib.decompressobj()
        value = decoder.decompress(data, budget + 1)
        expanded += len(value)
        if not decoder.eof or decoder.unused_data or expanded > budget:
            invalid()
        if sha1(value).hexdigest() != identifier:
            invalid()
        header, separator, body = value.partition(b'\0')
        try:
            kind, count = header.split(b' ')
            if not separator or int(count) != len(body) or kind not in (b'commit', b'tree', b'blob'):
                invalid()
        except (ValueError, TypeError):
            invalid()
        objects[identifier] = (kind, body)
    if objects.get(head, (None,))[0] != b'commit':
        invalid()
    for path, value in files.items():
        if path.startswith(prefix) and not path.startswith(git):
            blob = sha1(b'blob ' + str(len(value)).encode() + b'\0' + value).hexdigest()
            if objects.get(blob) != (b'blob', value):
                invalid()
    # Validate every object, including retained dangling recovery candidates.
    for identifier, (kind, body) in objects.items():
        if kind == b'commit':
            rows = body.split(b'\n\n', 1)[0].splitlines()
            if not rows or not rows[0].startswith(b'tree '):
                invalid()
            for row in rows:
                if row.startswith((b'tree ', b'parent ')):
                    wanted, key = row.split(b' ', 1)
                    expected_kind = b'tree' if wanted == b'tree' else b'commit'
                    if objects.get(key.decode('ascii'), (None,))[0] != expected_kind:
                        invalid()
        elif kind == b'tree':
            for _, _, child in tree_entries(body):
                if child not in objects:
                    invalid()
    return head, objects


def tree_entries(body):
    names = set()
    while body:
        header, separator, rest = body.partition(b'\0')
        try:
            mode, name = header.split(b' ', 1)
            text = name.decode('utf-8')
        except (ValueError, UnicodeError):
            invalid()
        if (not separator or len(rest) < 20 or mode not in (b'100644', b'40000')
                or not text or '/' in text or '\\' in text or text in ('.', '..')
                or text.casefold() in names):
            invalid()
        names.add(text.casefold())
        yield mode, text, rest[:20].hex()
        body = rest[20:]
