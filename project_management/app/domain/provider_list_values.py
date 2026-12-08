from dataclasses import asdict

from .capture_values import canonical_bytes, content_hash
from .contracts import ProjectError, ScopeDescriptor
from .provider_lists import (
    ApprovalProjection, ApprovedIdentity, ListDiagnostic, ListParserPolicy,
    SafeListProfile, SelectedRawRow, WorkbookSelection,
)
from .spreadsheet import SpreadsheetBounds


METADATA_BYTES = 1_048_576


def bounded_metadata(value):
    encoded = canonical_bytes(value)
    if len(encoded) > METADATA_BYTES:
        raise ProjectError('LIST_METADATA_LIMIT')
    return encoded


def list_descriptor(frozen_list_id, profile, approval_hash, population_hash, count):
    return ScopeDescriptor(
        provider_id=profile.provider_id,
        profile_id=profile.profile_id,
        endpoint=profile.endpoint_url,
        source_ref=f'frozen-list:{frozen_list_id}',
        query_kind='frozen_work_items',
        query=canonical_bytes({
            'frozen_list_id': frozen_list_id, 'approval_hash': approval_hash,
            'population_hash': population_hash, 'count': count,
        }).decode('utf-8'),
        source_version=approval_hash,
    )


def projection_from_json(value):
    try:
        policy = dict(value['parser_policy'])
        policy['bounds'] = SpreadsheetBounds(**policy['bounds'])
        projection = ApprovalProjection(
            **{key: item for key, item in value.items() if key not in {
                'profile', 'parser_policy', 'selection', 'selected_rows', 'diagnostics', 'identities',
            }},
            profile=SafeListProfile(**value['profile']), parser_policy=ListParserPolicy(**policy),
            selection=WorkbookSelection(**value['selection']),
            selected_rows=tuple(SelectedRawRow(**row) for row in value['selected_rows']),
            diagnostics=tuple(ListDiagnostic(**row) for row in value['diagnostics']),
            identities=tuple(ApprovedIdentity(**row) for row in value['identities']),
        )
        if (projection.schema_version != 1 or projection.parser_policy.schema_version != 1
                or not projection.identities
                or content_hash(asdict(projection)) != content_hash(value)):
            raise ValueError
        bounded_metadata(projection)
        return projection
    except ProjectError as error:
        if error.code != 'LIST_METADATA_LIMIT':
            raise
        raise ProjectError('FROZEN_LIST_INVALID') from None
    except (TypeError, ValueError, KeyError, AttributeError):
        raise ProjectError('FROZEN_LIST_INVALID') from None
