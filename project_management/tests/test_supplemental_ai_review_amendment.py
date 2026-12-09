"""R2/R3 and retained-authority amendments; no edits to the frozen nineteen."""

from contextlib import contextmanager
from dataclasses import replace
import json
import uuid

import pytest

from project_management.app.api import ProjectError
from project_management.app.api.summary_analysis import SummaryAnalysisService, AnalysisError
from project_management.app.domain.capture_values import canonical_bytes, content_hash
from project_management.tests.provider_list_capture_proposal_support import SummaryPort
from project_management.tests.supplemental_ai_amendment_support import implemented_contract, replay, unselected
from project_management.tests.supplemental_ai_proposal_support import (
    advance, capture_example, consent, prepare, revoke_use, source,  # noqa: F401
)
from project_management.tests.supplemental_ai_schema_support import baseline_contract


pytestmark = pytest.mark.django_db(transaction=True)


def service(example, contract):
    # Output cites primary fields ONLY; input still contains supplemental bytes.
    port = SummaryPort(contract)
    return SummaryAnalysisService(example.scenario.pipeline_value.archive, contract, port,
                                  supplemental_inputs=example.authority), port


@pytest.mark.xfail(reason='R2 uncited input dependency still forbids editorial purpose', strict=False)
def test_uncited_retained_supplement_cannot_enter_persistent_report(source):
    contract = implemented_contract()
    from project_management.app.api.reports import ReportDraftService, ReportError, ReportRenderer, ReportSelection
    from project_management.services.report_sources import ReportSourceReader
    from project_management.tests.report_render_fixtures import daily_template

    example = capture_example(source)
    analysis, port = service(example, contract)
    prepared = prepare(example, analysis, consent(example, contract))
    assert 'EXACT DEPENDENCY BODY' in prepared.attempt.request.input_json
    accepted = advance(example, analysis, prepared).accepted
    assert accepted and accepted.candidate['evidence'] == ['fields']
    s = example.scenario
    archive = s.pipeline_value.archive
    drafts = ReportDraftService(archive, ReportSourceReader(archive, contract), ReportRenderer())
    before = s.inventory()
    with pytest.raises(ReportError) as denied:
        drafts.create(s.actor, s.project.id, s.stage.id, command_id=str(uuid.uuid4()),
                      selection=ReportSelection(example.receipt.capture_id), template=daily_template())
    assert denied.value.code == 'REPORT_SUPPLEMENTAL_USE_UNSUPPORTED'
    assert s.inventory() == before
    assert len([c for c in port.calls if c[0] == 'start']) == 1


@pytest.mark.xfail(reason='R2 revocation is current eligibility, not permanent archive poison', strict=False)
def test_revoked_uncited_history_allows_independent_clean_summary(source):
    contract = implemented_contract()
    example = capture_example(source)
    analysis, port = service(example, contract)
    use = consent(example, contract)
    original = prepare(example, analysis, use)
    old = advance(example, analysis, original).accepted
    assert old is not None
    revoke_use(example, use)
    s = example.scenario
    archive = s.pipeline_value.archive
    with pytest.raises(ProjectError) as denied:
        archive.read_analysis_review(s.actor, s.project.id, s.stage.id, old.summary_id)
    assert denied.value.code == 'INPUT_MODEL_USE_REVOKED'
    clean = unselected(example, analysis)
    assert clean.kind == 'ready'
    value = json.loads(clean.attempt.request.input_json)
    assert value['supplemental'] == [] and value['baseline']['summary_id'] is None
    assert 'EXACT DEPENDENCY BODY' not in clean.attempt.request.input_json
    accepted = advance(example, analysis, clean).accepted
    assert accepted.revision == old.revision + 1
    assert accepted.target_capture_id == old.target_capture_id
    assert archive.read_analysis_review(
        s.actor, s.project.id, s.stage.id, accepted.summary_id,
    ).trust_level == 'system_validated'
    assert unselected(example, analysis).accepted.summary_id == accepted.summary_id
    with pytest.raises(ProjectError):
        archive.read_analysis_review(s.actor, s.project.id, s.stage.id, old.summary_id)
    assert len([c for c in port.calls if c[0] == 'start']) == 2


