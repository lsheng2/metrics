"""Proposed B2 consumer oracle; not part of frozen DEV12-1/2."""
from dataclasses import asdict, replace

import pytest

from project_management.app.domain.capture_values import canonical_bytes, decode_json
from project_management.app.domain.task_run_codec import result_from_record, snapshot_from_record

from ai_host.tests.test_task_run_port import PRINCIPAL, RecordingFacade, port, request, result, snapshot


FACTS = {
    'planned_output_mode': 'prompted_schema', 'wire_output_mode': 'prompted_schema',
    'request_intents': 2, 'responses_observed': 2, 'reported_model': 'reported-b',
    'reported_model_state': 'single', 'model_observation_complete': False,
}


def _observation(kind, facts=None):
    from ai_base_runtime.apps import ExecutionProvenance

    task = request()
    value = snapshot(task, status='running') if kind == 'snapshot' else result(task)
    dispatch = replace(value.dispatch, provenance=ExecutionProvenance(**(FACTS if facts is None else facts)))
    runtime_port = port(RecordingFacade(replace(value, dispatch=dispatch)))
    if kind == 'snapshot':
        return runtime_port.get(PRINCIPAL, task, value.run_id)
    return runtime_port.result(PRINCIPAL, task, value.run_id)


@pytest.mark.xfail(reason='B2-7 proposed consumer provenance round-trip')
@pytest.mark.parametrize('kind', ('snapshot', 'result'))
@pytest.mark.parametrize('state', ('incomplete', 'multiple', 'unobserved'))
def test_provenance_survives_adapter_and_durable_reconstruction(kind, state):
    facts = dict(FACTS)
    if state == 'multiple':
        facts.update(reported_model=None, reported_model_state='multiple', model_observation_complete=True)
    elif state == 'unobserved':
        facts.update(wire_output_mode='not_observed', request_intents=0, responses_observed=0,
                     reported_model=None, reported_model_state='unknown', model_observation_complete=False)
    observed = _observation(kind, facts)
    assert observed.dispatch.model == 'scripted'
    assert asdict(observed.dispatch.provenance) == {'format_version': 1, **facts}
    encoded = canonical_bytes(observed)
    reader = snapshot_from_record if kind == 'snapshot' else result_from_record
    restored = reader(decode_json(encoded))
    assert canonical_bytes(restored) == encoded
    assert asdict(restored.dispatch.provenance) == {'format_version': 1, **facts}
    assert type(restored.dispatch.provenance).__module__.startswith('project_management.')


@pytest.mark.xfail(reason='B2-7 proposed strict consumer format refusal')
@pytest.mark.parametrize('kind', ('snapshot', 'result'))
@pytest.mark.parametrize('mutation', ('missing', 'future-format', 'extra', 'bool-counter', 'inconsistent'))
def test_unsupported_provenance_is_rejected_without_rewriting_record(kind, mutation):
    data = decode_json(canonical_bytes(_observation(kind)))
    if mutation == 'missing':
        data['dispatch'].pop('provenance')
    elif mutation == 'future-format':
        data['dispatch']['provenance']['format_version'] = 2
    elif mutation == 'extra':
        data['dispatch']['provenance']['guessed_provider_model'] = 'configured'
    elif mutation == 'bool-counter':
        data['dispatch']['provenance']['request_intents'] = True
    else:
        data['dispatch']['provenance']['responses_observed'] = 3
    before = canonical_bytes(data)
    reader = snapshot_from_record if kind == 'snapshot' else result_from_record
    with pytest.raises(ValueError):
        reader(data)
    assert canonical_bytes(data) == before
