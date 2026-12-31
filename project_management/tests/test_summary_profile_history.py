from unittest.mock import patch
from datetime import UTC, datetime, timedelta

import pytest

from project_management.app.domain import ai_profiles
from project_management.app.domain.ai_profiles import TaskProfileDefinition
from project_management.app.domain.capture_values import canonical_bytes, decode_json
from project_management.app.domain.summary_contracts import AnalysisError


def historical_candidate():
    from project_management.tests.test_report_source_reader import TestReportSourceReader

    fixture = TestReportSourceReader()
    fixture.setUp()
    archive, repository, _, paths = fixture.memory_reader_with_capture(return_paths=True)
    repository.owner_subject = fixture.actor.subject
    envelope = decode_json(repository.files[paths['accepted']])
    return fixture, archive, repository, envelope['payload']['summary']['summary_id']


def test_trust_reader_selects_persisted_contract_after_current_profile_upgrade(tmp_path):
    fixture, archive, repository, summary_id = historical_candidate()
    old = fixture.contract.profile
    new_value = decode_json(old.definition_json.encode())
    new_value['version'] = str(int(old.version) + 1)
    new_value['instructions'] += '\nUse the supplied observations only.'
    current = TaskProfileDefinition(canonical_bytes(new_value).decode())
    (tmp_path / 'old.json').write_text(old.definition_json, encoding='utf-8')
    (tmp_path / 'new.json').write_text(current.definition_json, encoding='utf-8')
    definitions = {
        old.id: 'new.json',
        (old.id, old.version): ('old.json', old.definition_sha256),
        (current.id, current.version): ('new.json', current.definition_sha256),
    }
    before = dict(repository.files)
    with patch.object(ai_profiles, 'PROFILE_FILES', definitions), \
            patch.object(ai_profiles, 'CURRENT_PROFILE_VERSIONS', {old.id: current.version}, create=True), \
            patch.object(ai_profiles, 'files', return_value=tmp_path), \
            patch.object(archive, '_read_repository', return_value=repository):
        assert ai_profiles.load_task_profile(old.id).version == current.version
        assert archive.read_analysis_trust(
            fixture.actor, fixture.project.id, fixture.stage.id, summary_id,
        ) == 'system_validated'
    assert repository.files == before


@pytest.mark.parametrize('mismatch', ['version', 'definition', 'output_schema', 'missing'])
def test_exact_contract_rejects_unavailable_or_mismatched_identity(mismatch):
    from project_management.app.api.ai_profiles import load_task_contract

    profile = ai_profiles.load_task_profile('metrics.project_summary')
    identity = {
        'version': profile.version,
        'definition_sha256': profile.definition_sha256,
        'output_schema_sha256': profile.output_schema_sha256,
    }
    if mismatch == 'missing':
        del identity['output_schema_sha256']
    else:
        identity[{'version': 'version', 'definition': 'definition_sha256',
                  'output_schema': 'output_schema_sha256'}[mismatch]] = '0' * 64
    with pytest.raises(AnalysisError) as rejected:
        load_task_contract(profile.id, **identity)
    assert rejected.value.code == 'ANALYSIS_CONTRACT_INVALID'


def test_exact_contract_uses_all_persisted_identity_fields():
    from project_management.app.api.ai_profiles import load_task_contract

    for profile in ai_profiles.load_task_profiles():
        contract = load_task_contract(
            profile.id, version=profile.version, definition_sha256=profile.definition_sha256,
            output_schema_sha256=profile.output_schema_sha256,
        )
        assert contract.profile.definition_json == profile.definition_json


def test_unregistered_contract_cannot_write_a_new_attempt():
    from project_management.services.task_contracts import SummaryTaskContract
    from project_management.tests.summary_fixtures import SummaryScenario

    fixture = SummaryScenario()
    fixture.setUp()
    altered = fixture.contract.profile.definition
    altered['instructions'] += '\nUnregistered definition.'
    contract = SummaryTaskContract(TaskProfileDefinition(canonical_bytes(altered).decode()))
    with fixture.archive_service() as (root, archive):
        key = fixture.capture_source(archive)
        before = fixture.git_text(fixture.archive_path(root), 'rev-parse', 'main')
        with pytest.raises(AnalysisError) as rejected:
            archive.prepare_analysis(
                fixture.actor, fixture.project.id, fixture.stage.id, key,
                contract, fixture.principal(), datetime.now(UTC) + timedelta(minutes=5),
            )
        assert rejected.value.code == 'ANALYSIS_CONTRACT_INVALID'
        assert fixture.git_text(fixture.archive_path(root), 'rev-parse', 'main') == before
