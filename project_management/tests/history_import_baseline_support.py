"""Test-only singleton baseline serialization derived from fixed donor source.

Authority: 3d06b7a4a25434ee2fa133c9b4bef5f9c7c1366d:
domain/delta.py:78-127; delta_observation.py:40-72,96-132;
analysis.py:54-86; domain/analysis.py:14-41 (all below src/standup).
This is NOT an incremental delta engine or a donor runtime import.
"""

from copy import deepcopy

from project_management.tests.history_import_source_support import canonical, digest


def baseline_input(source, policy_hash, language):
    """AnalysisInput.document for this fixture's complete first capture only.

    Retain historical language, including zh-CN; this does not assert current
    English policy/summary acceptance. The ordinary fixed-donor producer requires
    English, whereas the retained historical importer deliberately does not.
    """
    assert source['previous_capture_id'] is None and source['capture_sequence'] == 1
    assert source['consistent_read']
    assert source['coverage']['fields']['state'] == source['coverage']['comments']['state'] == 'complete'
    assert source['coverage']['history']['state'] == 'complete'
    assert not source['field_history'] and not source['attachments']
    identity = {k: source[k] for k in ('workspace_id', 'rule_hash', 'principal_id', 'issue_id')}
    observations = [
        ('/raw_fields/' + name.replace('~', '~0').replace('/', '~1'), 'field', name,
         value, 'dependency_changed' if name == 'issuelinks' else 'field_changed')
        for name, value in sorted(source['raw_fields'].items())
    ]
    observations += [(f'/{name}', 'field', name, source[name], 'field_changed')
                     for name in ('issue_key', 'detail_updated')]
    observations += [(f'/comments/{n}', 'comment', row['id'], row, 'comment_added')
                     for n, row in enumerate(source['comments'])]
    changes, evidence = [], []
    for pointer, kind, identifier, value, change_kind in observations:
        ref = dict(**identity, capture_id=source['capture_id'], kind=kind,
                   source_id=identifier, json_pointer=pointer, source_hash=source['source_hash'])
        change_id = digest(canonical(dict(capture_id=source['capture_id'], kind=change_kind,
                                          source_id=identifier, before=None, after=ref)))
        changes.append(dict(change_id=change_id, capture_sequence=source['capture_sequence'],
                            kind=change_kind, source_id=identifier, before_ref=None, after_ref=ref,
                            before=None, after=value, observed_at=source['fetched_at'], source_complete=True))
        # _refs visits each change after-ref; subsequent raw-field refs duplicate
        # these and retain their first insertion position. No prior/context refs.
        evidence.append(dict(reference=ref, value=value))
    packet = dict(
        **identity, base_summary_id=None, base_capture_id=None, target_capture_id=source['capture_id'],
        changes=changes, current_facts={k: source[k] for k in ('issue_key', 'detail_updated', 'raw_fields')},
        context_refs=[], coverage=source['coverage'],
        source_versions=[{k: source[k] for k in (
            'capture_id', 'capture_sequence', 'source_hash', 'consistent_read', 'coverage',
        )}], mode='baseline', warnings=[], projection_anchor_capture_id=None,
    )
    # The caller-selected batch is provenance, not a current target authority.
    # document() retains batch_id and removes only the self-referential input_hash.
    return deepcopy(dict(
        schema_version=1, batch_id='run-1-101', workspace_id=source['workspace_id'],
        analysis_policy_hash=policy_hash, output_language=language,
        tickets=[dict(delta=packet, previous_summary=None, evidence=evidence)],
    ))
