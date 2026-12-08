"""Unapproved INPUT-E oracle: real ownership/storage/capture, external HTTP SPI only."""

from dataclasses import replace
from io import StringIO
import json

from django.core.management import call_command, CommandError
import pytest

from project_management.app.api import ProjectActor, ProjectError
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_input import build_initial_input
from project_management.app.domain.summary_delta import build_analysis_input
from project_management.models import ProjectAuditEvent
from project_management.tests.provider_list_capture_proposal_support import assert_closed
from project_management.tests.provider_list_approval_proposal_support import uid
from project_management.tests.supplemental_input_proposal_support import (
    capture, grant, prepare_source, read_evidence, request, revision, source, target_requests,
)
from provider_sync.app.api.access_contracts import AccessError, CaptureLimits


pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.xfail(reason='INPUT-E-1 EXP-1 owned durable grant and trusted host are not implemented')
def test_owned_cli_grant_replay_cas_and_revocation_lineage(source):
    from project_management.app.api.supplemental_inputs import SupplementalInputService
    from project_management.management.commands.project_inputs import Command

    s = prepare_source(source)
    service = SupplementalInputService(s.api, s.pipeline_value.archive)
    command = Command(supplemental_service=service)
    key, before_revision = uid(), revision(s)
    args = [
        'grant-linked-item', '--project-id', s.project.id, '--stage-id', s.stage.id,
        '--request-id', key, '--evidence-capture-id', s.original.capture_id,
        '--parent-id', '101', '--target-id', '201',
        '--expected-project-revision', str(before_revision),
    ]

    def run():
        out, err = StringIO(), StringIO()
        call_command(command, *args, stdout=out, stderr=err)
        assert err.getvalue() == ''
        value = json.loads(out.getvalue())
        assert value['schema_version'] == 1 and value['error'] is None
        return value['result']

    first = run()
    assert first['state'] == 'active' and first['revision'] == 1
    assert revision(s) == before_revision + 1
    assert run() == first and revision(s) == before_revision + 1
    history = service.history(s.actor, s.project.id, first['grant_id'])
    assert [(row.revision, row.state) for row in history] == [(1, 'active')]
    assert ProjectAuditEvent.objects.filter(project_id=s.project.id, kind='input_granted').count() == 1
    for flag, value in (('--actor', 'foreign'), ('--url', 'https://foreign.test/body'),
                        ('--token', 'synthetic-forbidden-token'), ('--recursive', 'true')):
        with pytest.raises(CommandError):
            call_command(command, *args, flag, value, stdout=StringIO(), stderr=StringIO())
    with pytest.raises(ProjectError) as foreign:
        service.history(ProjectActor('foreign'), s.project.id, first['grant_id'])
    assert foreign.value.code == 'PROJECT_NOT_FOUND'
    with pytest.raises(ProjectError) as stale:
        service.revoke(s.actor, s.project.id, first['grant_id'], request_id=uid(),
                       expected_revision=0, expected_project_revision=revision(s))
    assert stale.value.code == 'INPUT_GRANT_REVISION_CONFLICT'
    revoked = service.revoke(
        s.actor, s.project.id, first['grant_id'], request_id=uid(),
        expected_revision=1, expected_project_revision=revision(s),
    )
    assert (revoked.revision, revoked.state) == (2, 'revoked')
    # Reconstruct the real owner: process-local state is not durable authority.
    service = SupplementalInputService(s.api, s.pipeline_value.archive)
    command = Command(supplemental_service=service)
    replay = run()
    assert (replay['grant_id'], replay['revision'], replay['state']) == (first['grant_id'], 2, 'revoked')
    assert service.history(s.actor, s.project.id, first['grant_id'])[:1] == history
    assert [(row.revision, row.state) for row in service.history(
        s.actor, s.project.id, first['grant_id'],
    )] == [(1, 'active'), (2, 'revoked')]
    assert ProjectAuditEvent.objects.filter(project_id=s.project.id, kind='input_revoked').count() == 1
    assert not target_requests(s)


