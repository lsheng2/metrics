"""Closed project-root custody inventory; all leaves remain retained through copy."""
from contextlib import ExitStack, contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re

from project_management.app.domain.protection import ProtectionError
from project_management.storage.protection_native import NativeTree
from project_management.storage.protection_git import validate_git, tree_entries
from project_management.storage.protection_wire import identifier
from project_management.storage.protection_members import require_member


NAMESPACES = {
    'captures', 'bootstrap', 'source_resolution', 'analysis_attempts', 'accepted_summaries',
    'analysis_adoptions', 'report_publications', 'history_imports',
}


def invalid():
    raise ProtectionError('PROTECTION_ARCHIVE_INVALID')


@contextmanager
def held_inventory(root, prefixes, *, limits, check):
    with NativeTree(root) as tree, ExitStack() as stack:
        leaves, names, size = {}, set(), 0

        def visit(relative):
            nonlocal size
            check()
            path = tree.child(relative)
            if path.is_dir():
                tree._pin(path)
                if len(tree.directories) > limits.max_files + len(root.parents) + 1:
                    raise ProtectionError('PROTECTION_LIMIT_EXCEEDED')
                for child in sorted(path.iterdir()):
                    visit(relative + '/' + child.name)
            else:
                if relative in ('budget.lock',) or re.fullmatch(
                    r'projects/[^/]+/stages/[^/]+/runtime/(archive\.lock|operations/execution\.lock)', relative,
                ):
                    return
                folded = relative.casefold()
                if folded in names:
                    invalid()
                names.add(folded)
                handle = stack.enter_context(tree.open_read(relative))
                size += handle.size
                if len(names) > limits.max_files or size > limits.max_bytes:
                    raise ProtectionError('PROTECTION_LIMIT_EXCEEDED')
                leaves[relative] = handle

        for prefix in prefixes:
            visit(prefix)
        yield tree, leaves
        check()


def directory_inventory(tree):
    return sorted(path.relative_to(tree.root).as_posix() for path in tree.directories
                  if path != tree.root and path.is_relative_to(tree.root))


def validate_directories(directories, project_id, stages):
    base = f'projects/{project_id}'
    for name in directories:
        if name in ('projects', base, base + '/stages'):
            continue
        prefix = next((base + '/stages/' + stage for stage in stages
                       if name == base + '/stages/' + stage or name.startswith(base + '/stages/' + stage + '/')), None)
        if prefix is None:
            invalid()
        tail = name[len(prefix):].lstrip('/')
        parts = tail.split('/')
        if not tail or tail in ('archive', 'objects', 'runtime'):
            continue
        if parts[0] == 'archive':
            if parts[1] == '.git':
                if not re.fullmatch(r'archive/\.git(?:/(?:objects(?:/(?:[a-f0-9]{2}|info|pack))?|'
                                    r'info|refs(?:/(?:heads|tags))?|logs(?:/refs(?:/heads)?)?))?', tail):
                    invalid()
            elif parts[1] not in NAMESPACES:
                invalid()
        elif parts[0] == 'objects':
            if not re.fullmatch(r'objects/sha256(?:/[a-f0-9]{64})?', tail):
                invalid()
        elif parts[0] == 'runtime':
            if parts[1] not in {
                'empty-hooks', 'pending', 'finalize', 'report-drafts', 'report-preparations',
                'report-preparation-commands', 'report-preparation-slots', 'operations',
                'attachment-captures', 'attachment-requests', 'history_imports',
            }:
                invalid()
            if parts[1] == 'empty-hooks' and len(parts) != 2:
                invalid()
        else:
            invalid()


def bytes_inventory(leaves, check):
    result = {}
    for name, handle in leaves.items():
        check()
        result[name] = handle.read()
    return result


def validate_archive(files, project_id, stage_ids, *, budget, physical_root, check):
    try:
        marker = json.loads(files['archive-root.json'])
        if (set(marker) != {'schema_version', 'root_id', 'canonical_root', 'author_name', 'author_email', 'branch'}
                or type(marker['schema_version']) is not int or marker['schema_version'] != 1 or marker['branch'] != 'main'
                or not Path(marker['canonical_root']).is_absolute()):
            invalid()
        identifier(marker['root_id'])
        allowed_stages = {str(value) for value in stage_ids}
        prefixes = {f'projects/{project_id}/stages/{stage}' for stage in allowed_stages}
        for name in files:
            if name == 'archive-root.json':
                continue
            prefix = next((value for value in prefixes if name.startswith(value + '/')), None)
            if prefix is None:
                invalid()
            tail = name[len(prefix) + 1:]
            _classify(tail, files[name])
        heads = {}
        inspection = {'bytes': 0, 'objects': 0}
        for stage in sorted(allowed_stages):
            prefix = f'projects/{project_id}/stages/{stage}'
            if not any(name.startswith(prefix + '/') for name in files):
                continue  # A never-initialized DB stage has no archive bytes.
            head, objects = validate_git(files, prefix, marker, budget=budget, physical_root=physical_root,
                                         check=check, inspection=inspection)
            heads[stage] = head
            for _, kind, value in objects.objects():
                if kind == b'tree':
                    for mode, _, child in tree_entries(value):
                        expected = b'tree' if mode == b'40000' else b'blob'
                        if objects.rows[child][0].encode() != expected:
                            invalid()
                if kind == b'blob':
                    _references(value, files, prefix)
            bootstrap = prefix + f'/archive/bootstrap/stages/{stage}.json'
            identity = json.loads(files[bootstrap])
            expected = dict(schema_version=1, root_id=marker['root_id'], project_id=str(project_id),
                            stage_id=stage, **stage_ids[stage])
            if identity != expected:
                invalid()
        return {'root': marker, 'heads': heads}
    except (KeyError, ValueError, UnicodeError, TypeError):
        invalid()


def _classify(tail, data):
    parts = tail.split('/')
    if parts[0] == 'objects':
        if not re.fullmatch(r'objects/sha256/[a-f0-9]{64}/payload', tail):
            invalid()
        if sha256(data).hexdigest() != parts[2]:
            invalid()
    elif parts[0] == 'archive':
        if parts[1] == '.git':
            return
        require_member('archive', '/'.join(parts[1:]))
        if tail == 'archive/.gitattributes':
            if data != b'* -text -filter\n':
                invalid()
        elif parts[1] not in NAMESPACES:
            invalid()
        elif parts[-1].endswith('.json'):
            expected = list if parts[-1] in ('pages.json', 'page-intents.json') else dict
            if not isinstance(json.loads(data), expected):
                invalid()
    elif parts[0] == 'runtime':
        require_member('runtime', '/'.join(parts[1:]))
        if parts[1] == 'empty-hooks':
            invalid()
        if len(parts) == 2:
            if parts[1] != 'active-capture.json' and not re.fullmatch(r'index-[a-f0-9]{32}', parts[1]):
                invalid()
        if parts[-1].endswith(('.json', '.candidate')):
            if not isinstance(json.loads(data), dict):
                invalid()
    else:
        invalid()


def _references(raw, files, prefix):
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeError):
        return

    def check(item):
        if isinstance(item, dict):
            if {'page_id', 'sha256', 'size_bytes', 'content_type', 'request_fingerprint'} <= item.keys():
                identifier(item['sha256'], hashed=True)
                key = prefix + '/objects/sha256/' + item['sha256'] + '/payload'
                if key not in files or len(files[key]) != item['size_bytes']:
                    invalid()
            for child in item.values():
                check(child)
        elif isinstance(item, list):
            for child in item:
                check(child)
    check(value)
