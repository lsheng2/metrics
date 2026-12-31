"""Operation-level recipe identity; fragment execution stays in its existing journal."""
from collections.abc import Mapping

from project_management.app.domain.ai_profiles import load_fragment_recipe, resolve_fragment_recipe
from project_management.app.domain.run_fragment_contracts import FragmentRunBinding
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.task_run_codec import binding_from_record
from project_management.app.domain.task_runs import TaskRunBinding


def create_fragment_binding(principal, *, model_identity, runtime_version):
    recipe = load_fragment_recipe()

    def child(profile):
        return TaskRunBinding(
            principal=principal, profile_id=profile.id, profile_version=profile.version,
            profile_definition_sha256=profile.definition_sha256,
            output_schema_sha256=profile.output_schema_sha256,
            model_identity=model_identity, runtime_version=runtime_version,
        )

    return FragmentRunBinding(recipe.name, child(recipe.fragment), child(recipe.merge),
                              recipe.projection_schema_sha256)


def fragment_binding_from_record(value):
    if not isinstance(value, Mapping) or set(value) != {
            'recipe', 'fragment', 'merge', 'projection_schema_sha256'}:
        raise ValueError('Invalid fragment operation binding shape')
    binding = FragmentRunBinding(
        value['recipe'], binding_from_record(value['fragment']), binding_from_record(value['merge']),
        value['projection_schema_sha256'],
    )
    try:
        fragment_recipe_for_binding(binding)
    except AnalysisError:
        raise ValueError('Fragment recipe is unavailable or changed') from None
    return binding


def fragment_recipe_for_binding(binding):
    if not isinstance(binding, FragmentRunBinding):
        raise ValueError('An explicit fragment binding is required')
    def identity(child):
        return {'id': child.profile_id, 'version': child.profile_version,
                'definition_sha256': child.profile_definition_sha256,
                'output_schema_sha256': child.output_schema_sha256}

    recipe = resolve_fragment_recipe(identity(binding.fragment), identity(binding.merge),
                                     binding.projection_schema_sha256)
    if binding.recipe != recipe.name:
        raise ValueError('Fragment recipe changed')
    return recipe
