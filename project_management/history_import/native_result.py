"""Historical decisions are verified provenance, never PM summary acceptance."""

from project_management.app.domain.history_import_values import (
    canonical_bytes, content_hash, decode_json, identifier, require, shape, timestamp,
)
from .native_capture import material


def baseline_ticket(model_input, source):
    """Verify the native first-capture singleton, not a general delta engine."""
    shape(model_input, 'schema_version batch_id workspace_id output_language analysis_policy_hash tickets')
    require(type(model_input['schema_version']) is int and model_input['schema_version'] == 1)
    identifier(model_input['batch_id'])
    require(model_input['workspace_id'] == source['workspace_id'])
    tickets = model_input['tickets']
    require(type(tickets) is list and len(tickets) == 1)
    ticket = tickets[0]
    shape(ticket, 'delta previous_summary evidence')
    require(ticket['previous_summary'] is None)
    # A later first summary needs the full multi-capture observation engine.
    # Do not silently project that input down to its final source.
    require(source['previous_capture_id'] is None and type(source['capture_sequence']) is int
            and source['capture_sequence'] == 1 and source['consistent_read'] is True)
    require(not source['field_history'] and not source['attachments'])
    require(all(source['coverage'][name]['state'] == 'complete' for name in ('fields', 'comments', 'history')))
    require(type(source['raw_fields']) is dict)
    identity = {key: source[key] for key in ('workspace_id', 'rule_hash', 'principal_id', 'issue_id')}
    observations = []
    for name, value in sorted(source['raw_fields'].items()):
        pointer = '/raw_fields/' + name.replace('~', '~0').replace('/', '~1')
        observations.append((pointer, 'field', name, value,
                             'dependency_changed' if name == 'issuelinks' else 'field_changed'))
    for name in ('issue_key', 'detail_updated'):
        observations.append(('/' + name, 'field', name, source[name], 'field_changed'))
    for position, comment in enumerate(source['comments']):
        require(type(comment['id']) is str)
        observations.append((f'/comments/{position}', 'comment', comment['id'], comment, 'comment_added'))
    changes, resolved = [], []
    for pointer, kind, source_id, value, change_kind in observations:
        reference = {**identity, 'capture_id': source['capture_id'], 'kind': kind,
                     'source_id': source_id, 'json_pointer': pointer, 'source_hash': source['source_hash']}
        change_id = content_hash({
            'capture_id': source['capture_id'], 'kind': change_kind, 'source_id': source_id,
            'before': None, 'after': reference,
        })
        changes.append({
            'change_id': change_id, 'capture_sequence': source['capture_sequence'], 'kind': change_kind,
            'source_id': source_id, 'before_ref': None, 'after_ref': reference, 'before': None,
            'after': value, 'observed_at': source['fetched_at'], 'source_complete': True,
        })
        resolved.append({'reference': reference, 'value': value})
    expected = {
        **identity, 'base_summary_id': None, 'base_capture_id': None,
        'target_capture_id': source['capture_id'], 'changes': changes,
        'current_facts': {key: source[key] for key in ('issue_key', 'detail_updated', 'raw_fields')},
        'context_refs': [], 'coverage': source['coverage'], 'source_versions': [{
            key: source[key] for key in ('capture_id', 'capture_sequence', 'source_hash', 'consistent_read', 'coverage')
        }], 'mode': 'baseline', 'warnings': [], 'projection_anchor_capture_id': None,
    }
    # Canonical comparison preserves JSON types (True is not the integer 1).
    # Every supplied ref/value is matched to a closed source, including scalars
    # and comments; outer input/result hashes cannot substitute for this proof.
    require(canonical_bytes(ticket['delta']) == canonical_bytes(expected))
    require(canonical_bytes(ticket['evidence']) == canonical_bytes(resolved))
    return {canonical_bytes(row['reference']) for row in resolved}


