from collections.abc import Mapping

from project_management.app.domain.report_contracts import SummaryReference, FragmentSummaryReference


def summary_ref_from_mapping(value) -> SummaryReference:
    from project_management.app.domain.report_draft_values import (
        _keys, _str, _positive_int, validate_uuid_text, validate_hash_text, validate_git_commit_text,
    )

    fields = {'summary_id', 'revision', 'target_capture_id', 'source_hash', 'input_hash', 'result_hash', 'owning_commit'}
    fragmented = isinstance(value, Mapping) and value.get('recipe') == 'summary_fragments_v1'
    _keys(value, fields | {'recipe', 'projection_sha256'} if fragmented else fields)
    reference_type = FragmentSummaryReference if fragmented else SummaryReference
    extra = {'projection_sha256': validate_hash_text(value['projection_sha256'])} if fragmented else {}
    return reference_type(
        _str(value['summary_id']), _positive_int(value['revision']),
        validate_uuid_text(value['target_capture_id']), validate_hash_text(value['source_hash']),
        validate_hash_text(value['input_hash']), validate_hash_text(value['result_hash']),
        validate_git_commit_text(value['owning_commit']), **extra,
    )
