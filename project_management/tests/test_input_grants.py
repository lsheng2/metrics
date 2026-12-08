"""Owner transactions use real ORM; only audit storage failure is injected."""

from dataclasses import replace
from io import StringIO
import json

from django.core.management import call_command
import pytest

from project_management.app.api import ProjectActor, ProjectError
from project_management.models import Project, ProjectAuditEvent
from project_management.tests.provider_list_approval_proposal_support import uid
from project_management.tests.supplemental_input_proposal_support import (
    source, prepare_source, request, revision,
)


pytestmark = pytest.mark.django_db(transaction=True)


def fail_audit(*args, **kwargs):
    raise OSError('synthetic audit storage failure')


def test_grant_atomic_rollback_key_conflict_and_default_cli(source, monkeypatch, settings):
    from project_management.app.api.supplemental_inputs import (
        LinkedItemGrantRequest, SupplementalInputService,
    )
    from project_management.models_input_grants import ProjectInputGrant, ProjectInputGrantRevision

    s = prepare_source(source)
    service = SupplementalInputService(s.api, s.pipeline_value.archive)
    command = request(s, LinkedItemGrantRequest)
    before = revision(s)
    audit_count = ProjectAuditEvent.objects.count()
    with monkeypatch.context() as fault:
        fault.setattr(ProjectAuditEvent.objects, 'create', fail_audit)
        with pytest.raises(OSError):
            service.grant_linked_item(s.actor, s.project.id, s.stage.id, command,
                                     expected_project_revision=before)
    assert revision(s) == before
    assert ProjectInputGrant.objects.count() == ProjectInputGrantRevision.objects.count() == 0
    assert ProjectAuditEvent.objects.count() == audit_count

    # Discovery and default composition must use the real owner and retained archive.
    settings.METRICS_PROJECT_ARCHIVE_ROOT = str(s.archive_root)
    settings.METRICS_PROJECT_ARCHIVE_AUTHOR_NAME = s.pipeline_value.archive.config.author_name
    settings.METRICS_PROJECT_ARCHIVE_AUTHOR_EMAIL = s.pipeline_value.archive.config.author_email
    out = StringIO()
    call_command(
        'project_inputs', 'grant-linked-item', '--project-id', s.project.id,
        '--stage-id', s.stage.id, '--request-id', command.request_id,
        '--evidence-capture-id', command.evidence_capture_id,
        '--parent-id', '101', '--target-id', '201',
        '--expected-project-revision', str(before), stdout=out,
    )
    granted = json.loads(out.getvalue())['result']
    assert granted['state'] == 'active'
    assert revision(s) == before + 1
    with pytest.raises(ProjectError) as conflict:
        service.grant_linked_item(
            s.actor, s.project.id, s.stage.id, replace(command, target_stable_id='301'),
            expected_project_revision=before,
        )
    assert conflict.value.code == 'INPUT_GRANT_REVISION_CONFLICT'
    assert revision(s) == before + 1
    out = StringIO()
    call_command(
        'project_inputs', 'revoke', '--project-id', s.project.id,
        '--grant-id', granted['grant_id'], '--request-id', uid(),
        '--expected-revision', '1', '--expected-project-revision', str(before + 1),
        stdout=out,
    )
    assert json.loads(out.getvalue())['result']['state'] == 'revoked'
    assert len(service.history(s.actor, s.project.id, granted['grant_id'])) == 2
    with pytest.raises(ProjectError) as renewal:
        service.grant_linked_item(
            s.actor, s.project.id, s.stage.id, replace(command, request_id=uid()),
            expected_project_revision=revision(s),
        )
    assert renewal.value.code == 'INPUT_GRANT_REVOKED'


@pytest.fixture
def owned(source):
    """Seed retained authority at the ORM seam; no Git fixture for revoke/CAS cases."""
    from project_management.app.domain.input_grants import InputGrant
    from project_management.out.input_grants import OrmInputGrantRepository
    from project_management.app.api.supplemental_inputs import SupplementalInputService

    s = source
    value = InputGrant(
        uid(), 1, 'active', s.project.id, s.stage.id, s.actor.subject,
        'alpha-jira', 'jira', s.key(s.stage, '101').endpoint_id, s.principal,
        s.stage.definition_hash, '101', '201', uid(), 'a' * 64, uid(), None, '',
    )
    repository = OrmInputGrantRepository()
    current = repository.create(s.actor, value, 'b' * 64,
                                expected_project_revision=revision(s))
    return s, SupplementalInputService(s.api, s.pipeline_value.archive), current


