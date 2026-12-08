"""Explicit-only P1 fixture authoring qualification; NOT normal pytest discovery.

Select this file explicitly with the owned no-dotenv runner. It reads fixed source
blobs/JSON schemas, never imports or executes donor Python. The private archive is
an authoring dependency only. No pre-append manifest guard or runtime dependency
is added. Original 89-blob inventory and its historical receipts stay unchanged;
SOURCE_BLOBS below binds this bounded additional semantic inspection.
"""

from hashlib import sha1
import json
import subprocess

from jsonschema import Draft202012Validator
import pytest

from project_management.tests.test_history_import_baseline_input import ResultMaterial, input_document
from project_management.tests.history_import_source_support import canonical, digest


SOURCE_COMMIT = '3d06b7a4a25434ee2fa133c9b4bef5f9c7c1366d'
SOURCE_GIT = 'D:/AIGC/input-f-source-20261208.git'
SOURCE_BLOBS = {
    'src/standup/domain/analysis.py': '3095b952d114cba0a80ae1f153370cd20879c0a3',
    'src/standup/domain/delta_observation.py': '450723a4d54e21a2ad7d1915aad54dd97ad675f6',
    'src/standup/analysis.py': 'c2479760b55c701c3b3f483a8ee59944d26581a4',
    'src/standup/services/run_analysis.py': 'b1ba4cd14ee4ed9e555f7f48a19365a87f7898c8',
    'src/standup/storage/index_acceptance.py': '6d2ca8b8e5a4ee43e6a6d0d7108e263dd563246d',
    'src/standup/schemas/analysis-input.schema.json': '67cc77c85de8f90d6383d6312e35917d8a9d1dc0',
    'src/standup/schemas/delta.schema.json': 'f017d794625a158a17b080c5c3e8b8baaaa65212',
}


def source_blob(path):
    raw = subprocess.check_output(
        ['git', '--git-dir=' + SOURCE_GIT, 'show', f'{SOURCE_COMMIT}:{path}'], timeout=15)
    assert sha1(b'blob ' + str(len(raw)).encode('ascii') + b'\0' + raw).hexdigest() == SOURCE_BLOBS[path]
    return raw


def test_fixed_additional_source_blob_identities():
    for path in SOURCE_BLOBS:
        source_blob(path)


@pytest.mark.parametrize('language', ['en', 'zh-CN'])
def test_exact_donor_schema_and_historical_language_boundary(tmp_path, language):
    value = input_document(ResultMaterial(tmp_path, language))
    delta_schema = json.loads(source_blob('src/standup/schemas/delta.schema.json'))
    Draft202012Validator(delta_schema).validate(value['tickets'][0]['delta'])
    schema = json.loads(source_blob('src/standup/schemas/analysis-input.schema.json'))
    # The schema describes the in-memory DTO. document() omits input_hash only.
    dto = {**value, 'input_hash': digest(canonical(value))}
    errors = list(Draft202012Validator(schema).iter_errors(dto))
    if language == 'en':
        assert errors == []
    else:
        # DO NOT relax/copy the current English schema to approve old Chinese.
        assert len(errors) == 1
        assert list(errors[0].absolute_schema_path) == ['properties', 'output_language', 'const']
        assert errors[0].instance == 'zh-CN'
