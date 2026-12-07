"""PROPOSED LISTS-C oracles; neither frozen acceptance nor implementation authority.

The Git/bootstrap and HTTP cases require a separately authorized bounded packet.
Import the proposed API inside each test so its absence cannot break collection.
"""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import asdict, replace
from datetime import timedelta
import hashlib
from io import StringIO
import json
from threading import Barrier

from django.core.management import call_command, CommandError
from django.db import connection, connections, OperationalError
from django.test.utils import CaptureQueriesContext
import pytest

from project_management.app.api import ProjectActor, ProjectError, ScopeSelection
from project_management.models import Project, ProjectAuditEvent, ProjectStage
from project_management.tests.provider_list_approval_proposal_support import (
    ExternalBoundary, ExternalTouched, Scenario, canonical, digest, files,
    preparation_args, source_calls, uid,
)
from project_management.tests.spreadsheet_fixtures import workbook_bytes


pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.xfail(reason='add-provider-neutral-project-reporting LISTS-C-1')
def test_projection_preserves_parser_rows_and_excludes_volatile_resolution(tmp_path, monkeypatch):
    from project_management.app.api import provider_lists as proposed
    from project_management.app.api.spreadsheet import extract_workbook, SpreadsheetBounds

    s = Scenario(proposed, tmp_path, monkeypatch)
    raw = workbook_bytes([['label', 'id'], ['key', 'ALPHA-101'], ['numeric', 102],
                          ['duplicate', 'ALPHA-101']])
    s.path.write_bytes(raw)
    before = s.inventory()
    inspection = s.service.inspect_workbook(s.actor, s.project.id, 'alpha-jira', s.load)
    assert (inspection.source_sha256, inspection.file_bytes) == (hashlib.sha256(raw).hexdigest(), len(raw))
    first = s.preview(online_resolution=s.context())
    parsed = extract_workbook(raw, provider_id='jira', sheet='Scope', column='B')
    info = s.connection(s.registry()).describe_profile('alpha-jira', expected_provider_id='jira')
    identities = [
        dict(provider_id='jira', endpoint_id=info.endpoint.endpoint_id, stable_id=stable,
             display_key=f'ALPHA-{stable}', row=row, cell=f'B{row}')
        for stable, row in [('101', 2), ('102', 3)]
    ]
    expected = dict(
        schema_version=1, project_id=s.project.id,
        profile=dict(profile_id='alpha-jira', provider_id='jira', enabled=True,
                     endpoint_url=info.endpoint.base_url, endpoint_id=info.endpoint.endpoint_id,
                     decoder_revision='jira-stable-id-v1'),
        principal_id='principal-1', workbook_sha256=hashlib.sha256(raw).hexdigest(),
        workbook_size=len(raw), selection=dict(sheet='Scope', column='B', first_row=2),
        parser_policy=dict(schema_version=1, parser_revision='provider-list-parser-v1',
                           openpyxl_version='3.1.5', bounds=asdict(SpreadsheetBounds()), max_items=500),
        selected_rows=parsed['selected_rows'], diagnostics=parsed['diagnostics'], identities=identities,
    )
    assert canonical(asdict(first.approval_projection)) == canonical(expected)
    assert first.approval_hash == digest(expected)
    assert first.population_hash == digest(identities)
    assert s.inventory() == before
    assert len(s.loads) == 2
    s.now += timedelta(seconds=1)
    s.response_padding = 'Different transport byte accounting, same verified principal.'
    s.issues[0]['fields']['updated'] = '2026-12-01T01:00:00.000+0000'
    second = s.preview(selection=proposed.WorkbookSelection('Scope', 'b'),
                       online_resolution=s.context(limits=replace(s.context().limits, max_requests=20)))
    assert first.resolution_observation != second.resolution_observation
    assert first.resolution_observation.usage != second.resolution_observation.usage
    assert first.approval_hash == second.approval_hash
    stage = s.confirm(first, online_resolution=s.context())
    population = s.population(stage)
    assert [asdict(item) for item in population.identities] == identities
    assert population.metadata.approval_hash == first.approval_hash
    assert s.reader_api.read_artifact(s.actor, s.project.id, stage.selection.frozen_list_id) == raw
    assert len(s.transport.requests) == 12
    assert all('/search' not in path for _, path, _ in s.transport.requests)
    assert all(response.raw.closed for response in s.transport.responses)


