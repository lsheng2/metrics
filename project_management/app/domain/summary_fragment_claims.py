"""Only actually delivered evidence spans can authorize inherited claims."""
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from project_management.app.domain.capture_values import canonical_bytes, decode_json, content_hash
from project_management.app.domain.captures import ArchiveError
from project_management.app.domain.summary_contracts import AnalysisError
from project_management.app.domain.summary_fragment_contracts import SummaryProjection, ValidatedClaim, MAX_TASK_BYTES
from project_management.app.domain.summary_fragment_plan import logical_records, read_fragment_plan
from project_management.app.domain.summary_validation import _owner, _people, _valid_evidence_identity, validate_generated_narrative


def _recipe(plan):
    from project_management.app.domain.ai_profiles import load_fragment_recipe
    return load_fragment_recipe(plan_json=plan.canonical_json)


def _source(plan):
    return decode_json(plan.canonical_json.encode())['core']['logical_input']


def claim_wire(claim):
    return {'kind': claim.kind, 'value': claim.value, 'citations': list(claim.citations)}


def validate_fragment_claims(plan, fragment_key, output):
    try:
        plan = read_fragment_plan(plan.canonical_json)
        recipe = _recipe(plan)
        Draft202012Validator(recipe.fragment.output_schema).validate(output)
        if output['plan_digest'] != plan.plan_digest or output['fragment_key'] != fragment_key:
            raise ValueError
        fragment = next((part for part in plan.fragments if part.client_run_key == fragment_key), None)
        if fragment is None:
            raise ValueError
        pieces = decode_json(fragment.input_json.encode())['records']
        source, records = logical_records(_source(plan))
        evidence = {f'/evidence/{index}': row for index, row in enumerate(source['evidence'])}
        # The journal reconstructs and authorizes the retained manifests; here each
        # claim still has to cite an evidence row actually delivered in this fragment.
        supplemental = tuple(f"supplemental:{row['grant_id']}:{row['capture_id']}:"
                             for row in source['supplemental'])
        for row in evidence.values():
            if (row['source_hash'] != content_hash(row['value'])
                    or not _valid_evidence_identity(row, source['target_capture_id'], supplemental)):
                raise ValueError
        if len({row['ref_id'] for row in evidence.values()}) != len(evidence):
            raise ValueError
        validated = []
        for ordinal, claim in enumerate(output['claims']):
            cited = []
            for citation in claim['citations']:
                pointer, start, end = citation['record_id'], citation['start_byte'], citation['end_byte']
                if pointer not in evidence or not start < end:
                    raise ValueError
                matching = [piece for piece in pieces if piece['record_id'] == pointer
                            and piece['start_byte'] <= start < end <= piece['end_byte']]
                if len(matching) != 1:
                    raise ValueError
                piece = matching[0]
                actual = piece['text'].encode()[start - piece['start_byte']:end - piece['start_byte']]
                if actual != citation['quote'].encode():
                    raise ValueError
                cited.append(evidence[pointer])
            value = claim['value']
            if claim['kind'] == 'next_action':
                _owner(value, cited, _people(tuple(row['value'] for row in evidence.values())))
                if value['owner_basis'] == 'explicit' and not any(
                        value['owner_quote'] in span['quote'] for span in claim['citations']):
                    raise AnalysisError('ANALYSIS_OWNER_INVALID')
                validate_generated_narrative(value['action'], tuple(row['value'] for row in cited))
            elif isinstance(value, str):
                validate_generated_narrative(value, tuple(row['value'] for row in cited))
            digest = content_hash({'plan_digest': plan.plan_digest, 'fragment_key': fragment_key,
                                   'ordinal': ordinal, 'claim': claim})
            validated.append(ValidatedClaim('claim:' + digest, fragment_key, ordinal, claim['kind'],
                                            value, tuple(claim['citations'])))
        return tuple(validated)
    except (ValueError, KeyError, TypeError, AttributeError, ArchiveError, ValidationError):
        raise AnalysisError('ANALYSIS_RESULT_INVALID') from None


def select_merge_claims(plan, claims, output):
    try:
        Draft202012Validator(_recipe(plan).merge.output_schema).validate(output)
        if output['plan_digest'] != plan.plan_digest:
            raise ValueError
        provided = {claim.claim_id: claim for claim in claims}
        if len(provided) != len(claims):
            raise ValueError
        # Do not trust a caller-constructed ValidatedClaim as evidence authority.
        for part in plan.fragments:
            group = [row for row in claims if row.fragment_key == part.client_run_key]
            if [row.ordinal for row in group] != list(range(len(group))):
                raise ValueError
            validated = validate_fragment_claims(plan, part.client_run_key, {
                'plan_digest': plan.plan_digest, 'fragment_key': part.client_run_key,
                'claims': [claim_wire(row) for row in group],
            })
            if tuple(group) != validated:
                raise ValueError
        if any(row.fragment_key not in {part.client_run_key for part in plan.fragments} for row in claims):
            raise ValueError
        selected = tuple(provided[key] for key in output['selected_claim_ids'])
        if any(sum(row.kind == kind for row in selected) != 1
               for kind in ('what', 'current_position', 'verification')):
            raise ValueError
        return selected
    except (ValueError, KeyError, TypeError, AttributeError, ValidationError):
        raise AnalysisError('ANALYSIS_RESULT_INVALID') from None


def assemble_summary_projection(plan, claims, output):
    selected = select_merge_claims(plan, claims, output)
    source, records = logical_records(_source(plan))
    records = dict(records)
    recipe = _recipe(plan)
    candidate = {
        'kind': 'summary', 'recipe': recipe.name, 'binding': source['binding'],
        'target_capture_id': source['target_capture_id'], 'base_summary_id': source['baseline']['summary_id'],
        'input_hash': plan.logical_input_sha256, 'output_language': 'en',
        'next_actions': [], 'blockers': [], 'limitations': [], 'evidence': [],
    }
    lineage = []

    def append_unique(target, refs):
        target.extend(ref for ref in refs if ref not in target)

    for claim in selected:
        citations, refs = [], []
        for span in claim.citations:
            raw = records[span['record_id']]
            row = decode_json(raw)
            append_unique(refs, [row['ref_id']])
            citations.append({**span, **{key: row[key] for key in
                              ('ref_id', 'json_pointer', 'source_hash', 'capture_id')},
                              'record_sha256': content_hash(row)})
        append_unique(candidate['evidence'], refs)
        if claim.kind == 'next_action':
            candidate['next_actions'].append({**claim.value, 'evidence': refs})
        elif claim.kind in ('blocker', 'limitation'):
            append_unique(candidate[claim.kind + 's'], refs)
        else:
            candidate[claim.kind] = claim.value
        lineage.append({'claim_id': claim.claim_id, 'fragment_key': claim.fragment_key,
                        'kind': claim.kind, 'citations': citations})
    try:
        Draft202012Validator(decode_json(recipe.projection_schema_json.encode())).validate(candidate)
        if len(canonical_bytes(candidate)) > MAX_TASK_BYTES:
            raise ValueError
    except (ValueError, ValidationError):
        raise AnalysisError('ANALYSIS_RESULT_INVALID') from None
    return SummaryProjection(candidate, content_hash(candidate), recipe.projection_schema_sha256, tuple(lineage))
