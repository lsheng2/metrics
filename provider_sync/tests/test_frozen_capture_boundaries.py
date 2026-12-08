from copy import deepcopy

import pytest

from bug_metrics.app.api.provider_profile_registry import ProjectProviderProfileRegistry
from project_management.app.api import ProjectError
from project_management.tests.provider_list_capture_proposal_support import CaptureScenario, assert_closed
from provider_sync.app.api.access_contracts import AccessError, CaptureLimits


pytestmark = pytest.mark.django_db(transaction=True)


def test_explicit_source_composition_does_not_consult_unrelated_default_registry(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    stage = s.approve()
    pipeline = s.pipeline()
    monkeypatch.setattr(ProjectProviderProfileRegistry, 'load_default', staticmethod(
        lambda: ProjectProviderProfileRegistry.from_records([]),
    ))
    with pipeline.access.open_capture(s.capture_context(stage), online=True) as lease:
        observed = lease.enumerate()
        assert [row.identity.stable_id for row in observed.members] == ['101', '102']
        lease.verify_final()
        assert lease.usage.requests == len(s.transport.requests) == 6
    assert s.credentials == ['alpha-jira']
    assert_closed(s)


@pytest.mark.parametrize('change', ['endpoint', 'disabled'])
def test_current_profile_is_read_before_credentials_not_retained_registry(tmp_path, monkeypatch, change):
    s = CaptureScenario(tmp_path, monkeypatch)
    stage = s.approve()
    pipeline = s.pipeline()
    if change == 'endpoint':
        s.records[0]['connection_settings']['base_url'] = 'https://other.example.test/jira'
    else:
        s.records[0]['enabled'] = False
    before = s.inventory()
    with pytest.raises((AccessError, ProjectError)) as refused:
        pipeline.access.open_capture(s.capture_context(stage), online=True)
    assert refused.value.code in {'SOURCE_CHANGED', 'SOURCE_UNAVAILABLE', 'PROVIDER_ENDPOINT_INVALID'}
    assert s.credentials == [] and s.transport.requests == []
    assert s.inventory() == before


def test_metadata_tamper_after_open_refuses_before_next_external_read(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    stage = s.approve()
    with s.pipeline().access.open_capture(s.capture_context(stage), online=True) as lease:
        lease.enumerate()
        count = len(s.transport.requests)
        row = s.model.objects.get(pk=stage.selection.frozen_list_id)
        row.approval_json = deepcopy(row.approval_json)
        row.approval_json['principal_id'] = 'forged'
        row.save(update_fields=['approval_json'])
        with pytest.raises((AccessError, ProjectError)):
            lease.verify_final()
        assert len(s.transport.requests) == count
    assert_closed(s)


@pytest.mark.parametrize('status,code', [
    (401, 'PROVIDER_AUTH_FAILED'), (429, 'PROVIDER_RATE_LIMITED'), (500, 'PROVIDER_HTTP_ERROR'),
])
def test_only_missing_or_denied_records_become_missing_members(tmp_path, monkeypatch, status, code):
    s = CaptureScenario(tmp_path, monkeypatch)
    stage = s.approve()
    s.metadata_status['102'] = status
    with s.pipeline().access.open_capture(s.capture_context(stage), online=True) as lease:
        with pytest.raises(AccessError) as refused:
            lease.enumerate()
        assert refused.value.code == code
    assert_closed(s)


def test_population_ceiling_refuses_before_credentials(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    stage = s.approve()
    with pytest.raises(AccessError) as refused:
        s.pipeline().access.open_capture(
            s.capture_context(stage, limits=CaptureLimits(max_members=1)), online=True,
        )
    assert refused.value.code == 'PROVIDER_RECORD_LIMIT'
    assert s.credentials == [] and s.transport.requests == []
