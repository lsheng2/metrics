"""INPUT-G setup: existing E producer, ORM/archive and external-only doubles."""

from dataclasses import dataclass
import json
from datetime import UTC, datetime, timedelta

from project_management.app.api.ai_profiles import load_task_contract
from project_management.app.api.supplemental_inputs import (
    DependencyRead, LinkedItemGrantRequest, SupplementalInputService,
)
from project_management.app.domain.summary_delta import build_analysis_input
from project_management.tests.provider_list_capture_proposal_support import SummaryPort
from project_management.tests.supplemental_input_proposal_support import (
    capture, grant, prepare_source, read_evidence, revision, source,  # noqa: F401
)


@dataclass
class CapturedSupplement:
    scenario: object
    authority: object
    grant: object
    receipt: object
    dependency: object
    primary: object


def capture_example(source):
    s = prepare_source(source)
    archive = s.pipeline_value.archive
    authority = SupplementalInputService(s.api, archive)
    granted = grant(s, authority, LinkedItemGrantRequest)
    receipt = capture(s, authority, DependencyRead(granted.grant_id, granted.revision, '101', '201'))
    assert receipt.complete and receipt.failure_code is None
    dependency = read_evidence(s, authority, receipt, granted)
    parent = archive.read_snapshot(s.actor, s.project.id, s.stage.id, receipt.capture_id, s.key(s.stage, '101'))
    primary = build_analysis_input(
        s.project.id, s.stage, s.key(s.stage, '101'),
        (s.original.snapshots[0], receipt.snapshots[0]), (s.parent_snapshot, parent),
        'metrics.project_summary@3',
    )
    return CapturedSupplement(s, authority, granted, receipt, dependency, primary)


def current_response(prepared):
    """Reuse the real existing runtime-boundary fixture, not an accepted record."""
    from project_management.tests.supplemental_ai_schema_support import baseline_contract

    contract = baseline_contract()
    return SummaryPort(contract).output(type('RequestView', (), {'input_json': prepared.input_content})())


def example_document(example):
    from project_management.app.domain.capture_values import canonical_bytes

    return json.loads(canonical_bytes({
        'primary': json.loads(example.primary.input_content),
        'dependency': example.dependency,
        'grant': example.grant,
        'response': current_response(example.primary),
    }))


def execution_contract():
    """Probe decided public types before any expensive capture fixture."""
    from project_management.app.api.supplemental_inputs import SummaryUseGrantRequest, SummaryUseSelection
    from project_management.tests.supplemental_ai_schema_support import proposal_profile

    assert SummaryUseGrantRequest and SummaryUseSelection
    profile = proposal_profile()
    return load_task_contract(profile.id, version=profile.version,
                              definition_sha256=profile.definition_sha256,
                              output_schema_sha256=profile.output_schema_sha256)


def consent(example, contract):
    from project_management.app.api.supplemental_inputs import SummaryUseGrantRequest
    from project_management.tests.provider_list_approval_proposal_support import uid

    s = example.scenario
    request = SummaryUseGrantRequest(
        request_id=uid(), grant_id=example.grant.grant_id,
        expected_grant_revision=example.grant.revision,
        profile_revision=contract.profile_ref, profile_definition_sha256=contract.definition_hash,
        model_provider='typed-test-port', model_name='scripted',
    )
    return example.authority.grant_summary_use(
        s.actor, s.project.id, s.stage.id, request, expected_project_revision=revision(s),
    )


def revoke_use(example, use):
    from project_management.tests.provider_list_approval_proposal_support import uid

    s = example.scenario
    return example.authority.revoke_summary_use(
        s.actor, s.project.id, use.use_id, request_id=uid(),
        expected_revision=use.revision, expected_project_revision=revision(s),
    )


class SupplementalPort(SummaryPort):
    """Script only the model boundary; the real service must accept the result."""

    def output(self, request):
        output = super().output(request)
        value = json.loads(request.input_json)
        selected = [row for row in value['evidence'] if row['ref_id'].startswith('supplemental:')]
        assert selected, 'A deny-all or metadata-only producer cannot satisfy this oracle'
        output['evidence'].append(selected[0]['ref_id'])
        output['what'] = 'The linked evidence says "EXACT DEPENDENCY BODY".'
        return output


def analysis(example, contract):
    from project_management.app.api.summary_analysis import SummaryAnalysisService

    port = SupplementalPort(contract)
    return SummaryAnalysisService(example.scenario.pipeline_value.archive, contract, port,
                                  supplemental_inputs=example.authority), port


def prepare(example, service, use, *, capture_id=None):
    from project_management.app.api.supplemental_inputs import SummaryUseSelection

    s = example.scenario
    selected = SummaryUseSelection(use.use_id, use.revision, capture_id or example.receipt.capture_id)
    return service.prepare(
        s.actor, s.project.id, s.stage.id, s.key(s.stage, '101'),
        principal=s.principal_value(), deadline_at=datetime.now(UTC) + timedelta(seconds=240),
        supplemental_uses=(selected,),
    )


def advance(example, service, prepared):
    s = example.scenario
    return service.advance(s.actor, s.project.id, s.stage.id, prepared.attempt.attempt_id,
                           principal=s.principal_value())
