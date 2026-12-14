"""Draft FRAG06 corruption oracles: real acceptance, storage-SPI faults, real readers."""
from contextlib import contextmanager
from copy import deepcopy
import hashlib
import json

import pytest

from project_management.app.domain.capture_values import canonical_bytes
from project_management.app.domain.captures import ArchiveError
from project_management.app.domain.report_contracts import ReportSelection, ReportSourceError
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.services.report_sources import ReportSourceReader
from project_management.tests.summary_fragment_support import (
    POSITION, FragmentPort, arguments, capture_large, claim_id, drive, prepare, reopen, scenario,
)


NAMESPACES = ('bootstrap', 'captures', 'source_resolution', 'analysis_attempts',
              'accepted_summaries', 'analysis_adoptions', 'report_publications', 'history_imports')
FAULTS = ('candidate-rehashed', 'child-request-identity', 'child-result-identity',
          'missing-child-receipt', 'detached-child-receipt', 'merge-selection-rehashed', 'plan-span-mismatch')


def as_json(value):
    return json.loads(canonical_bytes(value))


def replace_values(value, rules, counts):
    """Operate on known durable leaf values, including JSON strings, not event suffixes."""
    for label, original, changed in rules:
        if value == original:
            counts[label] = counts.get(label, 0) + 1
            return deepcopy(changed)
    if isinstance(value, dict):
        return {key: replace_values(item, rules, counts) for key, item in value.items()}
    if isinstance(value, list):
        return [replace_values(item, rules, counts) for item in value]
    if isinstance(value, str) and value.startswith(('{', '[')):
        try:
            nested = json.loads(value)
        except ValueError:
            return value
        changed = replace_values(nested, rules, counts)
        return value if changed == nested else canonical_bytes(changed).decode('utf-8')
    return value


def contains_value(raw, expected):
    counts = {}
    replace_values(json.loads(raw), [('probe', expected, expected)], counts)
    return bool(counts)


def committed_inventory(repository):
    head = repository.head()
    paths = {path for namespace in NAMESPACES for path in repository.list_files(namespace, head)}
    return head, {path: repository.read_file(path, head) for path in sorted(paths)}


class ReadFault:
    def __init__(self):
        self.armed = False
        self.rules = []
        self.missing = set()
        self.only_paths = None
        self.reads = []
        self.hits = []

    def apply(self, path, commit, raw):
        self.reads.append((path, commit, hashlib.sha256(raw).hexdigest()))
        if not self.armed or not path.startswith(('analysis_attempts/', 'accepted_summaries/')):
            return raw
        if path in self.missing:
            self.hits.append((path, commit, 'missing', hashlib.sha256(raw).hexdigest()))
            raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
        if self.only_paths is not None and path not in self.only_paths:
            return raw
        counts = {}
        changed = replace_values(json.loads(raw), self.rules, counts)
        if not counts:
            return raw
        altered = canonical_bytes(changed)
        assert altered != raw, 'A mutation witness must change bytes, not merely locate a value.'
        self.hits.append((path, commit, counts, hashlib.sha256(altered).hexdigest()))
        return altered


class FaultRepository:
    """Delegating storage adapter; no acceptance, authority or reader methods are replaced."""
    def __init__(self, repository, fault):
        self.repository, self.fault = repository, fault

    def __getattr__(self, name):
        return getattr(self.repository, name)

    @contextmanager
    def open_read_view(self):
        with self.repository.open_read_view() as view:
            yield type(self)(view, self.fault)

    def read_file(self, path, commit='main'):
        return self.fault.apply(path, commit, self.repository.read_file(path, commit))

    def read_files(self, requests):
        requests = tuple(requests)
        contents = self.repository.read_files(requests)
        return tuple(self.fault.apply(item.path, item.commit_id, raw)
                     for item, raw in zip(requests, contents, strict=True))


