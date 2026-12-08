"""Historical decisions are verified provenance, never PM summary acceptance."""

from project_management.app.domain.history_import_values import decode_json, require, shape, timestamp
from .native_capture import material


def accepted(reader, commit, manifest, files, capture_sources):
    seen = set()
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
        policy, model_input = decode_json(files[policy_path]), decode_json(files[input_path])
        shape(model_input, 'schema_version workspace_id output_language analysis_policy_hash tickets')
        require(policy['output_language'] == body['content_language'] == model_input['output_language'])
        require(model_input['analysis_policy_hash'] == body['analysis_policy_hash'])
        require(model_input['workspace_id'] == reader.contract['workspace_id'])
        require(not model_input['tickets'])
        evidence = body['evidence']
        require(type(evidence) is list and evidence)
        require(not body['next_actions'] and not body['blockers'])
        for row in evidence:
            shape(row, 'workspace_id rule_hash principal_id issue_id capture_id kind source_id json_pointer source_hash')
            origin = reader.snapshots.get((issue, row['capture_id']))
            require(origin is not None and origin['capture_sequence'] <= source['capture_sequence'])
            for name in ('workspace_id', 'rule_hash', 'principal_id', 'issue_id', 'source_hash'):
                require(row[name] == origin[name])
            # Other native evidence kinds require their semantic resolvers in F2.
            require(row['kind'] == 'field' and row['json_pointer'] == '/raw_fields/' + row['source_id'])
            require(row['source_id'] in origin['raw_fields'])
        if issue in reader.visible:
            reader.add(files[path], commit, path, role='summary', issues=(issue,), replace=True)
            reader.summaries.append({
                'source_result_commit': commit, 'source_path': path, 'issue_id': issue,
                'summary_id': body['summary_id'], 'capture_id': source['capture_id'],
                'content_language': body['content_language'], 'generated_at': body['generated_at'],
            })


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
                   content_type=artifact['content_type'])
