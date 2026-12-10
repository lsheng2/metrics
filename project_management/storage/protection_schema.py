"""Reviewed PM19 catalog inventory. No installation tables or extensible discovery."""
from hashlib import sha256
import json

from project_management.app.domain.protection import ProtectionError


MODELS = (
    'Project', 'ProjectStage', 'ProjectAuditEvent', 'ReportTemplate',
    'ReportTemplateRevisionRecord', 'ReportTemplateCommand', 'ReportTemplateUsage',
    'ReportTemplateUse', 'ReportSeries', 'ReportSeriesPolicyRevisionRecord',
    'ReportSeriesCommand', 'ReportMeetingChange', 'ProjectFrozenList',
    'ProjectInputGrant', 'ProjectInputGrantRevision', 'SummaryUse', 'SummaryUseRevision',
    'ProjectHistoryImportPlan', 'ProjectHistoryImportCommand',
)
TABLES = tuple('project_management_' + name.lower() for name in MODELS)
SCHEMA_SHA256 = 'bb05c93cf6e0752030b9b5fa1fbd97510dc9edb92799c45f6edf09405ef731aa'


def schema_rows(connection):
    rows = connection.execute(
        "SELECT type,name,tbl_name,sql FROM sqlite_master "
        "WHERE tbl_name LIKE 'project_management_%' ORDER BY type,name"
    ).fetchall()
    return [tuple(row) for row in rows]


def schema_hash(rows):
    return sha256(json.dumps(rows, separators=(',', ':'), ensure_ascii=True).encode()).hexdigest()


def validate_schema(connection):
    rows = schema_rows(connection)
    if ({row[1] for row in rows if row[0] == 'table'} != set(TABLES)
            or any(row[0] not in ('table', 'index') for row in rows)
            or schema_hash(rows) != SCHEMA_SHA256):
        raise ProtectionError('PROTECTION_SCHEMA_CHANGED')
    from django.apps import apps
    models = {model.__name__: model for model in
              apps.get_app_config('project_management').get_models(include_auto_created=True)
              if not model._meta.proxy}
    if set(models) != set(MODELS):
        raise ProtectionError('PROTECTION_SCHEMA_CHANGED')
    for name, table in zip(MODELS, TABLES):
        model = models[name]
        actual = {row[1] for row in connection.execute(f'PRAGMA table_info("{table}")')}
        if model._meta.db_table != table or {field.column for field in model._meta.local_fields} != actual:
            raise ProtectionError('PROTECTION_SCHEMA_CHANGED')
    return rows
