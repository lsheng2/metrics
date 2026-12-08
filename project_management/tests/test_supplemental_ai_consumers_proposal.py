"""Frozen INPUT-G L1 oracles. Missing public interfaces fail before capture."""

from datetime import UTC, datetime, timedelta
import json

import pytest

from project_management.app.api import ProjectActor, ProjectError
from project_management.app.api.summary_analysis import AnalysisError
from project_management.app.domain.capture_values import canonical_bytes, content_hash
from project_management.tests.supplemental_ai_proposal_support import (
    advance, analysis, capture_example, consent, execution_contract, prepare,
    revision, revoke_use, source,  # noqa: F401
)


pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.xfail(reason='INPUT-G-1 explicit summary-use authority absent', strict=False)
def test_collection_grant_alone_denies_model_input_and_explicit_use_is_revocable(source):
    contract = execution_contract()
    from project_management.app.api.supplemental_inputs import SummaryUseSelection

    example = capture_example(source)
    s = example.scenario
    service, port = analysis(example, contract)
    with pytest.raises(ProjectError) as denied:
        service.prepare(
            s.actor, s.project.id, s.stage.id, s.key(s.stage, '101'),
            principal=s.principal_value(), deadline_at=datetime.now(UTC) + timedelta(seconds=240),
            supplemental_uses=(SummaryUseSelection(example.grant.grant_id, 1, example.receipt.capture_id),),
        )
    assert denied.value.code == 'INPUT_MODEL_USE_REQUIRED'
    assert port.calls == []
    use = consent(example, contract)
    assert (use.state, use.grant_id, use.grant_revision) == ('active', example.grant.grant_id, 1)
    revoked = revoke_use(example, use)
    assert revoked.state == 'revoked' and revoked.revision == use.revision + 1
    with pytest.raises(ProjectError) as denied:
        prepare(example, service, use)
    assert denied.value.code == 'INPUT_MODEL_USE_REVOKED'
    assert port.calls == []
    assert example.authority.read_dependency(
        s.actor, s.project.id, s.stage.id, example.receipt.capture_id,
        grant_id=example.grant.grant_id, expected_revision=example.grant.revision,
    ).snapshot == example.dependency.snapshot


@pytest.mark.xfail(reason='INPUT-G-2 authorized supplemental summary producer absent', strict=False)
def test_authorized_retained_text_reaches_request_and_real_acceptance_not_membership(source):
    contract = execution_contract()
    example = capture_example(source)
    use = consent(example, contract)
    service, port = analysis(example, contract)
    prepared = prepare(example, service, use)
    assert prepared.kind == 'ready'
    value = json.loads(prepared.attempt.request.input_json)
    row = value['supplemental'][0]
    assert row['grant_id'] == example.grant.grant_id and row['use_id'] == use.use_id
    assert row['snapshot_sha256'] == content_hash(example.dependency.snapshot)
    evidence = next(item for item in value['evidence'] if item['ref_id'].startswith('supplemental:'))
    assert evidence['value'] == example.dependency.snapshot.facts
    assert evidence['value']['description'] == 'EXACT DEPENDENCY BODY'
    assert value['binding']['stable_id'] == '101'
    assert prepared.attempt.request.profile_version == '4'
    step = advance(example, service, prepared)
    assert step.state == 'accepted' and step.accepted is not None
    assert len([call for call in port.calls if call[0] == 'start']) == 1
    s = example.scenario
    review = s.pipeline_value.archive.read_analysis_review(
        s.actor, s.project.id, s.stage.id, step.accepted.summary_id,
    )
    assert review.trust_level == 'system_validated'
    assert any(item['ref_id'] == evidence['ref_id'] for item in review.evidence)
    assert [item.stable_id for item in s.population(s.stage).identities] == ['101']


@pytest.mark.parametrize('fence', ['before-dispatch', 'during-result', 'source-revoked'])
@pytest.mark.xfail(reason='INPUT-G-4 dispatch and acceptance authority fence absent', strict=False)
def test_revocation_fences_dispatch_and_acceptance_without_claiming_recall(source, fence):
    contract = execution_contract()
    example = capture_example(source)
    use = consent(example, contract)
    service, port = analysis(example, contract)
    prepared = prepare(example, service, use)
    if fence == 'during-result':
        port.on_result = lambda: revoke_use(example, use)
    elif fence == 'source-revoked':
        s = example.scenario
        example.authority.revoke(
            s.actor, s.project.id, example.grant.grant_id, request_id='g-source-revoke',
            expected_revision=example.grant.revision, expected_project_revision=revision(s),
        )
    else:
        revoke_use(example, use)
    with pytest.raises(ProjectError) as denied:
        advance(example, service, prepared)
    assert denied.value.code == ('INPUT_GRANT_REVOKED' if fence == 'source-revoked'
                                  else 'INPUT_MODEL_USE_REVOKED')
    starts = [call for call in port.calls if call[0] == 'start']
    assert len(starts) == (1 if fence == 'during-result' else 0)


