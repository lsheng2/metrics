"""Lossless raw SQLite rows, constrained to the selected project's reviewed PM19."""
from hashlib import sha256
import json
import sqlite3

from project_management.app.domain.protection import ProtectionError
from project_management.storage.protection_schema import (
    MODELS, TABLES, SCHEMA_SHA256, validate_schema,
)
from project_management.storage.protection_wire import identifier


def _uuid(value):
    return identifier(str(value)).replace('-', '')


def _raw_rows(source, table, where, parameters, meter):
    columns = [row[1] for row in source.execute(f'PRAGMA table_info("{table}")')]
    expressions = []
    for name in columns:
        expressions.extend((f'typeof("{name}")',
                            f'CASE WHEN typeof("{name}")=\'text\' THEN CAST("{name}" AS BLOB) ELSE "{name}" END'))
    result = []
    for row in source.execute(f'SELECT {",".join(expressions)} FROM "{table}" WHERE {where} ORDER BY rowid',
                              parameters):
        meter['check']()
        values = [row[i + 1].decode('utf-8') if row[i] == 'text' else row[i + 1]
                  for i in range(0, len(row), 2)]
        meter['used'] += 128 + sum(len(value.encode('utf-8')) if isinstance(value, str)
                                  else len(value) if isinstance(value, bytes) else 8 for value in values)
        if meter['used'] > meter['maximum']:
            raise ProtectionError('PROTECTION_LIMIT_EXCEEDED')
        result.append(dict(zip(columns, values)))
    return columns, result


def _selected(source, subject, project_id, *, max_bytes=512 * 1024**2, check=lambda: None):
    project = _uuid(project_id)
    selected, columns = {}, {}
    meter = dict(used=0, maximum=max_bytes, check=check)
    indirect = {'ReportTemplateRevisionRecord': ('template_id', 'ReportTemplate'),
                'ReportSeriesPolicyRevisionRecord': ('series_id', 'ReportSeries'),
                'ReportMeetingChange': ('series_id', 'ReportSeries')}
    for model, table in zip(MODELS, TABLES):
        if model == 'Project':
            where, params = 'id=? AND owner_subject=?', (project, subject)
        elif model in indirect:
            foreign, parent = indirect[model]
            ids = sorted(row['id'] for row in selected['project_management_' + parent.lower()])
            where, params = f'"{foreign}" IN ({",".join("?" for _ in ids)})', ids
        else:
            where, params = 'project_id=?', (project,)
        names, rows = _raw_rows(source, table, where, params, meter)
        columns[table] = names
        if model == 'Project':
            if len(rows) != 1:
                raise ProtectionError('PROTECTION_NOT_AUTHORIZED')
        selected[table] = rows
    _membership(source, selected, subject, project)
    return columns, selected


def _membership(source, rows, subject, project):
    for table, selected in rows.items():
        for row in selected:
            for foreign in source.execute(f'PRAGMA foreign_key_list("{table}")'):
                _, _, target, field, target_field, *_ = foreign
                if row[field] is not None and (target not in rows or not any(
                    item[target_field] == row[field] for item in rows[target]
                )):
                    raise ProtectionError('PROTECTION_CATALOG_INVALID')
            if 'owner_subject' in row and row['owner_subject'] != subject:
                raise ProtectionError('PROTECTION_CATALOG_INVALID')
            if table.endswith('projectauditevent') and row['stage_id'] is not None:
                if row['stage_id'] not in {item['id'] for item in rows['project_management_projectstage']}:
                    raise ProtectionError('PROTECTION_CATALOG_INVALID')
            if table.endswith('reporttemplatecommand') and row['result_template_id'] is not None:
                if row['result_template_id'] not in {item['id'] for item in rows['project_management_reporttemplate']}:
                    raise ProtectionError('PROTECTION_CATALOG_INVALID')
            for name, value in row.items():
                if name in ('payload', 'payload_json', 'snapshot_json', 'approval_json', 'binding'):
                    _semantic(json.loads(value), rows, project)


