"""Committed manifests and copied objects are the only retained read authority."""

import base64

from project_management.app.domain.captures import ArchiveError, RawPageRef
from project_management.app.domain.history_import import (
    HistoricalItem, HistoricalSource, HistoricalSummary, HistoryImportPage, HistoryImportReceipt,
)
from project_management.app.domain.history_import_values import (
    canonical_bytes, content_hash, decode_json, digest, plan_from, require, timestamp,
)
from project_management.storage.objects import ObjectStore
from .authority import current
from .native_jira import JiraDocuments


def manifest_path(import_id):
    digest(import_id)
    return f'history_imports/{import_id}/manifest.json'


def load(service, actor, project_id, stage_id, import_id, target=None):
    from project_management.storage.readonly_catalog import is_readonly_catalog
    if is_readonly_catalog():
        from .protection_read import historical_target, require_history_scope
        require_history_scope(service, actor, project_id)
        if target is None:
            target = historical_target(service, actor, project_id, stage_id, import_id)
    project, stage, repo, binding, ids = target or current(service, actor, project_id, stage_id)
    path = manifest_path(import_id)
    require(path in repo.list_files('history_imports', binding['target_archive_head']), 'IMPORT_NOT_FOUND')
    commit = repo.find_commit_for_path(path, binding['target_archive_head'])
    require(commit is not None, 'IMPORT_NOT_FOUND')
    value = decode_json(repo.read_file(path, commit))
    require(value['schema_version'] == 1 and value['import_id'] == import_id)
    plan = plan_from(value['plan'])
    require((plan.actor_subject, plan.project_id, plan.stage_id) ==
            (actor.subject, str(project_id), str(stage_id)), 'IMPORT_SOURCE_UNAUTHORIZED')
    require(plan.verification == 'historical_only' and plan.can_import)
    stored, custody = service.repository.plan(actor, project_id, stage_id, plan.plan_id)
    require(stored == plan and custody['source_workspace_id'] == value['source_workspace_id'])
    require(value['command_hash'] == content_hash({
        'actor_subject': actor.subject, 'project_id': str(project_id), 'stage_id': str(stage_id),
        'plan_id': plan.plan_id, 'plan_hash': plan.plan_hash,
    }))
    for key in ('target_binding_hash', 'stage_definition_hash', 'membership_hash'):
        require(getattr(plan, key) == binding[key], 'IMPORT_SOURCE_UNAUTHORIZED')
    require(set(plan.issue_ids) <= set(ids), 'IMPORT_SOURCE_UNAUTHORIZED')
    require(import_id == content_hash([
        'pm-history-import-v1', str(project_id), str(stage_id), value['request_id'], plan.plan_hash,
    ]))
    accepted, imported, deadline = (timestamp(value[k]) for k in ('accepted_at', 'imported_at', 'deadline_at'))
    require(timestamp(plan.created_at) <= accepted < timestamp(plan.expires_at) and accepted <= imported < deadline)
    require(repo.parent_for_commit(commit) == plan.target_archive_head)
    require(len(value['objects']) == len(plan.files))
    store = ObjectStore(repo.objects, service.archive.config.limits.max_object_bytes)
    objects = {}
    for file, raw_ref in zip(plan.files, value['objects']):
        require(file.file_id == content_hash([file.source_kind, file.source_commit, file.source_path, file.sha256]))
        ref = RawPageRef(**raw_ref)
        require((ref.page_id, ref.sha256, ref.size_bytes, ref.content_type, ref.request_fingerprint) ==
                (file.file_id, file.sha256, file.size_bytes, file.content_type, plan.plan_hash))
        require(file.file_id not in objects)
        objects[file.file_id] = store.read(ref)
    require(repo.head() == binding['target_archive_head'], 'IMPORT_PLAN_CHANGED')
    receipt = HistoryImportReceipt(
        1, import_id, value['request_id'], plan.plan_id, plan.plan_hash, str(project_id), str(stage_id),
        plan.source, commit, plan.target_archive_head, plan.capture_times,
        value['imported_at'], value['accepted_at'], value['deadline_at'],
        plan.english_baseline_required_issue_ids,
    )
    return receipt, plan, value, objects


