"""Deletion-impact counters registered by downstream data owners."""
from collections.abc import Callable


_profile_counter: Callable[[str, str], dict[str, int]] | None = None
_scope_counter: Callable[[int], dict[str, int]] | None = None
_PROFILE_KEYS = ('fact_snapshots', 'facts', 'aggregate_artifacts', 'sync_cursors')
_SCOPE_KEYS = ('sync_cursors',)


def register_provider_profile_delete_counter(counter: Callable[[str, str], dict[str, int]]) -> None:
    if not callable(counter):
        raise TypeError('Provider profile deletion counter must be callable')
    global _profile_counter
    _profile_counter = counter


def register_scope_delete_counter(counter: Callable[[int], dict[str, int]]) -> None:
    if not callable(counter):
        raise TypeError('Scope deletion counter must be callable')
    global _scope_counter
    _scope_counter = counter


def provider_profile_delete_counts(provider_id: str, profile_id: str) -> dict[str, int]:
    counter = _profile_counter
    if counter is None:
        raise RuntimeError('Provider profile deletion counter is not registered')
    return _validated_counts(counter(provider_id, profile_id), _PROFILE_KEYS)


def scope_delete_counts(scope_id: int) -> dict[str, int]:
    counter = _scope_counter
    if counter is None:
        raise RuntimeError('Scope deletion counter is not registered')
    return _validated_counts(counter(scope_id), _SCOPE_KEYS)


def _validated_counts(counts: dict[str, int], required: tuple[str, ...]) -> dict[str, int]:
    if not isinstance(counts, dict) or any(
        key not in counts or type(counts[key]) is not int or counts[key] < 0 for key in required
    ):
        raise RuntimeError('Deletion impact counts are incomplete or invalid')
    return {key: counts[key] for key in required}


__all__ = [
    'provider_profile_delete_counts', 'register_provider_profile_delete_counter',
    'register_scope_delete_counter', 'scope_delete_counts',
]