@pytest.mark.parametrize('case,code', [
    ('missing', 'INPUT_GRANT_REQUIRED'),
    ('target', 'INPUT_GRANT_SCOPE_MISMATCH'),
    ('parent', 'INPUT_GRANT_SCOPE_MISMATCH'),
    ('stage', 'INPUT_GRANT_SCOPE_MISMATCH'),
    ('project', 'INPUT_GRANT_SCOPE_MISMATCH'),
    ('revision', 'INPUT_GRANT_REVISION_CONFLICT'),
    ('revoked', 'INPUT_GRANT_REVOKED'),
])
@pytest.mark.xfail(reason='INPUT-E-2 EXP-2 ungranted dependency consumer admission is not implemented')
def test_denied_dependency_does_zero_provider_io(source, case, code):
    from project_management.app.api.supplemental_inputs import (
        DependencyRead, LinkedItemGrantRequest, SupplementalInputService,
    )

    s = prepare_source(source)
    service = SupplementalInputService(s.api, s.pipeline_value.archive)
    granted = grant(s, service, LinkedItemGrantRequest)
    read = DependencyRead(granted.grant_id, granted.revision, '101', '201')
    context = s.capture_context(s.stage)
    if case == 'missing':
        read = replace(read, grant_id=None)
    elif case in ('target', 'parent'):
        read = replace(read, **{f'{case}_stable_id': '301'})
    elif case == 'revision':
        read = replace(read, expected_revision=0)
    elif case == 'stage':
        context = s.capture_context(s.approve(ids=('101',), key='other-stage'))
    elif case == 'project':
        context = replace(context, project_id=s.other.id)
    elif case == 'revoked':
        service.revoke(s.actor, s.project.id, granted.grant_id, request_id=uid(),
                       expected_revision=granted.revision, expected_project_revision=revision(s))
    before = s.inventory(), len(s.credentials), len(s.transport.requests)
    with pytest.raises(ProjectError) as caught:
        capture(s, service, read, context=context)
    assert caught.value.code == code
    assert (s.inventory(), len(s.credentials), len(s.transport.requests)) == before


@pytest.mark.xfail(reason='INPUT-E-3 EXP-3 single-hop dependency archival is not implemented')
def test_granted_dependency_retains_exact_bytes_without_population_expansion(source):
    from project_management.app.api.supplemental_inputs import (
        DependencyRead, LinkedItemGrantRequest, SupplementalInputService,
    )

    s = prepare_source(source)
    service = SupplementalInputService(s.api, s.pipeline_value.archive)
    granted = grant(s, service, LinkedItemGrantRequest)
    receipt = capture(s, service, DependencyRead(granted.grant_id, granted.revision, '101', '201'))
    assert receipt.complete and receipt.failure_code is None
    manifest = s.pipeline_value.archive.read_capture(s.actor, s.project.id, s.stage.id, receipt.capture_id)
    assert [row.stable_id for row in manifest.membership.items] == ['101']
    assert [row.identity.stable_id for row in receipt.snapshots] == ['101']
    assert manifest.intent.required_parts == ('facts', 'comments', 'history')
    evidence = read_evidence(s, service, receipt, granted)
    assert evidence.source_key == s.key(s.stage, '201')
    assert (evidence.grant_id, evidence.grant_revision) == (granted.grant_id, granted.revision)
    assert evidence.snapshot.facts['description'] == 'EXACT DEPENDENCY BODY'
    expected = json.dumps(s.issues[1], ensure_ascii=False).encode('utf-8')
    retained = [s.pipeline_value.archive.read_page(
        s.actor, s.project.id, s.stage.id, receipt.capture_id, page_id,
    ) for page_id in evidence.snapshot.raw_page_ids]
    assert expected in retained
    assert target_requests(s) and not target_requests(s, '301')
    assert [row.stable_id for row in s.population(s.stage).identities] == ['101']
    assert s.api.get_project(s.actor, s.project.id).stages[0].definition_hash == s.stage.definition_hash
    parent = s.pipeline_value.archive.read_snapshot(
        s.actor, s.project.id, s.stage.id, receipt.capture_id, s.key(s.stage, '101'),
    )
    assert parent.facts == s.parent_snapshot.facts
    current_input = build_analysis_input(
        s.project.id, s.stage, s.key(s.stage, '101'), (s.original.snapshots[0], receipt.snapshots[0]),
        (s.parent_snapshot, parent), 'metrics.project_summary@3',
    )
    assert 'EXACT DEPENDENCY BODY' not in current_input.input_content
    # A direct main-member read must not become an alternate dependency evidence API.
    with pytest.raises(AccessError) as not_member:
        s.pipeline_value.access.read_item(
            s.actor, s.project.id, s.stage.id, receipt.capture_id, '201',
        )
    assert getattr(not_member.value, 'code', None) == 'CAPABILITY_UNAVAILABLE'
    assert_closed(s)


