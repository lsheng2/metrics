from dataclasses import replace
from uuid import uuid4

import pytest

from project_management.app.api import report_factories
from project_management.app.api.reports import AuthoringTemplateSelection
from project_management import runtime
from project_management.app.domain.report_assists import MAX_OBSERVATIONS
from project_management.app.domain.report_authoring import AuthoredEditRequest
from project_management.app.domain.report_authoring_fragments import plain_text_fragment
from project_management.app.domain.report_contracts import ReportError
from project_management.app.domain.contracts import ProjectError
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.task_runs import TaskRunCancellation, TaskRunError
from project_management.storage.report_assists import ReportAssistStore
from project_management.tests.test_report_assist_service import assist_environment, submit
from project_management.tests.report_draft_fixtures import DraftArchive, StaticSourceReader, draft_selection


def test_shouldBuildAndSaveManualReportWhenAuthoringProfileCannotLoad(assist_environment, monkeypatch):
    env = assist_environment

    def missing():
        raise AnalysisError('ANALYSIS_CONTRACT_INVALID')

    monkeypatch.setattr(report_factories, '_authoring_contract', missing)
    manual = report_factories.build_report_service(project_api=object(), archive=env.archive, contract=object())
    saved = manual.save_authored(
        env.archive.actor, env.archive.project.id, env.archive.stage.id, env.draft.draft_id,
        command_id=str(uuid4()), expected_revision=1, expected_revision_hash=env.draft.revision_hash,
        edits=(AuthoredEditRequest(str(uuid4()), 'note', {'scope': 'report'}, plain_text_fragment('Manual note.')),),
    )
    assert saved.revision == 2
    with pytest.raises(ReportError) as unavailable:
        report_factories.build_report_assist_service(draft_service=manual)
    assert unavailable.value.code == 'REPORT_AI_UNAVAILABLE'
    assert env.requests == []


def test_shouldCreateRenderAndSaveManualDraftWithoutConsultingAi(tmp_path, monkeypatch):
    archive = DraftArchive(tmp_path)
    source = StaticSourceReader(rule_hash=archive.stage.definition_hash)

    def unavailable_profile():
        raise AnalysisError('ANALYSIS_CONTRACT_INVALID')

    def unexpected_runtime_access():
        pytest.fail('Manual creation, rendering and saving must not consult runtime readiness')

    monkeypatch.setattr(report_factories, '_authoring_contract', unavailable_profile)
    monkeypatch.setattr(runtime, 'get_project_runtime', unexpected_runtime_access)
    monkeypatch.setattr(report_factories, 'ReportSourceReader', lambda *args: source)
    manual = report_factories.build_report_service(project_api=object(), archive=archive, contract=object())
    draft = manual.create_authored(
        archive.actor, archive.project.id, archive.stage.id,
        command_id=str(uuid4()), selection=draft_selection(),
        template=AuthoringTemplateSelection('builtin', 'daily-standup', '2'),
    )
    args = (archive.actor, archive.project.id, archive.stage.id, draft.draft_id)
    assert manual.get(*args).revision == 1
    manual.render(*args, revision=1)
    saved = manual.save_authored(
        *args, command_id=str(uuid4()), expected_revision=1,
        expected_revision_hash=draft.revision_hash,
        edits=(AuthoredEditRequest(str(uuid4()), 'note', {'scope': 'report'},
                                  plain_text_fragment('Manual work without AI.')),),
    )
    reopened = manual.get(*args)
    assert reopened.revision == saved.revision == 2
    assert reopened.authored_edits[0].fragment == plain_text_fragment('Manual work without AI.')
    assert 'Manual work without AI.' in manual.render(*args, revision=2).html_fragment


@pytest.mark.parametrize('case', ('invalid_result', 'stale', 'rejected'))
def test_shouldSettleDefiniteFailureWithoutReleasingUnknownExposure(assist_environment, case):
    env = assist_environment

    def response(method, snapshot, result):
        if case == 'rejected':
            raise TaskRunError('input_schema_invalid', retry='correct')
        if method == 'result':
            if case == 'invalid_result':
                return replace(result, output_schema_sha256='0' * 64)
            env.drafts.save_authored(
                env.archive.actor, env.archive.project.id, env.archive.stage.id, env.draft.draft_id,
                command_id=str(uuid4()), expected_revision=1, expected_revision_hash=env.draft.revision_hash,
                edits=(AuthoredEditRequest(str(uuid4()), 'note', {'scope': 'report'},
                                           plain_text_fragment('New manual content.')),),
            )
            return result
        return snapshot

    env.state['response_hook'] = response
    result = submit(env)
    assert result.state == 'failed'
    env.state.pop('response_hook')
    current = env.drafts.get(env.archive.actor, env.archive.project.id, env.archive.stage.id, env.draft.draft_id)
    ready = submit(env, command_id=str(uuid4()), expected_revision=current.revision,
                   expected_revision_hash=current.revision_hash)
    assert ready.state == 'candidate_ready'


