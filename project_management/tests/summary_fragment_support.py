"""Draft external-boundary fixtures; no domain acceptance or validation is mocked."""
from dataclasses import replace
from datetime import UTC, datetime, timedelta
import hashlib
import json

from project_management.app.domain.capture_values import canonical_bytes
from project_management.app.domain.task_runs import (
    TaskDispatch, TaskResultSummary, TaskRunAdmissionMetadata, TaskRunCancellation,
    TaskRunError, TaskRunResult, TaskRunSnapshot, TaskUsage,
)
from project_management.services.summary_analysis import SummaryAnalysisService
from project_management.tests.summary_fixtures import SummaryScenario
from project_management.tests.task_run_provenance import task_provenance


FRAGMENT_PROFILE = 'metrics.project_summary_fragment'
MERGE_PROFILE = 'metrics.project_summary_merge'
WHAT = 'Intermittent validation failure.'
POSITION = 'The item is marked Fixed.'
VERIFICATION = 'The supplied comment requests validation on build r8.'
ACTION = {
    'action': 'Rerun validation on build r8.', 'owner_id': 'qa-b',
    'owner_basis': 'explicit', 'owner_quote': 'Bob (qa-b), please rerun validation on build r8.',
    'owner_confirmed': False, 'state': 'open',
}
KNOWN_USAGE = TaskUsage(input_tokens=101, output_tokens=37, total_tokens=138,
                       source='provider_reported')


def scenario():
    value = SummaryScenario()
    value.setUp()
    return value


def arguments(case):
    return case.actor, case.project.id, case.stage.id


