"""A recoverable observation stop must not be mistaken for an exercised fence."""
from types import SimpleNamespace

import pytest

from project_management.app.api import ProjectError
from project_management.app.domain.summary_contracts import AnalysisStep
from project_management.app.domain.summary_use import SummaryUseError
from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_profile
from project_management.tests.supplemental_ai_proposal_support import (
    capture_example, revoke_use, source,  # noqa: F401
)
from project_management.tests.summary_fragment_support import advance, drive
from project_management.tests.test_summary_fragment_authority_proposal import (
    FRAGMENT_PROFILE, MERGE_PROFILE, actor_arguments, setup, use_for,
)
from project_management.tests.test_summary_fragment_journal_proposal import stop_without_acceptance

def expiring_merge(source):
    example = capture_example(source)
    fragment = use_for(example, load_task_profile(FRAGMENT_PROFILE))
    merge = use_for(example, load_task_profile(MERGE_PROFILE))
    case, archive, service, port, attempt = setup(example, load_fragment_recipe(), fragment, merge)
    witness = {'expired': False, 'revoked': False}

    def revoke_after_merge_result():
        if port.starts[-1].profile_id == MERGE_PROFILE:
            revoke_use(example, merge)
            witness['revoked'] = True
        else:
            port.after_result = revoke_after_merge_result

    def observation_budget():
        # Existing injected budget seam: zero exactly before the first merge
        # result retrieval; later observations have at most the original 30s.
        if port.starts and port.starts[-1].profile_id == MERGE_PROFILE and not witness['expired']:
            witness['expired'] = True
            return 0
        return 30

    port.after_result = revoke_after_merge_result
    return example, case, archive, service, port, attempt, witness, observation_budget


@pytest.mark.django_db(transaction=True)
def test_real_merge_observation_expiry_recovers_original_key_then_refuses_revoked_use(source):
    example, case, archive, service, port, attempt, witness, budget = expiring_merge(source)
    step = None
    for _ in range(len(attempt.plan.fragments) + 2):
        step = advance(case, service, attempt, observation_budget=budget)
        if witness['expired']:
            break
    assert witness == {'expired': True, 'revoked': False}
    assert step is not None
    assert step.state == 'unknown'
    assert step.error_code == 'runtime_call_timeout'
    repository = archive._read_repository(*actor_arguments(example))
    prefix = f'analysis_attempts/{attempt.attempt_id}/runs/{attempt.plan.merge_key}'
    assert repository.list_files(prefix + '/observations')
    assert prefix + '/receipt.json' not in repository.list_files(f'analysis_attempts/{attempt.attempt_id}')
    starts = tuple(request.client_run_key for request in port.starts)
    assert starts[-1] == attempt.plan.merge_key

    with pytest.raises(ProjectError) as denied:
        advance(case, service, attempt, observation_budget=budget)
    assert denied.value.code == 'INPUT_MODEL_USE_REVOKED'
    assert witness['revoked']
    assert tuple(request.client_run_key for request in port.starts) == starts
    repository = archive._read_repository(*actor_arguments(example))
    assert archive._analysis_accepted(repository, source.key(source.stage, '101')) == (None, None)
    assert not repository.list_files('analysis_adoptions')


def test_shared_fence_driver_does_not_treat_recoverable_unknown_as_terminal():
    # Driver-only unit boundary: the integration check above separately proves
    # the real service's UNKNOWN -> original-key observation -> revocation path.
    case = SimpleNamespace(actor='actor', project=SimpleNamespace(id='project'),
                           stage=SimpleNamespace(id='stage'), principal=lambda: 'principal')
    attempt = SimpleNamespace(attempt_id='original-attempt')

    class DeclaredObservationSequence:
        calls = 0

        def advance(self, actor, project_id, stage_id, attempt_id, *, principal):
            assert (actor, project_id, stage_id, attempt_id, principal) == (
                'actor', 'project', 'stage', 'original-attempt', 'principal',
            )
            self.calls += 1
            if self.calls == 1:
                return AnalysisStep('unknown', attempt_id, error_code='runtime_call_timeout')
            raise SummaryUseError('INPUT_MODEL_USE_REVOKED')

    service = DeclaredObservationSequence()
    with pytest.raises(ProjectError) as denied:
        stop_without_acceptance(case, service, attempt)
    assert denied.value.code == 'INPUT_MODEL_USE_REVOKED'
    assert service.calls == 2


