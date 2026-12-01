from jira_sync import models as _models


def count_scope_sync_rows(scope_id: int) -> dict[str, int]:
    return {'sync_cursors': _models.JiraSyncCursor.objects.filter(scope_id=scope_id).count()}


__all__ = ['count_scope_sync_rows']
