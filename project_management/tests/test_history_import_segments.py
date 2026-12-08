import pytest

from project_management.app.api import ProjectError
from project_management.app.api.history_import import HistorySourceBinding, HistoryImportSelection
from project_management.history_import.native import NativeHistoryReader
from project_management.tests.history_import_source_support import NativeSource


@pytest.mark.parametrize('mutation', ['valid', 'missing', 'self', 'order', 'foreign'])
def test_native_segment_closure_reconstructs_or_refuses(tmp_path, mutation):
    source = NativeSource(tmp_path / 'source', segments=True,
                          mutation=None if mutation == 'valid' else mutation)
    reader = NativeHistoryReader(
        HistorySourceBinding('owned', source.root, 'synthetic'),
        HistoryImportSelection('owned', source.head, ('run-3',)),
    )
    if mutation != 'valid':
        with pytest.raises(ProjectError, match='IMPORT_SOURCE_INVALID'):
            reader.inspect()
        return
    inventory = reader.inspect()
    assert reader.snapshots['101', 'capture-3'] == source.sources[2]
    assert {(f.source_commit, f.source_path) for f in inventory['files']
            if f.source_kind == 'git_blob'} == set(source.expected_files)
