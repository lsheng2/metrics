"""Real retained dual-profile grants survive selection changes, not revocation."""
import json

import pytest

from project_management.app.api import ProjectError
from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_profile
from project_management.app.domain.ai_profiles import CURRENT_PROFILE_VERSIONS
from project_management.app.domain.capture_values import content_hash
from project_management.tests.supplemental_ai_proposal_support import (
    capture_example, revoke_use, source,  # noqa: F401
)
from project_management.tests.summary_fragment_support import (
    FRAGMENT_PROFILE, MERGE_PROFILE, assert_unchanged, drive, immutable_files,
)
from project_management.tests.test_summary_fragment_authority_proposal import (
    actor_arguments, setup, use_for,
)


pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.parametrize('accepted_before_rollout', [False, True])
def test_retained_dual_profile_history_uses_exact_old_pair_and_current_grants(
        source, monkeypatch, accepted_before_rollout):
    monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, FRAGMENT_PROFILE, '1')
    example = capture_example(source)
    fragment_profile = load_task_profile(FRAGMENT_PROFILE)
    merge_profile = load_task_profile(MERGE_PROFILE)
    fragment = use_for(example, fragment_profile)
    merge = use_for(example, merge_profile)
    case, archive, service, port, attempt = setup(example, load_fragment_recipe(), fragment, merge)
    accepted = drive(case, service, attempt) if accepted_before_rollout else None
    before = immutable_files(port.root, attempt.attempt_id)
    monkeypatch.setitem(CURRENT_PROFILE_VERSIONS, FRAGMENT_PROFILE, '2')
    args = actor_arguments(example)
    restored = archive.read_analysis_attempt(*args, attempt.attempt_id)
    assert restored.plan == attempt.plan
    if accepted is None:
        port.attempt = restored
        accepted = drive(case, service, restored)
    review = archive.read_analysis_review(*args, accepted.summary_id)
    assert review.summary_id == accepted.summary_id
    assert review.candidate == accepted.candidate
    assert review.trust_level == 'system_validated'
    receipts = archive.read_analysis_receipts(*args, attempt.attempt_id)
    assert len(receipts) == len(attempt.plan.fragments) + 1
    assert all(row.request.profile_version == '1' for row in receipts)
    assert all(row.request.deadline_at == attempt.deadline_at for row in receipts)
    assert_unchanged(before)
    # Old consent cannot authorize @2 either directly or through an adopted baseline.
    inventory = source.inventory()
    with pytest.raises(ProjectError) as incompatible:
        setup(example, load_fragment_recipe(), fragment, merge)
    assert incompatible.value.code == 'INPUT_MODEL_USE_SCOPE_MISMATCH'
    assert source.inventory() == inventory
    archive.adopt_analysis(*args, accepted.summary_id, expected_revision=accepted.revision,
                           expected_content_sha256=content_hash(accepted.candidate))
    repository = archive._read_repository(*args)
    accepted_path = f'accepted_summaries/{content_hash(attempt.source_key)}/{accepted.revision:08d}.json'
    adoption_path = f'analysis_adoptions/{content_hash(attempt.source_key)}/{accepted.revision:08d}.json'
    retained_records = {path: repository.read_file(path) for path in (accepted_path, adoption_path)}
    grant_before = example.authority.repository.current(args[0], args[1], example.grant.grant_id)
    calls = list(port.calls)
    _, _, _, primary_port, primary = setup(example, load_fragment_recipe(), None, None)
    logical = json.loads(primary.prepared.input_content)
    assert primary.prepared.base_summary_id is None
    assert primary.prepared.expected_revision == accepted.revision == 1
    assert logical['baseline'] == {'summary_id': None, 'accepted_revision': 0, 'capture_id': None, 'text': None}
    assert logical['supplemental'] == [] and logical['evidence']
    assert not any(row['ref_id'].startswith('supplemental:') for row in logical['evidence'])
    assert {row['capture_id'] for row in logical['evidence']} == {
        example.scenario.original.snapshots[0].capture_id, example.receipt.capture_id,
    }
    assert any(row['kind'] == 'field' and row['value']['summary'] == 'Interface check'
               for row in logical['evidence'])
    assert 'EXACT DEPENDENCY BODY' in json.dumps(accepted.candidate)
    model_material = primary.prepared.input_content + ''.join(part.input_json for part in primary.plan.fragments)
    assert 'EXACT DEPENDENCY BODY' not in model_material
    assert json.loads(primary.plan.canonical_json)['core']['fragment_profile']['version'] == '2'
    assert primary_port.calls == [] and port.calls == calls
    assert len(archive._analysis_accepted_history(repository, attempt.source_key)) == 1
    assert {path: repository.read_file(path) for path in retained_records} == retained_records
    assert example.authority.repository.current(args[0], args[1], example.grant.grant_id) == grant_before
    for retained_use, profile in ((fragment, fragment_profile), (merge, merge_profile)):
        assert example.authority.require_current_summary_use(
            *args, retained_use.use_id, expected_revision=retained_use.revision,
            profile_revision=f'{profile.id}@{profile.version}', profile_definition_sha256=profile.definition_sha256,
            model_provider='openai-compatible', model_name='scripted',
        ) == retained_use
    revoke_use(example, fragment)
    with pytest.raises(ProjectError) as denied:
        archive.read_analysis_review(*args, accepted.summary_id)
    assert denied.value.code == 'INPUT_MODEL_USE_REVOKED'
    assert port.calls == calls
    assert_unchanged(before)