@pytest.mark.xfail(reason='add-provider-neutral-project-reporting LISTS-C-1')
def test_new_approval_rejects_drift_partial_and_unqualified_inputs(tmp_path, monkeypatch):
    from project_management.app.api import provider_lists as proposed
    from provider_sync.app.api.access_contracts import AccessError
    from provider_sync.app.api.list_identity import ResolutionFailure

    s = Scenario(proposed, tmp_path, monkeypatch)
    loads = len(s.loads)
    s.refused('PROJECT_NOT_FOUND', lambda: s.service.preview_spreadsheet_list(
        ProjectActor('foreign'), s.project.id, 'alpha-jira', s.load, selection=s.selection))
    s.records[0]['enabled'] = False
    s.refused('SOURCE_UNAVAILABLE', s.preview)
    s.records[0]['enabled'] = True
    assert len(s.loads) == loads
    preview = s.preview()
    original = s.path.read_bytes()
    for changed in (
        {'max_items': 499},
        {'selection': proposed.WorkbookSelection('Scope', 'B', 3)},
    ):
        s.refused('SOURCE_CHANGED', lambda: s.confirm(preview, **changed))
    s.path.write_bytes(workbook_bytes([['label', 'id'], ['changed', '103']]))
    s.refused('SOURCE_CHANGED', lambda: s.confirm(preview))
    s.path.write_bytes(original)
    old_endpoint = s.records[0]['connection_settings']['base_url']
    s.records[0]['connection_settings']['base_url'] = 'https://other.example.test/jira'
    s.refused('SOURCE_CHANGED', lambda: s.confirm(preview))
    s.records[0]['connection_settings']['base_url'] = old_endpoint
    stage = s.confirm(preview)
    assert [(i.stable_id, i.display_key) for i in s.population(stage).identities] == [('101', None), ('102', None)]
    assert s.population(stage).metadata.principal_id is None
    s.path.write_bytes(workbook_bytes([['label', 'id'], ['valid', '101'], ['bad', '=1+1']]))
    invalid = s.preview()
    assert (invalid.can_confirm, invalid.approval_projection, invalid.approval_hash,
            invalid.candidate_identities) == (False, None, None, ())
    s.refused('INVALID_SELECTION', lambda: s.confirm(
        preview, key='invalid', expected_source_sha256=invalid.inspection.source_sha256))
    s.path.write_bytes(workbook_bytes([['label', 'id'], ['key', 'ALPHA-101'], ['id', '101']]))
    s.refused('LIST_RESOLUTION_REQUIRED', s.preview)
    s.refused('PROVIDER_DUPLICATE_ID', lambda: s.preview(online_resolution=s.context()),
              ResolutionFailure, no_external=False)
    s.path.write_bytes(workbook_bytes([['label', 'id'], ['key', 'ALPHA-101'], ['missing', '999']]))
    before = s.inventory()
    with pytest.raises(ResolutionFailure) as partial:
        s.preview(online_resolution=s.context())
    assert partial.value.failed_index == 1
    assert partial.value.usage.requests == 3
    assert s.inventory() == before
    s.path.write_bytes(original)
    s.refused('PART_CONTRACT_UNQUALIFIED', lambda: s.service.preview_spreadsheet_list(
        s.actor, s.project.id, 'beta-hsd', s.load, selection=s.selection, online_resolution=s.context()), AccessError)
    online = s.preview(online_resolution=s.context())
    s.principal = 'principal-2'
    s.refused('SOURCE_CHANGED', lambda: s.confirm(online, key='principal-drift', online_resolution=s.context()),
              no_external=False)
    s.principal = 'principal-1'
    s.path.write_bytes(workbook_bytes([['label', 'id'], ['key', 'ALPHA-101']]))
    mapping = s.preview(online_resolution=s.context())
    s.issues[0]['id'] = '111'
    s.refused('SOURCE_CHANGED', lambda: s.confirm(mapping, key='mapping-drift', online_resolution=s.context()),
              no_external=False)
    s.path.write_bytes(original)
    hsd = s.service.preview_spreadsheet_list(s.actor, s.project.id, 'beta-hsd', s.load, selection=s.selection)
    hsd_stage = s.confirm(hsd, key='offline-hsd', profile_id='beta-hsd')
    assert s.population(hsd_stage).metadata.profile.decoder_revision == 'hsdes-numeric-unverified-v1'
    assert s.population(hsd_stage).metadata.principal_id is None
    s.path.write_bytes(workbook_bytes([['label', 'id'], *[['raw', ' ' * 3000 + str(i)] for i in range(1, 401)]]))
    s.refused('LIST_METADATA_LIMIT', s.preview)


