"""Genuine E/G/H producers and exact raw catalog comparisons for P; no dummy rows."""
from contextlib import contextmanager
from copy import deepcopy
from types import SimpleNamespace
from uuid import UUID

from django.apps import apps
from django.db import connections
from django.db.backends.sqlite3.base import DatabaseWrapper


MODEL_NAMES = {
    'Project', 'ProjectStage', 'ProjectAuditEvent', 'ReportTemplate', 'ReportTemplateRevisionRecord',
    'ReportTemplateCommand', 'ReportTemplateUsage', 'ReportTemplateUse', 'ReportSeries',
    'ReportSeriesPolicyRevisionRecord', 'ReportSeriesCommand', 'ReportMeetingChange', 'ProjectFrozenList',
    'ProjectInputGrant', 'ProjectInputGrantRevision', 'SummaryUse', 'SummaryUseRevision',
    'ProjectHistoryImportPlan', 'ProjectHistoryImportCommand',
}


def catalog_rows(project_id):
    models = {model.__name__: model for model in apps.get_app_config('project_management').get_models()}
    assert set(models) == MODEL_NAMES, 'A new concrete model needs an explicit closure decision'
    result = {}
    quote = connections['default'].ops.quote_name
    with connections['default'].cursor() as cursor:
        for name, model in sorted(models.items()):
            table = quote(model._meta.db_table)
            if name == 'Project':
                where = 'id = %s'
            elif name == 'ReportTemplateRevisionRecord':
                where = f'template_id IN (SELECT id FROM {quote(models["ReportTemplate"]._meta.db_table)} WHERE project_id = %s)'
            elif name in {'ReportSeriesPolicyRevisionRecord', 'ReportMeetingChange'}:
                where = f'series_id IN (SELECT id FROM {quote(models["ReportSeries"]._meta.db_table)} WHERE project_id = %s)'
            else:
                where = 'project_id = %s'
            cursor.execute(f'SELECT * FROM {table} WHERE {where} ORDER BY {quote(model._meta.pk.column)}',
                           [UUID(project_id).hex])
            result[name] = (tuple(column[0] for column in cursor.description), tuple(cursor.fetchall()))
    return result


def assert_project_only_catalog(project_id):
    models = tuple(apps.get_app_config('project_management').get_models())
    assert set(connections['default'].introspection.table_names()) == {model._meta.db_table for model in models}
    selected = catalog_rows(project_id)
    with connections['default'].cursor() as cursor:
        for model in models:
            cursor.execute(f'SELECT COUNT(*) FROM {connections["default"].ops.quote_name(model._meta.db_table)}')
            assert cursor.fetchone()[0] == len(selected[model.__name__][1]), 'Foreign project rows leaked'


@contextmanager
def catalog_connection(path, *, readonly):
    previous = connections['default']
    settings = deepcopy(previous.settings_dict)
    settings['NAME'] = path.as_uri() + ('?mode=ro' if readonly else '?mode=rw')
    settings['OPTIONS'] = {'uri': True}
    isolated = DatabaseWrapper(settings, alias='default')
    connections['default'] = isolated
    try:
        yield
    finally:
        isolated.close()
        connections['default'] = previous


class FixtureStopped:
    """External stopped-owner seam only; default production guard is separately Q1/Q2."""
    @contextmanager
    def acquire(self, actor, project_id, deadline_at):
        assert actor.subject == 'local_operator' and project_id and deadline_at.tzinfo
        yield self

    def check(self):
        pass


def permission_family(tmp_path, monkeypatch, *, revoked):
    from project_management.tests.provider_list_capture_proposal_support import CaptureScenario
    from project_management.tests.attachment_proposal_support import (
        AttachmentHttp, assert_bytes, capture as capture_binary, grant as grant_binary,
        metadata, revoke as revoke_binary,
    )
    from project_management.tests.supplemental_ai_proposal_support import capture_example, consent, execution_contract, revoke_use
    from project_management.tests.supplemental_input_proposal_support import configured_access, revision
    from project_management.tests.provider_list_approval_proposal_support import uid
    from project_management.app.api.project_capture import ProjectCaptureService
    from provider_sync.tests.capture_gateway_fixtures import issue

    scenario = CaptureScenario(tmp_path, monkeypatch)
    scenario.stage = scenario.approve(ids=('101',))
    scenario.issues[0]['fields']['attachment'] = [metadata()]
    scenario.issues[0]['fields']['issuelinks'] = [{
        'id': '2001', 'type': {'id': '1', 'name': 'Relates'},
        'outwardIssue': {'id': '201', 'key': 'ALPHA-201'},
    }]
    scenario.issues.append(issue('201', description='EXACT DEPENDENCY BODY', issuelinks=[]))
    scenario.transport = AttachmentHttp(scenario)
    scenario.pipeline_value = scenario.pipeline()
    linked = capture_example(scenario)
    contract = execution_contract()
    use = consent(linked, contract)
    binary_grant = grant_binary(scenario, linked.authority, evidence_capture_id=linked.receipt.capture_id)
    capture_owner = ProjectCaptureService(
        scenario.api, configured_access(scenario, linked.authority),
        scenario.pipeline_value.archive, supplemental_inputs=linked.authority,
    )
    binary = capture_binary(scenario, capture_owner, binary_grant)
    evidence = assert_bytes(scenario, linked.authority, binary_grant, binary)
    if revoked:
        revoke_use(linked, use)
        linked.authority.revoke(
            scenario.actor, scenario.project.id, linked.grant.grant_id, request_id=uid(),
            expected_revision=linked.grant.revision, expected_project_revision=revision(scenario),
        )
        revoke_binary(scenario, linked.authority, binary_grant)
    fixture = SimpleNamespace(
        actor=scenario.actor, project_id=scenario.project.id, api=scenario.api,
        root=scenario.archive_root, archive=scenario.pipeline_value.archive, quiescence=FixtureStopped(),
    )
    return fixture, scenario, linked, use, binary_grant, binary, evidence
