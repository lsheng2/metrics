from datetime import datetime
import re

from .capture_values import canonical_bytes, content_hash, decode_json, json_value, sha256_bytes
from .history_import import HistoricalFile, HistoryImportPlan, HistoryImportSelection, HistoryImportError


def require(condition, code='IMPORT_SOURCE_INVALID'):
    if not condition:
        raise HistoryImportError(code)


def shape(value, fields):
    require(type(value) is dict and set(value) == set(fields.split()))


def identifier(value):
    require(type(value) is str and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,127}', value))
    return value


def digest(value, length=64):
    require(type(value) is str and re.fullmatch(r'[a-f0-9]{' + str(length) + '}', value))
    return value


def timestamp(value):
    try:
        result = datetime.fromisoformat(value)
        require(result.tzinfo is not None and result.utcoffset() is not None)
        return result
    except (TypeError, ValueError):
        raise HistoryImportError('IMPORT_SOURCE_INVALID') from None


def selection_from(value):
    result = HistoryImportSelection(value['source_id'], value['source_commit'], tuple(value['capture_ids']))
    validate_selection(result)
    return result


def validate_selection(value):
    require(isinstance(value, HistoryImportSelection))
    identifier(value.source_id)
    digest(value.source_commit, 40)
    require(type(value.capture_ids) is tuple and 0 < len(value.capture_ids) <= 500)
    require(len(set(value.capture_ids)) == len(value.capture_ids))
    for capture in value.capture_ids:
        identifier(capture)


def file_from(value):
    return HistoricalFile(**{**value, 'issue_ids': tuple(value['issue_ids'])})


def plan_from(value):
    body = {key: item for key, item in value.items() if key not in ('plan_id', 'plan_hash')}
    require(value['plan_id'] == content_hash(body), 'IMPORT_PLAN_CHANGED')
    require(value['plan_hash'] == content_hash({**body, 'plan_id': value['plan_id']}), 'IMPORT_PLAN_CHANGED')
    fields = dict(value)
    fields['source'] = selection_from(fields['source'])
    fields['files'] = tuple(file_from(item) for item in fields['files'])
    for key in ('dependency_capture_ids', 'issue_ids', 'eligible_ids', 'rejected_ids',
                'readable_sources', 'summaries', 'english_baseline_required_issue_ids'):
        fields[key] = tuple(fields[key])
    return HistoryImportPlan(**fields)