def item(service, actor, project_id, stage_id, import_id, item_id):
    receipt, plan, value, objects = load(service, actor, project_id, stage_id, import_id)
    visible = {r['issue_id'] for r in plan.readable_sources}
    require(item_id in visible, 'IMPORT_SOURCE_UNAUTHORIZED')
    lookup = {(f.source_commit, f.source_path): objects[f.file_id] for f in plan.files}
    contract = decode_json(lookup[plan.source.source_commit, 'workspace.lock.json'])
    def source_snapshot(row):
        raw = lookup[row['source_commit'], row['source_ref']]
        value = decode_json(raw)
        if value.get('storage_format') is None:
            return value
        files = {path: data for (commit, path), data in lookup.items() if commit == row['source_commit']}
        return JiraDocuments(files, value['run_id'], contract).snapshot(raw)

    sources = tuple(HistoricalSource(r['source_commit'], r['source_ref'],
                                    source_snapshot(r))
                    for r in plan.readable_sources if r['issue_id'] == item_id)
    summaries = tuple(HistoricalSummary(r['source_result_commit'], r['source_path'],
                                        decode_json(lookup[r['source_result_commit'], r['source_path']]))
                      for r in plan.summaries if r['issue_id'] == item_id)
    # Custody and provenance roles never grant visibility. Unattributed material
    # conservatively belongs to the whole imported population.
    files = tuple(f for f in plan.files
                  if item_id in (f.issue_ids or plan.issue_ids)
                  and set(f.issue_ids or plan.issue_ids) <= visible)
    return HistoricalItem(str(project_id), str(stage_id), import_id, item_id, 'historical_only',
                          value['source_workspace_id'], plan.source.source_commit, receipt.imported_at,
                          sources, summaries, files)


def read_file(service, actor, project_id, stage_id, import_id, file_id):
    _, plan, _, objects = load(service, actor, project_id, stage_id, import_id)
    file = next((f for f in plan.files if f.file_id == file_id), None)
    require(file is not None, 'IMPORT_NOT_FOUND')
    visible = {r['issue_id'] for r in plan.readable_sources}
    require(set(file.issue_ids or plan.issue_ids) <= visible, 'IMPORT_SOURCE_UNAUTHORIZED')
    return objects[file_id]


def listing(service, actor, project_id, stage_id, *, limit, after):
    from project_management.storage.readonly_catalog import is_readonly_catalog
    if is_readonly_catalog():
        from .protection_read import historical_listing
        return historical_listing(service, actor, project_id, stage_id, limit=limit, after=after)
    target = current(service, actor, project_id, stage_id)
    _, _, repo, binding, _ = target
    require(type(limit) is int and 1 <= limit <= 100, 'IMPORT_LIMIT')
    scope = content_hash([actor.subject, str(project_id), str(stage_id), binding['target_archive_head']])
    cursor_id = None
    if after is not None:
        require(type(after) is str and len(after) <= 1024, 'IMPORT_LIMIT')
        cursor = decode_json(base64.b64decode(after, altchars=b'-_', validate=True))
        require(cursor['scope'] == scope, 'IMPORT_PLAN_CHANGED')
        cursor_id = cursor['last']
    paths = repo.list_files('history_imports', binding['target_archive_head'])
    require(len(paths) <= 4096, 'IMPORT_LIMIT')
    receipts = []
    for path in paths:
        parts = path.split('/')
        require(len(parts) == 3 and parts[2] == 'manifest.json')
        receipts.append(load(service, actor, project_id, stage_id, parts[1], target)[0])
    receipts.sort(key=lambda r: (r.imported_at, r.import_id), reverse=True)
    if cursor_id is not None:
        positions = [n for n, r in enumerate(receipts) if r.import_id == cursor_id]
        require(len(positions) == 1, 'IMPORT_PLAN_CHANGED')
        receipts = receipts[positions[0] + 1:]
    selected = tuple(receipts[:limit])
    cursor = (base64.urlsafe_b64encode(canonical_bytes({'scope': scope, 'last': selected[-1].import_id})).decode()
              if len(receipts) > limit else None)
    return HistoryImportPage(selected, cursor)
