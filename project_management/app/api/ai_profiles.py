from importlib.resources import files

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

from project_management.app.domain.ai_profiles import TaskProfileDefinition
from project_management.app.domain.capture_values import canonical_bytes, decode_json
from project_management.app.domain.captures import ArchiveError
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.services.task_contracts import AuthoringTaskContract, SummaryTaskContract


CURRENT_PROFILE_VERSIONS = {'metrics.project_summary': '4', 'metrics.report_authoring': '1'}
PROFILE_FILES = {
    ('metrics.project_summary', '4'): (
        'project_summary_v4.json', '8e5c9ab8b85e0a6c1e68d1239e936befe66ebf3848cb8acabf2bdc83552563e4',
    ),
    ('metrics.project_summary', '3'): (
        'project_summary.json', '328c72f3e47dbf647e792d680c0d088c353d6e5fdf050f0d275e1aa0e5814fd6',
    ),
    ('metrics.report_authoring', '1'): (
        'report_authoring.json', '021bd0461c3a127f6ad989d32d9baa2b8557303f09a5078824466cdda7a511f0',
    ),
}


def _contains_reference(value):
    if isinstance(value, dict):
        return bool({'$ref', '$dynamicRef', '$recursiveRef'} & value.keys()) or any(
            _contains_reference(item) for item in value.values()
        )
    if isinstance(value, list):
        return any(_contains_reference(item) for item in value)
    return False


def load_task_profile(profile_id, *, version=None, definition_sha256=None):
    try:
        if (version is None) != (definition_sha256 is None):
            raise ValueError('Exact profile identity is incomplete')
        selected_version = CURRENT_PROFILE_VERSIONS[profile_id] if version is None else version
        name, digest = PROFILE_FILES[profile_id, selected_version]
        if definition_sha256 is not None and definition_sha256 != digest:
            raise ValueError('Profile definition differs')
        raw = files('project_management.ai_profiles').joinpath(name).read_bytes()
        if len(raw) > 1024 * 1024:
            raise ValueError('Profile is too large')
        value = decode_json(raw)
        if value['id'] != profile_id or value['version'] != selected_version:
            raise ValueError('Profile identity differs')
        for key in ('input_schema', 'output_schema'):
            schema = value[key]
            if _contains_reference(schema):
                raise ValueError('Profile schemas must be self-contained')
            Draft202012Validator.check_schema(schema)
        profile = TaskProfileDefinition(canonical_bytes(value).decode('utf-8'))
        if profile.definition_sha256 != digest:
            raise ValueError('Immutable profile definition differs')
        return profile
    except (KeyError, TypeError, ValueError, OSError, SchemaError, ArchiveError):
        raise AnalysisError('ANALYSIS_CONTRACT_INVALID') from None


def load_task_profiles():
    return tuple(load_task_profile(profile_id) for profile_id in CURRENT_PROFILE_VERSIONS)


def load_task_contract(profile_id, *, version=None, definition_sha256=None, output_schema_sha256=None):
    exact = (version, definition_sha256, output_schema_sha256)
    if any(value is not None for value in exact) and not all(value is not None for value in exact):
        raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
    profile = load_task_profile(profile_id, version=version, definition_sha256=definition_sha256)
    if output_schema_sha256 is not None and output_schema_sha256 != profile.output_schema_sha256:
        raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
    contracts = {'metrics.project_summary': SummaryTaskContract, 'metrics.report_authoring': AuthoringTaskContract}
    return contracts[profile.id](profile)