def capture_large(case, archive, *, size=90000):
    _, source = case.summary_source()
    comments = dict(source.comments_by_id)
    sentence = 'Logs attached. Failure reproduced on build r7. '
    comments['202'] = {**comments['202'], 'body': sentence * (size // len(sentence) + 1)}
    return case.capture_source(archive, replace(source, comments_by_id=comments))


def prepare(case, archive, port, source_key, recipe, budget, *, deadline=None):
    service = SummaryAnalysisService(archive, case.contract, port)
    result = service.prepare(
        *arguments(case), source_key, principal=case.principal(),
        deadline_at=deadline or datetime.now(UTC) + timedelta(seconds=240),
        recipe=recipe, budget=budget,
    )
    assert result.kind == 'ready'
    assert not hasattr(result.attempt, 'request'), 'The parent is not a fake runtime request.'
    return service, result.attempt


def citation_for(payload, quote):
    raw_quote = quote.encode('utf-8')
    for piece in payload['records']:
        offset = piece['text'].encode('utf-8').find(raw_quote)
        if offset >= 0:
            return {
                'record_id': piece['record_id'], 'start_byte': piece['start_byte'] + offset,
                'end_byte': piece['start_byte'] + offset + len(raw_quote), 'quote': quote,
            }
    return None


def fragment_output(input_json, *, overflow=False):
    payload = json.loads(input_json)
    claims = []
    examples = (
        ('what', WHAT, 'Intermittent validation failure'),
        ('current_position', POSITION, 'Fixed'),
        ('verification', VERIFICATION, 'Bob (qa-b), please rerun validation on build r8.'),
        ('next_action', ACTION, 'Bob (qa-b), please rerun validation on build r8.'),
        ('current_position', 'Failure was reproduced on build r7.', 'Failure reproduced on build r7.'),
    )
    for piece in payload['records']:
        for kind, value, quote in examples:
            citation = citation_for({'records': [piece]}, quote)
            if citation is not None:
                claims.append({'kind': kind, 'value': value, 'citations': [citation]})
    if overflow and claims:
        # Many candidate scalar claims are legal; selection cardinality is checked
        # only after complete merge-input admission. Empty fragment outputs are legal.
        citation = claims[0]['citations'][0]
        text = 'Evidence review remains required. ' * 11
        claims = [
            {'kind': 'what', 'value': text + f'Review item {index}.', 'citations': [citation]}
            for index in range(24)
        ]
    return {'plan_digest': payload['plan_digest'], 'fragment_key': payload['fragment_key'],
            'claims': claims}


def claim_id(output, ordinal, claim):
    # Independent frozen wire formula, never a production claim validator call.
    material = {'plan_digest': output['plan_digest'], 'fragment_key': output['fragment_key'],
                'ordinal': ordinal, 'claim': claim}
    return 'claim:' + hashlib.sha256(canonical_bytes(material)).hexdigest()


def expected_outputs(plan, logical_input, *, overflow=False):
    source = json.loads(logical_input)
    current_records = {f'/evidence/{index}' for index, row in enumerate(source['evidence'])
                       if row['capture_id'] == source['target_capture_id']}
    outputs = [fragment_output(part.input_json, overflow=overflow) for part in plan.fragments]
    desired = [('what', WHAT), ('current_position', POSITION),
               ('verification', VERIFICATION), ('next_action', ACTION)]
    selected = []
    for kind, value in desired:
        matches = [claim_id(output, index, claim)
                   for output in outputs for index, claim in enumerate(output['claims'])
                   if claim['kind'] == kind and claim['value'] == value
                   and all(citation['record_id'] in current_records for citation in claim['citations'])]
        if not overflow:
            assert len(matches) == 1, 'Select current-capture evidence without dropping historical claims.'
            selected.append(matches[0])
    return outputs, {'plan_digest': plan.plan_digest, 'selected_claim_ids': selected}


def response_pair(request, content, *, usage=KNOWN_USAGE):
    text = canonical_bytes(content).decode('utf-8')
    digest = hashlib.sha256(text.encode('utf-8')).hexdigest()
    dispatch = TaskDispatch(
        provider='openai-compatible', model='scripted', runtime_version='0.1.1.dev12',
        profile_definition_sha256=request.profile_definition_sha256,
        tool_definition_sha256=None, dispatched=True, uncertainty='dispatched', usage=usage,
        provenance=task_provenance(observed=True),
    )
    common = dict(
        run_id='synthetic-' + request.client_run_key, profile_id=request.profile_id,
        profile_version=request.profile_version, status='succeeded',
        source_input_sha256=request.input_sha256, input_sha256=request.input_sha256,
        effective_input_sha256=request.input_sha256, dispatch=dispatch, error_code=None, retry=None,
    )
    result = TaskRunResult(**common, output_schema_sha256=request.output_schema_sha256,
                           output_sha256=digest, content_json=text, usage=usage)
    snapshot = TaskRunSnapshot(**common, result=TaskResultSummary(
        output_sha256=digest, output_schema_sha256=request.output_schema_sha256, usage=usage,
    ))
    return snapshot, result


def contains(value, expected):
    if value == expected:
        return True
    if isinstance(value, dict):
        return any(contains(item, expected) for item in value.values())
    if isinstance(value, list):
        return any(contains(item, expected) for item in value)
    return False


def persisted_request(root, parent_id, request):
    expected = json.loads(canonical_bytes(request))
    paths = [path for path in root.rglob('request.json') if parent_id in path.parts]
    matches = [path for path in paths if contains(json.loads(path.read_bytes()), expected)]
    assert len(matches) == 1, 'Exact child request must already be durable at external start.'
    return matches[0]


def immutable_files(root, parent_id):
    return {path: path.read_bytes() for path in root.rglob('*.json') if parent_id in path.parts}


def assert_unchanged(files):
    for path, data in files.items():
        assert path.read_bytes() == data


def reopen(archive):
    return type(archive)(archive.project_api, archive.repository_factory, archive.config)


def advance(case, service, attempt, **kwargs):
    return service.advance(*arguments(case), attempt.attempt_id, principal=case.principal(), **kwargs)


def drive(case, service, attempt):
    # Finite test bound, not a new service timeout or a success stub.
    for _ in range(80):
        step = advance(case, service, attempt)
        if step.state == 'accepted':
            return step.accepted
        if step.state == 'unknown' and step.error_code == 'runtime_call_timeout':
            continue
        assert step.state in {'queued', 'running'}, (step.state, step.error_code)
    raise AssertionError('The bounded scripted task sequence did not reach acceptance.')


def receipt_rows(case, archive, attempt):
    # Main-selected content read: current authority remains mandatory, including
    # for incomplete parents. This is not the private original-key recovery path.
    return archive.read_analysis_receipts(*arguments(case), attempt.attempt_id)


class FragmentPort:
    """Only the external task transport is scripted; real business code judges it."""
    def __init__(self, root, *, usage=KNOWN_USAGE, overflow=False, lost_submit=False):
        self.root, self.usage, self.overflow = root, usage, overflow
        self.lost_submit = lost_submit
        self.attempt = None
        self.calls, self.starts, self.results = [], [], {}
        self.after_result = None
        self.pre_start_files = None

    def admission_metadata(self):
        return TaskRunAdmissionMetadata(
            model_identity={'provider': 'openai-compatible', 'model': 'scripted'},
            runtime_version='0.1.1.dev12',
        )

    def planned_outputs(self):
        return expected_outputs(self.attempt.plan, self.attempt.prepared.input_content, overflow=self.overflow)

    def start(self, principal, request, *, timeout=None):
        assert principal == self.attempt.principal
        assert request.deadline_at == self.attempt.deadline_at
        assert len(request.input_json.encode('utf-8')) <= 65536
        assert all(previous.client_run_key != request.client_run_key for previous in self.starts)
        persisted_request(self.root, self.attempt.attempt_id, request)
        self.calls.append(('start', request))
        self.starts.append(request)
        if self.pre_start_files is None:
            self.pre_start_files = immutable_files(self.root, self.attempt.attempt_id)
        if self.lost_submit:
            raise TaskRunError('RUN_UNAVAILABLE', runtime_code='runtime_call_timeout', retry='observe')
        outputs, merge = self.planned_outputs()
        if request.profile_id == FRAGMENT_PROFILE:
            index = [part.client_run_key for part in self.attempt.plan.fragments].index(request.client_run_key)
            assert request.input_json == self.attempt.plan.fragments[index].input_json
            content = outputs[index]
        else:
            assert request.profile_id == MERGE_PROFILE
            assert request.client_run_key == self.attempt.plan.merge_key
            assert len(self.results) == len(self.attempt.plan.fragments)
            supplied = json.loads(request.input_json)
            expected_ids = [claim_id(output, index, claim)
                            for output in outputs for index, claim in enumerate(output['claims'])]
            assert sorted(row['claim_id'] for row in supplied['claims']) == sorted(expected_ids)
            originals = {claim_id(output, index, claim): (output['fragment_key'], claim)
                         for output in outputs for index, claim in enumerate(output['claims'])}
            for retained in supplied['claims']:
                fragment_key, claim = originals[retained['claim_id']]
                snapshot, result = self.results[fragment_key]
                assert retained['fragment_key'] == fragment_key
                assert retained['claim'] == claim
                assert retained['run_id'] == snapshot.run_id == result.run_id
                assert retained['request_input_sha256'] == result.source_input_sha256
                assert retained['result_output_sha256'] == result.output_sha256
            content = merge
        pair = response_pair(request, content, usage=self.usage)
        self.results[request.client_run_key] = pair
        return pair[0]

    def lookup(self, principal, request, *, timeout=None):
        self.calls.append(('lookup', request))
        pair = self.results.get(request.client_run_key)
        return None if pair is None else pair[0]

    def get(self, principal, request, run_id, *, timeout=None):
        self.calls.append(('get', request))
        snapshot = self.results[request.client_run_key][0]
        assert snapshot.run_id == run_id
        return snapshot

    def result(self, principal, request, run_id, *, timeout=None):
        self.calls.append(('result', request))
        result = self.results[request.client_run_key][1]
        assert result.run_id == run_id
        if self.after_result is not None:
            callback, self.after_result = self.after_result, None
            callback()
        return result

    def cancel(self, principal, run_id, *, timeout=None):
        self.calls.append(('cancel', run_id))
        return TaskRunCancellation(run_id=run_id, canceled=False)
