"""Additional synthetic variants; frozen proposal fixtures remain untouched."""

from copy import deepcopy

from project_management.tests.history_import_source_support import NativeSource, canonical, digest


class MixedSource(NativeSource):
    def add_capture(self, source, *, segments=False, absent=False, mutation=None):
        run = f'run-{len(self.captures) + 1}'
        ids = ('102',) if absent else ('101', '102')
        files, refs = {}, {}
        for issue in ids:
            row = deepcopy(source)
            row['issue_id'], row['issue_key'] = issue, 'SYN-' + issue
            row['source_hash'] = digest(canonical({k: row[k] for k in (
                'issue_id', 'issue_key', 'detail_updated', 'raw_fields', 'comments', 'field_history', 'attachments',
            )}))
            # Keep the original issue key/hash for the existing native summary.
            if issue == '101':
                row = source
            path = f'raw/issues/{issue}/snapshot.json'
            files[path] = canonical(row)
            files[f'raw/issues/{issue}/fields.json'] = canonical(row['raw_fields'])
            marker = {k: row[k] for k in (
                'issue_id', 'capture_id', 'capture_sequence', 'previous_capture_id', 'source_hash',
            )}
            files[f"source-identities/{issue}/{row['capture_sequence']}-{row['capture_id']}.json"] = canonical({
                **marker, 'schema_version': 1, 'run_id': run, 'source_ref': path, 'sha256': digest(files[path]),
            })
            refs[issue] = dict(capture_id=row['capture_id'], source_hash=row['source_hash'],
                               source_ref=path, archive_commit=None)
        manifest = dict(
            schema_version=1, run_id=run, workspace_id='synthetic', rule_hash=self.contract['rule_hash'],
            previous_capture_commit=self.captures[-1] if self.captures else None,
            scope=dict(workspace_id='synthetic', run_id=run, rule_hash=self.contract['rule_hash'],
                       principal_id='old-principal', resolved_at=source['fetched_at'], complete=True,
                       members=[dict(issue_id=i, issue_key='SYN-' + i, marker=source['fetched_at'],
                                     source_group='primary') for i in ids],
                       membership_hash=digest(canonical(sorted(ids))), entered=list(ids),
                       left=['101'] if absent else [], reentered=[]),
            sources=refs, partial_sources={}, deltas={}, pending=[],
            file_hashes={p: digest(raw) for p, raw in files.items()},
        )
        self.captures.append(self.commit({**files, f'runs/{run}/capture.json': canonical(manifest)}))
