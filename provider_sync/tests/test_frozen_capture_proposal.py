"""Unapproved D producer oracle. No product predicates or Stage rows are patched."""

from dataclasses import replace

from django.db import connection
from django.test.utils import CaptureQueriesContext
import pytest

from project_management.app.api import ProjectActor, ProjectError
from project_management.tests.provider_list_capture_proposal_support import (
    CaptureScenario, assert_closed, assert_partition, stable_key,
)
from provider_sync.app.api.access_contracts import AccessError, CaptureLimits


pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.xfail(strict=False, reason='LISTS-D-3 frozen lease currently refused')
def test_fixed_population_500_long_ids_uses_real_markers_and_exact_missing_partition(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    ids = tuple(str(10**63 + index) for index in range(500))
    stage = s.approve(ids)
    population = s.population(stage)
    assert population.metadata.principal_id is None
    assert len(stage.descriptor.query.encode('utf-8')) < 16384
    assert ids[0] not in stage.descriptor.query and ids[-1] not in stage.descriptor.query
    s.metadata_status = {ids[-2]: 403, ids[-1]: 404}
    pipeline = s.pipeline()
    # Trusted test composition, not a CLI permission to raise configured limits.
    context = s.capture_context(stage, limits=CaptureLimits(max_requests=1020))
    with pipeline.access.open_capture(context, online=True) as lease:
        observed = lease.enumerate()
        assert_partition(observed, population)
        assert len(observed.members) == 498
        assert [item.identity.stable_id for item in observed.missing_members] == list(ids[-2:])
        assert [item.reason_code for item in observed.missing_members] == [
            'PROVIDER_PERMISSION_DENIED', 'PROVIDER_HTTP_ERROR',
        ]
        rows = {row['id']: row for row in s.issues}
        for member in observed.members:
            assert member.updated == rows[member.identity.stable_id]['fields']['updated']
            assert member.fields
            assert all(rows[member.identity.stable_id]['fields'][key] == value
                       for key, value in member.fields.items())
        assert s.metadata_reads == list(ids)
        assert lease.resolved_scope.original_rule_hash == stage.definition_hash
        assert lease.resolved_scope.effective_query == stage.descriptor.query
        assert lease.resolved_scope.principal_id == 'principal-1'
        assert lease.resolved_scope.dependencies == ()
        with pytest.raises(AccessError) as incomplete:
            lease.verify_final()
        assert incomplete.value.code == 'SOURCE_UNSTABLE'
    assert_closed(s)


@pytest.mark.xfail(strict=False, reason='LISTS-D-3 frozen lease currently refused')
@pytest.mark.parametrize('damage', ['wrong-id', 'missing-updated'])
def test_per_id_metadata_cannot_fabricate_or_substitute_a_member(tmp_path, monkeypatch, damage):
    s = CaptureScenario(tmp_path, monkeypatch)
    stage = s.approve()
    original = s.transport.responder

    def respond(path, params):
        status, value = original(path, params)
        if path.endswith('/issue/102'):
            if damage == 'wrong-id':
                value['id'] = '101'
            else:
                value['fields'].pop('updated', None)
        return status, value

    s.transport.responder = respond
    with s.pipeline().access.open_capture(s.capture_context(stage), online=True) as lease:
        with pytest.raises(AccessError) as invalid:
            lease.enumerate()
        assert invalid.value.code == 'PROVIDER_RECORD_INVALID'
    assert_closed(s)


@pytest.mark.xfail(strict=False, reason='LISTS-D-5 frozen lease currently refused')
def test_final_verification_reloads_owned_metadata_principal_and_all_markers(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    stage = s.approve()
    pipeline = s.pipeline()
    context = s.capture_context(stage)
    with pipeline.access.open_capture(context, online=True) as lease:
        first = lease.enumerate()
        assert_partition(first, s.population(stage))
        initial_usage = lease.usage
        with CaptureQueriesContext(connection) as queries:
            lease.verify_final()
        assert any('project_management_projectfrozenlist' in row['sql'].lower() for row in queries)
        assert s.metadata_reads == ['101', '102', '101', '102']
        assert sum(path.endswith('/myself') for _, path, _ in s.transport.requests) == 2
        assert lease.usage.requests == len(s.transport.requests) > initial_usage.requests
        assert initial_usage.downloaded_bytes < lease.usage.downloaded_bytes <= context.limits.max_download_bytes
    assert_closed(s)


@pytest.mark.xfail(strict=False, reason='LISTS-D-5 frozen lease currently refused')
@pytest.mark.parametrize('drift', ['marker', 'principal', 'endpoint', 'profile-disabled', 'missing', 'denied'])
def test_final_drift_never_completes_original_lease(tmp_path, monkeypatch, drift):
    s = CaptureScenario(tmp_path, monkeypatch)
    stage = s.approve()
    with s.pipeline().access.open_capture(s.capture_context(stage), online=True) as lease:
        initial = lease.enumerate()
        if drift == 'marker':
            s.issues[0]['fields']['updated'] = '2026-12-02T00:00:00.000+0000'
        elif drift == 'principal':
            s.principal = 'different-principal'
        elif drift == 'endpoint':
            s.records[0]['connection_settings']['base_url'] = 'https://other.example.test/jira'
        elif drift == 'profile-disabled':
            s.records[0]['enabled'] = False
        else:
            s.metadata_status['102'] = 404 if drift == 'missing' else 403
        with pytest.raises((AccessError, ProjectError)) as changed:
            lease.verify_final()
        expected = {
            'marker': {'SOURCE_UNSTABLE'},
            'principal': {'PRINCIPAL_CHANGED'},
            'endpoint': {'SOURCE_CHANGED', 'PROVIDER_ENDPOINT_INVALID'},
            'profile-disabled': {'SOURCE_CHANGED', 'SOURCE_UNAVAILABLE'},
            'missing': {'SOURCE_UNSTABLE'},
            'denied': {'SOURCE_UNSTABLE'},
        }
        assert changed.value.code in expected[drift]
        assert [stable_key(row) for row in initial.fixed_population] == [
            stable_key(row) for row in s.reader_api.read_population(
                s.actor, s.project.id, stage.selection.frozen_list_id).identities
        ]
    assert_closed(s)


@pytest.mark.xfail(strict=False, reason='LISTS-D-5 frozen lease currently refused')
def test_final_checks_spend_original_request_budget_without_reset(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    stage = s.approve()
    context = s.capture_context(stage, limits=CaptureLimits(max_requests=4))
    with s.pipeline().access.open_capture(context, online=True) as lease:
        assert_partition(lease.enumerate(), s.population(stage))
        assert lease.usage.requests == 3
        with pytest.raises(AccessError) as exhausted:
            lease.verify_final()
        assert exhausted.value.code == 'CAPTURE_REQUEST_LIMIT'
        assert lease.usage.requests == len(s.transport.requests) == 4
    assert_closed(s)


@pytest.mark.xfail(strict=False, reason='LISTS-D-5 frozen lease currently refused')
def test_online_approval_principal_cannot_be_rebound_on_first_capture(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    stage = s.approve(online=True)
    assert s.population(stage).metadata.principal_id == 'principal-1'
    s.principal = 'different-principal'
    before = s.inventory()
    with pytest.raises((AccessError, ProjectError)) as changed:
        s.pipeline().capture.capture(s.capture_context(stage))
    assert changed.value.code in {'SOURCE_CHANGED', 'PRINCIPAL_CHANGED'}
    assert s.inventory() == before
    assert_closed(s)


@pytest.mark.xfail(strict=False, reason='LISTS-D-6 C5 kind refusal precedes real provider qualification')
def test_unqualified_provider_and_foreign_owner_refuse_before_credentials(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    jira = s.approve()
    hsd = s.approve(profile='beta-hsd', key='hsd-offline')
    before = s.inventory()
    for stage, adapters in ((jira, {}), (hsd, None)):
        pipeline = s.pipeline(adapters=adapters)
        with pytest.raises(AccessError) as unqualified:
            pipeline.access.open_capture(s.capture_context(stage), online=True)
        assert unqualified.value.code == 'PART_CONTRACT_UNQUALIFIED'
    with pytest.raises(ProjectError) as foreign:
        s.pipeline().access.open_capture(
            replace(s.capture_context(jira), actor=ProjectActor('foreign')), online=True)
    assert foreign.value.code == 'PROJECT_NOT_FOUND'
    assert s.inventory() == before
    assert s.credentials == [] and s.transport.requests == []