def _semantic(value, rows, project):
    # UUID references are historical identities, but never another project's roots.
    relations = {'project_id': {project}, 'stage_id': {
        row['id'] for row in rows['project_management_projectstage']}}
    if isinstance(value, dict):
        for key, item in value.items():
            if key in relations and item is not None:
                if type(item) is not str or item.replace('-', '') not in relations[key]:
                    raise ProtectionError('PROTECTION_CATALOG_INVALID')
            _semantic(item, rows, project)
    elif isinstance(value, list):
        for item in value:
            _semantic(item, rows, project)


def _metadata(rows):
    def wire(value):
        return {'binary_hex': value.hex()} if isinstance(value, bytes) else value
    encoded = {table: [{key: wire(value) for key, value in row.items()} for row in values]
               for table, values in rows.items()}
    return dict(schema_sha256=SCHEMA_SHA256,
                row_counts={name: len(rows[table]) for name, table in zip(MODELS, TABLES)},
                rows_sha256=sha256(json.dumps(encoded, sort_keys=True, separators=(',', ':')).encode()).hexdigest())


def export_catalog(connection, actor, project_id, *, max_bytes=512 * 1024**2, check=lambda: None):
    source = connection.connection
    schema = validate_schema(source)
    if type(max_bytes) is not int or max_bytes < 4096 or max_bytes > 512 * 1024**2:
        raise ProtectionError('PROTECTION_LIMIT_EXCEEDED')
    previous = source.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,
                               min(source.getlimit(sqlite3.SQLITE_LIMIT_LENGTH), max_bytes))
    target = sqlite3.connect(':memory:')
    try:
        columns, rows = _selected(source, actor.subject, project_id, max_bytes=max_bytes, check=check)
        page_size = target.execute('PRAGMA page_size').fetchone()[0]
        target.execute(f'PRAGMA max_page_count={max_bytes // page_size}')
        for kind, _, _, sql in sorted(schema, key=lambda row: row[0] != 'table'):
            if sql is not None:
                target.execute(sql)
        for table, values in rows.items():
            check()
            names = columns[table]
            quoted = ','.join(f'"{name}"' for name in names)
            target.executemany(f'INSERT INTO "{table}" ({quoted}) VALUES ({",".join("?" for _ in names)})',
                               [tuple(row[name] for name in names) for row in values])
        target.commit()
        if target.execute('PRAGMA foreign_key_check').fetchall():
            raise ProtectionError('PROTECTION_CATALOG_INVALID')
        data = target.serialize()
        if len(data) > max_bytes:
            raise ProtectionError('PROTECTION_LIMIT_EXCEEDED')
        return data, _metadata(rows)
    except sqlite3.Error as error:
        code = getattr(error, 'sqlite_errorcode', None)
        raise ProtectionError('PROTECTION_LIMIT_EXCEEDED' if code in (sqlite3.SQLITE_FULL, sqlite3.SQLITE_TOOBIG)
                              else 'PROTECTION_CATALOG_INVALID') from None
    finally:
        target.close()
        source.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, previous)


def verify_catalog(data, subject, project_id, *, max_bytes=512 * 1024**2, check=lambda: None):
    if len(data) > max_bytes:
        raise ProtectionError('PROTECTION_LIMIT_EXCEEDED')
    database = sqlite3.connect(':memory:')
    try:
        database.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, max_bytes)
        database.deserialize(data)
        database.execute('PRAGMA trusted_schema=OFF')
        validate_schema(database)
        names = {row[0] for row in database.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )}
        extra = database.execute(
            "SELECT type,tbl_name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
        ).fetchall()
        if (names != set(TABLES) or any(kind not in ('table', 'index') or table not in TABLES for kind, table in extra)
                or database.execute('PRAGMA foreign_key_check').fetchall()):
            raise ProtectionError('PROTECTION_CATALOG_INVALID')
        _, rows = _selected(database, subject, project_id, max_bytes=max_bytes, check=check)
        if any(database.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0] != len(values)
               for table, values in rows.items()):
            raise ProtectionError('PROTECTION_CATALOG_INVALID')
        if database.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise ProtectionError('PROTECTION_CATALOG_INVALID')
        return _metadata(rows)
    except (sqlite3.Error, ValueError, UnicodeError, KeyError, TypeError):
        raise ProtectionError('PROTECTION_CATALOG_INVALID') from None
    finally:
        database.close()
