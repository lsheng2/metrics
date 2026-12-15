"""Unavailable input authority must fail closed without discarding adoption."""
import pytest

from project_management.app.api import ProjectError
from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_profile
from project_management.app.domain.capture_values import content_hash
from project_management.tests.supplemental_ai_proposal_support import capture_example, source  # noqa: F401
from project_management.tests.summary_fragment_support import drive
from project_management.tests.test_summary_fragment_authority_proposal import (
    FRAGMENT_PROFILE, MERGE_PROFILE, UncitedSupplementalFragmentPort,
    actor_arguments, setup, use_for,
)

pytestmark = pytest.mark.django_db(transaction=True)


def test_unavailable_dependency_does_not_silently_drop_an_adopted_fragment_baseline(source):
    # Mutation caught: treating unavailable as SOURCE_CHANGED makes adoption
    # selection silently return None instead of stopping the new operation.
    example = capture_example(source)
    recipe = load_fragment_recipe()
    fragment = use_for(example, load_task_profile(FRAGMENT_PROFILE))
    merge = use_for(example, load_task_profile(MERGE_PROFILE))
    case, archive, service, port, attempt = setup(
        example, recipe, fragment, merge, port_type=UncitedSupplementalFragmentPort,
    )
    accepted = drive(case, service, attempt)
    args = actor_arguments(example)
    archive.adopt_analysis(
        *args, accepted.summary_id, expected_revision=accepted.revision,
        expected_content_sha256=content_hash(accepted.candidate),
    )
    repository = archive._read_repository(*args)
    item, material = archive._verified_summary_by_id(repository, accepted.summary_id)
    assert archive._trusted_analysis_baseline(
        repository, attempt.source_key, material, recipe=recipe,
    ) == accepted
    assert archive._analysis_is_adopted(repository, item)
    adopted = {path: repository.read_file(path)
               for path in repository.list_files('analysis_adoptions')}
    assert adopted
    calls = list(port.calls)

    source.records[0]['enabled'] = False
    before = source.inventory()
    with pytest.raises(ProjectError) as denied:
        archive._trusted_analysis_baseline(
            repository, attempt.source_key, material, recipe=recipe,
        )
    assert denied.value.code == 'SOURCE_UNAVAILABLE'
    assert source.inventory() == before
    assert port.calls == calls
    assert {path: repository.read_file(path)
            for path in repository.list_files('analysis_adoptions')} == adopted
    assert archive._analysis_is_adopted(repository, item)

    source.records[0]['enabled'] = True
    assert archive._trusted_analysis_baseline(
        repository, attempt.source_key, material, recipe=recipe,
    ) == accepted
    assert port.calls == calls
