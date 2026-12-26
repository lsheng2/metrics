"""Path-preserving manifest reuse retains the original public reader refusals."""
from dataclasses import replace
import uuid

import pytest

from project_management.app.api.reports import ReportError, ReportLimits, ReportSelection, ReportSourceReader
from project_management.app.domain.capture_values import canonical_bytes, manifest_from_bytes


def scenario():
    from project_management.tests.test_report_source_reader import TestReportSourceReader

    case = TestReportSourceReader()
    case.setUp()
    return case


@pytest.mark.parametrize('fault', [
    'nested-only', 'canonical-incomplete-with-complete-shadow', 'malformed', 'project', 'stage',
    'membership', 'sequence', 'previous-capture', 'older-than-latest',
])
def test_manifest_reuse_preserves_canonical_identity_membership_and_order(fault):
    case = scenario()
    first = case.memory_capture()
    files = first['files']
    path = first['manifest_path']
    manifest = manifest_from_bytes(files[path])
    if fault == 'nested-only':
        files[path.replace('/manifest.json', '/nested/manifest.json')] = files.pop(path)
    elif fault == 'canonical-incomplete-with-complete-shadow':
        files[path.replace('/manifest.json', '/nested/manifest.json')] = files[path]
        files[path] = canonical_bytes(replace(manifest, membership=replace(
            manifest.membership, coverage=replace(manifest.membership.coverage, state='partial'),
        )))
    elif fault == 'malformed':
        files[path] = b'{'
    elif fault in {'project', 'stage'}:
        files[path] = canonical_bytes(replace(manifest, intent=replace(
            manifest.intent, **{fault + '_id': str(uuid.uuid4())},
        )))
    elif fault == 'membership':
        files[path] = canonical_bytes(replace(manifest, membership=replace(
            manifest.membership, coverage=replace(manifest.membership.coverage, state='partial'),
        )))
    elif fault in {'sequence', 'previous-capture'}:
        reference = replace(manifest.snapshots[0], **(
            {'sequence': 2} if fault == 'sequence' else {'previous_capture_id': str(uuid.uuid4())}))
        files[path] = canonical_bytes(replace(manifest, snapshots=(reference,)))
    else:
        following = case.memory_capture(previous=first['ref'], snapshot=first['snapshot'])
        files.update(following['files'])
    archive, repository = case.memory_archive(files)
    before = dict(repository.files)
    with pytest.raises(ReportError) as denied:
        case.read_memory_report(archive, repository, first['capture_id'])
    assert denied.value.code == 'REPORT_SOURCE_CHANGED'
    assert repository.files == before


def test_manifest_count_limit_precedes_body_fetch():
    case = scenario()
    first = case.memory_capture()
    following = case.memory_capture(previous=first['ref'], snapshot=first['snapshot'])
    archive, repository = case.memory_archive({**first['files'], **following['files']})
    with pytest.raises(ReportError) as denied:
        ReportSourceReader(archive, case.contract, ReportLimits(max_captures=1)).read(
            case.actor, case.project.id, case.stage.id, ReportSelection(following['capture_id']),
        )
    assert denied.value.code == 'REPORT_LIMIT'
    assert not repository.reads
