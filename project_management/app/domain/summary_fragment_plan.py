"""Deterministic, lossless framing; derived keys never enter their own digest."""
from datetime import datetime
import uuid

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from project_management.app.domain.capture_values import canonical_bytes, decode_json, content_hash, sha256_bytes
from project_management.app.domain.captures import ArchiveError
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_fragment_contracts import (
    FragmentPlan, FragmentRecipe, PlannedFragment, RECIPE, MAX_LOGICAL_BYTES, MAX_TASK_BYTES,
)
from project_management.app.domain.task_input_budget import escaped_task_size
from project_management.app.domain.task_run_codec import principal_from_record
from project_management.app.domain.task_runs import TaskPrincipal


LOGICAL_KEYS = {'recipe', 'binding', 'target_capture_id', 'baseline', 'required_parts',
                'coverage', 'delta', 'evidence', 'supplemental'}


def logical_records(raw):
    value = decode_json(raw.encode('utf-8'))
    if (not isinstance(value, dict) or set(value) != LOGICAL_KEYS or value['recipe'] != RECIPE
            or not isinstance(value['evidence'], list) or not value['evidence']
            or not isinstance(value['supplemental'], list)
            or canonical_bytes(value).decode() != raw):
        raise AnalysisError('ANALYSIS_INVALID')
    records = []
    for key, item in sorted(value.items()):
        pointer = '/' + key.replace('~', '~0').replace('/', '~1')
        values = enumerate(item) if key in {'evidence', 'supplemental'} else [(None, item)]
        for index, row in values:
            record_id = pointer if index is None else f'{pointer}/{index}'
            records.append((record_id, canonical_bytes(row)))
    return value, records


def _identity(profile):
    return {'id': profile.id, 'version': profile.version,
            'definition_sha256': profile.definition_sha256,
            'output_schema_sha256': profile.output_schema_sha256}


def _envelope(value, logical_hash, digest, key, pieces):
    return {'schema_version': 1, 'plan_digest': digest, 'fragment_key': key,
            'logical_input_sha256': logical_hash, 'binding': value['binding'],
            'target_capture_id': value['target_capture_id'], 'records': pieces}


def _piece(pointer, raw, start, text):
    data = text.encode('utf-8')
    return {'record_id': pointer, 'json_pointer': pointer, 'record_sha256': sha256_bytes(raw),
            'total_bytes': len(raw), 'start_byte': start, 'end_byte': start + len(data),
            'text': text, 'piece_sha256': sha256_bytes(data)}


def _frame(value, records, logical_hash, *, native_budget):
    measure = escaped_task_size if native_budget else lambda value: len(canonical_bytes(value))
    fragments, current = [], []
    for pointer, raw in records:
        text, start = raw.decode(), 0
        while text:
            def fits(count):
                piece = _piece(pointer, raw, start, text[:count])
                wire = _envelope(value, logical_hash, '0' * 64, str(uuid.UUID(int=0)), [*current, piece])
                return measure(wire) <= MAX_TASK_BYTES

            low, high = 0, min(len(text), MAX_TASK_BYTES)
            while low < high:
                middle = (low + high + 1) // 2
                if fits(middle):
                    low = middle
                else:
                    high = middle - 1
            if not low:
                if not current:
                    raise AnalysisError('ANALYSIS_INPUT_LIMIT')
                fragments.append(current)
                current = []
                continue
            piece = _piece(pointer, raw, start, text[:low])
            current.append(piece)
            start, text = piece['end_byte'], text[low:]
            if text or len(current) == 64:
                fragments.append(current)
                current = []
            if len(fragments) > 16:
                raise AnalysisError('ANALYSIS_INPUT_LIMIT')
    if current:
        fragments.append(current)
    if not 1 <= len(fragments) <= 16:
        raise AnalysisError('ANALYSIS_INPUT_LIMIT')
    return fragments


def build_fragment_plan(raw, *, recipe, parent_key, principal, deadline_at):
    return _build_fragment_plan(raw, recipe=recipe, parent_key=parent_key, principal=principal,
                                deadline_at=deadline_at, native_budget=True)


