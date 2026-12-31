"""Operation-owned cancellation must not acquire a different attempt's authority."""
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
import uuid

import pytest

from project_management.app.domain.ai_profiles import load_fragment_recipe
from project_management.app.domain.capture_values import content_hash
from project_management.app.domain.run_contracts import ItemRunResult, RunError
from project_management.app.domain.summary_fragment_contracts import FragmentBudget
from project_management.tests.test_project_fragment_entry_binding import selected_request
from project_management.tests.test_project_fragment_entry_worker import environment_for


def args_for(env):
    return env.actor, env.project.id, env.stage.id


def transition(env, operation, state, **changes):
    return env.run_service.transition(*args_for(env), operation.operation_id, lambda current: replace(
        current, state=state, revision=current.revision + 1, **changes,
    ))


def linked_attempt(env, port, *, operation_kind='fragment', attempt_kind='fragment', fault=None):
    """Persist a genuine request and attempt, then link them through real transitions."""
    args = args_for(env)
    if fault == 'source':
        other = deepcopy(env.provider.items[0])
        other['stable_id'] = 'ALPHA-OTHER'
        env.provider.items = (*env.provider.items, other)
    selected = selected_request(env)
    request = selected if operation_kind == 'fragment' else env.request()
    operation = env.run_service.submit(*args, request)
    port.operation_id = operation.operation_id
    context = env.run_service.capture_context(operation)
    env.capture_service.capture(context)
    manifest = env.archive.read_capture(*args, operation.capture_id)
    source = env.archive._source_key(manifest.intent, manifest.membership.items[0])
    expected_source = source
    if fault == 'capture':
        other_capture = str(uuid.uuid4())
        env.capture_service.capture(replace(context, capture_id=other_capture))
    if fault == 'source':
        source = env.archive._source_key(manifest.intent, manifest.membership.items[1])
    binding = env.run_service.operation_request(*args, operation.operation_id)[2]
    principal = binding.principal
    if fault == 'principal':
        principal = replace(principal, runtime_subject='another-synthetic-runtime-owner')
    deadline = env.run_service.operation_deadline(operation)
    if fault == 'deadline':
        deadline += timedelta(seconds=1)
    kwargs = {}
    if attempt_kind == 'fragment':
        kwargs = {'recipe': load_fragment_recipe(), 'budget': FragmentBudget(
            max_starts=16 if fault == 'budget' else 17, max_total_tokens=None,
        )}
    prepared = env.analysis_service.prepare(*args, source, principal=principal,
                                            deadline_at=deadline, **kwargs)
    assert prepared.kind == 'ready'
    attempt = prepared.attempt
    # Both records are genuine and readable; only their association is incorrect.
    assert env.archive.read_analysis_attempt(*args, attempt.attempt_id) == attempt
    operation = transition(env, operation, 'capturing')
    operation = transition(env, operation, 'analyzing', item_results=(
        ItemRunResult(content_hash(expected_source), 'running', attempt.attempt_id),
    ))
    return operation, attempt


def journal_bytes(root, attempt_id):
    files = {path: path.read_bytes() for path in root.rglob('*.json') if attempt_id in path.parts}
    assert files, 'The protected attempt journal must exist before exercising refusal.'
    return files


def assert_journal_unchanged(root, attempt_id, before):
    assert journal_bytes(root, attempt_id) == before


@pytest.mark.parametrize('operation_kind,attempt_kind,fault', [
    ('fragment', 'fragment', 'capture'),
    ('fragment', 'fragment', 'budget'),
    ('fragment', 'fragment', 'deadline'),
    ('fragment', 'fragment', 'principal'),
    ('fragment', 'fragment', 'source'),
    ('single', 'fragment', None),
    ('fragment', 'single', None),
])
def test_service_cancel_preserves_own_intent_without_mutating_unrelated_attempt(
    tmp_path, operation_kind, attempt_kind, fault,
):
    env, port = environment_for(tmp_path / 'archive', large=False)
    operation, attempt = linked_attempt(env, port, operation_kind=operation_kind,
                                        attempt_kind=attempt_kind, fault=fault)
    before = journal_bytes(env.archive.config.root, attempt.attempt_id)
    rejected = None
    try:
        env.run_service.cancel(*args_for(env), operation.operation_id, expected_revision=operation.revision)
    except RunError as error:
        rejected = error.code
    retained = env.run_service.get(*args_for(env), operation.operation_id)
    assert retained.cancel_requested and retained.state == 'cancel_requested'
    assert retained.deadline_at == operation.deadline_at
    assert_journal_unchanged(env.archive.config.root, attempt.attempt_id, before)
    assert port.calls == []
    assert rejected == 'RUN_STORAGE_INVALID'


@pytest.mark.parametrize('operation_kind,attempt_kind,fault', [
    ('fragment', 'fragment', 'capture'),
    ('fragment', 'fragment', 'budget'),
    ('fragment', 'fragment', 'deadline'),
    ('fragment', 'fragment', 'principal'),
    ('fragment', 'fragment', 'source'),
    ('single', 'fragment', None),
    ('fragment', 'single', None),
])
def test_worker_finish_cancel_refuses_unrelated_attempt_without_transport_or_journal_write(
    tmp_path, operation_kind, attempt_kind, fault,
):
    env, port = environment_for(tmp_path / 'archive', large=False)
    operation, attempt = linked_attempt(env, port, operation_kind=operation_kind,
                                        attempt_kind=attempt_kind, fault=fault)
    operation = transition(env, operation, 'cancel_requested', cancel_requested=True)
    before = journal_bytes(env.archive.config.root, attempt.attempt_id)
    completed = env.worker.execute(*args_for(env), operation.operation_id)
    assert_journal_unchanged(env.archive.config.root, attempt.attempt_id, before)
    assert port.calls == []
    assert completed.state == 'partial' and completed.cancel_requested
    assert completed.item_results[0].state == 'pending'
    assert completed.item_results[0].error_code == 'ANALYSIS_CONTRACT_INVALID'


def test_valid_fragment_cancel_keeps_original_request_and_stops_before_dispatch(tmp_path):
    env, port = environment_for(tmp_path / 'archive', large=False)
    operation, attempt = linked_attempt(env, port)
    requests = {p: p.read_bytes() for p in env.archive.config.root.rglob('request.json')}
    canceled = env.run_service.cancel(*args_for(env), operation.operation_id,
                                      expected_revision=operation.revision)
    assert canceled.cancel_requested
    completed = env.worker.execute(*args_for(env), operation.operation_id)
    retained = env.archive.read_analysis_attempt(*args_for(env), attempt.attempt_id)
    assert completed.state == 'canceled'
    assert retained.cancel_requested and not retained.dispatched
    assert retained.budget == attempt.budget and retained.deadline_at == attempt.deadline_at
    assert retained.plan == attempt.plan
    assert port.calls == []
    assert all(path.read_bytes() == data for path, data in requests.items())