@pytest.mark.xfail(reason='INPUT-E-4 EXP-4 current revocation at read and final acceptance is not implemented')
def test_inflight_revocation_denies_old_evidence_and_never_completes(source):
    from project_management.app.api.supplemental_inputs import (
        DependencyRead, LinkedItemGrantRequest, SupplementalInputService,
    )

    s = prepare_source(source)
    service = SupplementalInputService(s.api, s.pipeline_value.archive)
    granted = grant(s, service, LinkedItemGrantRequest)
    read = DependencyRead(granted.grant_id, granted.revision, '101', '201')
    successful = capture(s, service, read)
    assert successful.complete
    previous = read_evidence(s, service, successful, granted)
    history_before = service.history(s.actor, s.project.id, granted.grant_id)
    original_response, revoked = s.transport.responder, []

    def response(path, params):
        result = original_response(path, params)
        if '/issue/201' in path and not revoked:
            revoked.append(service.revoke(
                s.actor, s.project.id, granted.grant_id, request_id=uid(),
                expected_revision=granted.revision, expected_project_revision=revision(s),
            ))
        return result

    s.transport.responder = response
    result = capture(s, service, read)
    assert revoked and not result.complete and result.failure_code == 'INPUT_GRANT_REVOKED'
    assert result.capture_id != successful.capture_id
    for receipt in (successful, result):
        with pytest.raises(ProjectError) as denied:
            read_evidence(s, service, receipt, granted)
        assert denied.value.code == 'INPUT_GRANT_REVOKED'
    assert service.history(s.actor, s.project.id, granted.grant_id)[:1] == history_before
    historical = s.pipeline_value.archive.read_capture(
        s.actor, s.project.id, s.stage.id, successful.capture_id,
    )
    assert historical.complete and previous.snapshot.facts['description'] == 'EXACT DEPENDENCY BODY'
    before = len(s.transport.requests)
    with pytest.raises(ProjectError) as denied:
        capture(s, service, read)
    assert denied.value.code == 'INPUT_GRANT_REVOKED' and len(s.transport.requests) == before
    assert_closed(s)


@pytest.mark.parametrize('limit', ['requests', 'bytes'])
@pytest.mark.xfail(reason='INPUT-E-5 EXP-5 dependencies do not yet share the original capture budget')
def test_dependency_consumes_original_session_budget(source, limit):
    from project_management.app.api.supplemental_inputs import (
        DependencyRead, LinkedItemGrantRequest, SupplementalInputService,
    )

    s = prepare_source(source)
    service = SupplementalInputService(s.api, s.pipeline_value.archive)
    granted = grant(s, service, LinkedItemGrantRequest)
    prior = len(s.transport.requests)
    # Existing fixture capture measured the complete no-dependency request cost.
    limits = CaptureLimits(max_requests=prior) if limit == 'requests' else CaptureLimits(
        max_download_bytes=16384, max_response_bytes=8192,
    )
    if limit == 'bytes':
        s.issues[1]['fields']['description'] = 'x' * 32768
    context = s.capture_context(s.stage, limits=limits)
    result = capture(s, service, DependencyRead(granted.grant_id, granted.revision, '101', '201'),
                     context=context)
    assert not result.complete
    assert result.failure_code in (
        {'CAPTURE_REQUEST_LIMIT'} if limit == 'requests' else
        {'CAPTURE_RESPONSE_LIMIT', 'CAPTURE_DOWNLOAD_LIMIT'}
    )
    assert len(s.transport.requests) - prior <= limits.max_requests
    manifest = s.pipeline_value.archive.read_capture(s.actor, s.project.id, s.stage.id, result.capture_id)
    assert manifest.intent.deadline_at == context.deadline_at
    assert manifest.intent.request_id == context.request_id
    assert sum(page.size_bytes for page in manifest.pages) <= limits.max_download_bytes
    with pytest.raises(ProjectError) as incomplete:
        read_evidence(s, service, result, granted)
    assert incomplete.value.code == 'INPUT_DEPENDENCY_INCOMPLETE'
    assert_closed(s)


