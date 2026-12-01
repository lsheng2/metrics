import pytest
from django.test import Client, override_settings
from django.urls import reverse

from project_management.app.api import reports as report_api
from project_management.tests.test_report_meetings import calendar_read, change_request
from ui_web.tests.project_fixtures import ProjectRouteTestSupport, basic_header
from ui_web.tests.test_report_daily_ui_views import auth, daily_fixture, patch_default_facade


def url(fixture):
    return reverse('ui_web:report_meetings', kwargs={
        'project_id': fixture.project.id, 'stage_id': fixture.stage.id,
    })


def query(fixture):
    return {'series_id': fixture.series.series_id, 'from_date': '2026-11-09', 'through_date': '2026-11-22'}


@pytest.mark.django_db(transaction=True)
@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='')
def test_calendar_get_skip_restore_and_stale_form_keep_user_input(daily_fixture, monkeypatch):
    fixture = daily_fixture
    service = report_api.ReportMeetingService(fixture.continuity)
    request = change_request(fixture, calendar_read(fixture, service), reason='<b>Holiday</b>')
    with patch_default_facade(monkeypatch, fixture):
        client = Client()
        page = client.get(url(fixture), query(fixture), **auth())
        assert page.status_code == 200
        assert 'Unrecorded' in page.content.decode()
        assert 'data-meeting-change-form' in page.content.decode()
        created = client.post(url(fixture), request, **auth())
        assert created.status_code == 302, created.content.decode()
        after = client.get(created['Location'], **auth())
        assert 'Skipped' in after.content.decode()
        assert '&lt;b&gt;Holiday&lt;/b&gt;' in after.content.decode()
        assert '<b>Holiday</b>' not in after.content.decode()

        stale = client.post(url(fixture), {**request, 'command_id': 'bbbbbbbb-bbbb-4bbb-8bbb-000000015030',
                                         'reason': 'Retain this reason'}, **auth())
        assert stale.status_code == 409, stale.content.decode()
        assert 'Retain this reason' in stale.content.decode()
        assert 'data-meeting-error' in stale.content.decode()
        invalid_dates = client.post(url(fixture), {
            **request, 'from_date': '2026-11-22', 'through_date': '2026-11-09',
            'reason': 'Keep invalid-range note',
        }, **auth())
        assert invalid_dates.status_code == 422
        assert 'Keep invalid-range note' in invalid_dates.content.decode()
        assert '2026-11-22' in invalid_dates.content.decode()
        view = calendar_read(fixture, service)
        restored = client.post(url(fixture), change_request(fixture, view, command=15031, action='restore'),
                               HTTP_ACCEPT='application/json', **auth())
        assert restored.status_code == 200
        assert restored.json()['result']['revision'] == 2
        assert {day.state for day in calendar_read(fixture, service).days} == {'unrecorded'}


@pytest.mark.django_db(transaction=True)
@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='')
def test_calendar_denies_foreign_auth_csrf_unknown_fields_and_duplicate_json(daily_fixture, monkeypatch):
    fixture = daily_fixture
    service = report_api.ReportMeetingService(fixture.continuity)
    request = change_request(fixture, calendar_read(fixture, service))
    with patch_default_facade(monkeypatch, fixture):
        client = Client()
        assert client.get(url(fixture)).status_code == 401
        foreign = client.get(url(fixture), query(fixture), HTTP_AUTHORIZATION=basic_header('bob', 'builder'))
        assert foreign.status_code == 404
        assert Client(enforce_csrf_checks=True).post(url(fixture), request, **auth()).status_code == 403
        invalid = client.post(url(fixture), {**request, 'endpoint': 'https://untrusted.example'},
                              HTTP_ACCEPT='application/json', **auth())
        assert invalid.status_code == 422
        duplicate = client.post(url(fixture), '{"action":"skip","action":"restore"}',
                                content_type='application/json', HTTP_ACCEPT='application/json', **auth())
        assert duplicate.status_code == 422
        bad_range = client.post(url(fixture), {**request, 'through_date': '2027-12-31'},
                                HTTP_ACCEPT='application/json', **auth())
        assert bad_range.status_code in {413, 422}
    assert calendar_read(fixture, service).revision == 0