def test_revoke_audit_failure_rolls_back_authority_command_and_project(owned, monkeypatch):
    s, service, grant = owned
    before, request_id = revision(s), uid()
    with monkeypatch.context() as fault:
        fault.setattr(ProjectAuditEvent.objects, 'create', fail_audit)
        with pytest.raises(OSError):
            service.revoke(s.actor, s.project.id, grant.grant_id, request_id=request_id,
                           expected_revision=1, expected_project_revision=before)
    assert revision(s) == before
    assert service.history(s.actor, s.project.id, grant.grant_id) == (grant,)
    result = service.revoke(s.actor, s.project.id, grant.grant_id, request_id=request_id,
                            expected_revision=1, expected_project_revision=before)
    assert (result.state, result.revision, result.previous_revision_hash) == (
        'revoked', 2, grant.revision_hash,
    )
    assert result.revision_hash != grant.revision_hash
    assert service.revoke(s.actor, s.project.id, grant.grant_id, request_id=request_id,
                          expected_revision=1, expected_project_revision=before) == result
    assert revision(s) == before + 1
    with pytest.raises(ProjectError) as conflict:
        service.revoke(s.actor, s.project.id, grant.grant_id, request_id=request_id,
                       expected_revision=2, expected_project_revision=before)
    assert conflict.value.code == 'INPUT_GRANT_REVISION_CONFLICT'


def test_competing_project_cas_does_not_transition_grant(owned):
    s, service, grant = owned
    stale = revision(s)
    Project.objects.filter(pk=s.project.id).update(revision=stale + 1)
    with pytest.raises(ProjectError) as conflict:
        service.revoke(s.actor, s.project.id, grant.grant_id, request_id=uid(),
                       expected_revision=1, expected_project_revision=stale)
    assert conflict.value.code == 'INPUT_GRANT_REVISION_CONFLICT'
    assert service.history(s.actor, s.project.id, grant.grant_id) == (grant,)
    assert not ProjectAuditEvent.objects.filter(kind='input_revoked').exists()


@pytest.mark.parametrize('case,code', [
    ('missing', 'INPUT_GRANT_REQUIRED'), ('revision', 'INPUT_GRANT_REVISION_CONFLICT'),
    ('target', 'INPUT_GRANT_SCOPE_MISMATCH'), ('parent', 'INPUT_GRANT_SCOPE_MISMATCH'),
    ('principal', 'INPUT_GRANT_SCOPE_MISMATCH'), ('project', 'INPUT_GRANT_SCOPE_MISMATCH'),
    ('revoked', 'INPUT_GRANT_REVOKED'), ('foreign', 'PROJECT_NOT_FOUND'),
])
def test_current_authority_rejects_nonmatching_or_revoked_lineage(owned, case, code):
    s, service, grant = owned
    key = s.key(s.stage, '101')
    actor, project = s.actor, s.project.id
    args = dict(grant_id=grant.grant_id, expected_revision=1,
                parent_source_key=key, target_stable_id='201')
    if case == 'missing':
        args['grant_id'] = None
    elif case == 'revision':
        args['expected_revision'] = 0
    elif case == 'target':
        args['target_stable_id'] = '301'
    elif case in ('parent', 'principal'):
        args['parent_source_key'] = replace(
            key, **{'stable_id' if case == 'parent' else 'principal_id': 'other'},
        )
    elif case == 'project':
        project = s.other.id
    elif case == 'foreign':
        actor = ProjectActor('foreign')
    elif case == 'revoked':
        service.revoke(s.actor, s.project.id, grant.grant_id, request_id=uid(),
                       expected_revision=1, expected_project_revision=revision(s))
    with pytest.raises(ProjectError) as denied:
        service.require_current_dependency(actor, project, s.stage.id, **args)
    assert denied.value.code == code


def test_current_authority_rechecks_profile_without_credentials(owned):
    s, service, grant = owned
    args = dict(grant_id=grant.grant_id, expected_revision=1,
                parent_source_key=s.key(s.stage, '101'), target_stable_id='201')
    assert service.require_current_dependency(s.actor, s.project.id, s.stage.id, **args) is None
    s.records[0]['enabled'] = False
    with pytest.raises(ProjectError) as denied:
        service.require_current_dependency(s.actor, s.project.id, s.stage.id, **args)
    assert denied.value.code == 'SOURCE_UNAVAILABLE'
    assert s.credentials == [] and s.transport.requests == []
