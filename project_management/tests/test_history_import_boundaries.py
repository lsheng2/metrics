"""Cheap authority, host composition and storage admission consumers."""

from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
import pytest

from project_management.app.api import ProjectError
from project_management.app.api.capture_archive import ArchiveError
from project_management.tests.history_import_source_support import NativeSource
from project_management.tests.history_import_proposal_support import target, prepare, service, preview


@pytest.mark.parametrize('path', [
    'captures/other/manifest.json', 'history_imports/other/manifest.json',
    'history_imports/' + 'a' * 64 + '/extra.json',
    'history_imports/' + 'a' * 64 + '/../manifest.json',
])
def test_history_namespace_cannot_publish_other_paths(path):
    from project_management.storage.repository import CaptureArchiveRepository

    repository = object.__new__(CaptureArchiveRepository)
    with pytest.raises(ArchiveError) as error:
        repository._validate_record('a' * 64, 'history_imports', {path: b'{}'})
    assert error.value.code == 'UNSAFE_PATH'


@pytest.mark.django_db
def test_default_composition_requires_explicit_custody(settings, tmp_path):
    from project_management.container import build_history_import_service

    settings.METRICS_PROJECT_ARCHIVE_ROOT = str(tmp_path / 'archive')
    settings.METRICS_PROJECT_ARCHIVE_AUTHOR_NAME = 'Synthetic'
    settings.METRICS_PROJECT_ARCHIVE_AUTHOR_EMAIL = 'synthetic@example.test'
    settings.METRICS_PROJECT_HISTORY_SOURCES = [{
        'source_id': 'explicit', 'root': str(tmp_path / 'source'), 'source_workspace_id': 'synthetic',
    }]
    owner = build_history_import_service()
    assert tuple(owner.bindings) == ('explicit',)
    assert owner.bindings['explicit'].root == tmp_path / 'source'
    settings.METRICS_PROJECT_HISTORY_SOURCES = []
    assert not build_history_import_service().bindings


def test_cli_syntax_does_not_echo_private_arguments():
    from project_management.management.commands.project_history import Command

    output = StringIO()
    with pytest.raises(CommandError) as error:
        call_command(Command(), 'list', '--actor', 'DO-NOT-PRINT', stdout=output)
    assert 'DO-NOT-PRINT' not in str(error.value)
    assert output.getvalue() == ''


def test_bound_source_never_reads_alternate_object_directory(tmp_path):
    from project_management.app.api.history_import import HistorySourceBinding, HistoryImportSelection
    from project_management.history_import.native import NativeHistoryReader

    source = NativeSource(tmp_path / 'source')
    (source.archive / '.git' / 'objects' / 'info' / 'alternates').write_text(str(tmp_path / 'unowned'))
    with pytest.raises(ProjectError, match='IMPORT_SOURCE_INVALID'):
        NativeHistoryReader(HistorySourceBinding('explicit', source.root, 'synthetic'),
                            HistoryImportSelection('explicit', source.head, ('run-3',))).inspect()


@pytest.mark.django_db
def test_target_read_io_failure_is_not_reported_as_identity_drift(target, monkeypatch):
    from project_management.app.api import history_import as api
    from project_management.storage.git import GitRunner

    scenario = prepare(target)
    owner = service(api, scenario)

    def failed_native_read(*args, **kwargs):
        raise ArchiveError('ARCHIVE_STORAGE_UNAVAILABLE')

    monkeypatch.setattr(GitRunner, 'run', failed_native_read)
    with pytest.raises(ProjectError) as error:
        preview(api, scenario, owner)
    assert error.value.code == 'IMPORT_STORAGE_UNAVAILABLE'
