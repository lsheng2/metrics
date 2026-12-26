"""Exact retained pairs govern narrative reuse, not current defaults or recipe names."""
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid5
import json

import pytest

from project_management.app.api.ai_profiles import load_fragment_recipe
from project_management.app.domain.ai_profiles import CURRENT_PROFILE_VERSIONS
from project_management.app.domain.capture_values import canonical_bytes, content_hash, decode_json
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_delta import build_analysis_input
from project_management.app.domain.summary_fragment_claims import assemble_summary_projection, validate_fragment_claims
from project_management.app.domain.summary_fragment_contracts import (
    FragmentAcceptedSummary, FragmentAnalysisAttempt, FragmentBudget, FragmentReceipt, RECIPE,
)
from project_management.app.domain.summary_fragment_plan import build_fragment_plan
from project_management.services.summary_fragment_records import attempt_payload, child_request, run_prefix
from project_management.tests.summary_fragment_support import (
    ACTION, POSITION, VERIFICATION, WHAT, FRAGMENT_PROFILE, FragmentPort, arguments, assert_unchanged,
    claim_id, drive, fragment_output, immutable_files, prepare, scenario,
)
from project_management.tests.test_fragment_attempt_listing_reuse import inventory


@contextmanager
def adopted_primary(monkeypatch, version):
    case = scenario()
    monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, FRAGMENT_PROFILE, version)
    with case.archive_service() as (root, archive):
        key = case.capture_source(archive)
        port = FragmentPort(root)
        service, attempt = prepare(case, archive, port, key, load_fragment_recipe(), FragmentBudget())
        port.attempt = attempt
        accepted = drive(case, service, attempt)
        # Synthetic user adoption through the real ownership/revision boundary.
        archive.adopt_analysis(*arguments(case), accepted.summary_id,
                               expected_revision=accepted.revision,
                               expected_content_sha256=content_hash(accepted.candidate))
        repo = archive._read_repository(*arguments(case))
        yield case, root, archive, repo, key, attempt, accepted


@pytest.mark.parametrize('prior,current,fresh_capture', [
    ('1', '2', True), ('2', '1', True), ('1', '2', False), ('2', '2', True),
])
def test_primary_baseline_selection_uses_exact_pair_without_resetting_revision(
        monkeypatch, prior, current, fresh_capture):
    """Catches cross-pair promotion, history reset and nonce-based same-input replacement."""
    with adopted_primary(monkeypatch, prior) as (case, root, archive, repo, key, old, accepted):
        retained = immutable_files(root, old.attempt_id)
        old_plan = old.plan.canonical_json
        monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, FRAGMENT_PROFILE, current)
        assert archive.read_analysis_review(*arguments(case), accepted.summary_id).summary_id == accepted.summary_id
        if fresh_capture:
            assert case.capture_source(archive) == key
        before, head = inventory(root), repo.head()
        port = FragmentPort(root)
        if not fresh_capture and prior != current:
            with pytest.raises(AnalysisError) as denied:
                prepare(case, archive, port, key, load_fragment_recipe(), FragmentBudget())
            assert denied.value.code == 'ANALYSIS_CONTRACT_INVALID'
            assert repo.head() == head and inventory(root) == before
        else:
            _, new = prepare(case, archive, port, key, load_fragment_recipe(), FragmentBudget())
            logical = json.loads(new.prepared.input_content)
            assert new.prepared.expected_revision == accepted.revision == 1
            if prior == current:
                assert new.prepared.base_summary_id == accepted.summary_id
                assert logical['baseline']['text'] == canonical_bytes(accepted.candidate).decode()
            else:
                assert new.prepared.base_summary_id is None
                assert logical['baseline'] == {'summary_id': None, 'accepted_revision': 0,
                                               'capture_id': None, 'text': None}
                assert {row['capture_id'] for row in logical['evidence']} == {
                    old.prepared.target_capture_id, new.prepared.target_capture_id,
                }
            assert len(archive._analysis_accepted_history(repo, key)) == 1
        assert port.calls == [] and old.plan.canonical_json == old_plan
        assert_unchanged(retained)


class CurrentEvidencePort(FragmentPort):
    """Choose actual current evidence for output; original request bytes stay untouched."""
    def planned_outputs(self):
        logical = json.loads(self.attempt.prepared.input_content)
        current = {f'/evidence/{i}' for i, row in enumerate(logical['evidence'])
                   if row['capture_id'] == logical['target_capture_id']}
        outputs = []
        for part in self.attempt.plan.fragments:
            payload = json.loads(part.input_json)
            payload['records'] = [row for row in payload['records'] if row['record_id'] in current]
            outputs.append(fragment_output(canonical_bytes(payload).decode()))
        selected = []
        for kind, value in [('what', WHAT), ('current_position', POSITION),
                            ('verification', VERIFICATION), ('next_action', ACTION)]:
            matches = [claim_id(output, i, claim) for output in outputs for i, claim in enumerate(output['claims'])
                       if claim['kind'] == kind and claim['value'] == value]
            assert len(matches) == 1
            selected.append(matches[0])
        return outputs, {'plan_digest': self.attempt.plan.plan_digest, 'selected_claim_ids': selected}


