"""Proposed B2 acceptance at the actual summary/assist persistence owners."""
from dataclasses import asdict
from datetime import UTC, datetime, timedelta

import pytest

from project_management.app.domain.capture_values import canonical_bytes, decode_json, sha256_bytes
from project_management.app.domain.report_contracts import ReportError
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.task_runs import TaskDispatch, TaskResultSummary, TaskRunResult, TaskRunSnapshot
from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.services.report_assists import ReportAssistService
from project_management.services.report_assist_records import read_assist_candidate, read_assist_observation
from project_management.storage.report_assists import ReportAssistStore
from project_management.tests.summary_fixtures import SummaryScenario
from project_management.tests.test_report_assist_service import make_assist_environment, submit


def _facts():
    from project_management.app.domain.task_runs import TaskExecutionProvenance

    return TaskExecutionProvenance(
        format_version=1, planned_output_mode='prompted_schema', wire_output_mode='prompted_schema',
        request_intents=2, responses_observed=2, reported_model=None,
        reported_model_state='multiple', model_observation_complete=True,
    )


def _responses(case, attempt, output=None):
    content = canonical_bytes(output if output is not None else case.output(attempt.prepared)).decode()
    digest = sha256_bytes(content.encode())
    dispatch = TaskDispatch(
        provider='openai-compatible', model='scripted', runtime_version='test',
        profile_definition_sha256=attempt.profile_definition_hash, tool_definition_sha256=None,
        dispatched=True, uncertainty='dispatched', usage=None, provenance=_facts(),
    )
    common = dict(
        run_id='run-fixture', profile_id=attempt.request.profile_id, profile_version=attempt.request.profile_version,
        status='succeeded', source_input_sha256=attempt.prepared.input_hash,
        input_sha256=attempt.prepared.input_hash, effective_input_sha256=attempt.prepared.input_hash,
        dispatch=dispatch, error_code=None, retry=None,
    )
    return (
        TaskRunSnapshot(**common, result=TaskResultSummary(
            output_sha256=digest, output_schema_sha256=attempt.output_schema_hash, usage=None,
        )),
        TaskRunResult(**common, output_schema_sha256=attempt.output_schema_hash,
                      output_sha256=digest, content_json=content, usage=None),
    )


def _damage(dispatch, mutation):
    if mutation == 'missing':
        dispatch.pop('provenance')
    else:
        dispatch['provenance']['format_version'] = 999


class _NoDispatch:
    def __getattr__(self, name):
        raise AssertionError(f'Unexpected runtime call while reopening: {name}')


def _replace_test_git_record(case, root, path, value):
    """Create historical-format input only inside this test's local Git archive."""
    scratch = root.parent / 'historical-record.json'
    scratch.write_bytes(canonical_bytes(value))
    blob = case.git_text(root, 'hash-object', '-w', str(scratch))
    parent = case.git_text(root, 'rev-parse', 'main')
    case.git(root, 'read-tree', 'main')
    case.git(root, 'update-index', '--add', '--cacheinfo', f'100644,{blob},{path}')
    tree = case.git_text(root, 'write-tree')
    commit = case.git_text(
        root, '-c', 'user.name=Proposal Test', '-c', 'user.email=proposal@example.test',
        'commit-tree', tree, '-p', parent, '-m', 'Seed unsupported historical provenance',
    )
    case.git(root, 'update-ref', 'refs/heads/main', commit, parent)
    scratch.unlink()