@pytest.mark.parametrize('transition', ['v3-to-v4', 'same-v4-selection'])
@pytest.mark.xfail(reason='R3 same-capture semantic revision and exact replay absent', strict=False)
def test_same_capture_semantic_revision_is_readable_replayable_and_idempotent(source, monkeypatch, transition):
    contract = implemented_contract()
    from project_management.app.api.ai_profiles import CURRENT_PROFILE_VERSIONS

    example = capture_example(source)
    previous_contract = baseline_contract() if transition == 'v3-to-v4' else contract
    # Real migration setup: create through the old configuration, not a fake acceptance.
    monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, 'metrics.project_summary', previous_contract.profile.version)
    before_service, before_port = service(example, previous_contract)
    first = unselected(example, before_service)
    before = advance(example, before_service, first).accepted
    assert before is not None
    monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, 'metrics.project_summary', '4')
    next_service, next_port = service(example, contract)
    use = consent(example, contract) if transition == 'same-v4-selection' else None
    second = prepare(example, next_service, use) if use else unselected(example, next_service)
    assert second.kind == 'ready' and second.attempt.attempt_id != first.attempt.attempt_id
    assert second.attempt.prepared.target_capture_id == first.attempt.prepared.target_capture_id
    after = advance(example, next_service, second).accepted
    assert after.revision == before.revision + 1 and after.input_hash != before.input_hash
    assert after.target_capture_id == before.target_capture_id
    s = example.scenario
    archive = s.pipeline_value.archive
    for accepted in (before, after):
        assert archive.read_analysis_review(
            s.actor, s.project.id, s.stage.id, accepted.summary_id,
        ).trust_level == 'system_validated'
    inventory = s.inventory()
    assert replay(example, first, before_port, contract).summary_id == before.summary_id
    assert replay(example, second, next_port, contract).summary_id == after.summary_id
    repeat = prepare(example, next_service, use) if use else unselected(example, next_service)
    assert repeat.kind == 'no_work' and repeat.accepted.summary_id == after.summary_id
    assert s.inventory() == inventory
    assert first.attempt.request.profile_version == ('3' if transition == 'v3-to-v4' else '4')
    assert second.attempt.request.profile_version == '4'


@pytest.mark.parametrize('mutation', ['target-999', 'snapshot-hash', 'model-binding'])
@pytest.mark.xfail(reason='G3 retained resolution, not pure not-parent predicate', strict=False)
def test_rehashed_input_is_compared_to_real_grant_and_retained_snapshot(source, mutation):
    from project_management.services.summary_supplemental import verify_retained_supplemental_input

    contract = implemented_contract()
    example = capture_example(source)
    analysis, port = service(example, contract)
    prepared = prepare(example, analysis, consent(example, contract)).attempt.prepared
    s = example.scenario
    args = (s.pipeline_value.archive, example.authority, s.actor, s.project.id, s.stage.id)
    model = {'provider': 'typed-test-port', 'model': 'scripted'}
    assert verify_retained_supplemental_input(*args, prepared, model_identity=model) is None
    value = json.loads(prepared.input_content)
    row = value['supplemental'][0]
    if mutation == 'target-999':
        row['source_key']['stable_id'] = '999'  # Valid non-parent identity; not the retained201.
    elif mutation == 'snapshot-hash':
        row['snapshot_sha256'] = 'f' * 64
    else:
        row['model_name'] = 'another-model'
    forged = replace(prepared, input_content=canonical_bytes(value).decode(), input_hash=content_hash(value))
    # Rebuild a self-consistent envelope and UUID, eliminating cheap hash/ID rejection.
    request = contract.make_request(forged, str(uuid.uuid5(uuid.UUID(s.stage.id), forged.input_hash)),
                                    unselected_deadline())
    contract.validate_request(request)
    with pytest.raises((ProjectError, AnalysisError)) as denied:
        verify_retained_supplemental_input(*args, forged, model_identity=model)
    assert denied.value.code in {
        'INPUT_MODEL_USE_SCOPE_MISMATCH', 'INPUT_GRANT_SCOPE_MISMATCH',
        'ANALYSIS_EVIDENCE_INVALID', 'ANALYSIS_SOURCE_CHANGED',
    }
    assert port.calls == []


def unselected_deadline():
    from datetime import UTC, datetime, timedelta
    return datetime.now(UTC) + timedelta(seconds=240)


@pytest.mark.xfail(reason='R2 Project authority lock must include durable Git claim', strict=False)
def test_dispatch_claim_occurs_inside_the_same_project_authority_boundary(source, monkeypatch):
    contract = implemented_contract()
    from project_management.services.input_grants import SupplementalInputService
    from project_management.services.summary_journal import SummaryJournal

    example = capture_example(source)
    analysis, port = service(example, contract)
    prepared = prepare(example, analysis, consent(example, contract))
    boundary = SupplementalInputService._authority_boundary
    require_use = SupplementalInputService.require_current_summary_use
    append = SummaryJournal._append_analysis
    held, checked, claimed = [], [], []

    @contextmanager
    def observed_boundary(self, actor, project_id):
        with boundary(self, actor, project_id):
            held.append((str(project_id), object()))
            try:
                yield
            finally:
                held.pop()

    def observed_current(self, *args, **kwargs):
        result = require_use(self, *args, **kwargs)
        # Ordinary read checks may finish independently; only an enclosing live
        # boundary can qualify the later claim. Track its identity, not a boolean.
        if held and held[0][0] == str(example.scenario.project.id):
            checked.append(held[0][1])
        return result

    def observed_append(self, repository, attempt_id, event, *args, **kwargs):
        if event == 'dispatch':
            assert held and held[0][0] == str(example.scenario.project.id)
            assert held[0][1] in checked, 'Current-use check and Git claim used different transactions'
            claimed.append(attempt_id)
        return append(self, repository, attempt_id, event, *args, **kwargs)

    monkeypatch.setattr(SupplementalInputService, '_authority_boundary', observed_boundary)
    monkeypatch.setattr(SupplementalInputService, 'require_current_summary_use', observed_current)
    monkeypatch.setattr(SummaryJournal, '_append_analysis', observed_append)
    assert advance(example, analysis, prepared).state == 'accepted'
    assert claimed == [prepared.attempt.attempt_id] and not held
    assert len([c for c in port.calls if c[0] == 'start']) == 1
