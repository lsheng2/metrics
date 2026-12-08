"""Private plain-snapshot adapter; unqualified native variants fail closed."""

import re

from project_management.app.domain.history_import_values import (
    content_hash, decode_json, identifier, require, sha256_bytes, shape, timestamp,
)
from .native_jira import JiraDocuments, principal


def material(reader, commit, manifest, kind):
    run = re.escape(manifest['run_id'])
    patterns = {
        'capture': (
            r'raw/issues/[0-9]+/(?:snapshot|fields)\.json',
            r'source-identities/[0-9]+/[1-9][0-9]*-[A-Za-z0-9][A-Za-z0-9_-]{0,127}\.json',
            rf'runs/{run}/jira-evidence/[1-9][0-9]*\.json',
            rf'runs/{run}/jira-evidence/segments/[1-9][0-9]*/[0-9]+\.json',
        ),
        'result': (
            rf'runs/{run}/analysis/[0-9]+\.json',
            r'objects/model-inputs/[a-f0-9]{64}\.json',
            r'policies/[a-f0-9]{64}\.json',
        ),
    }
    require(type(manifest['file_hashes']) is dict)
    files = {}
    for path, expected in manifest['file_hashes'].items():
        require(any(re.fullmatch(pattern, path) for pattern in patterns[kind]))
        raw = reader.io.blob(commit, path)
        require(sha256_bytes(raw) == expected)
        if path.startswith(('policies/', 'objects/model-inputs/')):
            require(path.rsplit('/', 1)[-1] == expected + '.json')
            require(decode_json(raw).get('storage_format') is None)
        files[path] = raw
    return files


def validate_scope(manifest, contract):
    shape(manifest, 'schema_version run_id workspace_id rule_hash previous_capture_commit '
          'scope sources partial_sources deltas pending file_hashes')
    require(manifest['schema_version'] == 1 and manifest['workspace_id'] == contract['workspace_id'])
    identifier(manifest['run_id'])
    require(manifest['rule_hash'] == contract['rule_hash'])
    scope = manifest['scope']
    shape(scope, 'workspace_id run_id rule_hash principal_id resolved_at complete members '
          'membership_hash entered left reentered')
    require((scope['workspace_id'], scope['run_id'], scope['rule_hash'], scope['principal_id']) ==
            (contract['workspace_id'], manifest['run_id'], contract['rule_hash'], contract['approved_principal_id']))
    require(scope['complete'] is True)
    timestamp(scope['resolved_at'])
    ids = [row['issue_id'] for row in scope['members']]
    require(all(type(i) is str and re.fullmatch('[1-9][0-9]{0,63}', i) for i in ids))
    require(len(ids) == len(set(ids)) and content_hash(sorted(ids)) == scope['membership_hash'])
    # Delta/progress/partial/reentry formats need their own transitive verifier.
    require(not manifest.get('deltas') and not manifest.get('partial_sources')
            and not manifest.get('pending') and not scope.get('reentered'))
    require(set(manifest['sources']) == set(ids))
    return set(ids)