def _build_fragment_plan(raw, *, recipe, parent_key, principal, deadline_at, native_budget):
    try:
        if not isinstance(recipe, FragmentRecipe) or recipe.name != RECIPE:
            raise AnalysisError('ANALYSIS_CONTRACT_INVALID')
        if (not isinstance(principal, TaskPrincipal) or not isinstance(deadline_at, datetime)
                or deadline_at.tzinfo is None or deadline_at.utcoffset() is None):
            raise ValueError
        parent = uuid.UUID(parent_key)
        if str(parent) != parent_key:
            raise ValueError
        if len(raw.encode('utf-8')) > MAX_LOGICAL_BYTES:
            raise AnalysisError('ANALYSIS_INPUT_LIMIT')
        value, records = logical_records(raw)
        logical_hash = sha256_bytes(raw.encode('utf-8'))
        lengths = {key: len(value[key]) for key in ('evidence', 'supplemental')}
        specs = _frame(value, records, logical_hash, native_budget=native_budget)
        core = {
            'recipe': recipe.name, 'parent_key': parent_key, 'principal': principal,
            'deadline_at': deadline_at.isoformat(), 'fragment_profile': _identity(recipe.fragment),
            'merge_profile': _identity(recipe.merge), 'projection_schema_sha256': recipe.projection_schema_sha256,
            'logical_input': raw, 'logical_input_sha256': logical_hash, 'array_lengths': lengths,
            'record_manifest': [{'record_id': pointer, 'total_bytes': len(data),
                                 'record_sha256': sha256_bytes(data)} for pointer, data in records],
            'fragment_specs': specs,
        }
        digest = content_hash(core)
        fragments = []
        for index, pieces in enumerate(specs):
            key = str(uuid.uuid5(parent, f'fragment:{digest}:{index}'))
            wire = _envelope(value, logical_hash, digest, key, pieces)
            Draft202012Validator(recipe.fragment.input_schema).validate(wire)
            payload = canonical_bytes(wire)
            if (len(payload) > MAX_TASK_BYTES
                    or native_budget and escaped_task_size(wire) > MAX_TASK_BYTES):
                raise AnalysisError('ANALYSIS_INPUT_LIMIT')
            fragments.append(PlannedFragment(key, payload.decode(), sha256_bytes(payload)))
        merge_key = str(uuid.uuid5(parent, f'merge:{digest}'))
        wire = {'schema_version': 1, 'core': core, 'plan_digest': digest, 'merge_key': merge_key,
                'fragments': fragments, 'array_lengths': lengths}
        return FragmentPlan(canonical_bytes(wire).decode(), digest, logical_hash, merge_key,
                            tuple(fragments), deadline_at)
    except (ValueError, TypeError, KeyError, UnicodeError, ArchiveError, ValidationError):
        raise AnalysisError('ANALYSIS_INVALID') from None


def read_fragment_plan(raw):
    # Replanning verifies every retained piece, index, hash and derived mirror,
    # including against self-consistent rehashing of an incomplete plan.
    from project_management.app.domain.ai_profiles import load_fragment_recipe

    try:
        value = decode_json(raw.encode())
        core = value['core']
        recipe = load_fragment_recipe(plan_json=raw)
        # Historical source-budget plans retain their exact keys and failed requests.
        # Both strategies reconstruct the full source; neither trusts rehashed mirrors.
        for native_budget in (True, False):
            try:
                rebuilt = _build_fragment_plan(
                    core['logical_input'], recipe=recipe, parent_key=core['parent_key'],
                    principal=principal_from_record(core['principal']),
                    deadline_at=datetime.fromisoformat(core['deadline_at']), native_budget=native_budget,
                )
            except AnalysisError:
                if native_budget:
                    continue
                raise
            if rebuilt.canonical_json == raw:
                return rebuilt
        raise ValueError
    except (ValueError, KeyError, TypeError, AttributeError, ArchiveError):
        raise AnalysisError('ANALYSIS_INVALID') from None


def restore_fragment_input(raw):
    plan = read_fragment_plan(raw)
    return decode_json(plan.canonical_json.encode())['core']['logical_input']
