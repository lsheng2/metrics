"""Use permission exercises the real E owner, Project CAS and append-only ORM."""

from dataclasses import replace
from contextlib import contextmanager

import pytest
from django.db import OperationalError

from project_management.app.api import ProjectActor, ProjectError
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.models import ProjectAuditEvent
from project_management.tests.test_input_grants import owned, fail_audit
from project_management.tests.supplemental_input_proposal_support import source, revision
from project_management.tests.provider_list_approval_proposal_support import uid

pytestmark = pytest.mark.django_db(transaction=True)
DIGEST = '8e5c9ab8b85e0a6c1e68d1239e936befe66ebf3848cb8acabf2bdc83552563e4'


def command(grant):
    from project_management.app.api.supplemental_inputs import SummaryUseGrantRequest
    return SummaryUseGrantRequest(uid(), grant.grant_id, 1, 'metrics.project_summary@4',
                                  DIGEST, 'typed-test-port', 'scripted')


def create(owned, request=None, expected=None):
    s, service, grant = owned
    return service.grant_summary_use(
        s.actor, s.project.id, s.stage.id, request or command(grant),
        expected_project_revision=revision(s) if expected is None else expected,
    )


def require(owned, use, **changes):
    s, service, _ = owned
    args = dict(expected_revision=use.revision, profile_revision=use.profile_revision,
                profile_definition_sha256=use.profile_definition_sha256,
                model_provider=use.model_provider, model_name=use.model_name)
    args.update(changes)
    return service.require_current_summary_use(s.actor, s.project.id, s.stage.id,
                                               use.use_id, **args)


def test_use_rollback_replay_revocation_and_lineage(owned, monkeypatch):
    from project_management.models_summary_use import SummaryUse, SummaryUseRevision
    s, service, grant = owned
    request, before = command(grant), revision(s)
    audits = ProjectAuditEvent.objects.count()
    with monkeypatch.context() as fault:
        fault.setattr(ProjectAuditEvent.objects, 'create', fail_audit)
        with pytest.raises(OSError):
            create(owned, request, before)
    assert revision(s) == before
    assert SummaryUse.objects.count() == SummaryUseRevision.objects.count() == 0
    assert ProjectAuditEvent.objects.count() == audits
    use = create(owned, request, before)
    assert require(owned, use) == use
    assert use.grant_revision == grant.revision
    assert not hasattr(use, '__dict__')
    revoke_key = uid()
    with monkeypatch.context() as fault:
        fault.setattr(ProjectAuditEvent.objects, 'create', fail_audit)
        with pytest.raises(OSError):
            service.revoke_summary_use(
                s.actor, s.project.id, use.use_id, request_id=revoke_key,
                expected_revision=1, expected_project_revision=before + 1,
            )
    assert require(owned, use) == use and revision(s) == before + 1
    revoked = service.revoke_summary_use(
        s.actor, s.project.id, use.use_id, request_id=revoke_key,
        expected_revision=1, expected_project_revision=before + 1,
    )
    assert (revoked.state, revoked.revision, revoked.previous_revision_hash) == (
        'revoked', 2, use.revision_hash,
    )
    assert revoked.revision_hash != use.revision_hash
    assert create(owned, request, before) == revoked
    assert service.revoke_summary_use(
        s.actor, s.project.id, use.use_id, request_id=revoke_key,
        expected_revision=1, expected_project_revision=before + 1,
    ) == revoked
    assert revision(s) == before + 2
    assert list(SummaryUseRevision.objects.order_by('revision').values_list('payload', flat=True))[0]['state'] == 'active'
    assert SummaryUseRevision.objects.count() == 2
    assert list(ProjectAuditEvent.objects.filter(kind__startswith='input_summary_use_')
                .order_by('id').values_list('kind', flat=True)) == [
                    'input_summary_use_granted', 'input_summary_use_revoked']
    with pytest.raises(ProjectError) as denied:
        require(owned, use)
    assert denied.value.code == 'INPUT_MODEL_USE_REVOKED'
    service.require_current_dependency(
        s.actor, s.project.id, s.stage.id, grant_id=grant.grant_id,
        expected_revision=1, parent_source_key=s.key(s.stage, '101'), target_stable_id='201',
    )
    with pytest.raises(ProjectError) as denied:
        create(owned, replace(request, request_id=uid()))
    assert denied.value.code == 'INPUT_MODEL_USE_REVOKED'