@pytest.mark.django_db(transaction=True)
@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='')
def test_json_calendar_and_skipped_prepare_error_are_explicit(daily_fixture, monkeypatch):
    fixture = daily_fixture
    service = report_api.ReportMeetingService(fixture.continuity)
    view = calendar_read(fixture, service, '2026-11-03', '2026-11-03')
    request = change_request(fixture, view)
    with patch_default_facade(monkeypatch, fixture):
        client = Client()
        response = client.post(url(fixture), request, content_type='application/json', HTTP_ACCEPT='application/json', **auth())
        assert response.status_code == 200, response.content.decode()
        read = client.get(url(fixture), {
            'series_id': fixture.series.series_id, 'from_date': '2026-11-03', 'through_date': '2026-11-03',
        }, HTTP_ACCEPT='application/json', **auth())
        assert read.status_code == 200
        assert read.json()['result']['days'][0]['state'] == 'skipped'
        assert 'no-store' in read['Cache-Control']
        from ui_web.tests.test_report_daily_ui_views import choice, preparation_payload, prepare_url, preview_url

        preview = client.get(preview_url(fixture), {
            'series_id': fixture.series.series_id, 'meeting_date': '2026-11-03',
            'template_choice': choice(fixture.template_selection),
        }, HTTP_ACCEPT='application/json', **auth())
        assert preview.status_code == 200
        assert preview.json()['result']['preview']['meeting_skipped'] is True

        payload = preparation_payload(fixture, day='2026-11-03', command=15032)
        refused = client.post(prepare_url(fixture), payload, HTTP_ACCEPT='application/json', **auth())
        assert refused.status_code == 409
        assert refused.json()['error']['code'] == 'REPORT_MEETING_SKIPPED'


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('phase', ['before_restore', 'after_restore'])
@pytest.mark.parametrize('accept', ['application/json', 'text/html'])
@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='')
def test_calendar_read_deadline_is_unavailable_around_restore(tmp_path, monkeypatch, phase, accept):
    from project_management.storage.repository import CaptureArchiveRepository
    from project_management.tests.history_persistence_fixtures import history_fixture
    from project_management.tests.test_report_meetings import mutate

    fixture = history_fixture(tmp_path, actor_subject='basic:alice')
    service = report_api.ReportMeetingService(fixture.continuity)
    mutate(fixture, service, change_request(fixture, calendar_read(fixture, service)))
    restore = change_request(fixture, calendar_read(fixture, service), command=15033, action='restore')
    open_view = CaptureArchiveRepository.open_read_view
    views = []

    def exhausted_read_view(repository):
        view = open_view(repository)
        view.clock = lambda: view.deadline
        views.append(view)
        return view

    with patch_default_facade(monkeypatch, fixture):
        client = Client()
        if phase == 'after_restore':
            committed = client.post(url(fixture), restore, **auth())
            assert committed.status_code == 302, committed.content.decode()
        with monkeypatch.context() as failure:
            failure.setattr(CaptureArchiveRepository, 'open_read_view', exhausted_read_view)
            if phase == 'before_restore':
                response = client.get(url(fixture), query(fixture), HTTP_ACCEPT=accept, **auth())
            else:
                response = client.get(committed['Location'], HTTP_ACCEPT=accept, **auth())

        assert response.status_code == 503, response.content.decode()
        if accept == 'application/json':
            assert response.json()['error']['code'] == 'REPORT_STORAGE_UNAVAILABLE'
            assert response.json()['error']['retryable'] is True
        else:
            assert response.context['meeting_error_code'] == 'REPORT_STORAGE_UNAVAILABLE'
            assert response.context['meeting_query_form'].interval() == query(fixture)
            assert 'data-meeting-state=' not in response.content.decode()
        assert 'no-store' in response['Cache-Control']
        assert views and all(view._closed for view in views)
        calendar = calendar_read(fixture, service)
        assert calendar.revision == (1 if phase == 'before_restore' else 2)
        assert len(calendar.days) == 14
        assert {day.state for day in calendar.days} == (
            {'skipped'} if phase == 'before_restore' else {'unrecorded'}
        )

        resumed = client.post(url(fixture), restore, HTTP_ACCEPT='application/json', **auth())
        assert resumed.status_code == 200, resumed.content.decode()
        assert resumed.json()['result']['revision'] == 2
        assert resumed.json()['result']['replayed'] is (phase == 'after_restore')
        assert {day.state for day in calendar_read(fixture, service).days} == {'unrecorded'}


