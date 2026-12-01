import unittest
from uuid import uuid4

import pytest

from project_management.app.api.summary_analysis import SummaryAnalysisService
from project_management.app.domain.capture_values import canonical_bytes, decode_json
from project_management.app.domain.report_contracts import ReportError
from project_management.app.domain.summary_attempts import attempt_blocks_new_input
from project_management.app.domain.task_run_observations import submit_was_rejected
from project_management.app.domain.task_runs import TaskRunError
from project_management.tests.summary_fixtures import SummaryScenario
from project_management.tests.test_report_assist_service import make_assist_environment, submit
from project_management.tests.test_summary_analysis import MemoryJournal, RecordingPort


CASES = (
    ('admission_paused', 'observe', True),
    ('admission_queue_full', 'observe', True),
    ('retained_bytes_exhausted', 'repair', True),
    ('idempotency_capacity_exhausted', 'repair', True),
    ('unknown_exposure_limited', 'repair', True),
    ('input_schema_invalid', 'correct', True),
    ('admission_undetermined', 'observe', False),
    ('idempotency_conflict', 'correct', False),
    ('runtime_call_timeout', 'observe', False),
    ('run_not_found', 'observe', False),
    ('unrecognized_code', 'correct', False),
)


@pytest.mark.xfail(reason='DEV12-2 authoritative rejection classification')
def test_only_submit_rejection_is_proof_regardless_of_retry_advice():
    for code, retry, rejected in CASES:
        for operation in ('submit', 'lookup', 'get', 'result', 'cancel', 'observe', None):
            observation = {'operation': operation, 'code': code, 'retry': retry}
            assert submit_was_rejected(observation) is (rejected and operation == 'submit'), observation
    assert not submit_was_rejected({'operation': 'submit', 'retry': 'correct'})


class TestSummaryAdmissionPersistence(SummaryScenario, unittest.TestCase):
    @pytest.mark.xfail(reason='DEV12-2 persistent summary rejection')
    def test_summary_rejection_and_uncertainty_survive_reconstruction(self):
        for code, retry, rejected in CASES:
            attempt = self.attempt()
            archive = MemoryJournal(attempt)

            def refuse(*args):
                raise TaskRunError(code, retry=retry, runtime_code=code)

            port = RecordingPort(refuse)
            service = SummaryAnalysisService(archive, self.contract, port)
            step = service.advance(
                self.actor, self.project.id, self.stage.id, attempt.attempt_id,
                principal=attempt.principal,
            )
            assert step.state == ('rejected' if rejected else 'unknown')
            reloaded = MemoryJournal(archive.attempt)
            reloaded.observations = decode_json(canonical_bytes(archive.observations))
            rebuilt = SummaryAnalysisService(reloaded, self.contract, port)
            assert attempt_blocks_new_input(
                reloaded.attempt, reloaded.observations, self.contract,
                accepted_attempt_ids=set(), target_capture_id=attempt.prepared.target_capture_id,
            ) is not rejected
            assert rebuilt.advance(
                self.actor, self.project.id, self.stage.id, attempt.attempt_id,
                principal=attempt.principal,
            ).state == 'unknown'
            assert [call[0] for call in port.calls] == ['start', 'lookup']


@pytest.mark.xfail(reason='DEV12-2 persistent authoring rejection')
def test_authoring_rejection_and_uncertainty_survive_reconstruction(tmp_path):
    for index, (code, retry, rejected) in enumerate(CASES):
        env = make_assist_environment(tmp_path / str(index))

        def refuse(*args):
            raise TaskRunError(code, retry=retry, runtime_code=code)

        env.state['response_hook'] = refuse
        first = submit(env)
        assert first.state == ('failed' if rejected else 'unknown'), code
        old = env.service
        env.service = type(old)(
            env.drafts, old.contract, task_run_port=old.task_run_port,
            principal_resolver=old.principal_resolver,
        )
        env.state['service'] = env.service
        args = (env.archive.actor, env.archive.project.id, env.archive.stage.id, env.draft.draft_id)
        status = env.service.describe(*args)['latest']
        assert status.state == first.state
        env.state.pop('response_hook')
        if rejected:
            assert submit(env, command_id=str(uuid4())).state == 'candidate_ready'
        else:
            with pytest.raises(ReportError) as blocked:
                submit(env, command_id=str(uuid4()))
            assert blocked.value.code == 'REPORT_AI_BUSY'
            assert [method for method, _ in env.requests] == ['start']
