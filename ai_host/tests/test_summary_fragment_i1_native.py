"""I1 supplements the frozen native journey with its exact two-fragment bound."""
import hashlib
from importlib.metadata import distribution
import json
import os
from pathlib import Path

from ai_host.tests import test_summary_fragment_runtime_join_proposal as frozen
from project_management.tests.summary_fragment_support import FRAGMENT_PROFILE, MERGE_PROFILE


def test_installed_runtime_files_match_all_174_immutable_manifest_entries():
    from ai_host.admission import admit_runtime_candidate

    record = admit_runtime_candidate()
    installed = distribution(record['distribution'])
    observed = {name: hashlib.sha256(installed.locate_file(name).read_bytes()).hexdigest()
                for name in record['packageFiles']}
    assert len(observed) == 174
    assert observed == record['packageFiles']
    assert installed.version == '0.1.1.dev12'
    Path(os.environ['TEMP']).joinpath('runtime-files.json').write_text(json.dumps({
        'version': installed.version, 'wheel_sha256': record['wheelSha256'], 'actual_files': observed,
    }, indent=2), encoding='utf-8')


def test_native_i1_uses_exactly_two_fragments_and_one_merge(monkeypatch):
    starts = []
    original = frozen.RecordingNativePort.start

    def record_start(self, principal, request, *, timeout=None):
        starts.append({'profile_id': request.profile_id, 'key': request.client_run_key,
                       'input_sha256': request.input_sha256,
                       'input_bytes': len(request.input_json.encode()),
                       'profile_sha256': request.profile_definition_sha256,
                       'output_schema_sha256': request.output_schema_sha256,
                       'deadline_at': request.deadline_at.isoformat()})
        return original(self, principal, request, timeout=timeout)

    monkeypatch.setattr(frozen.RecordingNativePort, 'start', record_start)
    try:
        frozen.test_installed_dev12_accepts_one_reopenable_projection_and_excludes_host_secrets()
        assert [row['profile_id'] for row in starts] == [FRAGMENT_PROFILE, FRAGMENT_PROFILE, MERGE_PROFILE]
    finally:
        # Owned runner supplies this isolated artifact directory; no source or secrets are recorded.
        Path(os.environ['TEMP']).joinpath('fragment-starts.json').write_text(json.dumps(starts, indent=2), encoding='utf-8')
