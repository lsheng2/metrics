from typing import Mapping

from project_management.app.domain.capture_values import content_hash, json_value
from project_management.app.domain.run_contracts import RunError, RunOperation
from project_management.app.domain.run_values import (
    capture_id,
    int_value,
    mapping_value,
    operation_id,
    parse_instant,
    policy_from_mapping,
    policy_hash,
    policy_payload,
    request_from_mapping,
    request_hash,
    request_payload,
    text,
    utc_instant_millis,
    validate_hash_text,
    validate_uuid_text,
)
from project_management.app.domain.task_run_codec import binding_from_record
from project_management.app.domain.task_runs import TaskRunBinding
from project_management.app.domain.run_fragment_contracts import FragmentRunBinding, FragmentRunRequest
from project_management.app.domain.run_fragment_values import fragment_binding_from_record


def capture_limits_payload(limits):
    if isinstance(limits, Mapping):
        return capture_limits_from_mapping(limits)
    return {
        'max_requests': int_value(limits.max_requests),
        'max_download_bytes': int_value(limits.max_download_bytes),
        'max_response_bytes': int_value(limits.max_response_bytes),
        'max_members': int_value(limits.max_members),
        'max_details': int_value(limits.max_details),
        'max_comments_per_item': int_value(limits.max_comments_per_item),
        'max_history_per_item': int_value(limits.max_history_per_item),
        'page_size': int_value(limits.page_size),
    }


def capture_limits_from_mapping(value: Mapping):
    expected = {
        'max_requests',
        'max_download_bytes',
        'max_response_bytes',
        'max_members',
        'max_details',
        'max_comments_per_item',
        'max_history_per_item',
        'page_size',
    }
    if set(value) != expected:
        raise RunError('RUN_STORAGE_INVALID')
    return {key: int_value(value[key]) for key in expected}


def stored_request_payload(operation: RunOperation, request, policy,
                           binding: TaskRunBinding | FragmentRunBinding | None,
                           request_hash_value: str, capture_limits=None):
    request_body = request_payload(request)
    fragment = isinstance(request, FragmentRunRequest)
    payload = {
        'schema_version': 4 if fragment else 3,
        'operation_id': operation.operation_id,
        'project_id': operation.project_id,
        'stage_id': operation.stage_id,
        'actor_subject': operation.actor_subject,
        'command_id': operation.command_id,
        'request_hash': request_hash_value,
        'request': request_body,
        'policy': policy_payload(policy),
        'policy_hash': operation.policy_hash,
        'created_at': operation.created_at,
        'deadline_at': operation.deadline_at,
        'capture_id': operation.capture_id,
        'analysis_binding' if fragment else 'task_binding': json_value(binding),
        'capture_limits': capture_limits_payload(capture_limits) if capture_limits is not None else None,
        'stage_hash': operation.stage_hash,
    }
    payload['admission_hash'] = admission_hash(payload)
    validate_stored_request(payload)
    return payload


def validate_stored_request(value: Mapping):
    version = value.get('schema_version')
    if type(version) is not int or version not in (3, 4):
        raise RunError('RUN_STORAGE_INVALID')
    binding_key = 'analysis_binding' if version == 4 else 'task_binding'
    expected = {
        'schema_version',
        'operation_id',
        'project_id',
        'stage_id',
        'actor_subject',
        'command_id',
        'request_hash',
        'request',
        'policy',
        'policy_hash',
        'created_at',
        'deadline_at',
        'capture_id',
        binding_key,
        'capture_limits',
        'stage_hash',
        'admission_hash',
    }
    if set(value) != expected:
        raise RunError('RUN_STORAGE_INVALID')
    request = request_from_mapping(mapping_value(value['request']))
    if isinstance(request, FragmentRunRequest) != (version == 4):
        raise RunError('RUN_STORAGE_INVALID')
    policy = policy_from_mapping(mapping_value(value['policy']))
    binding = _binding_from_record(value[binding_key], request, value['actor_subject'])
    capture_limits = capture_limits_from_mapping(mapping_value(value['capture_limits']))
    request_hash_value = validate_hash_text(value['request_hash'])
    admission_hash_value = validate_hash_text(value['admission_hash'])
    if request_hash(request) != request_hash_value:
        raise RunError('RUN_STORAGE_INVALID')
    if admission_hash(value) != admission_hash_value:
        raise RunError('RUN_STORAGE_INVALID')
    op_id = validate_uuid_text(value['operation_id'])
    cap_id = validate_uuid_text(value['capture_id'])
    if cap_id != capture_id(op_id):
        raise RunError('RUN_STORAGE_INVALID')
    if operation_id(validate_uuid_text(value['stage_id']), request.command_id) != op_id:
        raise RunError('RUN_STORAGE_INVALID')
    if value['command_id'] != request.command_id:
        raise RunError('RUN_STORAGE_INVALID')
    if validate_hash_text(value['policy_hash']) != policy_hash(policy):
        raise RunError('RUN_STORAGE_INVALID')
    if parse_instant(value['deadline_at']) <= parse_instant(value['created_at']):
        raise RunError('RUN_STORAGE_INVALID')
    return request, policy, binding, request_hash_value, capture_limits


def _binding_from_record(value, request, actor_subject):
    target = getattr(request, 'target', None)
    manual = target is not None and target.analysis_mode == 'manual_only'
    if manual and value is None:
        return None
    try:
        binding = (fragment_binding_from_record(value) if isinstance(request, FragmentRunRequest)
                   else binding_from_record(value))
        if manual or binding.principal.subject != actor_subject:
            raise ValueError
        return binding
    except (ValueError, TypeError):
        raise RunError('RUN_STORAGE_INVALID') from None


def admission_hash(value: Mapping):
    return content_hash({
        key: item for key, item in value.items()
        if key not in {'request_hash', 'admission_hash'}
    })


def original_operation_from_record(value: Mapping) -> RunOperation:
    request, _, _, _, _ = validate_stored_request(value)
    return RunOperation(
        operation_id=value['operation_id'],
        command_id=request.command_id,
        project_id=validate_uuid_text(value['project_id']),
        stage_id=validate_uuid_text(value['stage_id']),
        actor_subject=text(value['actor_subject'], 160),
        stage_hash=validate_hash_text(value['stage_hash']),
        policy_hash=validate_hash_text(value['policy_hash']),
        created_at=utc_instant_millis(parse_instant(value['created_at'])),
        deadline_at=utc_instant_millis(parse_instant(value['deadline_at'])),
        capture_id=validate_uuid_text(value['capture_id']),
        state='queued',
        revision=1,
        cancel_requested=False,
        item_results=(),
        draft_id=None,
        draft_revision=None,
        draft_revision_hash=None,
        snapshot_hash=None,
        template_hash=None,
        error_code=None,
    )
