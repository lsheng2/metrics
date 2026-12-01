from django.apps import AppConfig


class ProviderSyncConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'provider_sync'

    def ready(self):
        from bug_metrics.app.api.delete_impact import register_provider_profile_delete_counter
        from provider_sync.app.api.delete_impact import count_provider_profile_rows

        register_provider_profile_delete_counter(count_provider_profile_rows)
