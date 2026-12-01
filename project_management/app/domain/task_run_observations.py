from .task_runs import TaskRunSnapshot


SUBMIT_REFUSAL_CODES = frozenset({
    'admission_paused', 'admission_queue_full', 'retained_bytes_exhausted',
    'idempotency_capacity_exhausted', 'unknown_exposure_limited',
    'invalid_request', 'profile_not_declared', 'input_schema_invalid',
    'input_hash_mismatch', 'input_too_large', 'limit_exceeded',
})


def execution_is_settled(snapshot):
    if not isinstance(snapshot, TaskRunSnapshot):
        raise TypeError('Typed task-run snapshot is required')
    return (snapshot.status in {'succeeded', 'failed', 'canceled', 'timed_out'}
            and snapshot.dispatch.uncertainty != 'unknown')


def submit_was_rejected(observation):
    code = observation.get('code')
    return (observation.get('operation') == 'submit'
            and isinstance(code, str) and code in SUBMIT_REFUSAL_CODES)
