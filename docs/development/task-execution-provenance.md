# Task Execution Provenance

The B2 source adapter carries required `TaskDispatch.provenance` as a
Dashboard-owned `TaskExecutionProvenance`, not a runtime object in the domain.
Its nested durable format is version1. Configured/requested model identity stays
separate from provider-reported labels; incomplete and multiple-model observations
are preserved through snapshot/result, accepted summary and report-assist storage.
Model labels are provider claims, not business acceptance or proof of model weights.

The strict readers reject missing/extra fields, unsupported versions and
inconsistent facts without modifying historical bytes, hashes or run keys.
Summary readers retain `ANALYSIS_RESULT_INVALID`; assist observations retain
`REPORT_ARTIFACT_INVALID` and candidates retain `REPORT_AI_RESULT_INVALID`.
There is no backfill or legacy-format fallback. The selected dev12 candidate is
bound by the [runtime manifest](../../ai_host/runtime_artifact.json). Deploying AIB domain v4
against v2/v3 stores is refused; rollout handling remains separately approved.

The adapter owns the explicit runtime-to-domain mapping in `ai_host/task_runs.py`.
The domain value is in `project_management/app/domain/task_provenance.py`;
`task_run_codec.py` reconstructs it only from the exact versioned field set.
Compact `result_reference` remains a correlation/digest reference rather than a
second full observation.

Qualification uses the frozen adapter round-trip and actual summary Git/assist
file-reopen tests in `test_provenance_contract_proposal.py` and
`test_provenance_durable_proposal.py`, plus existing summary/authoring joins and
the [isolated reporting test entry](reporting-delivery.md). Source evidence and
private-wheel evidence do not replace formal candidate admission.
The [bounded qualification receipt](../../openspec/changes/embed-ai-base-runtime-in-process/evidence/dev12-b2-private-20261202.json)
records the earlier private-wheel consumer slice and independent source review,
not the later immutable dev12 admission or human acceptance.
The [F17 integration receipt](../../openspec/changes/embed-ai-base-runtime-in-process/evidence/f17-b2-integration-20261202.json)
adds merged-tree meeting/storage regressions, boundary ratchets and installed
summary/authoring/publication/restart checks. It does not release F17 M4 or
qualify a later formal candidate or authorize real-state migration.

The approved contract and its setup-only test amendment remain in the
[embedded-runtime design](../../openspec/changes/embed-ai-base-runtime-in-process/design.md).

The [immutable dev12 admission receipt](../../openspec/changes/embed-ai-base-runtime-in-process/evidence/dev12-candidate-admission-20261202.json)
binds the selected wheel to fresh installation, runtime433/2 deferred M13 xfails,
business92, shared-host24 and full project-management1029 checks. Candidate
admission does not close F13/F7, host drain, M13, deployment or human acceptance.