def accepted(reader, commit, manifest, files, capture_sources):
    seen, used = set(), set()
    for decision in manifest['acceptance_decisions']:
        shape(decision, 'issue_id summary_id target_capture_id base_summary_id analysis_policy_hash input_hash '
              'generated_at projection_anchor_capture_id decision summary_ref expected_summary_id mode '
              'source_hash rule_hash principal_id')
        require(decision.get('decision') == 'accept')
        issue = decision['issue_id']
        require(issue in capture_sources and issue not in seen)
        seen.add(issue)
        source = capture_sources[issue]
        path = f"runs/{manifest['run_id']}/analysis/{issue}.json"
        require(decision['summary_ref'] == path and path in files)
        body = decode_json(files[path])
        shape(body, 'issue_id summary_id target_capture_id base_summary_id analysis_policy_hash input_hash '
              'generated_at projection_anchor_capture_id content_language what current_position next_actions '
              'blockers verification evidence')
        require(body['content_language'] in ('en', 'zh-CN'))
        for key in ('issue_id', 'summary_id', 'target_capture_id', 'base_summary_id',
                    'analysis_policy_hash', 'input_hash', 'generated_at', 'projection_anchor_capture_id'):
            require(body.get(key) == decision.get(key))
        # Non-baseline decisions/anchors require prior-summary closure, not a byte-only shortcut.
        require(body['base_summary_id'] is None and body.get('projection_anchor_capture_id') is None)
        require(decision['mode'] == 'baseline' and decision['expected_summary_id'] is None)
        require((body['target_capture_id'], decision['source_hash'], decision['rule_hash'], decision['principal_id']) ==
                (source['capture_id'], source['source_hash'], source['rule_hash'], source['principal_id']))
        timestamp(body['generated_at'])
        for name in ('what', 'current_position', 'verification'):
            require(type(body[name]) is str)
        policy_path = f"policies/{body['analysis_policy_hash']}.json"
        input_path = f"objects/model-inputs/{body['input_hash']}.json"
        require(policy_path in files and input_path in files)
        used.update((path, policy_path, input_path))
        policy, model_input = decode_json(files[policy_path]), decode_json(files[input_path])
        shape(policy, 'schema_version output_language prompt_version')
        require(policy['schema_version'] == 1 and type(policy['prompt_version']) is str)
        references = baseline_ticket(model_input, source)
        require(policy['output_language'] == body['content_language'] == model_input['output_language'])
        require(model_input['analysis_policy_hash'] == body['analysis_policy_hash'])
        require(model_input['workspace_id'] == reader.contract['workspace_id'])
        evidence = body['evidence']
        require(type(evidence) is list and evidence)
        require(not body['next_actions'] and not body['blockers'])
        for row in evidence:
            require(canonical_bytes(row) in references)
        if issue in reader.visible:
            reader.add(files[path], commit, path, role='summary', issues=(issue,), replace=True)
            reader.summaries.append({
                'source_result_commit': commit, 'source_path': path, 'issue_id': issue,
                'summary_id': body['summary_id'], 'capture_id': source['capture_id'],
                'content_language': body['content_language'], 'generated_at': body['generated_at'],
            })
    require(set(files) == used)


def result(reader, commit, path, manifest, captures):
    shape(manifest, 'schema_version run_id workspace_id capture_commit acceptance_decisions attempts pending '
          'render_status artifacts file_hashes report_sources')
    require(manifest['schema_version'] == 1 and manifest['workspace_id'] == reader.contract['workspace_id'])
    require(not manifest.get('report_source') and not manifest['attempts'] and not manifest['pending'])
    require(manifest['render_status'] == 'complete')
    capture_manifest, capture_sources = captures[manifest['capture_commit']]
    require(manifest['run_id'] == capture_manifest['run_id'])
    require(set(manifest['report_sources']) <= set(capture_sources))
    files = material(reader, commit, manifest, 'result')
    reader.add(reader.io.blob(commit, path), commit, path, role='manifest')
    for name, raw in files.items():
        reader.add(raw, commit, name, issues=tuple(sorted(capture_sources)))
    accepted(reader, commit, manifest, files, capture_sources)
    for issue, ref in manifest['report_sources'].items():
        shape(ref, 'capture_id summary_id summary_ref summary_commit')
        require(ref['capture_id'] == capture_sources[issue]['capture_id'])
        require(ref['summary_commit'] is None)
        matches = [d for d in manifest['acceptance_decisions'] if
                   (d['issue_id'], d['summary_id'], d['summary_ref'], d['target_capture_id']) ==
                   (issue, ref['summary_id'], ref['summary_ref'], ref['capture_id'])]
        require(len(matches) == 1)
    for artifact in manifest['artifacts']:
        shape(artifact, 'artifact_id sha256 size_bytes content_type relative_path')
        reader.add(reader.io.artifact(artifact), None, artifact['relative_path'],
                   content_type=artifact['content_type'], issues=tuple(sorted(capture_sources)))