@pytest.mark.xfail(reason='B2 consumer durable summary observation and accepted material')
@pytest.mark.parametrize('record', ('observation', 'accepted'))
@pytest.mark.parametrize('mutation', ('none', 'missing', 'future-format'))
def test_summary_reopen_preserves_facts_or_refuses_without_rewrite(record, mutation):
    expected = asdict(_facts())
    case = SummaryScenario()
    case.setUp()
    with case.archive_service() as (root, archive):
        source = case.capture_source(archive)
        args = (case.actor, case.project.id, case.stage.id)
        attempt = archive.prepare_analysis(
            *args, source, case.contract, case.principal(), datetime.now(UTC) + timedelta(minutes=5),
        ).attempt
        archive.claim_analysis_dispatch(*args, attempt.attempt_id)
        snapshot, result = _responses(case, attempt)
        archive.record_analysis_observation(*args, attempt.attempt_id, {'snapshot': snapshot})
        if record == 'accepted':
            archive.accept_analysis(*args, attempt.attempt_id, snapshot, result, case.contract)
        git_root = case.archive_path(root)
        paths = case.git_text(git_root, 'ls-tree', '-r', '--name-only', 'main').splitlines()
        path = next(p for p in paths if (
            '/observations/' in p if record == 'observation' else p.startswith('accepted_summaries/')
        ))
        if mutation != 'none':
            value = decode_json(case.git(git_root, 'show', f'main:{path}'))
            dispatch = (value['payload']['snapshot']['dispatch'] if record == 'observation'
                        else value['payload']['summary']['run_result']['dispatch'])
            _damage(dispatch, mutation)
            _replace_test_git_record(case, git_root, path, value)
        before = {p: case.git(git_root, 'show', f'main:{p}') for p in paths}
        old_head = case.git_text(git_root, 'rev-parse', 'main')
        archive_type, api, factory, config = type(archive), archive.project_api, archive.repository_factory, archive.config
        del archive
        reopened = archive_type(api, factory, config)

        def read():
            if record == 'observation':
                service = SummaryAnalysisService(reopened, case.contract, _NoDispatch())
                current = reopened.read_analysis_attempt(*args, attempt.attempt_id)
                observed, _ = service._observations((*args, attempt.attempt_id), current)
                return asdict(observed.dispatch.provenance)
            prepared = reopened.prepare_analysis(
                *args, source, case.contract, case.principal(), datetime.now(UTC) + timedelta(minutes=5),
            )
            assert prepared.kind == 'no_work'
            return prepared.accepted.run_result['dispatch']['provenance']

        if mutation == 'none':
            assert read() == expected
        else:
            with pytest.raises(AnalysisError) as error:
                read()
            assert error.value.code == 'ANALYSIS_RESULT_INVALID'
        assert reopened.read_analysis_attempt(*args, attempt.attempt_id).request == attempt.request
        assert case.git_text(git_root, 'rev-parse', 'main') == old_head
        assert {p: case.git(git_root, 'show', f'main:{p}') for p in paths} == before


@pytest.mark.xfail(reason='B2 consumer durable assist observation and candidate')
@pytest.mark.parametrize('record', ('observation', 'candidate'))
@pytest.mark.parametrize('mutation', ('none', 'missing', 'future-format'))
def test_assist_reopen_preserves_facts_or_refuses_without_rewrite(tmp_path, monkeypatch, record, mutation):
    expected = asdict(_facts())
    monkeypatch.setattr(SummaryScenario, 'responses', _responses)
    env = make_assist_environment(tmp_path)
    ready = submit(env)
    assert ready.state == 'candidate_ready'
    args = (env.archive.actor, env.archive.project.id, env.archive.stage.id, env.draft.draft_id)
    with env.archive._report_repository(*args[:3], write=True) as repo:
        store = ReportAssistStore(repo)
        name = 'observation-00' if record == 'observation' else 'candidate'
        value = store.read(ready.assist_id, name)
        if mutation != 'none':
            _damage(value['snapshot' if record == 'observation' else 'result']['dispatch'], mutation)
            store.write(ready.assist_id, name, value, immutable=False)
        root = repo.runtime
    before = {p: p.read_bytes() for p in root.rglob('*.json')}
    original_requests = list(env.requests)
    contract = env.service.contract
    env.state.pop('service')
    del env.service
    reopened = ReportAssistService(env.drafts, contract, task_run_port=_NoDispatch())
    with env.archive._report_repository(*args[:3]) as repo:
        store = ReportAssistStore(repo)
        intent = store.read(ready.assist_id, 'intent')
        value = store.read(ready.assist_id, name)

        def read():
            if record == 'candidate':
                reopened.candidate(*args, ready.assist_id)
                _, result, _ = read_assist_candidate(intent, value, contract)
                return asdict(result.dispatch.provenance)
            reopened.describe(*args)
            from project_management.app.domain.task_run_codec import request_from_record
            observed, _ = read_assist_observation(value, request_from_record(intent['request']), contract)
            return asdict(observed.dispatch.provenance)

        if mutation == 'none':
            assert read() == expected
        else:
            with pytest.raises(ReportError) as error:
                read()
            assert error.value.code == (
                'REPORT_ARTIFACT_INVALID' if record == 'observation' else 'REPORT_AI_RESULT_INVALID'
            )
    assert {p: p.read_bytes() for p in root.rglob('*.json')} == before
    assert env.requests == original_requests