@pytest.mark.xfail(reason='add-provider-neutral-project-reporting LISTS-C-2')
def test_owned_replay_survives_source_loss_and_rejects_conflicts_without_io(tmp_path, monkeypatch):
    from project_management.app.api import provider_lists as proposed

    s = Scenario(proposed, tmp_path, monkeypatch)
    preview = s.preview()
    stage = s.confirm(preview)
    frozen_id = stage.selection.frozen_list_id
    s.dynamic(key='ordinary-stage')
    s.api.archive_project(s.actor, s.project.id)
    s.records.clear()
    s.path.unlink()
    s.service = s.new_service()
    before, loads = s.inventory(), len(s.loads)
    expired = s.context(deadline_at=s.now - timedelta(days=1))
    replay = s.confirm(preview, online_resolution=expired, max_items=1)
    assert replace(replay, source_status=stage.source_status) == stage
    assert replay.source_status == 'unchecked'
    assert s.inventory() == before
    assert len(s.loads) == loads
    for changed in (
        {'name': 'Different'}, {'profile_id': 'beta-hsd'}, {'expected_approval_hash': '0' * 64},
        {'expected_source_sha256': '0' * 64}, {'selection': proposed.WorkbookSelection('Scope', 'A', 2)},
    ):
        s.refused('STAGE_RULE_IMMUTABLE', lambda: s.confirm(preview, **changed))
    s.refused('PROJECT_ARCHIVED', lambda: s.confirm(preview, key='new-stage'))
    s.refused('STAGE_RULE_IMMUTABLE', lambda: s.confirm(preview, key='ordinary-stage'))
    s.refused('PROJECT_NOT_FOUND', lambda: s.service.confirm_spreadsheet_stage(
        ProjectActor('foreign'), s.project.id, **s.command(preview)))
    s.refused('FROZEN_LIST_NOT_FOUND', lambda: s.reader_api.read_population(s.actor, s.other.id, frozen_id))
    s.refused('PROJECT_NOT_FOUND', lambda: s.reader_api.metadata(ProjectActor('foreign'), s.project.id, frozen_id))
    assert len(s.loads) == loads


@pytest.mark.xfail(reason='add-provider-neutral-project-reporting LISTS-C-3')
def test_audit_failure_final_metadata_drift_and_limits_leave_no_partial_commit(tmp_path, monkeypatch):
    from project_management.app.api import provider_lists as proposed

    s = Scenario(proposed, tmp_path, monkeypatch)
    preview = s.preview()
    before = s.inventory()

    def fail_audit(**kwargs):
        raise OperationalError('synthetic audit storage failure')

    with monkeypatch.context() as fault:
        fault.setattr(ProjectAuditEvent.objects, 'create', fail_audit)
        with pytest.raises(OperationalError, match='synthetic audit'):
            s.confirm(preview)
    assert s.inventory() == before
    observations = []

    def drift_after_insert():
        if connection.in_atomic_block and ProjectStage.objects.filter(project_id=s.project.id, key='release').exists():
            observations.append('inside-transaction-after-stage-insert')
            s.records[0]['enabled'] = False

    s.registry_hook = drift_after_insert
    s.refused('SOURCE_CHANGED', lambda: s.confirm(preview))
    assert observations
    s.registry_hook = None
    s.records[0]['enabled'] = True
    original_load = s.load

    def archive_after_read():
        data = original_load()
        Project.objects.filter(pk=s.project.id).update(archived=True)
        return data

    with pytest.raises(ProjectError) as archived:
        s.confirm(preview, load_bytes=archive_after_read)
    assert archived.value.code == 'PROJECT_ARCHIVED'
    assert s.model.objects.count() == ProjectStage.objects.count() == 0
    assert Project.objects.get(pk=s.project.id).revision == 0
    Project.objects.filter(pk=s.project.id).update(archived=False)
    dynamic = s.dynamic()
    template = ProjectStage.objects.get(pk=dynamic.id)
    ProjectStage.objects.bulk_create([
        ProjectStage(project_id=s.project.id, key=f'limit-{i}', name='Limit',
                     selection_json=template.selection_json, descriptor_json=template.descriptor_json,
                     definition_hash=template.definition_hash) for i in range(99)
    ])
    s.refused('PROJECT_LIMIT', lambda: s.confirm(preview))
    assert s.model.objects.count() == 0


