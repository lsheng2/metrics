"""Synthetic native donor bytes only; never import or execute the donor runtime."""

import base64
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess


TIME = '2026-10-23T00:01:00+00:00'


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode()


def digest(raw):
    return sha256(raw).hexdigest()


def git(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT='0')
    return subprocess.check_output(
        ['git', '-c', 'core.autocrlf=false', '-c', 'core.hooksPath=' + os.devnull,
         '-c', 'user.name=Import Fixture', '-c', 'user.email=import@example.test',
         '-C', str(root), *args], env=env, stderr=subprocess.PIPE, timeout=15,
    )


def tree(root):
    return {p.relative_to(root).as_posix(): digest(p.read_bytes())
            for p in root.rglob('*') if p.is_file()}


def snapshot(sequence, rule):
    comments = [
        dict(id=str(100 + n), body=chr(64 + n), author_id=None, update_author_id=None,
             created=TIME, updated=TIME, visibility=None,
             raw=dict(id=str(100 + n), body=chr(64 + n), created=TIME, updated=TIME))
        for n in range(1, sequence + 1)
    ]
    component = dict(state='complete', expected_count=None, observed_count=None, reason=None)
    value = dict(
        schema_version=1, workspace_id='synthetic', rule_hash=rule,
        principal_id='old-principal', issue_id='101', issue_key='SYN-1',
        capture_id=f'capture-{sequence}', capture_sequence=sequence,
        previous_capture_id=f'capture-{sequence - 1}' if sequence > 1 else None,
        fetched_at=f'2026-10-23T00:0{sequence}:00+00:00',
        search_updated=None, detail_updated=TIME, consistent_read=True,
        raw_fields=dict(summary='原始故障', description='Original\r\ntext',
                        status={'id': '1', 'name': 'Open', 'statusCategory': {'key': 'new'}}, resolution=None,
                        assignee=None, reporter=None, priority={'name': 'Major'},
                        created=TIME, updated=TIME, fixVersions=[], versions=[],
                        labels=[], issuelinks=[]),
        comments=comments, field_history=[], attachments=[],
        coverage=dict(fields=component,
                      comments={**component, 'expected_count': sequence, 'observed_count': sequence},
                      history={**component, 'expected_count': 0, 'observed_count': 0},
                      attachments=dict(state='not_requested', expected_count=None,
                                       observed_count=None, reason='metadata_only')),
    )
    value['source_hash'] = digest(canonical({k: value[k] for k in (
        'issue_id', 'issue_key', 'detail_updated', 'raw_fields', 'comments', 'field_history', 'attachments',
    )}))
    return value


def segmented(source, run):
    """Exact jira-snapshot-refs-v1 and jira-json-segments-v1 physical formats."""
    meta = {k: v for k, v in source.items()
            if k not in ('raw_fields', 'comments', 'field_history', 'attachments', 'search_updated')}
    result = {}
    for number, path, params, payload in (
        (1, '/rest/api/2/issue/101', {'fields': '*all'},
         {'id': '101', 'key': 'SYN-1', 'fields': source['raw_fields']}),
        (2, '/rest/api/2/issue/101/comment', {'startAt': 0, 'maxResults': 100},
         {'comments': [c['raw'] for c in source['comments']], 'total': len(source['comments'])}),
    ):
        origin = 'https://source.example.test'
        binding = {k: source[k] for k in ('workspace_id', 'rule_hash', 'principal_id',
                   'issue_id', 'capture_id', 'capture_sequence', 'previous_capture_id')}
        envelope = dict(schema_version=1, workspace_id='synthetic', run_id=run,
                        rule_hash=source['rule_hash'], principal_id='old-principal',
                        jira_instance_id='old-instance', origin=origin,
                        response=dict(request_number=number, path=path, parameters=params,
                                      payload=payload, sha256=digest(canonical(payload)),
                                      binding={**binding, 'run_id': run}, origin=origin,
                                      validation='json_object'))
        raw = canonical(envelope)
        logical = f'runs/{run}/jira-evidence/{number}.json'
        parts = []
        for index, offset in enumerate(range(0, len(raw), 512)):
            part = f'runs/{run}/jira-evidence/segments/{number}/{index}.json'
            parts.append(part)
            result[part] = canonical(dict(index=index, data=base64.b64encode(raw[offset:offset + 512]).decode()))
        result[logical] = canonical(dict(storage_format='jira-json-segments-v1',
            logical_path=logical, byte_length=len(raw), chunk_bytes=512,
            sha256=digest(raw), segments=parts))
    result['raw/issues/101/snapshot.json'] = canonical(dict(
        storage_format='jira-snapshot-refs-v1', run_id=run, source=meta,
        issue_response=1, comments=[[2, n] for n in range(len(source['comments']))],
        history_count=0, attachment_count=0, search_updated=None,
    ))
    return result