def capture(reader, commit, path, manifest):
    ids = validate_scope(manifest, reader.contract)
    files = material(reader, commit, manifest, 'capture')
    documents = JiraDocuments(files, manifest['run_id'], reader.contract)
    reader.add(reader.io.blob(commit, path), commit, path, role='manifest')
    visible = ids & reader.visible if reader.retaining else set()
    snapshots = {}
    for issue, ref in manifest['sources'].items():
        shape(ref, 'capture_id source_hash source_ref archive_commit')
        require(ref['archive_commit'] is None)
        source_path = f'raw/issues/{issue}/snapshot.json'
        require(ref['source_ref'] == source_path and source_path in files)
        snapshot = documents.snapshot(files[source_path])
        shape(snapshot, 'schema_version workspace_id rule_hash principal_id issue_id issue_key capture_id '
              'capture_sequence previous_capture_id fetched_at search_updated detail_updated consistent_read '
              'raw_fields comments field_history attachments coverage source_hash')
        require(snapshot.get('storage_format') is None)
        require(snapshot['schema_version'] == 1 and snapshot['issue_id'] == issue)
        require((snapshot['workspace_id'], snapshot['rule_hash'], snapshot['principal_id']) ==
                (reader.contract['workspace_id'], reader.contract['rule_hash'],
                 reader.contract['approved_principal_id']))
        require(snapshot['capture_id'] == ref['capture_id'] and snapshot['source_hash'] == ref['source_hash'])
        identifier(snapshot['capture_id'])
        previous = reader.last_sources.get(issue)
        require(snapshot['capture_sequence'] == (previous['capture_sequence'] + 1 if previous else 1))
        require(snapshot['previous_capture_id'] == (previous['capture_id'] if previous else None))
        timestamp(snapshot['fetched_at'])
        require(snapshot['consistent_read'] is True)
        # History/attachment and comparison/delta projections require F2 semantic
        # closure. Refuse them rather than certify only their enclosing JSON hash.
        require(not snapshot['field_history'] and not snapshot['attachments'])
        for component in ('fields', 'comments', 'history'):
            require(snapshot['coverage'][component]['state'] == 'complete')
        require(snapshot['coverage']['attachments']['state'] in ('complete', 'not_requested'))
        for component, count in (('comments', len(snapshot['comments'])), ('history', 0), ('attachments', 0)):
            coverage = snapshot['coverage'][component]
            shape(coverage, 'state expected_count observed_count reason')
            for name in ('expected_count', 'observed_count'):
                require(coverage[name] is None or type(coverage[name]) is int and coverage[name] == count)
                require(coverage['state'] != 'complete' or coverage[name] == count)
        comments = snapshot['comments']
        require(type(comments) is list)
        require(len({c['id'] for c in comments}) == len(comments))
        require(snapshot['coverage']['comments']['observed_count'] == len(comments))
        for comment in comments:
            shape(comment, 'id body author_id update_author_id created updated visibility raw')
            require(all(comment[k] == comment['raw'][k] for k in ('id', 'body', 'created', 'updated')))
            for key, raw_key in (('author_id', 'author'), ('update_author_id', 'updateAuthor')):
                require(comment[key] == principal(comment['raw'].get(raw_key)))
            require(comment['visibility'] == comment['raw'].get('visibility'))
        require(snapshot['source_hash'] == content_hash({k: snapshot[k] for k in (
            'issue_id', 'issue_key', 'detail_updated', 'raw_fields', 'comments', 'field_history', 'attachments',
        )}))
        if previous:
            old_comments = {c['id']: c for c in previous['comments']}
            new_comments = {c['id']: c for c in comments}
            require(set(old_comments) <= set(new_comments))
            require(all(old_comments[key]['visibility'] == new_comments[key]['visibility'] for key in old_comments))
        marker_path = f"source-identities/{issue}/{snapshot['capture_sequence']}-{snapshot['capture_id']}.json"
        require(marker_path in files)
        marker = decode_json(files[marker_path])
        require(marker == {
            **{k: snapshot[k] for k in ('issue_id', 'capture_id', 'capture_sequence', 'previous_capture_id', 'source_hash')},
            'schema_version': 1, 'run_id': manifest['run_id'], 'source_ref': source_path,
            'sha256': sha256_bytes(files[source_path]),
        })
        fields = files.get(f'raw/issues/{issue}/fields.json')
        require(fields is None or decode_json(fields) == snapshot['raw_fields'])
        reader.last_sources[issue] = snapshot
        reader.snapshots[issue, snapshot['capture_id']] = snapshot
        snapshots[issue] = snapshot
        if issue in visible:
            reader.readable.append({
                'issue_id': issue, 'capture_id': snapshot['capture_id'], 'source_ref': source_path,
                'source_commit': commit, 'source_hash': snapshot['source_hash'], 'coverage': snapshot['coverage'],
            })
    for name, raw in files.items():
        match = re.match(r'(?:raw/issues/|source-identities/)([0-9]+)/', name)
        if name.startswith(f"runs/{manifest['run_id']}/jira-evidence/"):
            # A response may contain other items. Treat raw pages/parts as shared.
            reader.add(raw, commit, name, issues=tuple(sorted(ids)))
            continue
        require(match is not None and match[1] in ids)
        role = 'evidence' if match[1] in visible else 'provenance_only'
        reader.add(raw, commit, name, role=role, issues=(match[1],))
    documents.complete()
    return snapshots