@pytest.mark.xfail(reason='add-provider-neutral-project-reporting LISTS-C-3')
def test_independent_connections_converge_without_orphan_or_extra_revision(tmp_path, monkeypatch):
    from project_management.app.api import provider_lists as proposed

    s = Scenario(proposed, tmp_path, monkeypatch)
    raw = s.path.read_bytes()
    previews = [s.preview()]
    second_raw = workbook_bytes([['label', 'id'], ['different', '103']])
    s.path.write_bytes(second_raw)
    previews.append(s.preview())
    for different in (False, True):
        key = 'race-different' if different else 'race-same'
        gate, handles = Barrier(2, timeout=10), []
        revision = Project.objects.get(pk=s.project.id).revision

        def compete(index):
            connections.close_all()
            payload = second_raw if different and index else raw
            approval = previews[index] if different else previews[0]

            def load():
                handles.append(id(connection.connection))
                gate.wait()
                return payload

            try:
                return s.new_service().confirm_spreadsheet_stage(
                    s.actor, s.project.id, **s.command(approval, key=key, load_bytes=load))
            except ProjectError as error:
                return error.code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(compete, (0, 1)))
        assert len(set(handles)) == 2
        winner = next(value for value in results if not isinstance(value, str))
        for index, result in enumerate(results):
            if isinstance(result, str):
                assert result in {'PROJECT_BUSY', 'STAGE_RULE_IMMUTABLE'}
            approval = previews[index] if different else previews[0]
            payload = second_raw if different and index else raw
            call = lambda: s.confirm(approval, key=key, load_bytes=lambda: payload)
            if approval.approval_hash == s.population(winner).metadata.approval_hash:
                assert call().id == winner.id
            else:
                s.refused('STAGE_RULE_IMMUTABLE', call)
        assert ProjectStage.objects.filter(project_id=s.project.id, key=key).count() == 1
        assert s.model.objects.filter(stage_id=winner.id).count() == 1
        assert ProjectAuditEvent.objects.filter(stage_id=winner.id, kind='stage_created').count() == 1
        assert Project.objects.get(pk=s.project.id).revision == revision + 1