def test_shouldKeepUnverifiedRuntimeBindingUnknown(assist_environment):
    env = assist_environment
    env.state['response_hook'] = lambda method, snapshot, result: replace(snapshot, profile_version='wrong-version')
    unknown = submit(env)
    assert unknown.state == 'unknown'
    with pytest.raises(ReportError) as busy:
        submit(env, command_id=str(uuid4()))
    assert busy.value.code == 'REPORT_AI_BUSY'
    assert len(env.requests) == 1


def test_result_refusal_records_actual_operation_not_submit(assist_environment):
    env = assist_environment

    def response(method, snapshot, result):
        if method == 'result':
            raise TaskRunError('admission_paused', retry='observe')
        return snapshot

    env.state['response_hook'] = response
    status = submit(env)
    assert status.state == 'observing'
    with env.archive._report_repository(env.archive.actor, env.archive.project.id, env.archive.stage.id) as repo:
        observation = ReportAssistStore(repo).observations(status.assist_id)[-1]
    assert observation['operation'] == 'result'
    assert observation['snapshot']['run_id']


def test_shouldObserveCanceledRequestUntilRemoteExposureIsSettled(assist_environment):
    env = assist_environment
    env.state['drop_submit'] = True
    started = submit(env)

    def response(method, snapshot, result):
        if method == 'cancel':
            return TaskRunCancellation(run_id=snapshot.run_id, canceled=True)
        return replace(snapshot, status='indeterminate', dispatch=replace(snapshot.dispatch, uncertainty='unknown'))

    env.state['response_hook'] = response
    args = (env.archive.actor, env.archive.project.id, env.archive.stage.id, env.draft.draft_id, started.assist_id)
    requested = env.service.cancel(*args, command_id=str(uuid4()))
    assert requested.state == 'cancel_requested'
    env.state.pop('response_hook')
    settled = env.service.observe(*args)
    assert settled.state == 'canceled'
    with pytest.raises(ReportError) as canceled:
        env.service.candidate(*args)
    assert canceled.value.code == 'REPORT_AI_CANCELED'
    assert env.requests[-1][0] == 'get'
    assert not any(method == 'result' for method, _ in env.requests)


def test_unknown_cancel_never_admits_when_lookup_has_no_row(assist_environment):
    env = assist_environment
    env.state['drop_submit'] = True
    started = submit(env)
    env.state['absent_lookup'] = True
    args = (env.archive.actor, env.archive.project.id, env.archive.stage.id, env.draft.draft_id, started.assist_id)
    result = env.service.cancel(*args, command_id=str(uuid4()))
    assert result.state == 'cancel_requested'
    assert env.service.observe(*args).state == 'cancel_requested'
    assert [method for method, _ in env.requests] == ['start', 'lookup', 'lookup']


def test_shouldBoundObservationIoBeforeCallingSdkAgain(assist_environment):
    env = assist_environment
    env.state['drop_submit'] = True
    started = submit(env)
    env.state['response_hook'] = lambda method, snapshot, result: replace(
        snapshot, status='indeterminate', dispatch=replace(snapshot.dispatch, uncertainty='unknown'),
    )
    args = (env.archive.actor, env.archive.project.id, env.archive.stage.id, env.draft.draft_id, started.assist_id)
    for _ in range(MAX_OBSERVATIONS + 2):
        observed = env.service.observe(*args)
    assert observed.state == 'unknown'
    assert observed.error_code == 'REPORT_AI_LIMIT'
    assert len(env.requests) <= MAX_OBSERVATIONS


