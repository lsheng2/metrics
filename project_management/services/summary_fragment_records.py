"""Codecs and exact child bindings for the explicit fragment journal variant."""
from contextlib import nullcontext
from dataclasses import replace
from datetime import datetime
import uuid

from project_management.app.api.ai_profiles import load_fragment_recipe, load_task_contract
from project_management.app.domain.capture_values import canonical_bytes, content_hash, decode_json
from project_management.app.domain.captures import ArchiveError, SourceChainKey
from project_management.storage.paths import validate_uuid
from project_management.app.spi.archive_reads import ArchiveBlobRequest
from project_management.app.domain.summary_contracts import AnalysisError, PreparedAnalysis
from project_management.app.domain.summary_fragment_contracts import (
    FragmentAnalysisAttempt, FragmentAcceptedSummary, FragmentBudget, FragmentReceipt, FragmentRunError, RECIPE, MAX_TASK_BYTES,
)
from project_management.app.domain.summary_fragment_plan import read_fragment_plan
from project_management.app.domain.summary_fragment_claims import claim_wire, validate_fragment_claims
from project_management.app.domain.task_run_observations import execution_is_settled
from project_management.app.domain.task_run_codec import (
    principal_from_record, request_from_record, result_from_record, snapshot_from_record,
)


def attempt_payload(attempt):
    data = decode_json(canonical_bytes(attempt))
    data['plan'] = attempt.plan.canonical_json
    return data


def read_attempt(repository, attempt_id, envelope):
    try:
        attempt = _decode_attempt(repository, attempt_id, envelope)
        paths = tuple(repository.list_files(f'analysis_attempts/{attempt_id}'))
        return replace(attempt, dispatched=any(path.endswith('/request.json') for path in paths)), paths
    except (ValueError, KeyError, TypeError, AttributeError):
        raise AnalysisError('ANALYSIS_INVALID') from None


def _decode_attempt(repository, attempt_id, envelope):
    try:
        data = dict(envelope['payload'])
        data['source_key'] = SourceChainKey(**data['source_key'])
        prepared = dict(data['prepared'])
        prepared['source_key'] = SourceChainKey(**prepared['source_key'])
        data['prepared'] = PreparedAnalysis(**prepared)
        data['principal'] = principal_from_record(data['principal'])
        data['plan'] = read_fragment_plan(data['plan'])
        data['budget'] = FragmentBudget(**data['budget'])
        data['deadline_at'] = datetime.fromisoformat(data['deadline_at'])
        attempt = FragmentAnalysisAttempt(**data)
        core = decode_json(attempt.plan.canonical_json.encode())['core']
        if (envelope['schema_version'] != 3 or envelope['attempt_id'] != attempt_id
                or attempt.attempt_id != attempt_id or attempt.recipe != RECIPE
                or attempt.project_id != repository.project.id or attempt.stage_id != repository.stage.id
                or attempt.principal.subject != repository.owner_subject
                or attempt.source_key != attempt.prepared.source_key or attempt.dispatched or attempt.cancel_requested
                or attempt.attempt_id != str(uuid.uuid5(uuid.UUID(attempt.stage_id), attempt.prepared.input_hash))
                or core['parent_key'] != attempt_id or core['principal'] != decode_json(canonical_bytes(attempt.principal))
                or core['logical_input'] != attempt.prepared.input_content
                or attempt.plan.logical_input_sha256 != attempt.prepared.input_hash
                or attempt.plan.deadline_at != attempt.deadline_at
                or len(attempt.plan.fragments) + 1 > attempt.budget.max_starts
                or type(attempt.prepared.expected_revision) is not int or attempt.prepared.expected_revision < 0):
            raise ValueError
        source = decode_json(attempt.prepared.input_content.encode())
        from project_management.services.summary_supplemental import validate_fragment_pair

        validate_fragment_pair(source['supplemental'], load_fragment_recipe(plan_json=attempt.plan.canonical_json))
        if (source['target_capture_id'] != attempt.prepared.target_capture_id
                or source['baseline']['summary_id'] != attempt.prepared.base_summary_id):
            raise ValueError
        return attempt
    except (ValueError, KeyError, TypeError, AttributeError):
        raise AnalysisError('ANALYSIS_INVALID') from None


def receipt_from_record(value):
    try:
        if set(value) != {'request', 'snapshot', 'result'}:
            raise ValueError
        return FragmentReceipt(request_from_record(value['request']), snapshot_from_record(value['snapshot']),
                               result_from_record(value['result']))
    except (ValueError, KeyError, TypeError):
        raise AnalysisError('ANALYSIS_RESULT_INVALID') from None


