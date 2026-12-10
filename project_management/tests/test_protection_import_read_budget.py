"""Genuine native-donor artifact -> import -> backup/restore -> public F read budget."""
import json
from types import SimpleNamespace

import pytest

from project_management.tests.history_import_source_support import NativeSource, canonical, digest


class LargeArtifactSource(NativeSource):
    """Use the real donor writer; enlarge its first result before that commit exists."""
    def commit(self, values):
        path = 'runs/run-1/result.json'
        if path in values:
            self.report = b'original retained report\r\n' + b'x' * (1024 * 1024 - 26)
            artifact = self.root / 'artifacts' / digest(self.report) / 'payload'
            artifact.parent.mkdir(parents=True)
            artifact.write_bytes(self.report)
            result = json.loads(values[path])
            result['artifacts'] = [dict(artifact_id=digest(self.report), sha256=digest(self.report),
                                       size_bytes=len(self.report), content_type='text/plain',
                                       relative_path=f'{digest(self.report)}/payload')]
            values = {**values, path: canonical(result)}
        return super().commit(values)


@pytest.mark.django_db(transaction=True)
def test_genuine_F_original_reads_share_nested_observation_budget(tmp_path, monkeypatch):
    from bug_metrics.app.api.provider_profile_registry import ProjectProviderProfileRegistry
    from project_management.app.api import history_import
    from project_management.app.api.protection import ProtectionError
    from project_management.storage.protection_read_scope import require_scope
    from project_management.tests.history_import_proposal_support import prepare, service, preview, apply
    from project_management.tests.provider_list_capture_proposal_support import CaptureScenario
    from project_management.tests.protection_family_proposal_support import FixtureStopped
    from project_management.tests.protection_proposal_support import approve, backed_up, command, limits, planned_service
    from project_management.tests.protection_read_scope_support import readers_without_authority

    s = CaptureScenario(tmp_path, monkeypatch)
    s.stage = s.approve(ids=('101',))
    s.pipeline_value = s.pipeline()
    prepare(s)
    s.donor = LargeArtifactSource(s.root / 'large-native-source')
    owner = service(history_import, s)
    plan = preview(history_import, s, owner)
    imported = apply(s, owner, plan)
    artifact, = (f for f in plan.files if f.source_kind == 'artifact')
    args = s.actor, s.project.id, s.stage.id, imported.import_id, artifact.file_id
    expected = s.donor.report
    assert len(expected) == 1024 * 1024
    assert owner.read_file(*args) == expected  # Normal non-scoped F current authority.
    fixture = SimpleNamespace(actor=s.actor, project_id=s.project.id, api=s.api,
                              archive=s.pipeline_value.archive, root=s.archive_root, quiescence=FixtureStopped())
    protection = planned_service(fixture)
    _, receipt = backed_up(protection, fixture, tmp_path)
    approval = approve(protection, fixture, tmp_path / 'restore', 'restore', backup_command_id=receipt.command_id)
    bound = limits(max_bytes=32 * 1024 * 1024)
    restored = protection.restore(s.actor, s.project.id, command_id=command(),
                                   receipt=receipt, approval=approval, limits=bound)
    s.donor.root.rename(tmp_path / 'unavailable-large-native-source')
    api, archive = readers_without_authority(fixture, restored.archive_root)
    restored_owner = history_import.HistoryImportService(
        api, archive, source_bindings=(), profile_registry=ProjectProviderProfileRegistry.from_records([]))
    total = 0
    with protection.open_restored_catalog(s.actor, s.project.id, restore_command_id=restored.command_id):
        frame = require_scope(s.actor, s.project.id, restored.archive_root)
        with pytest.raises(ProtectionError) as denied:
            for _ in range(33):
                with protection.open_restored_catalog(s.actor, s.project.id, restore_command_id=restored.command_id):
                    assert require_scope(s.actor, s.project.id) is frame
                    assert restored_owner.read_file(*args) == expected
                    total += len(expected)
        assert denied.value.code == 'PROTECTION_LIMIT_EXCEEDED'
        assert 0 < total <= bound.max_bytes
        assert total <= frame.budget.bytes <= bound.max_bytes
        print(dict(returned=total, bytes=frame.budget.bytes, files=frame.budget.files, cap=bound.max_bytes))
    assert owner.read_file(*args) == expected  # Source-independent retained import, unchanged current guards.
    assert protection.status(s.actor, s.project.id, command_id=restored.command_id) == restored
