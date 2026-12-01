from project_management.app.domain.task_runs import TaskExecutionProvenance


def provenance_values(*, observed=False):
    return {
        'planned_output_mode': 'prompted_schema',
        'wire_output_mode': 'prompted_schema' if observed else 'not_observed',
        'request_intents': int(observed), 'responses_observed': int(observed),
        'reported_model': 'synthetic-provider' if observed else None,
        'reported_model_state': 'single' if observed else 'unknown',
        'model_observation_complete': observed,
    }


def task_provenance(*, observed=False):
    return TaskExecutionProvenance(format_version=1, **provenance_values(observed=observed))
