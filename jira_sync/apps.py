from django.apps import AppConfig


class JiraSyncConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'jira_sync'

    def ready(self):
        from bug_metrics.app.api.delete_impact import register_scope_delete_counter
        from jira_sync.app.api.delete_impact import count_scope_sync_rows

        register_scope_delete_counter(count_scope_sync_rows)