def retain_candidate_with_supplied_baseline(case, root, archive, key, baseline):
    """Inject a self-consistent historical fixture; no baseline/replay validator is mocked.

    Intent, dispatch and acceptance are deliberately raw fixture writes. Public
    observation/receipt APIs still validate every scripted child result. This
    bypasses *admission* only to test whether historical readers enforce the rule.
    """
    recipe, deadline, budget = load_fragment_recipe(), datetime.now(UTC) + timedelta(seconds=240), FragmentBudget()
    with archive._analysis_repository(*arguments(case), observation=True) as repo:
        chain, snapshots = archive._analysis_source(repo, key)
        prepared = build_analysis_input(case.project.id, repo.stage, key, chain, snapshots,
                                        RECIPE, baseline, expected_revision=baseline.revision)
        attempt_id = str(uuid5(UUID(case.stage.id), prepared.input_hash))
        plan = build_fragment_plan(prepared.input_content, recipe=recipe, parent_key=attempt_id,
                                   principal=case.principal(), deadline_at=deadline)
        attempt = FragmentAnalysisAttempt(attempt_id, case.project.id, case.stage.id, key,
                                          case.principal(), prepared, plan, deadline, budget)
        prefix = f'analysis_attempts/{attempt_id}'
        archive._append_fragment(repo, attempt_id, 'intent', attempt_payload(attempt), prefix + '/intent.json')
        intent = archive._analysis_envelope(repo, prefix + '/intent.json', 'intent')
    port, receipts = CurrentEvidencePort(root), []
    port.attempt = attempt
    for index in range(len(plan.fragments) + 1):
        request = child_request(attempt, index, tuple(receipts))
        with archive._analysis_repository(*arguments(case), observation=True) as repo:
            archive._append_fragment(repo, attempt_id, 'fragment_request',
                                     {'intent_hash': content_hash(intent), 'request': request},
                                     run_prefix(attempt, request.client_run_key) + '/request.json')
        snapshot = port.start(case.principal(), request)
        archive.record_fragment_observation(*arguments(case), attempt_id, case.principal(), request, snapshot)
        result = port.result(case.principal(), request, snapshot.run_id)
        archive.record_fragment_receipt(*arguments(case), attempt_id, case.principal(), request, snapshot, result)
        receipts.append(FragmentReceipt(request, snapshot, result))
    claims = tuple(claim for receipt in receipts[:-1] for claim in validate_fragment_claims(
        plan, receipt.request.client_run_key, decode_json(receipt.result.content_json.encode())))
    projection = assemble_summary_projection(plan, claims, decode_json(receipts[-1].result.content_json.encode()))
    candidate = FragmentAcceptedSummary(
        str(uuid5(UUID(attempt_id), 'accepted')), baseline.revision + 1, prepared.target_capture_id,
        prepared.source_hash, prepared.input_hash, plan.plan_digest, projection.candidate,
        projection.projection_sha256, projection.projection_schema_sha256, projection.inherited_lineage,
        tuple(receipts[:-1]), receipts[-1].result,
    )
    with archive._analysis_repository(*arguments(case), observation=True) as repo:
        key_hash = content_hash(key)
        envelope = archive._analysis_event(attempt_id, 'accepted', {'summary': candidate})
        envelope.update(schema_version=3, source_key_hash=key_hash, revision=candidate.revision)
        path = f'accepted_summaries/{key_hash}/{candidate.revision:08d}.json'
        record_id = str(uuid5(UUID(case.stage.id), f'accepted:{key_hash}:{candidate.revision:08d}'))
        archive._commit_analysis_event(repo, record_id, 'accepted_summaries', path, envelope)
    return attempt, candidate, port


@pytest.mark.parametrize('prior,consumer', [('1', '2'), ('2', '1'), ('1', '1'), ('2', '2')])
def test_retained_reader_rejects_self_consistent_other_pair_but_reads_exact_history(monkeypatch, prior, consumer):
    """Catches a writer-only fix: historical acceptance must reject the same illegal reuse."""
    with adopted_primary(monkeypatch, prior) as (case, root, archive, repo, key, old, accepted):
        assert case.capture_source(archive) == key
        retained = immutable_files(root, old.attempt_id)
        monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, FRAGMENT_PROFILE, consumer)
        attempt, candidate, port = retain_candidate_with_supplied_baseline(case, root, archive, key, accepted)
        assert attempt.prepared.base_summary_id == accepted.summary_id
        assert attempt.prepared.expected_revision == accepted.revision == 1 and candidate.revision == 2
        assert len(archive._analysis_accepted_history(repo, key)) == 2
        # Reading history must use its own pair, never whichever default is current.
        monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, FRAGMENT_PROFILE, '2' if consumer == '1' else '1')
        before, head, calls = inventory(root), repo.head(), list(port.calls)
        assert archive.read_analysis_review(*arguments(case), accepted.summary_id).summary_id == accepted.summary_id
        if prior != consumer:
            with pytest.raises(AnalysisError) as denied:
                archive.read_analysis_review(*arguments(case), candidate.summary_id)
            assert denied.value.code == 'ANALYSIS_RESULT_INVALID'
        else:
            review = archive.read_analysis_review(*arguments(case), candidate.summary_id)
            assert review.summary_id == candidate.summary_id and review.revision == 2
        assert inventory(root) == before and repo.head() == head and port.calls == calls
        assert_unchanged(retained)