class FaultFactory:
    def __init__(self, original, fault):
        self.original, self.fault = original, fault

    def open(self, *args, **kwargs):
        return FaultRepository(self.original.open(*args, **kwargs), self.fault)


def rules_for(fault_name, attempt, accepted, port, committed):
    fault = ReadFault()
    first, second = accepted.child_receipts[:2]
    result_record = as_json(first.result)
    # The exact result must have its own durable child-journal binding. No guessed
    # receipt filename or requirement that the public accepted DTO is stored whole.
    settled_paths = {path for path, raw in committed.items()
                     if path.startswith(f'analysis_attempts/{attempt.attempt_id}/')
                     and contains_value(raw, result_record)}
    assert settled_paths, 'A real settled child result needs a durable journal read seam.'
    if fault_name == 'candidate-rehashed':
        candidate = deepcopy(accepted.candidate)
        candidate['what'] = 'This altered statement was not selected by the recorded merge.'
        digest = hashlib.sha256(canonical_bytes(candidate)).hexdigest()
        assert digest != accepted.projection_sha256 != accepted.merge_result.output_sha256
        fault.rules = [('candidate', accepted.candidate, candidate),
                       ('projection-hash', accepted.projection_sha256, digest)]
    elif fault_name == 'child-request-identity':
        request = as_json(first.request)
        altered = {**request, 'client_run_key': '00000000-0000-4000-8000-000000000099'}
        assert altered['client_run_key'] != request['client_run_key']
        fault.rules = [('request', request, altered)]
    elif fault_name == 'child-result-identity':
        altered = {**result_record, 'run_id': 'synthetic-foreign-settlement'}
        assert altered['run_id'] != result_record['run_id']
        fault.rules = [('result', result_record, altered)]
    elif fault_name == 'missing-child-receipt':
        fault.missing = settled_paths
    elif fault_name == 'detached-child-receipt':
        # Substitute genuine OTHER child facts only at the original child's journal
        # locations; the original plan/request/accepted binding stays authoritative.
        fault.only_paths = settled_paths
        fault.rules = [('other-result', result_record, as_json(second.result)),
                       ('other-snapshot', as_json(first.snapshot), as_json(second.snapshot))]
    elif fault_name == 'merge-selection-rehashed':
        outputs, original = port.planned_outputs()
        old_position = [claim_id(output, index, claim) for output in outputs
                        for index, claim in enumerate(output['claims'])
                        if claim['kind'] == 'current_position' and claim['value'] == POSITION]
        alternatives = [claim_id(output, index, claim) for output in outputs
                        for index, claim in enumerate(output['claims'])
                        if claim['kind'] == 'current_position' and claim['value'] != POSITION]
        assert len(old_position) == 1 and alternatives
        changed = {**original, 'selected_claim_ids': [alternatives[0] if key == old_position[0] else key
                                                    for key in original['selected_claim_ids']]}
        text = canonical_bytes(changed).decode('utf-8')
        digest = hashlib.sha256(text.encode()).hexdigest()
        assert json.loads(accepted.merge_result.content_json) == original
        assert digest != accepted.merge_result.output_sha256
        fault.rules = [('merge-selection', accepted.merge_result.content_json, text),
                       ('merge-output-hash', accepted.merge_result.output_sha256, digest)]
    else:
        assert fault_name == 'plan-span-mismatch'
        part = next(part for part in attempt.plan.fragments
                    if any(piece['record_id'] == '/evidence/1' and len(piece['text']) > 100
                           for piece in json.loads(part.input_json)['records']))
        value = json.loads(part.input_json)
        changed = deepcopy(value)
        piece = next(piece for piece in changed['records']
                     if piece['record_id'] == '/evidence/1' and len(piece['text']) > 100)
        piece['text'] = piece['text'][:-1]
        piece['end_byte'] -= 1
        piece['piece_sha256'] = hashlib.sha256(piece['text'].encode()).hexdigest()
        # Rehash the local payload, but keep original whole-record hash/input/plan
        # binding: one missing original byte is not repaired by a fresh local hash.
        digest = hashlib.sha256(canonical_bytes(changed)).hexdigest()
        fault.rules = [('span-input', value, changed), ('fragment-input-hash', part.input_sha256, digest)]
    # Prove the planned fault reaches actual persisted leaves before arming readers.
    probes = []
    for path, raw in committed.items():
        if not path.startswith(('analysis_attempts/', 'accepted_summaries/')):
            continue
        if fault.only_paths is not None and path not in fault.only_paths:
            continue
        counts = {}
        replace_values(json.loads(raw), fault.rules, counts)
        if counts or path in fault.missing:
            probes.append(path)
    assert probes, 'No durable mutation target: resolve the storage contract, not the assertion.'
    return fault, set(probes)