def accepted_from_record(value):
    try:
        data = dict(value)
        data['child_receipts'] = tuple(receipt_from_record(row) for row in data['child_receipts'])
        data['merge_result'] = result_from_record(data['merge_result'])
        data['inherited_lineage'] = tuple(data['inherited_lineage'])
        result = FragmentAcceptedSummary(**data)
        if result.recipe != RECIPE:
            raise ValueError
        return result
    except (ValueError, KeyError, TypeError):
        raise AnalysisError('ANALYSIS_RESULT_INVALID') from None


def contract_for_request(request):
    return load_task_contract(request.profile_id, version=request.profile_version,
                              definition_sha256=request.profile_definition_sha256,
                              output_schema_sha256=request.output_schema_sha256)


def child_request(attempt, index, receipts):
    recipe = load_fragment_recipe(plan_json=attempt.plan.canonical_json)
    if index < len(attempt.plan.fragments):
        part = attempt.plan.fragments[index]
        profile, key, payload = recipe.fragment, part.client_run_key, part.input_json
    elif index == len(attempt.plan.fragments) and len(receipts) == index:
        claims = []
        for receipt in receipts:
            output = contract_for_request(receipt.request).validate_result_envelope(
                receipt.request, receipt.snapshot, receipt.result,
            )
            validated = validate_fragment_claims(attempt.plan, receipt.request.client_run_key, output)
            claims.extend({'claim_id': row.claim_id, 'fragment_key': row.fragment_key,
                           'claim': claim_wire(row), 'run_id': receipt.result.run_id,
                           'request_input_sha256': receipt.request.input_sha256,
                           'result_output_sha256': receipt.result.output_sha256} for row in validated)
        source = decode_json(attempt.prepared.input_content.encode())
        payload = canonical_bytes({
            'schema_version': 1, 'plan_digest': attempt.plan.plan_digest,
            'logical_input_sha256': attempt.prepared.input_hash, 'binding': source['binding'],
            'target_capture_id': attempt.prepared.target_capture_id, 'claims': claims,
        }).decode()
        profile, key = recipe.merge, attempt.plan.merge_key
    else:
        raise AnalysisError('ANALYSIS_RESULT_INVALID')
    if len(payload.encode()) > MAX_TASK_BYTES:
        raise AnalysisError('ANALYSIS_INPUT_LIMIT')
    prepared = replace(attempt.prepared, input_content=payload, input_hash=content_hash(decode_json(payload.encode())))
    contract = load_task_contract(profile.id, version=profile.version,
                                  definition_sha256=profile.definition_sha256,
                                  output_schema_sha256=profile.output_schema_sha256)
    return contract.make_request(prepared, key, attempt.deadline_at)


def observed_fact(previous, current):
    """Append and replay use fact compatibility, never arrival position, as authority."""
    if isinstance(current, FragmentRunError):
        if not current.rejected:
            return previous
        if previous is not None and not isinstance(previous, FragmentRunError):
            raise AnalysisError('ANALYSIS_RESULT_INVALID')
        return previous or current
    if (isinstance(previous, FragmentRunError)
            or previous is not None and previous.run_id != current.run_id):
        raise AnalysisError('ANALYSIS_RESULT_INVALID')
    if previous is not None and execution_is_settled(previous):
        if not execution_is_settled(current):
            return previous
        if previous.status != current.status:
            raise AnalysisError('ANALYSIS_RESULT_INVALID')
    return current


def blocks_new_input(archive, repository, attempt, *, accepted_attempt_ids, target_capture_id):
    if attempt.attempt_id in accepted_attempt_ids:
        return False
    if not attempt.dispatched:
        return not attempt.cancel_requested and attempt.prepared.target_capture_id == target_capture_id
    receipts, active = read_runs(archive, repository, attempt)
    if active is not None:
        if isinstance(active[1], FragmentRunError):
            return not active[1].rejected
        return active[1] is None or not execution_is_settled(active[1])
    if not receipts:
        return True
    # No in-flight key remains. Unstarted siblings still reserve this same source
    # until cancellation, source supersession, or complete execution settlement.
    return (not attempt.cancel_requested and attempt.prepared.target_capture_id == target_capture_id
            and len(receipts) < len(attempt.plan.fragments) + 1)


def run_prefix(attempt, key):
    if key not in (*[part.client_run_key for part in attempt.plan.fragments], attempt.plan.merge_key):
        raise AnalysisError('ANALYSIS_INVALID')
    return f'analysis_attempts/{attempt.attempt_id}/runs/{key}'


def read_runs(archive, repository, attempt):
    """Execution truth comes from original child records, never accepted copies."""
    return _replay_runs(archive, attempt, _read_run_bytes(repository, attempt.attempt_id))


