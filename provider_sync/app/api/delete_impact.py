from provider_sync import models as _models


def count_provider_profile_rows(provider_id: str, profile_id: str) -> dict[str, int]:
    identity = {'provider_id': provider_id, 'profile_id': profile_id}
    return {
        'fact_snapshots': _models.ProviderFactSnapshot.objects.filter(**identity).count(),
        'facts': _models.ProviderFact.objects.filter(**identity).count(),
        'aggregate_artifacts': _models.ProviderAggregateArtifact.objects.filter(**identity).count(),
        'sync_cursors': _models.ProviderSyncCursor.objects.filter(**identity).count(),
    }


__all__ = ['count_provider_profile_rows']
