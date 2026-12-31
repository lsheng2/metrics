"""Public replay and actual runtime identity, distinct from configured admission."""
from dataclasses import replace

import pytest

from project_management.app.api import ProjectError
from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_profile
from project_management.app.domain.summary_use import SummaryUseError
from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.supplemental_ai_proposal_support import capture_example, revoke_use, revision, source  # noqa: F401
from project_management.tests.summary_fragment_support import advance, drive, reopen
from project_management.tests.test_summary_fragment_authority_proposal import (
    FRAGMENT_PROFILE, MERGE_PROFILE, SupplementalFragmentPort, actor_arguments, setup, use_for,
)
from project_management.tests.provider_list_approval_proposal_support import uid

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.parametrize('profile', [FRAGMENT_PROFILE, MERGE_PROFILE])
@pytest.mark.parametrize('envelope,field', [('snapshot', 'provider'), ('snapshot', 'model'),
                                          ('result', 'provider'), ('result', 'model')])
@pytest.mark.parametrize('observed', [None, '', 'other'])
def test_missing_or_different_actual_identity_cannot_use_configured_consent(profile, envelope, field, observed):
    from types import SimpleNamespace
    from project_management.services.summary_dependencies import require_fragment_execution_identity

    dependencies = tuple({'profile_revision': name + '@1', 'profile_definition_sha256': 'a' * 64,
                          'model_provider': 'consented-provider', 'model_name': 'consented-model'}
                         for name in (FRAGMENT_PROFILE, MERGE_PROFILE))
    receipt = SimpleNamespace(
        request=SimpleNamespace(profile_id=profile, profile_version='1', profile_definition_sha256='a' * 64),
        snapshot=SimpleNamespace(dispatch=SimpleNamespace(provider='consented-provider', model='consented-model')),
        result=SimpleNamespace(dispatch=SimpleNamespace(provider='consented-provider', model='consented-model')),
    )
    require_fragment_execution_identity(dependencies, (receipt,))
    setattr(getattr(receipt, envelope).dispatch, field, observed)
    with pytest.raises(SummaryUseError) as denied:
        require_fragment_execution_identity(dependencies, (receipt,))
    assert denied.value.code == 'INPUT_MODEL_USE_SCOPE_MISMATCH'


def authorized(source, *, port_type=SupplementalFragmentPort):
    example = capture_example(source)
    fragment = use_for(example, load_task_profile(FRAGMENT_PROFILE))
    merge = use_for(example, load_task_profile(MERGE_PROFILE))
    case, archive, service, port, attempt = setup(example, load_fragment_recipe(), fragment, merge, port_type=port_type)
    return example, fragment, merge, case, archive, service, port, attempt


@pytest.mark.parametrize('revoked', ['fragment', 'merge', 'grant'])
def test_direct_accepted_replay_rechecks_current_use_without_reexecution(source, revoked):
    example, fragment, merge, case, archive, service, port, attempt = authorized(source)
    accepted = drive(case, service, attempt)
    args = actor_arguments(example)
    before, calls = source.inventory(), list(port.calls)
    assert archive.accept_fragment_analysis(*args, attempt.attempt_id, case.principal()) == accepted
    assert source.inventory() == before and port.calls == calls
    if revoked == 'grant':
        example.authority.revoke(*args[:2], example.grant.grant_id, request_id=uid(),
                                 expected_revision=example.grant.revision, expected_project_revision=revision(source))
    else:
        revoke_use(example, fragment if revoked == 'fragment' else merge)
    before = source.inventory()
    with pytest.raises(ProjectError):
        archive.accept_fragment_analysis(*args, attempt.attempt_id, case.principal())
    assert source.inventory() == before and port.calls == calls