@pytest.mark.django_db(transaction=True)
@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='')
def test_restore_corrupt_calendar_still_fails_closed(tmp_path, monkeypatch):
    from project_management.models_report_series import ReportMeetingChange
    from project_management.tests.history_persistence_fixtures import history_fixture
    from project_management.tests.test_report_meetings import mutate

    fixture = history_fixture(tmp_path, actor_subject='basic:alice')
    service = report_api.ReportMeetingService(fixture.continuity)
    mutate(fixture, service, change_request(fixture, calendar_read(fixture, service)))
    restore = change_request(fixture, calendar_read(fixture, service), command=15034, action='restore')
    record = ReportMeetingChange.objects.get(series_id=fixture.series.series_id, revision=1)
    record.payload_json['request']['reason'] = 'Tampered calendar'
    record.save(update_fields=['payload_json'])

    with patch_default_facade(monkeypatch, fixture):
        response = Client().post(url(fixture), restore, HTTP_ACCEPT='application/json', **auth())

    assert response.status_code == 400, response.content.decode()
    assert response.json()['error']['code'] == 'REPORT_ARTIFACT_INVALID'
    assert response.json()['error']['retryable'] is False
    assert list(ReportMeetingChange.objects.filter(series_id=fixture.series.series_id)
                .values_list('revision', flat=True)) == [1]


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('fault', ['intent_open', 'directory_scan', 'directory_metadata', 'intent_metadata'])
@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='', DEBUG=False)
def test_calendar_filesystem_outage_is_unavailable_without_losing_state(tmp_path, monkeypatch, fault):
    import errno
    import os
    from pathlib import Path
    from project_management.tests.history_persistence_fixtures import history_fixture
    from project_management.tests.test_report_meeting_resumption import prepare
    from project_management.tests.test_report_meetings import mutate

    fixture = history_fixture(tmp_path, actor_subject='basic:alice')
    prepare(fixture, '2026-11-03', 15300)
    service = report_api.ReportMeetingService(fixture.continuity)
    mutate(fixture, service, change_request(fixture, calendar_read(fixture, service)))
    runtime = (fixture.archive_root / 'projects' / fixture.project.id
               / 'stages' / fixture.stage.id / 'runtime')
    preparation_root = runtime / 'report-preparations'
    target = next(preparation_root.glob('*/intent.json'))
    retained = target.read_bytes()
    owner, attribute = (os, 'scandir') if fault == 'directory_scan' else (
        Path, 'open' if fault == 'intent_open' else 'lstat',
    )
    original = getattr(owner, attribute)
    failed_path = preparation_root if fault.startswith('directory_') else target

    def unavailable(path, *args, **kwargs):
        if Path(path) == failed_path:
            raise PermissionError(errno.EACCES, 'synthetic meeting storage outage')
        return original(path, *args, **kwargs)

    with patch_default_facade(monkeypatch, fixture):
        with monkeypatch.context() as failure:
            failure.setattr(owner, attribute, unavailable)
            response = Client(raise_request_exception=False).get(
                url(fixture), query(fixture), HTTP_ACCEPT='application/json', **auth(),
            )
    assert response.status_code == 503
    assert response.json()['error']['code'] == 'REPORT_STORAGE_UNAVAILABLE'
    assert response.json()['error']['retryable'] is True
    assert 'no-store' in response['Cache-Control']
    current = calendar_read(fixture, service)
    assert current.revision == 1
    assert len(current.days) == 14
    assert {day.state for day in current.days} == {'skipped'}
    assert target.read_bytes() == retained


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('method', ['GET', 'POST'])
@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='', DEBUG=False)
def test_calendar_does_not_misread_an_inflight_immutable_publication(tmp_path, monkeypatch, method):
    from pathlib import Path
    from project_management.storage.locks import exclusive_lock
    from project_management.storage.paths import write_bytes
    from project_management.tests.history_persistence_fixtures import history_fixture
    from project_management.tests.test_report_meeting_resumption import prepare
    from project_management.tests.test_report_meetings import mutate

    fixture = history_fixture(tmp_path, actor_subject='basic:alice')
    prepare(fixture, '2026-11-03', 15400)
    service = report_api.ReportMeetingService(fixture.continuity)
    mutate(fixture, service, change_request(fixture, calendar_read(fixture, service)))
    restore = change_request(fixture, calendar_read(fixture, service), command=15402, action='restore')
    runtime = (fixture.archive_root / 'projects' / fixture.project.id
               / 'stages' / fixture.stage.id / 'runtime')
    target = next((runtime / 'report-preparations').glob('*/intent.json'))
    retained = target.read_bytes()
    observations = []
    original_exists = Path.exists
    client = Client(raise_request_exception=False)

    def read_before_cleanup(path):
        if path.parent == target.parent and path.name.startswith('.intent.json.') and path.suffix == '.tmp':
            response = (client.get(url(fixture), query(fixture), HTTP_ACCEPT='application/json', **auth())
                        if method == 'GET' else
                        client.post(url(fixture), restore, HTTP_ACCEPT='application/json', **auth()))
            problem = response.json().get('error')
            observations.append((response.status_code, None if problem is None else problem['code']))
        return original_exists(path)

    with patch_default_facade(monkeypatch, fixture):
        with exclusive_lock(fixture.archive_root / 'budget.lock'):
            target.unlink()
            with monkeypatch.context() as interleaving:
                interleaving.setattr(Path, 'exists', read_before_cleanup)
                write_bytes(target.parent, target.name, retained, immutable=True)

        assert observations == [(200, None) if method == 'GET' else (409, 'REPORT_MEETING_REVISION_CONFLICT')]
        assert calendar_read(fixture, service).revision == 1
        restored = client.post(url(fixture), restore, HTTP_ACCEPT='application/json', **auth())
        assert restored.status_code == 200
        assert restored.json()['result']['revision'] == 2
        assert restored.json()['result']['replayed'] is False
        assert {day.state for day in calendar_read(fixture, service).days} == {'unrecorded'}
        assert target.read_bytes() == retained


