from project_management.app.domain.ai_profiles import (
    CURRENT_PROFILE_VERSIONS, PROFILE_FILES, load_fragment_recipe, load_task_profile, load_task_profiles,
)
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.services.task_contracts import AuthoringTaskContract, SummaryTaskContract, TaskProfileContract


__all__ = ['CURRENT_PROFILE_VERSIONS', 'PROFILE_FILES', 'load_fragment_recipe',
           'load_task_profile', 'load_task_profiles', 'load_task_contract']


def load_task_contract(profile_id, *, version=None, definition_sha256=None, output_schema_sha256=None):
    exact = (version, definition_sha256, output_schema_sha256)
    if any(value is not None for value in exact) and not all(value is not None for value in exact):
        raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
    profile = load_task_profile(profile_id, version=version, definition_sha256=definition_sha256)
    if output_schema_sha256 is not None and output_schema_sha256 != profile.output_schema_sha256:
        raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
    contracts = {
        'metrics.project_summary': SummaryTaskContract, 'metrics.report_authoring': AuthoringTaskContract,
        'metrics.project_summary_fragment': TaskProfileContract, 'metrics.project_summary_merge': TaskProfileContract,
    }
    return contracts[profile.id](profile)
