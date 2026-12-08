"""Direct compatibility and synthetic schema checks for the C1 foundation."""
from dataclasses import asdict, replace
from io import StringIO

from django.core.management import call_command
import pytest

from project_management.app.api import ProjectError, ScopeSelection


def test_selection_codec_keeps_existing_storage_shape():
    from project_management.app.api import selection_from_json, selection_to_json

    for source in ({'profile_id': 'alpha', 'scope_id': 7},
                   {'profile_id': 'beta', 'scope_id': None}):
        assert selection_to_json(selection_from_json(source)) == source
    with pytest.raises(ProjectError, match='Source selection'):
        selection_from_json({'profile_id': 'alpha', 'scope_id': True})
    with pytest.raises(ProjectError, match='Source selection'):
        selection_from_json({'profile_id': 'alpha', 'scope_id': None, 'query': '{}'})


def test_list_selection_cannot_alias_dynamic_scope():
    from project_management.app.api import selection_to_json

    with pytest.raises(ProjectError, match='Source selection'):
        selection_to_json(ScopeSelection('alpha', 7, '11111111-1111-1111-1111-111111111111'))
    selection = ScopeSelection('alpha', frozen_list_id='11111111-1111-1111-1111-111111111111')
    assert selection_to_json(selection) == asdict(selection)


@pytest.mark.django_db
def test_project_migrations_match_models():
    call_command('makemigrations', 'project_management', check=True, dry_run=True, stdout=StringIO())


@pytest.mark.django_db(transaction=True)
def test_real_resolution_endpoint_drift_cannot_approve_even_after_profile_flips_back(tmp_path, monkeypatch):
    from project_management.app.api import provider_lists
    from project_management.tests.provider_list_approval_proposal_support import Scenario

    s = Scenario(provider_lists, tmp_path, monkeypatch)
    connection = s.records[0]['connection_settings']
    connection['auth_mode'] = 'cloud_basic'
    original_endpoint = s.connection(s.registry()).describe_profile('alpha-jira').endpoint.endpoint_id
    calls = []

    def switch_before_provider_read():
        calls.append(connection['auth_mode'])
        if len(calls) == 2:
            connection['auth_mode'] = 'server_pat'

    s.registry_hook = switch_before_provider_read
    original_close = s.transport.close

    def restore_when_transport_closes():
        original_close()
        connection['auth_mode'] = 'cloud_basic'
        s.registry_hook = None

    monkeypatch.setattr(s.transport, 'close', restore_when_transport_closes)
    before = s.inventory()
    preview, refusal = None, None
    try:
        preview = s.preview(online_resolution=s.context())
    except ProjectError as error:
        refusal = error.code
    assert connection['auth_mode'] == 'cloud_basic'
    assert s.connection(s.registry()).describe_profile('alpha-jira').endpoint.endpoint_id == original_endpoint
    assert len(s.transport.requests) == 4
    assert all(response.raw.closed for response in s.transport.responses)
    assert s.inventory() == before
    approved_endpoints = None if preview is None else (
        preview.approval_projection.profile.endpoint_id,
        preview.resolution_observation.endpoint_id,
        preview.candidate_identities[0].endpoint_id,
    )
    assert refusal == 'SOURCE_CHANGED', f'Approved mismatched PM/B/identity endpoints: {approved_endpoints}'


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('field,value', [('profile_id', 'other-jira'), ('provider_id', 'hsdes')])
def test_real_resolution_receipt_must_match_requested_profile_and_provider(
        tmp_path, monkeypatch, field, value):
    from project_management.app.api import provider_lists
    from project_management.tests.provider_list_approval_proposal_support import Scenario

    s = Scenario(provider_lists, tmp_path, monkeypatch)
    resolve = s.resolver.resolve
    receipts = []

    def corrupt_completed_receipt(*args, **kwargs):
        receipt = resolve(*args, **kwargs)
        receipts.append(receipt)
        return replace(receipt, **{field: value})

    # Fault only the result boundary after real B has validated the full ordered population.
    monkeypatch.setattr(s.resolver, 'resolve', corrupt_completed_receipt)
    before = s.inventory()
    refusal = None
    try:
        s.preview(online_resolution=s.context())
    except ProjectError as error:
        refusal = error.code
    assert len(receipts) == 1
    assert [binding.identity.stable_id for binding in receipts[0].bindings] == ['101', '102']
    assert receipts[0].principal.principal_id == 'principal-1'
    assert len(s.transport.requests) == 4
    assert all(response.raw.closed for response in s.transport.responses)
    assert s.inventory() == before
    assert refusal == 'SOURCE_CHANGED', f'Approved a real B receipt with mismatched {field}'