@pytest.mark.parametrize('profile,envelope,field', [
    (FRAGMENT_PROFILE, 'snapshot', 'provider'),
    (FRAGMENT_PROFILE, 'result', 'model'),
    (MERGE_PROFILE, 'snapshot', 'model'),
    (MERGE_PROFILE, 'result', 'provider'),
])
def test_actual_dispatch_mismatch_retains_facts_but_never_authorizes_remaining_work(source, profile, envelope, field):
    class WrongExecutionPort(SupplementalFragmentPort):
        def start(self, principal, request, *, timeout=None):
            snapshot = super().start(principal, request, timeout=timeout)
            if request.profile_id == profile:
                snapshot, result = self.results[request.client_run_key]
                if envelope == 'snapshot':
                    snapshot = replace(snapshot, dispatch=replace(snapshot.dispatch, **{field: 'different-actual'}))
                else:
                    result = replace(result, dispatch=replace(result.dispatch, **{field: 'different-actual'}))
                self.results[request.client_run_key] = snapshot, result
            return snapshot

    example, _, _, case, archive, service, port, attempt = authorized(source, port_type=WrongExecutionPort)
    assert port.admission_metadata().model_identity == {'provider': 'openai-compatible', 'model': 'scripted'}
    with pytest.raises(SummaryUseError) as denied:
        drive(case, service, attempt)
    assert denied.value.code == 'INPUT_MODEL_USE_SCOPE_MISMATCH'
    expected = 1 if profile == FRAGMENT_PROFILE else len(attempt.plan.fragments) + 1
    assert len(port.starts) == expected
    args = actor_arguments(example)
    repository = archive._read_repository(*args)
    assert archive._analysis_accepted(repository, source.key(source.stage, '101')) == (None, None)
    from project_management.services.summary_fragment_records import read_runs
    receipts, active = read_runs(archive, repository, archive._analysis_attempt(repository, attempt.attempt_id))
    assert active is None and len(receipts) == expected
    last = receipts[-1]
    actual = last.snapshot if envelope == 'snapshot' else last.result
    assert getattr(actual.dispatch, field) == 'different-actual'
    assert last.result.usage.total_tokens == 138
    before, calls = source.inventory(), list(port.calls)
    opened = reopen(archive)
    resumed = SummaryAnalysisService(opened, service.contract, port, supplemental_inputs=example.authority)
    with pytest.raises(SummaryUseError):
        advance(case, resumed, attempt)
    with pytest.raises(SummaryUseError):
        opened.read_analysis_receipts(*args, attempt.attempt_id)
    assert source.inventory() == before and port.calls == calls
    canceled = resumed.cancel(*args, attempt.attempt_id, principal=case.principal())
    assert canceled.state == 'canceled'
    retained, active = read_runs(opened, opened._read_repository(*args), opened._analysis_attempt(opened._read_repository(*args), attempt.attempt_id))
    assert retained == receipts and active is None


def test_reopened_review_and_report_reject_consistently_changed_actual_execution(source):
    from project_management.app.api.reports import ReportSelection
    from project_management.services.report_sources import ReportSourceReader
    from project_management.tests.test_summary_fragment_reader_integrity_proposal import ReadFault, FaultFactory, as_json

    example, _, _, case, archive, service, port, attempt = authorized(source)
    accepted = drive(case, service, attempt)
    args = actor_arguments(example)
    fault = ReadFault()
    original = as_json(accepted.child_receipts[0].snapshot.dispatch)
    fault.rules = [('actual-dispatch', original, {**original, 'model': 'different-actual'})]
    opened = type(archive)(archive.project_api, FaultFactory(archive.repository_factory, fault), archive.config)
    SummaryAnalysisService(opened, service.contract, port, supplemental_inputs=example.authority)
    assert opened.read_analysis_review(*args, accepted.summary_id).candidate == accepted.candidate
    before = source.inventory()
    fault.armed = True
    for read in (lambda: opened.read_analysis_review(*args, accepted.summary_id),
                 lambda: ReportSourceReader(opened, service.contract).read(*args, ReportSelection(example.receipt.capture_id))):
        with pytest.raises(SummaryUseError) as denied:
            read()
        assert denied.value.code == 'INPUT_MODEL_USE_SCOPE_MISMATCH'
        assert fault.hits
    assert source.inventory() == before
    fault.armed = False
    assert opened.read_analysis_review(*args, accepted.summary_id).candidate == accepted.candidate