@pytest.mark.parametrize('reader_kind', ['review', 'report'])
@pytest.mark.parametrize('fault_name', FAULTS)
@pytest.mark.xfail(reason='W5.FRAG-06: real accepted fragment material must be reconstructed by guarded readers')
def test_guarded_reader_rejects_corrupted_real_fragment_acceptance_without_mutation(reader_kind, fault_name):
    from project_management.app.api.ai_profiles import load_fragment_recipe
    from project_management.app.domain.summary_fragment_contracts import FragmentBudget

    case = scenario()
    with case.archive_service() as (root, archive):
        key = capture_large(case, archive)
        port = FragmentPort(root)
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(),
                                   FragmentBudget(max_starts=17, max_total_tokens=None))
        port.attempt = attempt
        accepted = drive(case, service, attempt)
        assert accepted.revision == 1 and len(accepted.child_receipts) >= 2
        repository = archive._read_repository(*arguments(case))
        original_head, committed = committed_inventory(repository)
        fault, target_paths = rules_for(fault_name, attempt, accepted, port, committed)
        guarded = type(archive)(archive.project_api, FaultFactory(archive.repository_factory, fault), archive.config)

        def read():
            if reader_kind == 'review':
                return guarded.read_analysis_review(*arguments(case), accepted.summary_id)
            return ReportSourceReader(guarded, case.contract).read(
                *arguments(case), ReportSelection(attempt.prepared.target_capture_id, purpose='standup'),
            )

        clean = read()
        if reader_kind == 'review':
            assert clean.candidate == accepted.candidate and clean.trust_level == 'system_validated'
        else:
            assert clean.rows[0].summary_ref.summary_id == accepted.summary_id
            assert clean.rows[0].what == accepted.candidate['what']
        observed_paths = {path for path, _, _ in fault.reads}
        assert target_paths & observed_paths, 'The real reader must consume a bound fault target.'
        calls = list(port.calls)
        runtime_facts = canonical_bytes(port.results)
        fault.reads.clear()
        fault.armed = True
        with pytest.raises((AnalysisError, ArchiveError) if reader_kind == 'review' else ReportSourceError) as denied:
            read()
        if reader_kind == 'report':
            assert denied.value.code == 'REPORT_SOURCE_CHANGED'
        assert fault.hits, 'A missing-method or unrelated refusal cannot satisfy this corruption oracle.'
        assert {hit[0] for hit in fault.hits} <= target_paths
        assert port.calls == calls
        # The fault adapter never writes. Original Git objects, head, acceptance and
        # editorial/adoption watermarks must still be readable through a clean reopen.
        assert committed_inventory(repository) == (original_head, committed)
        restored = reopen(archive)
        history = restored._analysis_accepted_history(repository, key)
        assert len(history) == 1 and history[0][0] == accepted
        assert not repository.list_files('analysis_adoptions')
        assert not repository.list_files('report_publications')
        assert restored.read_analysis_review(*arguments(case), accepted.summary_id).candidate == accepted.candidate
        assert port.calls == calls
        assert canonical_bytes(port.results) == runtime_facts