@pytest.mark.django_db(transaction=True)
def test_default_factory_uses_real_provider_resolver_without_construction_io(tmp_path, monkeypatch):
    import requests

    from project_management.app.api import provider_lists
    from project_management.services.provider_list_input import ProjectListInputService
    from project_management.tests.provider_list_approval_proposal_support import Scenario
    from provider_sync.app.api.list_identity import ProviderListIdentityResolver

    s = Scenario(provider_lists, tmp_path, monkeypatch)
    registry_reads = []
    s.registry_hook = lambda: registry_reads.append(True)
    s.service = provider_lists.build_project_list_input_service(
        registry_loader=s.registry, resolver_factory=s.connection)
    assert registry_reads == s.credentials == s.loads == s.transport.requests == []
    assert provider_lists.ProjectListInputService is ProjectListInputService
    assert type(s.service) is ProjectListInputService
    assert type(s.service.identity_resolver) is ProviderListIdentityResolver
    monkeypatch.setattr(requests.adapters.HTTPAdapter, 'send',
                        lambda adapter, request, **kwargs: s.transport.send(request, **kwargs))
    preview = s.preview(online_resolution=s.context())
    stage = s.confirm(preview, online_resolution=s.context())
    population = s.population(stage)
    assert [(item.stable_id, item.display_key) for item in population.identities] == [
        ('101', 'ALPHA-101'), ('102', 'ALPHA-102'),
    ]
    assert population.metadata.principal_id == 'principal-1'
    assert population.metadata.approval_hash == preview.approval_hash
    assert len(s.loads) == len(s.credentials) == 2
    assert len(s.transport.requests) == 8
    assert all(response.raw.closed for response in s.transport.responses)


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('case,code', [
    ('wrong-owner', 'PROJECT_NOT_FOUND'),
    ('disabled', 'SOURCE_UNAVAILABLE'),
    ('invalid-type', 'INVALID_ARGUMENTS'),
    ('invalid-request', 'INVALID_ARGUMENTS'),
    ('wrong-context-project', 'INVALID_SELECTION'),
    ('wrong-context-actor', 'INVALID_SELECTION'),
    ('hsd-online', 'PART_CONTRACT_UNQUALIFIED'),
])
def test_default_factory_context_admission_precedes_source_and_credentials(
        tmp_path, monkeypatch, case, code):
    from project_management.app.api import ProjectActor, provider_lists
    from project_management.tests.provider_list_approval_proposal_support import Scenario
    from provider_sync.app.api.access_contracts import AccessError

    s = Scenario(provider_lists, tmp_path, monkeypatch)
    s.service = provider_lists.build_project_list_input_service(
        registry_loader=s.registry, resolver_factory=s.connection)
    actor, profile, context = s.actor, 'alpha-jira', s.context()
    if case == 'wrong-owner':
        actor, context = ProjectActor('foreign'), True
    elif case == 'disabled':
        s.records[0]['enabled'] = False
        context = True
    elif case == 'invalid-type':
        context = True
    elif case == 'invalid-request':
        context = replace(context, request_id='invalid')
    elif case == 'wrong-context-project':
        context = replace(context, project_id=s.other.id)
    elif case == 'wrong-context-actor':
        context = replace(context, actor=ProjectActor('foreign'))
    elif case == 'hsd-online':
        profile = 'beta-hsd'
    before = s.inventory()
    with pytest.raises((ProjectError, AccessError)) as caught:
        s.service.preview_spreadsheet_list(
            actor, s.project.id, profile, s.load, selection=s.selection, online_resolution=context)
    assert caught.value.code == code
    assert s.inventory() == before
    assert s.loads == s.credentials == s.transport.requests == []


@pytest.mark.django_db(transaction=True)
def test_oversized_stored_approval_is_invalid_without_hiding_healthy_stage(tmp_path, monkeypatch):
    from copy import deepcopy

    from project_management.app.api import provider_lists
    from project_management.app.domain.provider_list_values import bounded_metadata
    from project_management.tests.provider_list_approval_proposal_support import Scenario

    s = Scenario(provider_lists, tmp_path, monkeypatch)
    dynamic = s.dynamic()
    stage = s.confirm(s.preview())
    frozen_id = stage.selection.frozen_list_id
    saved = s.model.objects.get(pk=frozen_id)
    original_hashes = (saved.approval_hash, saved.population_hash)
    tampered = deepcopy(saved.approval_json)
    tampered['selected_rows'][0]['raw_value'] = 'x' * (1_048_576 + 1)
    with pytest.raises(ProjectError) as new_input:
        bounded_metadata(tampered)
    assert new_input.value.code == 'LIST_METADATA_LIMIT'
    s.model.objects.filter(pk=frozen_id).update(approval_json=tampered)
    saved.refresh_from_db()
    assert (saved.approval_hash, saved.population_hash) == original_hashes
    before = s.inventory()
    errors = {}
    for name, operation in (
        ('metadata', lambda: s.reader_api.metadata(s.actor, s.project.id, frozen_id)),
        ('population', lambda: s.population(stage)),
        ('catalog', lambda: s.catalog.resolve(s.actor, s.project.id, stage.selection)),
    ):
        try:
            operation()
        except ProjectError as error:
            errors[name] = error.code
        else:
            errors[name] = None
    try:
        detail = s.api.get_project(s.actor, s.project.id)
        statuses = {item.id: item.source_status for item in detail.stages}
    except ProjectError as error:
        statuses = error.code
    assert s.inventory() == before
    assert (errors, statuses) == (
        {'metadata': 'FROZEN_LIST_INVALID', 'population': 'FROZEN_LIST_INVALID',
         'catalog': 'FROZEN_LIST_INVALID'},
        {dynamic.id: 'current', stage.id: 'unavailable'},
    )
