"""Real operation/archive flow; only the upstream provider and task port are synthetic."""
from copy import deepcopy
from project_management.app.domain.run_contracts import RunPolicy
from project_management.out.capture_archive import LocalArchiveRepositoryFactory
from project_management.tests.project_run_fixtures import ManualRunEnvironment
from project_management.tests.summary_fragment_support import (
    FRAGMENT_PROFILE, MERGE_PROFILE, VERIFICATION, FragmentPort, expected_outputs, response_pair,
)
from project_management.tests.test_project_fragment_entry_binding import selected_request


class OperationFragmentPort(FragmentPort):
    def __init__(self, environment, **kwargs):
        super().__init__(environment.archive.config.root, **kwargs)
        self.environment = environment
        self.operation_id = None

    def start(self, principal, request, *, timeout=None):
        if self.attempt is None:
            env = self.environment
            args = env.actor, env.project.id, env.stage.id
            operation = env.run_service.get(*args, self.operation_id)
            assert len(operation.item_results) == 1
            attempt_id = operation.item_results[0].attempt_id
            assert attempt_id is not None, 'The operation must retain the attempt before external dispatch.'
            self.attempt = env.archive.read_analysis_attempt(*args, attempt_id)
        return super().start(principal, request, timeout=timeout)


def environment_for(root, *, lost_submit=False, large=True, project=None, stage=None):
    env = ManualRunEnvironment(root, policy=RunPolicy(timeout_seconds=120), project=project, stage=stage)
    env.archive.repository_factory = LocalArchiveRepositoryFactory()
    if large:
        item = deepcopy(env.provider.items[0])
        item['comments']['202']['body'] += '\n' + 'Logs attached. Failure reproduced on build r7. ' * 2000
        env.provider.items = (item,)
    port = OperationFragmentPort(env, lost_submit=lost_submit)
    env.install_summary_service(port)
    return env, port


def submit_selected(env, port, *, max_starts=17):
    operation = env.run_service.submit(env.actor, env.project.id, env.stage.id,
                                       selected_request(env, max_starts=max_starts))
    port.operation_id = operation.operation_id
    return operation


def test_ordinary_worker_uses_fragments_for_large_input_and_creates_a_readable_draft(tmp_path):
    env, port = environment_for(tmp_path / 'archive')
    operation = submit_selected(env, port)
    args = env.actor, env.project.id, env.stage.id
    completed = env.worker.execute(*args, operation.operation_id)
    assert completed.state == 'draft_ready', (completed.state, completed.error_code, completed.item_results)
    assert completed.item_results[0].state == 'accepted'
    assert len(port.attempt.prepared.input_content.encode('utf-8')) > 65536
    assert len(port.attempt.plan.fragments) >= 2
    assert len(port.starts) == len(port.attempt.plan.fragments) + 1 <= 17
    assert [request.profile_id for request in port.starts] == (
        [FRAGMENT_PROFILE] * len(port.attempt.plan.fragments) + [MERGE_PROFILE]
    )
    assert len({request.client_run_key for request in port.starts}) == len(port.starts)
    assert all(len(request.input_json.encode('utf-8')) <= 65536 for request in port.starts)
    rendered = env.draft_service.render(*args, completed.draft_id, revision=completed.draft_revision)
    assert VERIFICATION in rendered.plain_text
    assert env.provider.open_count == 1
    assert env.run_service.submit(*args, selected_request(env, operation.command_id)) == completed
    assert len(port.starts) == len(port.attempt.plan.fragments) + 1


def test_lost_child_submit_reopens_original_key_without_reposting_it(tmp_path):
    root = tmp_path / 'archive'
    env, port = environment_for(root, lost_submit=True)
    operation = submit_selected(env, port)
    args = env.actor, env.project.id, env.stage.id
    partial = env.worker.execute(*args, operation.operation_id)
    assert partial.state == 'partial', (partial.state, partial.error_code, partial.item_results)
    assert len(port.starts) == 1
    attempt_id = partial.item_results[0].attempt_id
    original_request = port.starts[0]
    original_parent = env.archive.read_analysis_attempt(*args, attempt_id)
    request_paths = tuple(root.rglob('request.json'))
    original_bytes = {p: p.read_bytes() for p in request_paths}

    reopened, observed_port = environment_for(root, project=env.project, stage=env.stage)
    observed_port.operation_id = operation.operation_id
    observed_port.attempt = reopened.archive.read_analysis_attempt(*args, attempt_id)
    outputs, _ = expected_outputs(original_parent.plan, original_parent.prepared.input_content)
    observed_port.results[original_request.client_run_key] = response_pair(original_request, outputs[0])
    result = reopened.run_service.recover_attempt(
        *args, operation.operation_id, attempt_id, expected_revision=partial.revision,
    )
    assert result.state == 'running'
    assert observed_port.starts == []
    assert observed_port.calls[0] == ('lookup', original_request)
    assert reopened.run_service.get(*args, operation.operation_id) == partial
    retained = reopened.archive.read_analysis_attempt(*args, attempt_id)
    assert retained.deadline_at == original_parent.deadline_at
    assert retained.plan.plan_digest == original_parent.plan.plan_digest
    assert retained.budget == original_parent.budget
    assert all(p.read_bytes() == data for p, data in original_bytes.items())


def test_fragment_budget_refuses_an_infeasible_plan_before_any_dispatch(tmp_path):
    env, port = environment_for(tmp_path / 'archive', large=False)
    operation = submit_selected(env, port, max_starts=1)
    completed = env.worker.execute(env.actor, env.project.id, env.stage.id, operation.operation_id)
    assert completed.state == 'partial', (completed.state, completed.error_code, completed.item_results)
    assert port.starts == []
    assert completed.item_results[0].error_code == 'ANALYSIS_INPUT_LIMIT'
    assert completed.item_results[0].attempt_id is None
    assert completed.item_results[0].accepted_summary_id is None