class NativeSource:
    """No installation, credentials, real histories, runtime operations or provider IO."""

    def __init__(self, root, *, segments=False, language='zh-CN', mutation=None):
        self.root = root
        self.archive = root / 'archive'
        self.archive.mkdir(parents=True)
        git(self.archive, 'init', '--initial-branch=main')
        identity = dict(schema_version=1, workspace_id='synthetic', program_id='old',
                        stage_id='old', jira_instance_id='old-instance',
                        source={'kind': 'jql', 'jql': 'project = SYN'},
                        membership_mode='dynamic',
                        locked_definition={'effective_jql': 'project = SYN', 'filters': {}},
                        frozen_issue_ids=[], approved_principal_id='old-principal',
                        resolver_version='test-v1')
        rule_identity = {key: value for key, value in identity.items() if key != 'schema_version'}
        self.contract = dict(**identity, rule_hash=digest(canonical(rule_identity)),
                             approved_actor_id='old-owner', approved_at=TIME)
        self.material = {}
        self.commit({
            'bootstrap.json': canonical(dict(schema_version=1, workspace_id='synthetic',
                installation_id='installation-synthetic', operation_id='bootstrap-synthetic',
                git_settings=dict(git_author_name='Import Fixture', git_author_email='import@example.test',
                                  git_branch='main', data_remote=None))),
            'workspace.lock.json': canonical(self.contract),
        })
        self.captures, self.sources = [], []
        for sequence in range(1, 4):
            source = snapshot(sequence, self.contract['rule_hash'])
            self.sources.append(source)
            self.add_capture(source, segments=segments, mutation=mutation if sequence == 3 else None)
        self.add_result(language)
        self.head = self.commit_id()
        self.expected_files = {key: raw for key, raw in self.material.items()
                               if key[1] not in ('bootstrap.json', 'workspace.lock.json')}
        for path in ('bootstrap.json', 'workspace.lock.json'):
            self.expected_files[(self.head, path)] = git(self.archive, 'show', f'{self.head}:{path}')

    def commit_id(self):
        return git(self.archive, 'rev-parse', 'HEAD').decode().strip()

    def commit(self, values):
        for path, raw in values.items():
            target = self.archive / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        git(self.archive, 'add', '--', *values)
        git(self.archive, 'commit', '-m', 'synthetic history')
        commit = self.commit_id()
        self.material.update({(commit, p): raw for p, raw in values.items()})
        return commit

    def add_capture(self, source, *, segments=False, absent=False, mutation=None):
        run = f'run-{len(self.captures) + 1}'
        path = 'raw/issues/101/snapshot.json'
        files = {} if absent else (segmented(source, run) if segments else {
            path: canonical(source), 'raw/issues/101/fields.json': canonical(source['raw_fields']),
        })
        if mutation:
            logical = f'runs/{run}/jira-evidence/1.json'
            descriptor = json.loads(files[logical])
            if mutation == 'missing':
                del files[descriptor['segments'][0]]
            else:
                descriptor['segments'][0] = {
                    'self': logical, 'order': descriptor['segments'][-1],
                    'foreign': 'runs/other/jira-evidence/segments/1/0.json',
                }[mutation]
                files[logical] = canonical(descriptor)
        if not absent:
            marker = {k: source[k] for k in ('issue_id', 'capture_id', 'capture_sequence', 'previous_capture_id', 'source_hash')}
            files[f"source-identities/101/{source['capture_sequence']}-{source['capture_id']}.json"] = canonical(
                dict(**marker, schema_version=1, run_id=run, source_ref=path, sha256=digest(files[path])))
        manifest = dict(schema_version=1, run_id=run, workspace_id='synthetic',
            rule_hash=self.contract['rule_hash'], previous_capture_commit=self.captures[-1] if self.captures else None,
            scope=dict(workspace_id='synthetic', run_id=run, rule_hash=self.contract['rule_hash'],
                principal_id='old-principal', resolved_at=source['fetched_at'], complete=True,
                members=[] if absent else [dict(issue_id='101', issue_key='SYN-1', marker=TIME, source_group='primary')],
                membership_hash=digest(canonical([] if absent else ['101'])),
                entered=[] if absent else ['101'], left=['101'] if absent else [], reentered=[]),
            sources={} if absent else {'101': dict(capture_id=source['capture_id'],
                source_hash=source['source_hash'], source_ref=path, archive_commit=None)},
            partial_sources={}, deltas={}, pending=[], file_hashes={p: digest(raw) for p, raw in files.items()})
        self.captures.append(self.commit({**files, f'runs/{run}/capture.json': canonical(manifest)}))

    def add_result(self, language):
        from project_management.tests.history_import_baseline_support import baseline_input

        source = self.sources[0]
        policy = canonical(dict(schema_version=1, output_language=language, prompt_version='synthetic'))
        payload = canonical(baseline_input(source, digest(policy), language))
        path = 'runs/run-1/analysis/101.json'
        summary = dict(issue_id='101', summary_id='old-summary', target_capture_id='capture-1',
            base_summary_id=None, analysis_policy_hash=digest(policy), input_hash=digest(payload),
            generated_at=TIME, projection_anchor_capture_id=None, content_language=language,
            what='启动失败', current_position='Awaiting retest.', next_actions=[], blockers=[],
            verification='Not verified.', evidence=[dict(workspace_id='synthetic',
                rule_hash=source['rule_hash'], principal_id='old-principal', issue_id='101',
                capture_id='capture-1', kind='field', source_id='summary',
                json_pointer='/raw_fields/summary', source_hash=source['source_hash'])])
        decision = {k: summary[k] for k in ('issue_id', 'summary_id', 'target_capture_id', 'base_summary_id',
                    'analysis_policy_hash', 'input_hash', 'generated_at', 'projection_anchor_capture_id')}
        decision.update(decision='accept', summary_ref=path, expected_summary_id=None, mode='baseline',
                        source_hash=source['source_hash'], rule_hash=source['rule_hash'], principal_id='old-principal')
        self.summary_raw = canonical(summary)
        files = {path: self.summary_raw, f'policies/{digest(policy)}.json': policy,
                 f'objects/model-inputs/{digest(payload)}.json': payload}
        self.report = b'original retained report\r\n'
        artifact = self.root / 'artifacts' / digest(self.report) / 'payload'
        artifact.parent.mkdir(parents=True)
        artifact.write_bytes(self.report)
        result = dict(schema_version=1, run_id='run-1', workspace_id='synthetic',
            capture_commit=self.captures[0], acceptance_decisions=[decision], attempts=[], pending=[],
            render_status='complete', artifacts=[dict(artifact_id=digest(self.report), sha256=digest(self.report),
                size_bytes=len(self.report), content_type='text/plain', relative_path=f'{digest(self.report)}/payload')],
            file_hashes={p: digest(raw) for p, raw in files.items()},
            report_sources={'101': dict(capture_id='capture-1', summary_id='old-summary', summary_ref=path, summary_commit=None)})
        self.commit({**files, 'runs/run-1/result.json': canonical(result)})