@pytest.mark.xfail(reason='add-provider-neutral-project-reporting LISTS-C-4')
def test_catalog_preserves_legacy_bytes_and_bounds_large_population(tmp_path, monkeypatch):
    from project_management.app.api import provider_lists as proposed, selection_to_json, selection_from_json

    s = Scenario(proposed, tmp_path, monkeypatch)
    for profile in ('alpha-jira', 'beta-hsd'):
        stage = s.dynamic(key=profile, profile=profile)
        expected = {'profile_id': profile, 'scope_id': s.scope.id if profile == 'alpha-jira' else None}
        row = ProjectStage.objects.get(pk=stage.id)
        assert row.selection_json == expected == selection_to_json(selection_from_json(expected))
        before = (deepcopy(row.selection_json), deepcopy(row.descriptor_json), row.definition_hash,
                  list(ProjectAuditEvent.objects.filter(stage_id=stage.id).values()))
        assert s.dynamic(key=profile, profile=profile).id == stage.id
        row.refresh_from_db()
        assert (row.selection_json, row.descriptor_json, row.definition_hash,
                list(ProjectAuditEvent.objects.filter(stage_id=stage.id).values())) == before
        descriptor_bytes = json.dumps(row.descriptor_json, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode()
        assert row.definition_hash == hashlib.sha256(descriptor_bytes).hexdigest()
        if profile == 'alpha-jira':
            assert (stage.descriptor.query_kind, stage.descriptor.query, stage.descriptor.source_ref,
                    stage.descriptor.source_version) == (
                        'jql', 'project = ALPHA', f'scope:{s.scope.id}',
                        hashlib.sha256(b'project = ALPHA').hexdigest())
        else:
            assert (stage.descriptor.query_kind, stage.descriptor.source_ref,
                    stage.descriptor.source_version) == ('saved_query', 'query-2', 'hash-2')
            assert json.loads(stage.descriptor.query) == {
                'source_query_ref': 'query-2', 'criteria_snapshot': '', 'exclusion_snapshot': '',
                'tenant_or_site': '', 'subject_or_issue_type': '',
            }
    ids = [str(10**63 + i) for i in range(500)]
    s.path.write_bytes(workbook_bytes([['label', 'id'], *[['long', item] for item in ids]]))
    stage = s.confirm(s.preview())
    assert [item.stable_id for item in s.population(stage).identities] == ids
    assert len(stage.descriptor.query.encode()) < 16384
    assert s.catalog.resolve(s.actor, s.project.id, stage.selection) == stage.descriptor
    s.refused('FROZEN_LIST_NOT_FOUND', lambda: s.catalog.resolve(s.actor, s.other.id, stage.selection))
    s.refused('PROJECT_NOT_FOUND', lambda: s.catalog.resolve(ProjectActor('foreign'), s.project.id, stage.selection))
    s.refused('INVALID_SELECTION', lambda: s.api.add_stage(
        s.actor, s.project.id, key='bypass', name='Bypass', selection=stage.selection))
    for payload in ({'profile_id': 'alpha-jira', 'scope_id': s.scope.id, 'frozen_list_id': stage.selection.frozen_list_id},
                    {'profile_id': 'alpha-jira', 'scope_id': True}, {'profile_id': 'alpha-jira', 'scope_id': None, 'query': '{}'}):
        s.refused('INVALID_SELECTION', lambda: selection_from_json(payload))


@pytest.mark.xfail(reason='add-provider-neutral-project-reporting LISTS-C-4')
def test_blob_damage_and_self_rehashed_projection_tampering_are_distinct(tmp_path, monkeypatch):
    from project_management.app.api import provider_lists as proposed

    s = Scenario(proposed, tmp_path, monkeypatch)
    dynamic = s.dynamic()
    preview = s.preview()
    stage = s.confirm(preview)
    frozen_id = stage.selection.frozen_list_id
    saved = s.model.objects.get(pk=frozen_id)
    original = deepcopy(saved.approval_json)
    population = s.population(stage)
    for damaged in (None, b'corrupt'):
        s.model.objects.filter(pk=frozen_id).update(workbook_bytes=damaged)
        with CaptureQueriesContext(connection) as queries:
            assert s.reader_api.metadata(s.actor, s.project.id, frozen_id) == population.metadata
            assert s.population(stage) == population
        selects = [q['sql'].lower() for q in queries if q['sql'].lstrip().lower().startswith('select')]
        assert selects and all('workbook_bytes' not in sql.split(' from ')[0] for sql in selects)
        s.refused('SOURCE_ARTIFACT_CORRUPT', lambda: s.reader_api.read_artifact(s.actor, s.project.id, frozen_id))
    tampered = deepcopy(original)
    tampered['identities'][0]['stable_id'] = '999'
    s.model.objects.filter(pk=frozen_id).update(
        approval_json=tampered, approval_hash=digest(tampered), population_hash=digest(tampered['identities']))
    s.refused('FROZEN_LIST_INVALID', lambda: s.population(stage))
    s.refused('FROZEN_LIST_INVALID', lambda: s.catalog.resolve(s.actor, s.project.id, stage.selection))
    s.refused('FROZEN_LIST_INVALID', lambda: s.confirm(preview))
    detail = s.api.get_project(s.actor, s.project.id)
    assert {item.id: item.source_status for item in detail.stages} == {dynamic.id: 'current', stage.id: 'unavailable'}
    s.model.objects.filter(pk=frozen_id).update(
        approval_json=original, approval_hash=preview.approval_hash, population_hash=preview.population_hash,
        stage_id=dynamic.id)
    s.refused('FROZEN_LIST_INVALID', lambda: s.reader_api.metadata(s.actor, s.project.id, frozen_id))


@pytest.mark.xfail(reason='add-provider-neutral-project-reporting LISTS-C-5')
def test_cli_preflight_precedes_every_runtime_composition_boundary(tmp_path, monkeypatch):
    from project_management.app.api import provider_lists as proposed
    from project_management.management.commands import project_run
    from project_management.app.api.project_runs import RunError

    s = Scenario(proposed, tmp_path, monkeypatch)
    stage = s.confirm(s.preview())
    dynamic = s.dynamic()
    external = ExternalBoundary()
    for name in ('get_project_runtime', 'open_local_task_run_port', 'build_project_runtime', 'build_run_read_service'):
        monkeypatch.setattr(project_run, name, external)
    common = ['--command-id', uid(), '--template-id', uid(), '--template-revision', '1',
              '--template-revision-hash', 'a' * 64, '--source-mode', 'refresh', '--analysis-mode', 'manual_only']
    cases = [
        (['start', s.project.id, stage.id, '--expected-stage-hash', stage.definition_hash, '--execute-local'], 'RUN_UNAVAILABLE'),
        (['resume', s.project.id, stage.id, uid(), '--expected-revision', '1'], 'RUN_UNAVAILABLE'),
        (['prepare', s.project.id, stage.id, '--series-id', uid(), '--meeting-date', '2026-11-02',
          '--expected-series-policy-hash', 'b' * 64, *common, '--execute-local'], 'REPORT_SOURCE_UNSUPPORTED'),
        (['reprepare', s.project.id, stage.id, uid(), '--expected-operation-revision', '1',
          *common, '--execute-local'], 'REPORT_SOURCE_UNSUPPORTED'),
    ]
    before = s.inventory()
    for argv, code in cases:
        with pytest.raises(CommandError) as error:
            call_command('project_run', *argv, stdout=StringIO(), stderr=StringIO())
        assert json.loads(str(error.value))['error']['code'] == code
        assert s.inventory() == before
        assert external.calls == []
    installed_lookups = []

    def installed_runtime():
        installed_lookups.append('lookup')
        return SimpleRuntime(external)

    monkeypatch.setattr(project_run, 'get_project_runtime', installed_runtime)
    for argv, code in cases:
        with pytest.raises(CommandError) as error:
            call_command('project_run', *argv, stdout=StringIO(), stderr=StringIO())
        assert json.loads(str(error.value))['error']['code'] == code
        assert s.inventory() == before
        assert installed_lookups == [] and external.calls == []
    monkeypatch.setattr(project_run, 'get_project_runtime', external)
    with pytest.raises(ExternalTouched):
        call_command('project_run', 'start', s.project.id, dynamic.id,
                     '--expected-stage-hash', dynamic.definition_hash, '--execute-local',
                     stdout=StringIO(), stderr=StringIO())
    assert len(external.calls) == 1
    # Real _execute and real submit, not the existing CLI context-only proxy.
    report = s.report_services(dynamic)
    report.run.notifier = None
    monkeypatch.setattr(project_run, 'get_project_runtime', lambda: SimpleRuntime(report.run))
    with pytest.raises(CommandError) as unavailable:
        call_command('project_run', 'start', s.project.id, dynamic.id,
                     '--expected-stage-hash', dynamic.definition_hash,
                     stdout=StringIO(), stderr=StringIO())
    assert json.loads(str(unavailable.value))['error']['code'] == RunError('RUN_UNAVAILABLE').code


class SimpleRuntime:
    def __init__(self, service):
        self.run_service = service


@pytest.mark.xfail(reason='add-provider-neutral-project-reporting LISTS-C-5')
def test_source_operations_refuse_without_business_or_external_effects(tmp_path, monkeypatch):
    from project_management.app.api import provider_lists as proposed

    s = Scenario(proposed, tmp_path, monkeypatch)
    stage = s.confirm(s.preview())
    report = s.report_services(stage)
    for initialized in (False, True):
        if initialized:
            report.archive.initialize_stage(s.actor, s.project.id, stage.id)
        calls, completion = source_calls(s, stage, report)
        for label, error, code, operation in calls:
            s.refused(code, operation, error)
            assert report.external.calls == [], label
        before = s.inventory()
        result = completion()
        assert result.error.code == 'COMPLETION_PROVIDER_UNQUALIFIED'
        assert s.inventory() == before
        assert report.external.calls == []


@pytest.mark.xfail(reason='add-provider-neutral-project-reporting LISTS-C-5')
def test_local_bootstrap_series_and_workspace_remain_available_without_capture(tmp_path, monkeypatch):
    from project_management.app.api import provider_lists as proposed, reports, supports_capture_query_kind
    from project_management.tests.provider_list_approval_proposal_support import check_workspace

    s = Scenario(proposed, tmp_path, monkeypatch)
    stage = s.confirm(s.preview())
    report = s.report_services(stage)
    args = (s.actor, s.project.id, stage.id)
    assert supports_capture_query_kind(stage.descriptor.query_kind) is False
    assert [supports_capture_query_kind(kind) for kind in ('jql', 'saved_query', 'unknown')] == [True, True, False]
    assert report.archive.stage_archive_status(*args) == 'absent'
    before = files(s.archive_root)
    identity = report.archive.initialize_stage(*args)
    assert identity.head_commit and identity.descriptor_hash == stage.definition_hash
    assert files(s.archive_root) != before
    assert report.archive.initialize_stage(*args) == identity
    assert report.archive.read_source_resolution(*args) is None
    assert report.archive.list_captures(*args).items == ()
    command = dict(command_id=uid(), series_id=report.series.series_id, expected_revision=1,
                   expected_revision_hash=report.series.revision_hash, name='Revised local policy',
                   calendar=report.series.calendar, template_selection=report.template)
    revision = report.continuity.save_series_policy(*args, **command)
    assert (revision.revision, revision.name) == (2, 'Revised local policy')
    before = s.inventory()
    assert report.continuity.save_series_policy(*args, **command) == revision
    assert s.inventory() == before
    s.refused('REPORT_REVISION_CONFLICT', lambda: report.continuity.save_series_policy(
        *args, **{**command, 'command_id': uid()}), reports.ReportError)
    s.refused('PROJECT_NOT_FOUND', lambda: report.continuity.create_series(
        ProjectActor('foreign'), s.project.id, stage.id, command_id=uid(), name='Foreign',
        calendar=revision.calendar, template_selection=report.template))
    s.refused('PROJECT_NOT_FOUND', lambda: report.continuity.create_series(
        s.actor, s.other.id, stage.id, command_id=uid(), name='Other project',
        calendar=revision.calendar, template_selection=report.template))
    check_workspace(s, stage, report, monkeypatch)
    # No capture is invented to satisfy the retained manual path.
    manual = preparation_args(report)
    manual.update(source_mode='saved_capture', capture_id=uid(),
                  expected_series_policy_hash=revision.revision_hash)
    before = s.inventory()
    with pytest.raises(reports.ReportSourceError) as missing:
        report.preparation.prepare(*args, **manual)
    assert missing.value.code == 'REPORT_SOURCE_CHANGED'
    assert s.inventory() == before
    s.api.archive_project(s.actor, s.project.id)
    s.refused('PROJECT_ARCHIVED', lambda: report.continuity.create_series(
        *args, command_id=uid(), name='Archived new series', calendar=revision.calendar,
        template_selection=report.template))
    assert report.external.calls == []
    assert s.credentials == [] and s.transport.requests == []