@pytest.mark.django_db(transaction=True)
@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='')
def test_calendar_read_rejects_mixed_audit_and_occupancy_generations(tmp_path, monkeypatch):
    from project_management.services import report_meetings
    from project_management.tests.history_persistence_fixtures import history_fixture, prepare_daily
    from project_management.tests.test_report_meetings import mutate

    fixture = history_fixture(tmp_path, actor_subject='basic:alice')
    service = report_api.ReportMeetingService(fixture.continuity)
    mutate(fixture, service, change_request(fixture, calendar_read(fixture, service)))
    restore = change_request(fixture, calendar_read(fixture, service), command=15420, action='restore')
    original = report_meetings.occupied_meetings

    def intervening_restore_and_preparation(*args, **kwargs):
        mutate(fixture, service, restore)
        prepare_daily(fixture, 71, '2026-11-09', None)
        return original(*args, **kwargs)

    with patch_default_facade(monkeypatch, fixture):
        with monkeypatch.context() as interleaving:
            interleaving.setattr(report_meetings, 'occupied_meetings', intervening_restore_and_preparation)
            response = Client().get(url(fixture), query(fixture), HTTP_ACCEPT='application/json', **auth())
    assert response.status_code == 409, response.content.decode()
    assert response.json()['error']['code'] == 'REPORT_MEETING_REVISION_CONFLICT'
    current = calendar_read(fixture, service)
    assert current.revision == 2
    assert current.days[0].state == 'occupied'
    assert {day.state for day in current.days[1:]} == {'unrecorded'}


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('fault', ['projection', 'archive_identity'])
@pytest.mark.parametrize('accept', ['application/json', 'text/html'])
@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='')
def test_restore_uses_command_authority_not_read_projection(tmp_path, monkeypatch, fault, accept):
    import errno
    from pathlib import Path
    from project_management.tests.history_persistence_fixtures import history_fixture
    from project_management.tests.test_report_meeting_resumption import prepare
    from project_management.tests.test_report_meetings import mutate

    fixture = history_fixture(tmp_path, actor_subject='basic:alice')
    prepare(fixture, '2026-11-03', 15500)
    service = report_api.ReportMeetingService(fixture.continuity)
    mutate(fixture, service, change_request(fixture, calendar_read(fixture, service)))
    restore = change_request(fixture, calendar_read(fixture, service), command=15502, action='restore',
                             reason='Keep this reason if archive identity cannot be read')
    runtime = (fixture.archive_root / 'projects' / fixture.project.id
               / 'stages' / fixture.stage.id / 'runtime')
    target = (next((runtime / 'report-preparations').glob('*/intent.json'))
              if fault == 'projection' else fixture.archive_root / 'archive-root.json')
    original_open = Path.open

    def unavailable(path, *args, **kwargs):
        if path == target:
            raise PermissionError(errno.EACCES, 'synthetic scoped read outage')
        return original_open(path, *args, **kwargs)

    with patch_default_facade(monkeypatch, fixture):
        with monkeypatch.context() as failure:
            failure.setattr(Path, 'open', unavailable)
            client = Client()
            response = client.post(url(fixture), restore, HTTP_ACCEPT=accept, **auth())
            unreadable = client.get(url(fixture), query(fixture), HTTP_ACCEPT='application/json', **auth())
    expected = (200 if accept == 'application/json' else 302) if fault == 'projection' else 503
    assert response.status_code == expected
    assert unreadable.status_code == 503
    assert unreadable.json()['error']['code'] == 'REPORT_STORAGE_UNAVAILABLE'
    if fault == 'archive_identity':
        if accept == 'application/json':
            assert response.json()['error']['code'] == 'REPORT_STORAGE_UNAVAILABLE'
        else:
            assert response.context['meeting_change_form']['reason'].value() == restore['reason']
            assert response.context['meeting_query_form'].interval() == query(fixture)
    current = calendar_read(fixture, service)
    assert current.revision == (2 if fault == 'projection' else 1)
    assert {day.state for day in current.days} == (
        {'unrecorded'} if fault == 'projection' else {'skipped'}
    )


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('phase', ['snapshot', 'current'])
@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='')
def test_calendar_keeps_preparation_occupied_while_initial_draft_is_unpublished(tmp_path, monkeypatch, phase):
    from pathlib import Path
    from project_management.tests.history_persistence_fixtures import history_fixture, prepare_daily

    fixture = history_fixture(tmp_path, actor_subject='basic:alice')
    prepared = prepare_daily(fixture, 73, '2026-11-03', None)
    expected_draft_id = prepared.context_ref.draft_id
    draft_root = (fixture.archive_root / 'projects' / fixture.project.id / 'stages' / fixture.stage.id
                  / 'runtime' / 'report-drafts' / expected_draft_id)
    interval = {**query(fixture), 'from_date': '2026-11-03', 'through_date': '2026-11-03'}
    original_open = Path.open
    observations = []

    def read_during_creation(path, *args, **kwargs):
        if path.parent == draft_root and path.name.startswith(f'.{phase}.json.') and path.suffix == '.tmp':
            response = Client().get(url(fixture), interval, HTTP_ACCEPT='application/json', **auth())
            payload = response.json()
            observations.append((
                response.status_code,
                None if payload['error'] is None else payload['error']['code'],
                () if payload['result'] is None else tuple(day['state'] for day in payload['result']['days']),
            ))
        return original_open(path, *args, **kwargs)

    with patch_default_facade(monkeypatch, fixture):
        with monkeypatch.context() as interleaving:
            interleaving.setattr(Path, 'open', read_during_creation)
            draft = fixture.draft_service.create_authored(
                fixture.actor, fixture.project.id, fixture.stage.id,
                command_id=prepared.command_id, selection=prepared.selection,
                template=fixture.template_selection, preparation_id=prepared.preparation_id,
            )
    assert observations == [(200, None, ('occupied',))]
    assert draft.draft_id == expected_draft_id
    assert draft.revision == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize('artifact', ['intent', 'current'])
@override_settings(METRICS_BASIC_AUTH_USERS=ProjectRouteTestSupport.basic_auth_users,
                   METRICS_PROJECT_LOCAL_OPERATOR_USERNAME='')
def test_calendar_draft_lifecycle_does_not_accept_corrupt_published_metadata(tmp_path, monkeypatch, artifact):
    from project_management.tests.history_persistence_fixtures import history_fixture
    from project_management.tests.test_report_meeting_resumption import prepare

    fixture = history_fixture(tmp_path, actor_subject='basic:alice')
    draft = prepare(fixture, '2026-11-03', 15600)
    root = (fixture.archive_root / 'projects' / fixture.project.id / 'stages' / fixture.stage.id
            / 'runtime' / 'report-drafts' / draft.draft_id)
    if artifact == 'intent':
        (root / 'current.json').unlink()
    (root / f'{artifact}.json').write_bytes(b'{}')
    with patch_default_facade(monkeypatch, fixture):
        response = Client().get(url(fixture), query(fixture), HTTP_ACCEPT='application/json', **auth())
    assert response.status_code == 400
    assert response.json()['error']['code'] == 'REPORT_ARTIFACT_INVALID'