@pytest.mark.parametrize('fault,code', [
    ('owner', 'PROJECT_NOT_FOUND'), ('stage', 'INPUT_GRANT_SCOPE_MISMATCH'),
    ('missing', 'INPUT_GRANT_REQUIRED'), ('revision', 'INPUT_GRANT_REVISION_CONFLICT'),
    ('revoked', 'INPUT_GRANT_REVOKED'), ('profile', 'ANALYSIS_CONTRACT_INVALID'),
    ('digest', 'ANALYSIS_CONTRACT_INVALID'), ('provider', 'INPUT_MODEL_USE_SCOPE_MISMATCH'),
    ('model', 'INPUT_MODEL_USE_SCOPE_MISMATCH'),
])
def test_grant_denies_without_mutation(owned, fault, code):
    s, service, grant = owned
    request = command(grant)
    actor, stage = s.actor, s.stage.id
    if fault == 'owner':
        actor = ProjectActor('foreign')
    elif fault == 'stage':
        stage = uid()
    elif fault == 'revoked':
        service.revoke(s.actor, s.project.id, grant.grant_id, request_id=uid(),
                       expected_revision=1, expected_project_revision=revision(s))
    else:
        field, value = {
            'missing': ('grant_id', uid()), 'revision': ('expected_grant_revision', True),
            'profile': ('profile_revision', 'metrics.project_summary@3'),
            'digest': ('profile_definition_sha256', 'a' * 64),
            'provider': ('model_provider', ''), 'model': ('model_name', ''),
        }[fault]
        request = replace(request, **{field: value})
    before = revision(s), ProjectAuditEvent.objects.count()
    with pytest.raises((ProjectError, AnalysisError)) as denied:
        service.grant_summary_use(actor, s.project.id, stage, request,
                                  expected_project_revision=before[0])
    assert denied.value.code == code
    assert (revision(s), ProjectAuditEvent.objects.count()) == before


def test_competing_commands_and_current_authority(owned):
    s, service, grant = owned
    request, before = command(grant), revision(s)
    use = create(owned, request, before)
    for changed in (replace(request, model_name='different'), replace(request, request_id=uid())):
        with pytest.raises(ProjectError) as denied:
            create(owned, changed, before)
        assert denied.value.code == 'INPUT_MODEL_USE_REVISION_CONFLICT'
    with pytest.raises(ProjectError) as denied:
        service.grant_summary_use(ProjectActor('foreign'), s.project.id, s.stage.id,
                                  request, expected_project_revision=before)
    assert denied.value.code == 'PROJECT_NOT_FOUND'
    for args, code in [
        ({'expected_revision': True}, 'INPUT_MODEL_USE_REVISION_CONFLICT'),
        ({'model_name': 'other'}, 'INPUT_MODEL_USE_SCOPE_MISMATCH'),
        ({'model_provider': 'other'}, 'INPUT_MODEL_USE_SCOPE_MISMATCH'),
        ({'profile_definition_sha256': 'a' * 64}, 'INPUT_MODEL_USE_SCOPE_MISMATCH'),
        ({'profile_revision': 'metrics.project_summary@3'}, 'INPUT_MODEL_USE_SCOPE_MISMATCH'),
    ]:
        with pytest.raises(ProjectError) as denied:
            require(owned, use, **args)
        assert denied.value.code == code
    with pytest.raises(ProjectError) as denied:
        service.revoke_summary_use(s.actor, s.project.id, use.use_id, request_id=uid(),
                                  expected_revision=1, expected_project_revision=before)
    assert denied.value.code == 'INPUT_MODEL_USE_REVISION_CONFLICT'
    assert require(owned, use) == use
    service.revoke(s.actor, s.project.id, grant.grant_id, request_id=uid(),
                   expected_revision=1, expected_project_revision=revision(s))
    with pytest.raises(ProjectError) as denied:
        require(owned, use)
    assert denied.value.code == 'INPUT_GRANT_REVOKED'


def test_real_capture_use_revocation_preserves_local_e_read(source):
    from project_management.tests.supplemental_ai_proposal_support import capture_example
    example = capture_example(source)
    owned = example.scenario, example.authority, example.grant
    s, service, grant = owned
    use = create(owned)
    assert require(owned, use) == use
    service.revoke_summary_use(s.actor, s.project.id, use.use_id, request_id=uid(),
                              expected_revision=1, expected_project_revision=revision(s))
    assert service.read_dependency(
        s.actor, s.project.id, s.stage.id, example.receipt.capture_id,
        grant_id=grant.grant_id, expected_revision=1,
    ) == example.dependency


def test_revoke_lock_contention_uses_project_busy_without_changing_authority(owned, monkeypatch):
    s, service, _ = owned
    use = create(owned)
    before = revision(s)

    @contextmanager
    def locked(*args):
        raise OperationalError('database is locked')
        yield

    with monkeypatch.context() as fault:
        fault.setattr(service, '_authority_boundary', locked)
        with pytest.raises(ProjectError) as denied:
            service.revoke_summary_use(
                s.actor, s.project.id, use.use_id, request_id=uid(),
                expected_revision=1, expected_project_revision=before,
            )
        assert denied.value.code == 'PROJECT_BUSY'
    assert require(owned, use) == use and revision(s) == before
