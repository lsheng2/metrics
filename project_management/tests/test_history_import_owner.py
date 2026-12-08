"""Focused native-reader checks; no provider, model or target capture setup."""

import json

import pytest

from project_management.app.api import ProjectError
from project_management.tests.history_import_source_support import NativeSource, canonical, digest


def inspect(source):
    from project_management.app.api.history_import import HistorySourceBinding, HistoryImportSelection
    from project_management.history_import.native import NativeHistoryReader

    return NativeHistoryReader(
        HistorySourceBinding('owned', source.root, 'synthetic'),
        HistoryImportSelection('owned', source.head, ('run-3',)),
    ).inspect()


def test_native_inventory_preserves_original_prefix_and_hashes(tmp_path):
    source = NativeSource(tmp_path / 'source')
    inventory = inspect(source)
    assert inventory['dependency_capture_ids'] == ('run-1', 'run-2')
    files = inventory['files']
    assert {(f.source_commit, f.source_path) for f in files if f.source_kind == 'git_blob'} == set(source.expected_files)
    assert all(f.sha256 == digest(source.expected_files[f.source_commit, f.source_path])
               for f in files if f.source_kind == 'git_blob')
    assert len(inventory['readable_sources']) == 3


@pytest.mark.parametrize('fault', [
    'hash', 'identity', 'path', 'unsupported', 'duplicate-json', 'comment-raw', 'unverified-reference',
])
def test_native_inventory_refuses_unverified_material(tmp_path, fault):
    class MalformedSource(NativeSource):
        def commit(self, values):
            path = 'runs/run-3/capture.json'
            if path in values:
                manifest = json.loads(values[path])
                if fault == 'hash':
                    manifest['file_hashes']['raw/issues/101/snapshot.json'] = 'f' * 64
                elif fault == 'identity':
                    manifest['workspace_id'] = 'foreign'
                elif fault == 'path':
                    manifest['file_hashes']['../outside'] = 'f' * 64
                elif fault == 'unsupported':
                    manifest['deltas'] = {'101': {'unverified': True}}
                elif fault == 'unverified-reference':
                    manifest['comparison_proof'] = {'commit': 'f' * 40, 'path': 'unverified.json'}
                elif fault == 'comment-raw':
                    source_path = 'raw/issues/101/snapshot.json'
                    snapshot = json.loads(values[source_path])
                    snapshot['comments'][0]['raw']['body'] = 'NOT the projected comment'
                    snapshot['source_hash'] = digest(canonical({k: snapshot[k] for k in (
                        'issue_id', 'issue_key', 'detail_updated', 'raw_fields', 'comments', 'field_history', 'attachments',
                    )}))
                    values[source_path] = canonical(snapshot)
                    marker_path = 'source-identities/101/3-capture-3.json'
                    marker = json.loads(values[marker_path])
                    marker.update(source_hash=snapshot['source_hash'], sha256=digest(values[source_path]))
                    values[marker_path] = canonical(marker)
                    for name in (source_path, marker_path):
                        manifest['file_hashes'][name] = digest(values[name])
                    manifest['sources']['101']['source_hash'] = snapshot['source_hash']
                raw = canonical(manifest)
                if fault == 'duplicate-json':
                    raw = raw[:-1] + b',"schema_version":1}'
                values[path] = raw
            return super().commit(values)

    source = MalformedSource(tmp_path / 'source')
    with pytest.raises(ProjectError, match='IMPORT_SOURCE_INVALID'):
        inspect(source)


@pytest.mark.django_db
def test_history_schema_and_isolated_django_check():
    from io import StringIO
    from django.core.management import call_command
    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor
    from project_management.models import ProjectHistoryImportCommand, ProjectHistoryImportPlan

    call_command('check', stdout=StringIO())
    call_command('makemigrations', 'project_management', check=True, dry_run=True, stdout=StringIO())
    executor = MigrationExecutor(connection)
    state = executor.loader.project_state([('project_management', '0007_project_history_import')])
    for model in (ProjectHistoryImportPlan, ProjectHistoryImportCommand):
        historical = state.apps.get_model('project_management', model.__name__)
        assert {f.name for f in historical._meta.fields} == {f.name for f in model._meta.fields}
        assert model._meta.db_table in connection.introspection.table_names()