@pytest.mark.xfail(reason='INPUT-G-4 revoked unknown dispatch cannot be resubmitted', strict=False)
def test_unknown_after_dispatch_stays_original_key_observation_not_cancellation_proof(source):
    contract = execution_contract()
    example = capture_example(source)
    use = consent(example, contract)
    service, port = analysis(example, contract)
    port.force_unknown = True
    prepared = prepare(example, service, use)
    request = prepared.attempt.request
    assert advance(example, service, prepared).state == 'unknown'
    revoke_use(example, use)
    step = advance(example, service, prepared)
    assert step.state == 'unknown' and step.accepted is None
    assert len([call for call in port.calls if call[0] == 'start']) == 1
    observed = [call for call in port.calls if call[0] in {'lookup', 'get'}]
    assert observed and all(call[2] == request for call in observed)
    assert not any(call[0] == 'cancel' for call in port.calls)


@pytest.mark.parametrize('consumer', ['prepare', 'review', 'report', 'trust', 'attempt'])
@pytest.mark.xfail(reason='INPUT-G-5 current consumers lack supplemental revocation checks', strict=False)
def test_previously_accepted_supplement_cannot_be_reused_or_read_after_revocation(source, consumer):
    contract = execution_contract()
    example = capture_example(source)
    use = consent(example, contract)
    service, port = analysis(example, contract)
    prepared = prepare(example, service, use)
    accepted = advance(example, service, prepared).accepted
    assert accepted is not None
    revoke_use(example, use)
    s = example.scenario
    archive = s.pipeline_value.archive
    if consumer == 'prepare':
        with pytest.raises(ProjectError) as denied:
            prepare(example, service, use)
        assert denied.value.code == 'INPUT_MODEL_USE_REVOKED'
    elif consumer == 'review':
        with pytest.raises(ProjectError) as denied:
            archive.read_analysis_review(s.actor, s.project.id, s.stage.id, accepted.summary_id)
        assert denied.value.code == 'INPUT_MODEL_USE_REVOKED'
    elif consumer == 'trust':
        with pytest.raises(ProjectError) as denied:
            archive.read_analysis_trust(s.actor, s.project.id, s.stage.id, accepted.summary_id)
        assert denied.value.code == 'INPUT_MODEL_USE_REVOKED'
    elif consumer == 'attempt':
        with pytest.raises(ProjectError) as denied:
            archive.read_analysis_attempt(s.actor, s.project.id, s.stage.id, prepared.attempt.attempt_id)
        assert denied.value.code == 'INPUT_MODEL_USE_REVOKED'
    else:
        from project_management.app.api.reports import ReportSelection
        from project_management.services.report_sources import ReportSourceReader

        snapshot = ReportSourceReader(archive, contract).read(
            s.actor, s.project.id, s.stage.id,
            ReportSelection(example.receipt.capture_id, timezone='UTC'),
        )
        row = snapshot.rows[0]
        assert row.pending_reason == 'summary_authority_revoked'
        assert row.summary_ref is None and row.what is None and row.evidence == ()
        assert row.status == 'Open'
    assert len([call for call in port.calls if call[0] == 'start']) == 1


@pytest.mark.parametrize('fault', ['foreign-owner', 'stale-capture', 'forged-text'])
@pytest.mark.xfail(reason='INPUT-G-6 retained source resolution at consumers absent', strict=False)
def test_foreign_stale_and_rehashed_but_unretained_evidence_are_not_authority(source, monkeypatch, fault):
    contract = execution_contract()
    example = capture_example(source)
    use = consent(example, contract)
    service, port = analysis(example, contract)
    s = example.scenario
    if fault == 'foreign-owner':
        original = s.actor
        s.actor = ProjectActor('foreign-owner')
        with pytest.raises(ProjectError):
            prepare(example, service, use)
        s.actor = original
    elif fault == 'stale-capture':
        with pytest.raises((ProjectError, AnalysisError)) as denied:
            prepare(example, service, use, capture_id=s.original.capture_id)
        assert denied.value.code in {'INPUT_DEPENDENCY_INCOMPLETE', 'ANALYSIS_SOURCE_CHANGED'}
    else:
        from project_management.storage.repository import CaptureArchiveRepository

        prepared = prepare(example, service, use)
        raw_read = CaptureArchiveRepository.read_file

        def corrupt(repository, path, *args, **kwargs):
            data = raw_read(repository, path, *args, **kwargs)
            if path == f'analysis_attempts/{prepared.attempt.attempt_id}/intent.json':
                envelope = json.loads(data)
                payload = envelope['payload']
                value = json.loads(payload['prepared']['input_content'])
                value['evidence'][-1]['value']['description'] = 'UNRETAINED TEXT'
                value['evidence'][-1]['source_hash'] = content_hash(value['evidence'][-1]['value'])
                text = canonical_bytes(value).decode()
                payload['prepared'].update(input_content=text, input_hash=content_hash(value))
                payload['request'].update(input_json=text, input_sha256=content_hash(value))
                return canonical_bytes(envelope)
            return data

        monkeypatch.setattr(CaptureArchiveRepository, 'read_file', corrupt)
        with pytest.raises(AnalysisError):
            advance(example, service, prepared)
    assert not any(call[0] == 'start' for call in port.calls)
