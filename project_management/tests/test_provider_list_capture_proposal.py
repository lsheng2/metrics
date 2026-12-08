"""PROPOSED LISTS-D acceptance, non-strict xfail until one human succession checkpoint.

Only real PM/provider services and persistence; external transport/model SPI doubles.
The parent owns all execution, selected interpreter, isolation and cleanup.
"""

from datetime import UTC, datetime, timedelta
from io import StringIO
import json
import os

from django.core.management import call_command, CommandError
import pytest

from project_management.app.api import ProjectError
from project_management.tests.provider_list_capture_proposal_support import (
    CaptureScenario, ReparseStatus, assert_closed, assert_redacted, base_args,
    cli, command, confirm_args, selection_args,
)
from project_management.tests.provider_list_approval_proposal_support import files, uid
from project_management.tests.spreadsheet_fixtures import workbook_bytes
from provider_sync.app.api.access_contracts import CaptureLimits


pytestmark = pytest.mark.django_db(transaction=True)


def test_trusted_cli_matches_public_inspect_preview_and_confirmation(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    instance = command(s)
    inspection, output = cli(instance, 'inspect', *base_args(s))
    expected = s.service.inspect_workbook(s.actor, s.project.id, 'alpha-jira', s.load)
    assert (inspection['project_id'], inspection['source_sha256'], inspection['file_bytes']) == (
        s.project.id, expected.source_sha256, expected.file_bytes,
    )
    preview = s.preview()
    result, preview_output = cli(instance, 'preview', *base_args(s), *selection_args())
    assert result['approval_hash'] == preview.approval_hash
    assert result['population_hash'] == preview.population_hash
    assert result['can_confirm'] is True
    result, confirmed_output = cli(instance, 'confirm-stage', *confirm_args(s, preview))
    # The public service, not a mocked call count or CLI-owned ledger, is authority.
    stage = s.confirm(preview)
    assert result['id'] == stage.id
    assert [item.stable_id for item in s.population(stage).identities] == ['101', '102']
    assert_redacted(output + preview_output + confirmed_output, s)
    assert s.credentials == [] and s.transport.requests == []
    # Also exercise real management-command discovery/default composition.
    out, err = StringIO(), StringIO()
    call_command('project_lists', 'inspect', *base_args(s), stdout=out, stderr=err)
    assert json.loads(out.getvalue())['result']['source_sha256'] == expected.source_sha256
    assert err.getvalue() == ''


def test_cli_refuses_unsafe_paths_authority_flags_and_raised_limits_without_io(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    configured = CaptureLimits(max_requests=7, max_download_bytes=8192, max_response_bytes=4096, max_members=2)
    instance = command(s, limits=configured)
    original = s.inventory()

    def refused(argv):
        stdout, stderr = StringIO(), StringIO()
        with pytest.raises(CommandError) as error:
            call_command(instance, *argv, stdout=stdout, stderr=stderr)
        text = str(error.value) + stdout.getvalue() + stderr.getvalue()
        assert json.loads(str(error.value))['error']['code'] == 'INVALID_SELECTION'
        assert_redacted(text, s)
        assert 'synthetic-forbidden-secret' not in text
        assert s.inventory() == original
        assert s.credentials == [] and s.transport.requests == []
        return text

    for flag, value in (
        ('--actor', 'foreign'), ('--descriptor', '{"query":"forged"}'),
        ('--url', 'https://forbidden.example.test'), ('--token', 'synthetic-forbidden-secret'),
        ('--max-requests', '8'), ('--max-download-bytes', '8193'),
        ('--max-response-bytes', '4097'), ('--max-items', '3'),
    ):
        refused(['preview', *base_args(s), *selection_args(), flag, value])
    for path in (r'\\server\share\private.xlsx', r'\\?\C:\private.xlsx',
                 r'\\.\C:\private.xlsx', str(tmp_path)):
        argv = base_args(s)
        argv[-1] = path
        assert path not in refused(['inspect', *argv])
    original_lstat = os.lstat

    def reparse(path, *args, **kwargs):
        value = original_lstat(path, *args, **kwargs)
        return ReparseStatus(value) if os.fspath(path) == str(s.path) else value

    # Fake only the OS metadata SPI; no symlink/junction creation privilege needed.
    with monkeypatch.context() as metadata:
        metadata.setattr(os, 'lstat', reparse)
        refused(['inspect', *base_args(s)])


def test_cli_lower_limits_reach_real_online_resolver_not_a_separate_budget(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    instance = command(s)
    s.path.write_bytes(workbook_bytes([['label', 'id'], ['first', 'ALPHA-101'], ['second', 'ALPHA-102']]))
    deadline = (datetime.now(UTC) + timedelta(minutes=4)).isoformat()
    with pytest.raises(CommandError) as offline:
        call_command(instance, 'preview', *base_args(s), *selection_args(),
                     stdout=StringIO(), stderr=StringIO())
    assert json.loads(str(offline.value))['error']['code'] == 'LIST_RESOLUTION_REQUIRED'
    assert s.transport.requests == []
    with pytest.raises(CommandError) as bounded:
        call_command(instance, 'preview', *base_args(s), *selection_args(),
                     '--online-resolve', '--deadline-at', deadline, '--max-requests', '2',
                     stdout=StringIO(), stderr=StringIO())
    assert json.loads(str(bounded.value))['error']['code'] == 'CAPTURE_REQUEST_LIMIT'
    assert len(s.transport.requests) == 2
    assert s.model.objects.count() == 0
    assert_redacted(str(bounded.value), s)
    for flag in ('--max-download-bytes', '--max-response-bytes'):
        before = len(s.transport.requests)
        with pytest.raises(CommandError) as bytes_limit:
            call_command(instance, 'preview', *base_args(s), *selection_args(),
                         '--online-resolve', '--deadline-at', deadline, flag, '1',
                         stdout=StringIO(), stderr=StringIO())
        assert json.loads(str(bytes_limit.value))['error']['code'] == 'CAPTURE_RESPONSE_LIMIT'
        assert len(s.transport.requests) == before + 1
    s.path.write_bytes(workbook_bytes([['label', 'id'], ['only', '101']]))
    lowered, _ = cli(instance, 'preview', *base_args(s), *selection_args(), '--max-items', '1')
    assert lowered['can_confirm'] is True
    assert lowered['approval_projection']['parser_policy']['max_items'] == 1
    assert_closed(s)


def test_cli_exact_replay_precedes_file_profile_and_online_admission(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    preview = s.preview()
    stage = s.confirm(preview)
    argv = confirm_args(s, preview)
    s.api.archive_project(s.actor, s.project.id)
    s.records.clear()
    s.path.unlink()
    s.service = s.new_service()
    before = s.inventory()
    instance = command(s)
    result, output = cli(instance, 'confirm-stage', *argv)
    assert result['id'] == stage.id and result['definition_hash'] == stage.definition_hash
    assert s.inventory() == before
    assert s.credentials == [] and s.transport.requests == []
    assert_redacted(output, s)
    # Syntax is valid; expired online admission cannot preempt an exact replay.
    result, _ = cli(instance, 'confirm-stage', *argv, '--online-resolve',
                    '--deadline-at', '2000-01-01T00:00:00+00:00', '--max-items', '1')
    assert result['id'] == stage.id and s.inventory() == before
    conflict = list(argv)
    conflict[conflict.index('--name') + 1] = 'Changed'
    with pytest.raises(CommandError) as immutable:
        call_command(instance, 'confirm-stage', *conflict, stdout=StringIO(), stderr=StringIO())
    assert json.loads(str(immutable.value))['error']['code'] == 'STAGE_RULE_IMMUTABLE'
    assert s.inventory() == before and s.transport.requests == []


@pytest.mark.parametrize('pending', ['missing', 'denied', 'detail-budget'])
def test_partial_capture_retains_full_membership_and_valid_item_snapshot(tmp_path, monkeypatch, pending):
    s = CaptureScenario(tmp_path, monkeypatch)
    stage = s.approve()
    if pending != 'detail-budget':
        s.metadata_status['102'] = 404 if pending == 'missing' else 403
    limits = CaptureLimits(max_details=1) if pending == 'detail-budget' else CaptureLimits()
    pipeline = s.pipeline()
    context = s.capture_context(stage, limits=limits)
    receipt = pipeline.capture.capture(context)
    manifest = pipeline.archive.read_capture(s.actor, s.project.id, stage.id, context.capture_id)
    assert receipt.membership_complete is True and receipt.complete is False
    assert [item.stable_id for item in manifest.membership.items] == ['101', '102']
    assert [item.identity.stable_id for item in receipt.snapshots] == ['101']
    assert receipt.failure_code == 'CAPTURE_DETAILS_PENDING'
    snapshot = pipeline.access.read_item(s.actor, s.project.id, stage.id, context.capture_id, '101')
    assert snapshot.consistent and snapshot.coverage.facts.state == 'complete'
    assert snapshot.facts['status']['name'] == 'Open'
    assert snapshot.facts['resolution'] is None
    assert all(row.identity.stable_id != '102' for row in manifest.snapshots)
    assert_closed(s)


def test_partial_worker_stops_before_analysis_but_valid_accepted_item_reuses(tmp_path, monkeypatch):
    from project_management.app.api.project_runs import ProjectRunWorker, RunRequest
    from project_management.app.api.reports import TemplateSelection
    from project_management.app.api.summary_analysis import AnalysisError

    s = CaptureScenario(tmp_path, monkeypatch)
    stage = s.approve()
    report, port = s.report(stage)
    args = (s.actor, s.project.id, stage.id)
    assert report.capture.capture(s.capture_context(stage)).complete
    analysis = report.run.analysis_service
    deadline = datetime.now(UTC) + timedelta(minutes=4)
    prepared = analysis.prepare(*args, s.key(stage, '101'), principal=s.principal_value(), deadline_at=deadline)
    accepted = analysis.advance(*args, prepared.attempt.attempt_id, principal=s.principal_value())
    assert accepted.state == 'accepted'
    before_calls = list(port.calls)
    s.metadata_status['102'] = 403
    request = RunRequest(uid(), stage.definition_hash, TemplateSelection('daily-standup', '1', {}), 'UTC')
    operation = report.run.submit(*args, request)
    result = ProjectRunWorker(report.run).execute(*args, operation.operation_id)
    assert (result.state, result.error_code, result.draft_id) == ('partial', 'RUN_CAPTURE_UNCERTAIN', None)
    assert port.calls == before_calls
    manifest = report.archive.read_capture(*args, result.capture_id)
    assert [item.stable_id for item in manifest.membership.items] == ['101', '102']
    assert [item.identity.stable_id for item in manifest.snapshots] == ['101']
    before = files(s.archive_root)
    reused = analysis.prepare(*args, s.key(stage, '101'), principal=s.principal_value(), deadline_at=deadline)
    assert reused.kind == 'no_work'
    assert reused.accepted.target_capture_id == prepared.attempt.prepared.target_capture_id
    assert files(s.archive_root) == before and port.calls == before_calls
    with pytest.raises(AnalysisError) as pending:
        analysis.prepare(*args, s.key(stage, '102'), principal=s.principal_value(), deadline_at=deadline)
    assert pending.value.code == 'ANALYSIS_SOURCE_INCOMPLETE'
    assert files(s.archive_root) == before and port.calls == before_calls
    # The exception is reuse-only, not generic permission to analyze partial sources.
    s.issues[0]['fields']['summary'] = 'Changed current item requiring new analysis'
    s.issues[0]['fields']['updated'] = '2026-12-03T00:00:00.000+0000'
    assert report.capture.capture(s.capture_context(stage)).complete is False
    before = files(s.archive_root)
    with pytest.raises(AnalysisError) as changed_partial:
        analysis.prepare(*args, s.key(stage, '101'), principal=s.principal_value(), deadline_at=deadline)
    assert changed_partial.value.code == 'ANALYSIS_SOURCE_INCOMPLETE'
    assert files(s.archive_root) == before and port.calls == before_calls


def test_offline_approval_binds_first_verified_source_and_rejects_next_principal(tmp_path, monkeypatch):
    s = CaptureScenario(tmp_path, monkeypatch)
    stage = s.approve()
    approval = s.population(stage)
    assert approval.metadata.principal_id is None
    pipeline = s.pipeline()
    receipt = pipeline.capture.capture(s.capture_context(stage))
    assert receipt.complete
    resolution = pipeline.archive.read_source_resolution(s.actor, s.project.id, stage.id)
    assert (resolution.principal_id, resolution.original_rule_hash, resolution.effective_query) == (
        'principal-1', stage.definition_hash, stage.descriptor.query,
    )
    assert s.population(stage) == approval
    before = files(s.archive_root)
    s.principal = 'different-principal'
    with pytest.raises(ProjectError) as drift:
        pipeline.capture.capture(s.capture_context(stage))
    assert drift.value.code == 'SOURCE_CHANGED'
    assert files(s.archive_root) == before and s.population(stage) == approval
    assert_closed(s)


def test_qualified_capture_preserves_local_series_and_original_attempt_cancellation(tmp_path, monkeypatch):
    from project_management.app.api import supports_capture_query_kind
    from project_management.app.domain.task_run_codec import snapshot_from_record
    from project_management.app.domain.task_run_observations import execution_is_settled

    s = CaptureScenario(tmp_path, monkeypatch)
    stage = s.approve()
    report, port = s.report(stage)
    args = (s.actor, s.project.id, stage.id)
    local = report.archive.initialize_stage(*args)
    assert report.archive.initialize_stage(*args) == local
    policy = report.continuity.save_series_policy(
        *args, command_id=uid(), series_id=report.series.series_id,
        expected_revision=report.series.revision, expected_revision_hash=report.series.revision_hash,
        name='D local policy', calendar=report.series.calendar, template_selection=report.template,
    )
    assert policy.revision == 2
    assert report.capture.capture(s.capture_context(stage)).complete
    assert supports_capture_query_kind(stage.descriptor.query_kind) is True
    assert supports_capture_query_kind('unknown') is False
    analysis = report.run.analysis_service
    prepared = analysis.prepare(
        *args, s.key(stage, '101'), principal=s.principal_value(),
        deadline_at=datetime.now(UTC) + timedelta(minutes=4),
    )
    port.force_running = True
    step = analysis.advance(*args, prepared.attempt.attempt_id, principal=s.principal_value())
    assert step.state == 'running'
    original = report.archive.read_analysis_attempt(*args, prepared.attempt.attempt_id)
    prior_observations = report.archive.read_analysis_observations(*args, original.attempt_id)
    original_snapshot = snapshot_from_record(prior_observations[-1]['snapshot'])
    assert original_snapshot.status == 'running'
    original_call_start = len(port.calls)
    canceled = analysis.cancel(*args, original.attempt_id, principal=original.principal,
                               timeout_seconds=2, observation_budget=lambda: 1.0)
    original_call_slice = tuple(port.calls[original_call_start:])
    assert canceled.run_id == original_snapshot.run_id

    def assert_original_authority():
        retained = report.archive.read_analysis_attempt(*args, original.attempt_id)
        assert retained.attempt_id == original.attempt_id
        assert retained.request == original.request and retained.principal == original.principal
        assert retained.profile_definition_hash == original.profile_definition_hash
        assert retained.output_schema_hash == original.output_schema_hash
        assert retained.request.client_run_key == original.request.client_run_key
        assert retained.request.deadline_at == original.request.deadline_at
        assert retained.cancel_requested is True
        assert sum(method == 'start' for method, *_ in port.calls) == 1
        for method, principal, request, run_id, _ in port.calls:
            assert principal == original.principal
            if request is not None:
                assert request == original.request
            if method in {'cancel', 'get'}:
                assert run_id == original_snapshot.run_id

    def assert_cancellation_observation(result, previous):
        assert_original_authority()
        assert result.attempt_id == original.attempt_id
        assert result.state in {'canceled', 'cancel_requested'}
        observations = report.archive.read_analysis_observations(*args, original.attempt_id)
        assert observations[:len(previous)] == previous
        latest = observations[-1]
        observed = snapshot_from_record(latest['snapshot'])
        report.summary_contract.validate_snapshot(original.request, observed)
        assert observed.run_id == original_snapshot.run_id
        if result.state == 'canceled':
            assert result.error_code is None
            assert observed.status == 'canceled' and execution_is_settled(observed)
        else:
            assert result.error_code == 'runtime_call_timeout'
            assert latest['state'] == 'cancel_requested'
            assert latest['code'] == 'runtime_call_timeout' and latest['retry'] == 'observe'
            assert latest['run_id'] == original_snapshot.run_id
            assert not execution_is_settled(observed)
        return observations

    after_cancel = assert_cancellation_observation(canceled, prior_observations)
    for method, _, _, _, timeout in original_call_slice:
        if method in {'cancel', 'get'}:
            assert 0 < timeout <= 1.0
    # A separate existing recovery observation, not replenishment of the expired
    # 2s call or its 1s cap. recover reloads the original persisted task contract;
    # advance uses its normal 30s observation window and <=10s cancellation cap.
    recovery_call_start = len(port.calls)
    recovered = analysis.recover(*args, original.attempt_id, principal=original.principal)
    assert_cancellation_observation(recovered, after_cancel)
    for method, _, _, _, timeout in port.calls[recovery_call_start:]:
        assert method in {'cancel', 'get'}
        assert 0 < timeout <= 10.0
    assert tuple(port.calls[original_call_start:recovery_call_start]) == original_call_slice
    # Pending remains pending: no assertion of eventual settlement in a wall-time
    # bound. Deterministic same-deadline/ack-vs-observed-state oracles live in
    # test_summary_analysis.py; this node retains the real durable recovery chain.
    # No kind mutation/withdrawal: this is ordinary cancellation of a legitimate D producer.


def test_qualified_frozen_workspace_preserves_local_authority_and_jql_controls(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from django.test import Client, override_settings
    from django.urls import reverse
    from project_management.tests.provider_list_approval_proposal_support import preparation_args
    from ui_web.facades import project_runs, report_daily
    from ui_web.tests.project_fixtures import basic_header

    s = CaptureScenario(tmp_path, monkeypatch)
    jira = s.approve()
    report = s.report_services(jira)
    assert report.capture.capture(s.capture_context(jira)).complete
    # Only runtime composition SPIs are substituted; HTTP/facade/owner services are real.
    monkeypatch.setattr(project_runs, 'get_project_runtime', lambda: SimpleNamespace(run_service=report.run))
    monkeypatch.setattr(report_daily, 'get_report_preparation_service', lambda: report.preparation)
    with override_settings(
        METRICS_BASIC_AUTH_USERS={'oracle': 'synthetic-only', 'foreign': 'synthetic-other'},
        METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='oracle',
        METRICS_PROJECT_ARCHIVE_ROOT=str(s.archive_root),
        METRICS_PROJECT_ARCHIVE_AUTHOR_NAME='Synthetic Oracle',
        METRICS_PROJECT_ARCHIVE_AUTHOR_EMAIL='oracle@example.test',
    ):
        client = Client(enforce_csrf_checks=True)
        ids = dict(project_id=s.project.id, stage_id=jira.id)
        stage_url = reverse('ui_web:project_stage_reports', kwargs=ids)
        series_url = reverse('ui_web:report_series_create', kwargs=ids)
        auth = {'HTTP_AUTHORIZATION': basic_header('oracle', 'synthetic-only')}
        before = s.inventory()
        response = client.get(stage_url, **auth)
        assert response.status_code == 200
        assert s.inventory() == before
        facts = ('source_capture_supported', 'refresh_supported', 'ai_supported')
        assert tuple(response.context[name] for name in facts) == (True, True, True)
        assert response.context['archive_stage_status'] == 'ready'
        assert response.context['run']['runtime_ready'] is True
        assert client.get(stage_url, HTTP_AUTHORIZATION=basic_header('foreign', 'synthetic-other')).status_code == 404
        headers = {**auth, 'HTTP_X_CSRFTOKEN': client.cookies['csrftoken'].value}
        choice = f'user|{report.template.template_id}|{report.template.revision}|{report.template.revision_hash}'
        data = dict(command_id=uid(), series_name='D local series', calendar_choice='iso8601',
                    timezone='UTC', template_choice=choice)
        assert client.post(series_url, data, **auth).status_code == 403
        assert client.post(series_url, data, **{
            **headers, 'HTTP_AUTHORIZATION': basic_header('foreign', 'synthetic-other'),
        }).status_code == 404
        assert s.inventory() == before
        assert client.post(series_url, data, **headers).status_code == 302
        args = (s.actor, s.project.id, jira.id)
        created = next(item for item in report.continuity.list_series(*args).items if item.name == 'D local series')
        policy_url = reverse('ui_web:report_series_policy', kwargs={**ids, 'series_id': created.series_id})
        data.update(command_id=uid(), series_name='D revised policy', expected_revision=created.revision,
                    expected_revision_hash=created.revision_hash)
        before = s.inventory()
        assert client.post(policy_url, data, **auth).status_code == 403
        assert s.inventory() == before
        assert client.post(policy_url, data, **headers).status_code == 302
        revised = report.continuity.get_series_policy(*args, series_id=created.series_id, revision=2)
        assert revised.name == 'D revised policy'
        before = s.inventory()
        assert client.post(policy_url, data, **headers).status_code == 302
        assert s.inventory() == before
        dynamic = s.dynamic(key='d-jql-control')
        control = client.get(reverse('ui_web:project_stage_reports', kwargs={**ids, 'stage_id': dynamic.id}), **auth)
        assert control.status_code == 200
        assert tuple(control.context[name] for name in facts) == (True, True, True)
        assert control.context['archive_stage_status'] == 'absent'
        dynamic_report = s.report_services(dynamic)
        notifications = []
        dynamic_report.run.notifier = lambda *args: notifications.append(args)
        queued = dynamic_report.preparation.prepare(
            s.actor, s.project.id, dynamic.id, **preparation_args(dynamic_report))
        assert queued.state == 'queued' and queued.operation_id and len(notifications) == 1
        assert dynamic_report.archive.list_captures(s.actor, s.project.id, dynamic.id).items == ()
        assert dynamic_report.external.calls == []
    assert report.external.calls == []