@pytest.mark.parametrize('drift', ['principal', 'endpoint', 'profile-disabled'])
@pytest.mark.xfail(reason='INPUT-E-5 EXP-6 dependency grant source rechecks are not implemented')
def test_source_drift_never_spends_grant_on_another_source(source, drift):
    from project_management.app.api.supplemental_inputs import (
        DependencyRead, LinkedItemGrantRequest, SupplementalInputService,
    )
    from provider_sync.app.api.access_contracts import AccessError
    from bug_metrics.app.api.provider_connections import ConnectionError

    s = prepare_source(source)
    service = SupplementalInputService(s.api, s.pipeline_value.archive)
    granted = grant(s, service, LinkedItemGrantRequest)
    if drift == 'principal':
        s.principal = 'different-principal'
    elif drift == 'endpoint':
        s.records[0]['connection_settings']['base_url'] = 'https://different.example.test/jira'
    else:
        s.records[0]['enabled'] = False
    s.pipeline_value = s.pipeline()
    with pytest.raises((ProjectError, AccessError, ConnectionError)):
        capture(s, service, DependencyRead(granted.grant_id, granted.revision, '101', '201'))
    assert not target_requests(s)


@pytest.mark.parametrize('target', ['*', 'https://foreign.test/body', '301'])
@pytest.mark.xfail(reason='INPUT-E-6 EXP-7 only captured stable link identities may be granted')
def test_grant_rejects_wildcards_urls_and_unobserved_targets_without_io(source, target):
    from project_management.app.api.supplemental_inputs import LinkedItemGrantRequest, SupplementalInputService

    s = prepare_source(source)
    service = SupplementalInputService(s.api, s.pipeline_value.archive)
    before = s.inventory(), len(s.credentials), len(s.transport.requests)
    with pytest.raises(ProjectError) as denied:
        service.grant_linked_item(
            s.actor, s.project.id, s.stage.id, request(s, LinkedItemGrantRequest, target_stable_id=target),
            expected_project_revision=revision(s),
        )
    assert denied.value.code == 'INPUT_GRANT_TARGET_INVALID'
    assert (s.inventory(), len(s.credentials), len(s.transport.requests)) == before


@pytest.mark.xfail(reason='INPUT-E-6 EXP-8 HSD must remain unqualified before credentials')
def test_hsd_grant_denied_without_credentials_or_fabricated_provider_contract(source):
    from project_management.app.api.supplemental_inputs import LinkedItemGrantRequest, SupplementalInputService

    s = prepare_source(source)
    service = SupplementalInputService(s.api, s.pipeline_value.archive)
    stage = s.approve(ids=('101',), profile='beta-hsd', key='unqualified')
    before = s.inventory(), len(s.credentials), len(s.transport.requests)
    with pytest.raises(ProjectError) as denied:
        service.grant_linked_item(
            s.actor, s.project.id, stage.id, request(s, LinkedItemGrantRequest),
            expected_project_revision=revision(s),
        )
    assert denied.value.code == 'INPUT_PART_UNQUALIFIED'
    assert (s.inventory(), len(s.credentials), len(s.transport.requests)) == before


def test_current_summary_profile_still_excludes_and_rejects_supplemental_bodies(source):
    """Current non-regression only; this is NOT a passing INPUT-E acceptance."""
    s = prepare_source(source)
    reference = s.original.snapshots[0]
    key = s.key(s.stage, '101')
    source_snapshot = s.parent_snapshot
    second = replace(reference, capture_id=uid(), sequence=2, previous_capture_id=reference.capture_id)

    def builders(snapshot):
        yield lambda: build_initial_input(
            s.project.id, s.stage, key, reference, snapshot, 'metrics.project_summary@3',
        )
        yield lambda: build_analysis_input(
            s.project.id, s.stage, key, (reference, second), (snapshot, snapshot),
            'metrics.project_summary@3',
        )

    for build in builders(source_snapshot):
        value = json.loads(build().input_content)
        assert value['required_parts'] == ['facts', 'comments', 'history']
        assert 'EXACT DEPENDENCY BODY' not in json.dumps(value)
        assert {row['kind'] for row in value['evidence']} <= {'field', 'comment', 'history'}
    for part in ('dependencies', 'attachments'):
        invalid = replace(source_snapshot, coverage=replace(
            source_snapshot.coverage, **{part: replace(
                getattr(source_snapshot.coverage, part), state='complete', reason_code=None,
                observed_count=1, total_count=1,
            )},
        ), **{part + '_by_id': {'201': {'body': 'EXACT DEPENDENCY BODY'}}})
        for build in builders(invalid):
            with pytest.raises(AnalysisError) as denied:
                build()
            assert denied.value.code == 'ANALYSIS_PART_UNSUPPORTED'
