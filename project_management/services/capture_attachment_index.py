"""Join attachment role to original admission, owner revision and exact main parent."""

from project_management.app.domain.attachment_grants import AttachmentGrant, AttachmentMetadata, observed_metadata
from project_management.app.domain.capture_values import canonical_bytes, content_hash, decode_json
from project_management.app.domain.captures import ArchiveError, SourceChainKey


def grant_from_wire(value):
    return AttachmentGrant(**{**value, 'metadata': AttachmentMetadata(**value['metadata'])})


def attachment_binding(intent, input_value, grants):
    if len(grants) != 1 or content_hash(input_value) != intent.original_input_hash:
        raise ArchiveError('ARCHIVE_CAPTURE_CONFLICT')
    grant = grants[0]
    page_key = f'attachment:{grant.attachment_id}'
    page_id = content_hash({'intent_hash': content_hash(intent),
                            'item': (grant.provider_id, grant.endpoint_id, grant.parent_stable_id),
                            'page_key': page_key})
    binding = decode_json(canonical_bytes({
        'input': input_value, 'grants': grants, 'page_id': page_id, 'page_key': page_key,
    }))
    validate_index(intent, index_from_binding(intent, binding), binding)
    return binding


def index_from_binding(intent, binding):
    return {'schema_version': 1, 'role': 'attachment_binary', 'intent_hash': content_hash(intent),
            'input': binding['input'], 'grants': binding['grants'], 'entries': []}


def validate_index(intent, value, binding):
    try:
        if (set(value) != {'schema_version', 'role', 'intent_hash', 'input', 'grants', 'entries'}
                or type(value['schema_version']) is not int or value['schema_version'] != 1
                or value['role'] != 'attachment_binary' or value['intent_hash'] != content_hash(intent)
                or value['input'] != binding['input'] or value['grants'] != binding['grants']
                or content_hash(value['input']) != intent.original_input_hash
                or len(value['grants']) != 1 or len(value['entries']) > 1):
            raise ValueError
        context = value['input']['context']
        if (any(context[key] != getattr(intent, key)
                for key in ('project_id', 'stage_id', 'capture_id', 'request_id'))
                or context['deadline_at'] != intent.deadline_at.isoformat()
                or value['input']['required_parts'] != list(intent.required_parts)):
            raise ValueError
        grant = grant_from_wire(value['grants'][0])
        if (grant.state != 'active' or type(grant.revision) is not int or grant.revision < 1
                or grant.owner_subject != context['actor']['subject']
                or (grant.project_id, grant.stage_id) != (intent.project_id, intent.stage_id)
                or (grant.provider_id, grant.endpoint_id, grant.principal_id, grant.stage_definition_hash)
                != (intent.source.provider_id, intent.source.endpoint_id,
                    intent.source.principal_id, intent.source.rule_hash)
                or content_hash(grant.metadata) != grant.metadata_sha256
                or content_hash({k: v for k, v in value['grants'][0].items()
                                 if k != 'revision_hash'}) != grant.revision_hash
                or value['input']['attachment_reads'] != [dict(
                    grant_id=grant.grant_id, expected_revision=grant.revision,
                    parent_stable_id=grant.parent_stable_id, attachment_id=grant.attachment_id)]):
            raise ValueError
        return grant
    except (KeyError, TypeError, ValueError, AttributeError):
        raise ArchiveError('ARCHIVE_MANIFEST_INVALID') from None


def validate_entry(intent, binding, grant, entry, membership, refs, pages, page_intents):
    try:
        parent = next(row for row in refs if row.identity.stable_id == grant.parent_stable_id)
        page = next(row for row in pages if row.page_id == entry['page_id'])
        page_intent = next(row for row in page_intents if row['page_id'] == page.page_id)
        source_key = SourceChainKey(grant.provider_id, grant.endpoint_id, grant.parent_stable_id,
                                    grant.principal_id, grant.stage_definition_hash)
        if (entry['role'] != 'attachment_binary' or entry['grant_id'] != grant.grant_id
                or entry['grant_revision'] != grant.revision or entry['grant_revision_hash'] != grant.revision_hash
                or entry['parent_stable_id'] != grant.parent_stable_id
                or entry['parent_source_key'] != decode_json(canonical_bytes(source_key))
                or entry['parent_source_hash'] != parent.source_hash
                or entry['metadata'] != decode_json(canonical_bytes(grant.metadata))
                or entry['metadata_sha256'] != grant.metadata_sha256
                or entry['page_id'] != binding['page_id'] or entry['sha256'] != page.sha256
                or entry['size_bytes'] != page.size_bytes
                or content_hash({k: v for k, v in entry.items() if k != 'entry_sha256'}) != entry['entry_sha256']
                or type(entry['complete']) is not bool
                or (entry['complete'] and (entry['failure_code'] is not None
                                          or page.size_bytes != grant.metadata.size_bytes))
                or not any((row.provider_id, row.endpoint_id, row.stable_id)
                           == (parent.identity.provider_id, parent.identity.endpoint_id, parent.identity.stable_id)
                           for row in membership.items)
                or page_intent.get('role') != 'attachment_binary'
                or page_intent.get('grant_id') != grant.grant_id
                or page_intent.get('grant_revision') != grant.revision
                or page_intent.get('metadata_sha256') != grant.metadata_sha256
                or page_intent.get('item') != decode_json(canonical_bytes(parent.identity))
                or page_intent['sha256'] != page.sha256 or page_intent['size_bytes'] != page.size_bytes):
            raise ValueError
        return page
    except (KeyError, TypeError, ValueError, StopIteration):
        raise ArchiveError('ARCHIVE_MANIFEST_INVALID') from None


def require_snapshot_metadata(snapshot, grant):
    raw = snapshot.attachments_by_id.get(grant.attachment_id)
    try:
        valid = snapshot.consistent and observed_metadata(raw) == grant.metadata
    except Exception:
        valid = False
    if not valid:
        raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