def test_shouldAcceptLastAdmittedResultAndCancelWithoutExtraObservation(assist_environment):
    env = assist_environment

    def no_result(method, snapshot, result):
        if method == 'result':
            raise TaskRunError('RUN_UNAVAILABLE', runtime_code='runtime_call_timeout', retry='observe')
        return snapshot

    env.state['response_hook'] = no_result
    started = submit(env)
    args = (env.archive.actor, env.archive.project.id, env.archive.stage.id, env.draft.draft_id, started.assist_id)
    for _ in range(MAX_OBSERVATIONS - 2):
        assert env.service.observe(*args).state == 'observing'
    env.state.pop('response_hook')
    assert env.service.observe(*args).state == 'candidate_ready'
    before = len(env.requests)
    assert env.service.cancel(*args, command_id=str(uuid4())).state == 'canceled'
    assert len(env.requests) == before


def test_shouldFailClosedOnMalformedStoredActivePointer(assist_environment):
    env = assist_environment
    with env.archive._report_repository(env.archive.actor, env.archive.project.id, env.archive.stage.id, write=True) as repo:
        ReportAssistStore(repo).write(env.draft.draft_id, 'active', {})
    with pytest.raises(ReportError) as invalid:
        env.service.describe(env.archive.actor, env.archive.project.id, env.archive.stage.id, env.draft.draft_id)
    assert invalid.value.code == 'REPORT_ARTIFACT_INVALID'


@pytest.mark.parametrize('field,value', (
    ('snapshot', {'state': 'succeeded'}),
    ('cancel', {'run_id': 'run-fixture', 'canceled': 'yes'}),
))
def test_malformed_typed_observation_has_a_report_error(assist_environment, field, value):
    env = assist_environment
    ready = submit(env)
    with env.archive._report_repository(env.archive.actor, env.archive.project.id, env.archive.stage.id, write=True) as repo:
        store = ReportAssistStore(repo)
        observation = store.read(ready.assist_id, 'observation-00')
        store.write(ready.assist_id, 'observation-00', {**observation, field: value}, immutable=False)
    with pytest.raises(ReportError) as invalid:
        env.service.describe(env.archive.actor, env.archive.project.id, env.archive.stage.id, env.draft.draft_id)
    assert invalid.value.code == 'REPORT_ARTIFACT_INVALID'


@pytest.mark.parametrize('name,value', (
    ('observation-00', {'state': []}),
    ('exchange-00', {'operation': []}),
))
def test_shouldReturnStructuredErrorForMalformedStoredStateTypes(assist_environment, name, value):
    env = assist_environment
    with env.archive._report_repository(env.archive.actor, env.archive.project.id, env.archive.stage.id, write=True) as repo:
        store = ReportAssistStore(repo)
        assist_id = str(uuid4())
        store.write(assist_id, name, value)
        with pytest.raises(ReportError) as invalid:
            store.exchange_count(assist_id)
        assert invalid.value.code == 'REPORT_ARTIFACT_INVALID'


def set_assist_query_kind(env, query_kind):
    env.archive.stage = replace(
        env.archive.stage, descriptor=replace(env.archive.stage.descriptor, query_kind=query_kind),
    )
    env.archive.repository.stage = env.archive.stage


def assist_storage_bytes(env):
    return {path.relative_to(env.archive.root).as_posix(): path.read_bytes()
            for path in env.archive.root.rglob('*') if path.is_file()}


def record_principal_calls(env):
    calls = []
    resolver = env.service.principal_resolver

    def resolve(actor):
        calls.append(actor)
        return resolver(actor)

    env.service.principal_resolver = resolve
    return calls


# LISTS-D admits frozen_work_items; refusal vectors must remain unsupported kinds.
@pytest.mark.parametrize('query_kind', ('future_query_kind', 'unknown'))
@pytest.mark.parametrize('state', ('unknown', 'observing'))
def test_unsupported_stored_assist_observation_refuses_before_effects(assist_environment, query_kind, state):
    env = assist_environment
    if state == 'unknown':
        env.state['drop_submit'] = True
    else:
        def result_unavailable(method, snapshot, result):
            if method == 'result':
                raise TaskRunError('admission_paused', retry='observe')
            return snapshot
        env.state['response_hook'] = result_unavailable
    started = submit(env)
    assert started.state == state
    env.state.pop('response_hook', None)
    set_assist_query_kind(env, query_kind)
    args = (env.archive.actor, env.archive.project.id, env.archive.stage.id, env.draft.draft_id, started.assist_id)
    principal_calls = record_principal_calls(env)
    env.requests.clear()
    before = assist_storage_bytes(env)
    exchanges = ReportAssistStore(env.archive.repository).exchange_count(started.assist_id)

    with pytest.raises(ProjectError) as foreign:
        env.service.observe(replace(env.archive.actor, subject='foreign-owner'), *args[1:])
    assert foreign.value.code == 'PROJECT_NOT_FOUND'
    assert principal_calls == env.requests == []
    assert assist_storage_bytes(env) == before
    with pytest.raises(ReportError) as refused:
        env.service.observe(*args)

    assert refused.value.code == 'REPORT_SOURCE_UNSUPPORTED'
    assert principal_calls == env.requests == []
    assert ReportAssistStore(env.archive.repository).exchange_count(started.assist_id) == exchanges
    assert assist_storage_bytes(env) == before


