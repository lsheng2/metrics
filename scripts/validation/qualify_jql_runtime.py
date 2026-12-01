"""Qualify the retained JQL artifacts before changing their admitted Node runtime."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
ASSET_HASHES = {
    'parser.cjs': 'bundle_sha256',
    'THIRD-PARTY-LICENSES.txt': 'licenses_sha256',
}
POSITIVE_CASES = (
    ('project = ALPHA', (), ()),
    ('filter IN (12, 34, 12)', ('12', '34'), ()),
    ('filter = 12 OR filter = 34', ('12', '34'), ()),
    ('assignee = currentUser()', (), ('currentuser',)),
    ('summary ~ "filter = 99 and currentUser()" AND project = ALPHA', (), ()),
    ('project = ALPHA ORDER BY updated DESC', (), ()),
)


def encoded_manifest(manifest):
    return (json.dumps(manifest, indent=2) + '\n').encode('utf-8')


def qualify_runtime(root, *, version, executable='node', write=False):
    from provider_sync.app.api.access_contracts import AccessError
    from provider_sync.out.jql import JqlParser
    from provider_sync.out.jql_process import run_node

    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version):
        raise ValueError('An exact Node version is required')
    vendor = Path(root).resolve() / 'provider_sync' / 'out' / '_jql'
    manifest_path = vendor / 'manifest.json'
    original_manifest = manifest_path.read_bytes()
    manifest = json.loads(original_manifest)
    if manifest.get('schema_version') != 1:
        raise ValueError('Unsupported JQL manifest schema')
    assets = {name: (vendor / name).read_bytes() for name in ASSET_HASHES}
    for name, field in ASSET_HASHES.items():
        if hashlib.sha256(assets[name]).hexdigest() != manifest[field]:
            raise ValueError(f'JQL artifact integrity mismatch: {name}')

    parser = JqlParser(executable=executable)
    observed = run_node(parser.executable, ['--version'], b'', 5).decode('ascii').strip()
    if observed != f'v{version}':
        raise ValueError(f'Node {version} required; observed {observed}')
    candidate = {**manifest, 'node_tested': version}
    candidate_bytes = encoded_manifest(candidate)

    def require_rejection(query):
        try:
            parser.parse(query)
        except AccessError as error:
            if error.code == 'SCOPE_UNVERIFIABLE':
                return
            raise ValueError(f'Unexpected JQL rejection: {error.code}') from error
        raise ValueError('JQL admission accepted an invalid qualification case')

    # Exercise the production loader and its bounded Windows process runner on a private candidate.
    with TemporaryDirectory(prefix='dashboard-jql-qualification-') as temporary:
        parser.root = Path(temporary)
        temporary_manifest = parser.root / 'manifest.json'
        temporary_manifest.write_bytes(candidate_bytes)
        for name, content in assets.items():
            (parser.root / name).write_bytes(content)
        for query, filters, functions in POSITIVE_CASES:
            try:
                result = parser.parse(query)
            except AccessError as error:
                raise ValueError('JQL parser rejected a positive qualification case') from error
            if (result.filter_ids, result.functions) != (filters, functions):
                raise ValueError('JQL parser changed its qualified extraction behavior')
        for query in ('', 'project ='):
            require_rejection(query)
        temporary_manifest.write_bytes(encoded_manifest({**candidate, 'node_tested': '0.0.0'}))
        require_rejection('project = ALPHA')
        temporary_manifest.write_bytes(candidate_bytes)
        for name, content in assets.items():
            (parser.root / name).write_bytes(content + b'\n// qualification mutation\n')
            require_rejection('project = ALPHA')
            (parser.root / name).write_bytes(content)

    if manifest_path.read_bytes() != original_manifest or any(
        (vendor / name).read_bytes() != content for name, content in assets.items()
    ):
        raise ValueError('JQL artifacts changed during qualification')
    if write:
        manifest_path.write_bytes(candidate_bytes)
    return {
        'schema_version': 1,
        'kind': 'dashboard-jql-runtime-qualification',
        'passed': True,
        'node_version': version,
        'node_executable': parser.executable,
        'positive_cases': len(POSITIVE_CASES),
        'negative_cases': 2 + 1 + len(assets),
        'bundle_sha256': manifest['bundle_sha256'],
        'licenses_sha256': manifest['licenses_sha256'],
        'original_manifest_sha256': hashlib.sha256(original_manifest).hexdigest(),
        'qualified_manifest_sha256': hashlib.sha256(candidate_bytes).hexdigest(),
        'manifest_written': write,
    }


def main(argv=None):
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument('--root', type=Path, default=ROOT)
    arguments.add_argument('--node', default='node')
    arguments.add_argument('--version', required=True)
    arguments.add_argument('--write', action='store_true')
    arguments.add_argument('--output', type=Path)
    options = arguments.parse_args(argv)
    if options.output and (options.output.exists() or not options.output.parent.is_dir()):
        arguments.error('--output requires a new file in an existing directory')

    from django.conf import settings
    import django
    from scripts.validation.run_report_authoring_tests import test_settings

    try:
        with TemporaryDirectory(prefix='dashboard-jql-settings-') as temporary:
            settings.configure(**test_settings(Path(temporary)))
            django.setup()
            result = qualify_runtime(
                options.root, version=options.version, executable=options.node, write=options.write,
            )
        rendered = json.dumps(result, indent=2) + '\n'
        if options.output:
            with options.output.open('x', encoding='utf-8') as output:
                output.write(rendered)
        print(rendered, end='')
    except (OSError, ValueError) as error:
        print(f'JQL qualification failed: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