@pytest.mark.parametrize(('state', 'code', 'expected'), [
    pytest.param('unknown', None, 'unknown', id='missing-unknown-code'),
    pytest.param('unknown', 'other-error', 'other-error', id='other-unknown-error'),
    pytest.param('canceled', 'ANALYSIS_CANCELED', 'ANALYSIS_CANCELED', id='canceled'),
    pytest.param('rejected', 'RUN_REJECTED', 'RUN_REJECTED', id='rejected'),
    pytest.param('rejected', 'runtime_call_timeout', 'runtime_call_timeout', id='timeout-not-unknown'),
    pytest.param('succeeded', None, 'succeeded', id='succeeded'),
])
def test_shared_fence_driver_keeps_other_stopping_states(state, code, expected):
    case = SimpleNamespace(actor='actor', project=SimpleNamespace(id='project'),
                           stage=SimpleNamespace(id='stage'), principal=lambda: 'principal')
    attempt = SimpleNamespace(attempt_id='original-attempt')

    class TerminalObservation:
        calls = 0

        def advance(self, actor, project_id, stage_id, attempt_id, *, principal):
            assert (actor, project_id, stage_id, attempt_id, principal) == (
                'actor', 'project', 'stage', 'original-attempt', 'principal',
            )
            self.calls += 1
            assert self.calls == 1
            return AnalysisStep(state, attempt_id, error_code=code)

    service = TerminalObservation()
    assert stop_without_acceptance(case, service, attempt) == expected
    assert service.calls == 1


@pytest.mark.parametrize('state', ['accepted', 'unknown'])
def test_shared_fence_driver_preserves_acceptance_refusal_and_iteration_bound(state):
    case = SimpleNamespace(actor='actor', project=SimpleNamespace(id='project'),
                           stage=SimpleNamespace(id='stage'), principal=lambda: 'principal')
    attempt = SimpleNamespace(attempt_id='original-attempt')

    class RepeatingObservation:
        calls = 0

        def advance(self, actor, project_id, stage_id, attempt_id, *, principal):
            assert (actor, project_id, stage_id, attempt_id, principal) == (
                'actor', 'project', 'stage', 'original-attempt', 'principal',
            )
            self.calls += 1
            return AnalysisStep(state, attempt_id, error_code='runtime_call_timeout')

    service = RepeatingObservation()
    with pytest.raises(AssertionError):
        stop_without_acceptance(case, service, attempt)
    assert service.calls == (1 if state == 'accepted' else 80)


def test_success_driver_reaches_actual_model_fence_after_recoverable_unknown():
    case = SimpleNamespace(actor='actor', project=SimpleNamespace(id='project'),
                           stage=SimpleNamespace(id='stage'), principal=lambda: 'principal')
    attempt = SimpleNamespace(attempt_id='original-attempt')

    class PendingThenDenied:
        calls = 0

        def advance(self, actor, project_id, stage_id, attempt_id, *, principal):
            assert (actor, project_id, stage_id, attempt_id, principal) == (
                'actor', 'project', 'stage', 'original-attempt', 'principal',
            )
            self.calls += 1
            if self.calls == 1:
                return AnalysisStep('unknown', attempt_id, error_code='runtime_call_timeout')
            raise SummaryUseError('INPUT_MODEL_USE_SCOPE_MISMATCH')

    service = PendingThenDenied()
    with pytest.raises(ProjectError) as denied:
        drive(case, service, attempt)
    assert denied.value.code == 'INPUT_MODEL_USE_SCOPE_MISMATCH'
    assert service.calls == 2


@pytest.mark.parametrize(('state', 'code', 'calls'), [
    ('unknown', 'runtime_call_timeout', 80),
    ('unknown', None, 1),
    ('rejected', 'runtime_call_timeout', 1),
])
def test_success_driver_preserves_failure_and_iteration_bounds(state, code, calls):
    case = SimpleNamespace(actor='actor', project=SimpleNamespace(id='project'),
                           stage=SimpleNamespace(id='stage'), principal=lambda: 'principal')
    attempt = SimpleNamespace(attempt_id='original-attempt')

    class RepeatingObservation:
        count = 0

        def advance(self, actor, project_id, stage_id, attempt_id, *, principal):
            assert (actor, project_id, stage_id, attempt_id, principal) == (
                'actor', 'project', 'stage', 'original-attempt', 'principal',
            )
            self.count += 1
            return AnalysisStep(state, attempt_id, error_code=code)

    service = RepeatingObservation()
    with pytest.raises(AssertionError):
        drive(case, service, attempt)
    assert service.count == calls