@pytest.mark.parametrize('query_kind', ('future_query_kind', 'unknown'))
def test_unsupported_stored_assist_cancel_can_settle_through_observe(assist_environment, query_kind):
    env = assist_environment
    env.state['drop_submit'] = True
    started = submit(env)
    set_assist_query_kind(env, query_kind)
    args = (env.archive.actor, env.archive.project.id, env.archive.stage.id, env.draft.draft_id, started.assist_id)
    original_intent = ReportAssistStore(env.archive.repository).read(started.assist_id, 'intent')

    def uncertain_cancel(method, snapshot, result):
        if method == 'cancel':
            return TaskRunCancellation(run_id=snapshot.run_id, canceled=True)
        return replace(snapshot, status='indeterminate', dispatch=replace(snapshot.dispatch, uncertainty='unknown'))

    env.state['response_hook'] = uncertain_cancel
    requested = env.service.cancel(*args, command_id=str(uuid4()))
    assert requested.state == 'cancel_requested'
    env.state.pop('response_hook')
    assert env.service.observe(*args).state == 'canceled'
    assert [method for method, _ in env.requests] == ['start', 'lookup', 'cancel', 'get', 'get']
    assert ReportAssistStore(env.archive.repository).read(started.assist_id, 'intent') == original_intent
    principal_calls = record_principal_calls(env)
    env.requests.clear()
    before = assist_storage_bytes(env)
    assert env.service.observe(*args).state == 'canceled'
    assert env.service.describe(*args[:4])['latest'].state == 'canceled'
    with pytest.raises(ReportError) as canceled:
        env.service.candidate(*args)
    assert canceled.value.code == 'REPORT_AI_CANCELED'
    assert principal_calls == env.requests == []
    assert assist_storage_bytes(env) == before


@pytest.mark.parametrize('query_kind', ('future_query_kind', 'unknown'))
def test_unsupported_stored_assist_candidate_and_status_remain_local(assist_environment, query_kind):
    env = assist_environment
    ready = submit(env)
    args = (env.archive.actor, env.archive.project.id, env.archive.stage.id, env.draft.draft_id, ready.assist_id)
    expected = env.service.candidate(*args)
    set_assist_query_kind(env, query_kind)
    principal_calls = record_principal_calls(env)
    env.requests.clear()
    before = assist_storage_bytes(env)

    assert env.service.observe(*args).state == 'candidate_ready'
    assert env.service.candidate(*args) == expected
    assert env.service.describe(*args[:4])['latest'].state == 'candidate_ready'
    assert principal_calls == env.requests == []
    assert assist_storage_bytes(env) == before


@pytest.mark.parametrize('state', ('unknown', 'observing'))
def test_frozen_query_kind_observation_reuses_original_assist_intent(assist_environment, state):
    """Kind capability is not producer qualification; LISTS-D covers that boundary."""
    env = assist_environment
    if state == 'unknown':
        env.state['drop_submit'] = True
    else:
        def result_unavailable(method, snapshot, result):
            if method == 'result':
                raise TaskRunError('admission_paused', retry='observe')
            return snapshot
        env.state['response_hook'] = result_unavailable
    started = submit(env)
    assert started.state == state
    env.state.pop('response_hook', None)
    args = (env.archive.actor, env.archive.project.id, env.archive.stage.id, env.draft.draft_id, started.assist_id)
    original_intent = ReportAssistStore(env.archive.repository).read(started.assist_id, 'intent')
    set_assist_query_kind(env, 'frozen_work_items')
    env.requests.clear()

    observed = env.service.observe(*args)

    assert observed.state == 'candidate_ready'
    assert [method for method, _ in env.requests] == (
        ['lookup', 'result'] if state == 'unknown' else ['get', 'result']
    )
    assert ReportAssistStore(env.archive.repository).read(started.assist_id, 'intent') == original_intent
