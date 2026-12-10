"""Bounded, non-executing validation of the loose Git format emitted by PM."""
import configparser
from hashlib import sha1, sha256
import json
import re

from project_management.app.domain.protection import ProtectionError
from project_management.storage.git import OPTIONS
from project_management.storage.protection_git_cli import GitMaterial, validate_pack_files


def invalid():
    raise ProtectionError('PROTECTION_ARCHIVE_INVALID')


def validate_git(files, stage_prefix, marker, *, budget, physical_root, check, inspection):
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
    except (KeyError, ValueError, UnicodeError, configparser.Error):
        invalid()
    from pathlib import Path
    bound = getattr(check, '__self__', None)
    if bound is None:
        invalid()
    material = GitMaterial(physical_root / stage_prefix / 'archive',
                           physical_root / stage_prefix / 'runtime' / 'empty-hooks',
                           check=check, max_bytes=budget, max_objects=bound.limits.max_files, inspection=inspection)
    validate_pack_files(files, git, bound.limits.max_files)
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
        if relative == 'packed-refs':
            continue  # Git resolves loose-ref precedence and validates packed references.
        if relative == 'info/refs':
            if any(re.fullmatch(rb'[a-f0-9]{40}\trefs/(heads|tags)/[a-zA-Z0-9._/-]+(?:\^\{\})?', line) is None
                   for line in data.splitlines()):
                invalid()
            continue
        if relative == 'objects/info/packs':
            for line in data.splitlines():
                if not line:
                    continue
                match = re.fullmatch(rb'P (pack-[a-f0-9]{40}\.pack)', line)
                if match is None or git + 'objects/pack/' + match[1].decode() not in files:
                    invalid()
            continue
        if re.fullmatch(r'objects/pack/pack-[a-f0-9]{40}\.(pack|idx|rev)', relative):
            continue
        if re.fullmatch(r'refs/(heads|tags)/[a-zA-Z0-9._/-]+', relative):
            continue
        if re.fullmatch(r'objects/[a-f0-9]{2}/[a-f0-9]{38}', relative) is None:
            invalid()
    head = material.inspect()
    for line in files.get(git + 'info/refs', b'').splitlines():
        if line.split(b'\t', 1)[0].decode() not in material.rows:
            invalid()
    for path, value in files.items():
        if path.startswith(prefix) and not path.startswith(git):
            blob = sha1(b'blob ' + str(len(value)).encode() + b'\0' + value).hexdigest()
            if material.rows.get(blob) != ('blob', len(value)):
                invalid()
    return head, material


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