def read_observation_material(archive, repository, attempt_id, principal):
    validate_uuid(attempt_id)
    stored_bytes = _read_run_bytes(repository, attempt_id)
    prefix = f'analysis_attempts/{attempt_id}'
    if prefix + '/intent.json' not in stored_bytes:
        raise ArchiveError('ARCHIVE_MANIFEST_INVALID')
    intent = archive._decode_analysis_envelope(stored_bytes[prefix + '/intent.json'], 'intent')
    attempt = _decode_attempt(repository, attempt_id, intent)
    cancel_path = prefix + '/cancel.json'
    canceled = False
    if cancel_path in stored_bytes:
        cancel = archive._decode_analysis_envelope(stored_bytes[cancel_path], 'cancel')
        canceled = archive._decode_analysis_cancel(attempt_id, intent, cancel)
    attempt = replace(attempt, cancel_requested=canceled,
                      dispatched=any(path.endswith('/request.json') for path in stored_bytes))
    # Archive access is already checked; full execution identity still precedes
    # child replay or any mutation. No permission result survives this call.
    if attempt.principal != principal:
        raise AnalysisError('ANALYSIS_PRINCIPAL_MISMATCH')
    receipts, active = _replay_runs(archive, attempt, stored_bytes)
    return attempt, receipts, active


def _read_run_bytes(repository, attempt_id):
    prefix = f'analysis_attempts/{attempt_id}'
    # Preserve the existing per-batch quota and lifetime: only load bytes in
    # this pinned view; replay and historical validation happen after closure.
    # Report readers already carry a fixed commit and expose the read batch
    # without a view factory; do not unwrap them or move their pinned head.
    open_view = getattr(repository, 'open_read_view', None)
    with open_view() if open_view is not None else nullcontext(repository) as view:
        paths = set(view.list_files(prefix))
        ordered = sorted(paths)
        head = view.head()
        contents = view.read_files(tuple(ArchiveBlobRequest(head, path) for path in ordered))
    return dict(zip(ordered, contents, strict=True))


def _replay_runs(archive, attempt, stored_bytes):
    prefix = f'analysis_attempts/{attempt.attempt_id}'
    paths = set(stored_bytes)

    def envelope_at(path, kind):
        return archive._decode_analysis_envelope(stored_bytes[path], kind)

    intent = envelope_at(prefix + '/intent.json', 'intent')
    receipts, active = [], None
    keys = [part.client_run_key for part in attempt.plan.fragments] + [attempt.plan.merge_key]
    seen = set()
    try:
        for index, key in enumerate(keys):
            run = run_prefix(attempt, key)
            path = run + '/request.json'
            if path not in paths:
                continue
            if active is not None or index != len(receipts):
                raise ValueError
            envelope = envelope_at(path, 'fragment_request')
            if (envelope['schema_version'] != 3 or envelope['attempt_id'] != attempt.attempt_id
                    or envelope['payload']['intent_hash'] != content_hash(intent)):
                raise ValueError
            request = request_from_record(envelope['payload']['request'])
            if request != child_request(attempt, index, receipts):
                raise ValueError
            seen.add(path)
            observations = sorted(path for path in paths if path.startswith(run + '/observations/'))
            snapshot = None
            for number, path in enumerate(observations, 1):
                if path != run + f'/observations/{number:08d}.json' or number > 17:
                    raise ValueError
                observation = envelope_at(path, 'fragment_observation')
                payload = observation['payload']
                if (observation['schema_version'] != 3 or observation['attempt_id'] != attempt.attempt_id
                        or payload['request_hash'] != content_hash(request)):
                    raise ValueError
                if set(payload) == {'request_hash', 'error'}:
                    current = FragmentRunError(**payload['error'])
                elif set(payload) == {'request_hash', 'snapshot'}:
                    current = snapshot_from_record(payload['snapshot'])
                    contract_for_request(request).validate_snapshot(request, current)
                else:
                    raise ValueError
                snapshot = observed_fact(snapshot, current)
            result_path = run + '/receipt.json'
            if result_path not in paths:
                active = (request, snapshot)
                continue
            stored = envelope_at(result_path, 'fragment_receipt')
            if stored['schema_version'] != 3 or stored['attempt_id'] != attempt.attempt_id:
                raise ValueError
            receipt = receipt_from_record(stored['payload'])
            if receipt.request != request or snapshot is not None and receipt.snapshot.run_id != snapshot.run_id:
                raise ValueError
            contract_for_request(request).validate_result_envelope(request, receipt.snapshot, receipt.result)
            if index < len(attempt.plan.fragments):
                validate_fragment_claims(attempt.plan, key, decode_json(receipt.result.content_json.encode()))
            receipts.append(receipt)
        if seen != {path for path in paths if path.endswith('/request.json')}:
            raise ValueError
        return tuple(receipts), active
    except (ValueError, KeyError, TypeError, AttributeError):
        raise AnalysisError('ANALYSIS_RESULT_INVALID') from None
