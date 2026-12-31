from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError

from .captures import ArchiveError
from .summary_contracts import AnalysisError

from .capture_values import canonical_bytes, content_hash, decode_json, sha256_bytes


@dataclass(frozen=True, slots=True)
class TaskProfileDefinition:
    definition_json: str

    def __post_init__(self):
        raw = self.definition_json.encode('utf-8')
        value = decode_json(raw)
        if (type(value) is not dict or canonical_bytes(value) != raw
                or set(value) != {'id', 'version', 'instructions', 'input_schema', 'output_schema', 'limits'}
                or type(value['id']) is not str or not value['id'].startswith('metrics.')
                or type(value['version']) is not str or value['version'] in {'', 'latest'}
                or type(value['instructions']) is not str or not value['instructions']
                or any(type(value[key]) is not dict for key in ('input_schema', 'output_schema', 'limits'))):
            raise ValueError('Invalid Metrics task profile')

    @property
    def definition(self):
        return decode_json(self.definition_json.encode('utf-8'))

    @property
    def id(self):
        return self.definition['id']

    @property
    def version(self):
        return self.definition['version']

    @property
    def instructions(self):
        return self.definition['instructions']

    @property
    def input_schema(self):
        return self.definition['input_schema']

    @property
    def output_schema(self):
        return self.definition['output_schema']

    @property
    def limits(self):
        return self.definition['limits']

    @property
    def definition_sha256(self):
        return sha256_bytes(self.definition_json.encode('utf-8'))

    @property
    def output_schema_sha256(self):
        return content_hash(self.output_schema)


CURRENT_PROFILE_VERSIONS = {
    'metrics.project_summary': '4', 'metrics.report_authoring': '1',
    'metrics.project_summary_fragment': '2', 'metrics.project_summary_merge': '1',
}
PROFILE_FILES = {
    ('metrics.project_summary_fragment', '2'): (
        'project_summary_fragment_v2.json', 'a50e104ccc32c805d14d11b95b7c63d0f5e6aa7ed3c9aa162db21dd0437a8223',
    ),
    ('metrics.project_summary_fragment', '1'): (
        'project_summary_fragment.json', 'b9f54e7c1212473159b9f9d8e70da474ad6a339e1f95338d4770bba44feb0c7e',
    ),
    ('metrics.project_summary_merge', '1'): (
        'project_summary_merge.json', '2777544431deb485e72fd795f2d07b1b1b3b7f9af7ef358d8d811cb1edb659d2',
    ),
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


@lru_cache(maxsize=16)
def _check_schema(schema_bytes):
    schema = decode_json(schema_bytes)
    if _contains_reference(schema):
        raise ValueError('Profile schemas must be self-contained')
    Draft202012Validator.check_schema(schema)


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
            _check_schema(canonical_bytes(value[key]))
        profile = TaskProfileDefinition(canonical_bytes(value).decode('utf-8'))
        if profile.definition_sha256 != digest:
            raise ValueError('Immutable profile definition differs')
        return profile
    except (KeyError, TypeError, ValueError, OSError, SchemaError, ArchiveError):
        raise AnalysisError('ANALYSIS_CONTRACT_INVALID') from None


def load_task_profiles():
    return tuple(load_task_profile(profile_id) for profile_id in CURRENT_PROFILE_VERSIONS)


def _recorded_fragment_profiles(fragment, merge, projection_schema_sha256, projection_digest):
    try:
        if ((fragment['version'], merge['version']) not in {('1', '1'), ('2', '1')}
                or projection_schema_sha256 != projection_digest):
            raise ValueError
        profiles = []
        for identity, profile_id in ((fragment, 'metrics.project_summary_fragment'),
                                     (merge, 'metrics.project_summary_merge')):
            if (set(identity) != {'id', 'version', 'definition_sha256', 'output_schema_sha256'}
                    or identity['id'] != profile_id):
                raise ValueError
            profile = load_task_profile(profile_id, version=identity['version'],
                                        definition_sha256=identity['definition_sha256'])
            if identity['output_schema_sha256'] != profile.output_schema_sha256:
                raise ValueError
            profiles.append(profile)
        return profiles
    except (KeyError, TypeError, ValueError, AttributeError, ArchiveError):
        raise AnalysisError('ANALYSIS_CONTRACT_INVALID') from None


def _fragment_projection():
    schema = canonical_bytes(decode_json(
        files('project_management.ai_profiles').joinpath('summary_projection.schema.json').read_bytes(),
    ))
    digest = '7c0f67d1d588c5f54fdae0bb3872de26dbb91c546efc807d6fed019eb1159757'
    if sha256_bytes(schema) != digest:
        raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
    return schema.decode(), digest


def resolve_fragment_recipe(fragment, merge, projection_schema_sha256):
    """Resolve one supported immutable pair, independently of current admission."""
    from .summary_fragment_contracts import FragmentRecipe

    schema, digest = _fragment_projection()
    fragment, merge = _recorded_fragment_profiles(fragment, merge, projection_schema_sha256, digest)
    return FragmentRecipe(fragment, merge, schema, digest)


def load_fragment_recipe(*, plan_json=None):
    from .summary_fragment_contracts import FragmentRecipe

    if plan_json is not None:
        try:
            core = decode_json(plan_json.encode('utf-8'))['core']
            identities = core['fragment_profile'], core['merge_profile'], core['projection_schema_sha256']
        except (KeyError, TypeError, ValueError, AttributeError, ArchiveError):
            raise AnalysisError('ANALYSIS_CONTRACT_INVALID') from None
        return resolve_fragment_recipe(*identities)
    # Selection governs new work; retained records name their own immutable pair.
    schema, digest = _fragment_projection()
    return FragmentRecipe(load_task_profile('metrics.project_summary_fragment'),
                          load_task_profile('metrics.project_summary_merge'), schema, digest)
