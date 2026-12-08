# W3.LISTS.D Proposed Scope And Oracle Succession

Status: APPROVED FOR IMPLEMENTATION at Checkpoint1,2026-12-08T15:13:50.338+08:00,
for `d7dc419e9782ec562a497888e4e10ffdbb645a46`; not feature qualification.
Drafted against product HEAD `88a849e`; approval-time proposal text below is retained.
`tasks.md` is the only execution ledger. This packet neither implements D nor
reopens the withdrawn current F1 blocker. It requests **one explicit human
scope/oracle succession checkpoint**, covering this contract, patch, scenarios
and exact test/support bytes. Approval cannot be inferred from XFAIL or review.

## Approved D6 Cancellation Oracle Correction

Human approval2026-12-08T16:36:11.630+08:00 ("批准") authorizes only the
same-node amendment to
`test_qualified_capture_preserves_local_series_and_original_attempt_cancellation`.
It preserves the original2s timeout,1s callback cap and every original
request/principal/profile/key/budget check, including when cancellation is pending.
Terminal success requires a validated, settled canceled snapshot. Pending requires
exact runtime_call_timeout, persisted cancel intent and matching durable timeout
observation/run identity; it is never counted as terminal cancellation.
One same-attempt `recover()` uses its separate existing observation budget
(advance's normal30s window, cancellation cap at most10s), not a renewed original
call or task deadline. Both outcomes retain original authority and history;
no second start or wall-clock settlement guarantee is added. Existing deterministic
same-deadline and acknowledgement-versus-observed-snapshot cancellation tests in
`test_summary_analysis.py` remain complementary, not replaced or rerun here.
The d6-first failure and acceptance-owner disposition remain historical failures.
At amendment authoring only the existing D6 body changed and its XFAIL remained.
Subsequent parent qualification and implementation-time marker removal/approved
C5 succession are recorded solely in `tasks.md`, not inferred from this approval.
Definition SHA256 (UTF-8, LF, from `def` through final comment, one final newline):
`0a8030f1bdcf094e36ee1a4d289cb5ffe25a77e5b0291800a42977d64baab49b`.
This technical oracle approval is not D qualification, C5 retirement, publication,
live/model/data/migration authority or human final acceptance.

## Outcome, Non-goals And Budget

An existing owner uses trusted local `project_lists` inspect/preview/confirm-stage,
then captures the approved immutable population through the existing provider
lease and archive. Missing current records remain pending, not deleted or closed.
The approved list is not permission to read a provider or invoke a model.

Proposed budget: three increments already identified by the ledger: CLI, fixed
capture, joined affected-consumer qualification plus one delta review; then stop
and replan. This is one bounded oracle draft, not a new task ledger.
No upload UI, attachment/dependency bodies, importer, migration, scheduler, new
runtime/daemon/compatibility mode, production config changes or publication.
HSD online remains unqualified. Provider/model/data/remotes and human acceptance
retain separate authority. No external API is inferred from synthetic fixtures.

## Concrete Interfaces

Keep the C public service and all DTO constructors unchanged. CLI calls
`project_management.app.api.provider_lists` inspection/preview/confirmation;
it does not store its own approval, compute a competing hash or supply descriptors.
Use the existing trusted host identity `ProjectActor('local_operator')`, as in
`project_run`; no `--actor`, URL, token, descriptor or caller approval object.
Machine output follows that command's schema-version-1 result/error JSON envelope.
Successful results serialize the public DTO. Errors are safe codes/messages,
including argument parsing; they never echo paths, tokens or provider bodies.

Freeze the command composition seam needed to exercise real services:

```text
project_management.management.commands.project_lists.Command(
    ..., list_service: ProjectListInputService | None = None,
    limits: CaptureLimits = CaptureLimits(), ...)
```

These are trusted Python composition inputs, not command flags or new persistent
settings. Omitted service builds the existing public service with the default
registry/connection resolver. Tests inject a real service, never a mock service.
Limits are the trusted configured ceiling; defaults remain existing CaptureLimits
(256 requests, 256 MiB download, 16 MiB response, 500 members). CLI may only lower
them with the four already-proposed flags. `--max-items` maps to `max_members`
and the public parser `max_items`; no independent reset between resolution reads.
Raising, zero/negative values or authority flags yields `INVALID_SELECTION`.
Jira-key online resolution uses the existing ProviderRequestContext and requires
`--online-resolve --deadline-at <aware UTC instant>`; numeric offline approval
does not acquire credentials. Missing online resolution yields
`LIST_RESOLUTION_REQUIRED`. Lower byte/request limits reach the real resolver.

The CLI syntax is provider-lists.md section14, unchanged. File admission belongs
inside the service's lazy `load_bytes` callback, after owner/replay admission.
Ordinary local regular files only: reject UNC/network/device paths and reparse
components, including parents; inspect lstat metadata before following a path,
bound bytes, and reject a changed/replaced object at open/read. No path in output.
The executable OS-SPI case models a reparse leaf without creating a junction;
ancestor/replacement race checks remain named implementation-focused checks.

Exact confirm replay calls the service before file existence, profile lookup or
online deadline admission. The callback must remain unused for replay. Ordinary
CLI syntax still parses; an expired online deadline is not new-source authority.
Archive/profile/file loss returns the original Stage/list/hash without new
revision/audit; conflicting definitions retain `STAGE_RULE_IMMUTABLE`.

Extend only the existing provider DTO at
`provider_sync.app.api.access_contracts`:

```text
@dataclass(frozen=True, slots=True)
MissingMember(identity: WorkItemIdentity, reason_code: str)

MembershipObservation(
    members, coverage, raw_page_ids, definition_hash, usage,
    fixed_population: tuple[WorkItemIdentity, ...] | None = None,
    missing_members: tuple[MissingMember, ...] = ())
```

Keep the five existing positional fields. JQL uses None/empty defaults. No new
storage copy of population, principal, missing markers or baseline is required.
The real ProviderAccessService/ProviderCaptureLease reads the C owner-bound
reader; production composition must wire that reader without a caller population.
The frozen Jira branch uses per-ID existing issue metadata reads, never search or
JQL expansion. C's compact descriptor and original rule hash remain immutable.
Metadata/profile/endpoint/source hashes and owner binding must be checked before
external use, and again at completion. C4 already rejects self-rehashed metadata
and linkage tampering; D does not manufacture a corrupt Stage as a valid producer.

The full ordered approved identity tuple is outside the descriptor, including
500 64-digit IDs. Identity partition compares provider/endpoint/stable-ID triples;
display keys may be newly observed for offline approvals, never identity authority.
Each identity occurs exactly once in real observed markers or MissingMember.
Markers require actual updated/fields/hash, no invented timestamp or empty facts.
404 and 403 become missing with `PROVIDER_HTTP_ERROR` and
`PROVIDER_PERMISSION_DENIED`; invalid/mismatched ID or absent updated fails with
`PROVIDER_RECORD_INVALID`, never substitutes a member.
The population coverage is complete/count N even when current reads are missing.
It proves approved membership, not completeness of provider data.

## Capture, Reuse And Worker Semantics

ProjectCaptureService uses `fixed_population` for MembershipInput when present,
otherwise the existing dynamic marker identities. It retains complete approved
membership and valid observed snapshots within the original detail/request/byte
budget. Missing members or pending details seal partial with
`CAPTURE_DETAILS_PENDING`; no fake snapshot for missing IDs. Original raw failure
evidence remains in the existing archive. No new Stage-complete/unchanged claim.

The current `ProjectRunWorker.execute` checks receipt.complete before analysis.
**Keep this stop**: partial => `RUN_CAPTURE_UNCERTAIN`, no model dispatch, no
draft-ready result. D does not add general per-item worker scheduling.

There is a real additional consumer constraint:
`SummaryJournalReads._analysis_source` currently requires `current.complete`.
D proposes a narrow fixed-list exception for per-item public analysis preparation:
complete approved membership, same source/principal, a consistent current
required-parts snapshot and the existing verified accepted material permit
unchanged-item `no_work`. Another item's absence must not invalidate that reuse.
A missing/currently inaccessible item still returns `ANALYSIS_SOURCE_INCOMPLETE`;
an older snapshot is not current access. This does not authorize the worker to
analyze partial captures. New analysis on partial captures is outside this
oracle's promise; retain refusal unless a later explicit contract authorizes it.
The implementation must not use the exception to bypass accepted-baseline checks.

Offline numeric approval retains principal=None forever in immutable metadata.
The first real verified capture binds through existing SourceResolutionInput and
`source_resolution/first.json`, not by mutating approval. A stored approval
principal, if non-null, must match the first lease; subsequent leases match the
first archived resolution. No credential fallback or rebinding.

Completion reloads owned metadata/current profile, verifies the principal and
repeats every lightweight marker under the **same lease/session budget and
deadline**. No new request context, replenishment or detail bypass. Drift cannot
complete; final missing/denied observations yield SOURCE_UNSTABLE and remain
pending. Principal drift yields PRINCIPAL_CHANGED; endpoint/profile drift fails
closed under existing source/endpoint errors. Partial snapshots remain evidence,
not acceptance of a changed source.

## Authority Matrix And Acceptance Mapping

| ID / authority | Producer owner | Concrete consumers / decisive checks |
| --- | --- | --- |
| LISTS-D-1 trusted local command | proposed management/commands/project_lists.py; existing services/provider_list_input.py | real public service projection, ORM list/Stage/audit; CLI JSON; real list resolver request/byte accounting. CLI success, unsafe inputs, lowering tests. |
| LISTS-D-2 immutable replay | out/provider_lists.py existing repository/service | CLI lazy file callback, archived project and unavailable registry; exact hash/id/inventory and conflicting-name check. |
| LISTS-D-3 fixed identity partition | provider_sync/app/api/access.py, services/capture_lease.py, Jira adapter; C owned reader | lease observations and ProjectCaptureService; 500 long IDs, 403/404 partition, wrong identity/missing updated negatives. |
| LISTS-D-4 partial/current evidence | project_management/services/capture.py and archive | read_capture/read_item, project_run_worker.py, summary_journal_reads.py and summary_journal.py; retained snapshots, no dispatch/draft, valid no_work and missing-item refusal. |
| LISTS-D-5 original binding/budget | provider lease/session and PM source_resolution.py | final verification, first-resolution storage, next capture, approval reader; metadata reread, marker/principal/endpoint/profile/missing/denied drift, exhausted original requests, immutable approval. |
| LISTS-D-6 capability succession | PM kind capability and separate provider qualification | qualified Jira capture/workspace; real provider capture refuses absent adapter/HSD before credentials; original summary cancel request/profile/key/budget; local series/policy, foreign-owner/CSRF checks and ordinary JQL queue/display controls. |

The workspace's `source_capture_supported`, `refresh_supported` and `ai_supported`
facts remain kind-derived via `supports_capture_query_kind`; they are necessary
capability, not provider qualification or permission. Frozen-kind support is True
independently of provider. HSD/absent-adapter refusal is tested at actual provider
capture admission before credentials, not by requiring False workspace facts.
D6 does not introduce a global provider-aware display/admission gate.

Falsifiable hypothesis: an approved fixed population can reach a real owned Jira
lease and archive without live expansion, while missing current facts cannot
make a capture/worker complete or erase valid item evidence.
Cheapest producer check is the malformed-metadata node (one of two parameter
cases); cheapest overall check is the CLI public-contract node.

The source-only oracle uses the two test files plus the D support module. C's
Scenario is reused unchanged for real persistence/composition; D has its own
HTTP case rather than reusing C's phase-specific workspace assertions.
Only HTTP transport, model/principal/notification and OS-metadata SPIs are faked.
No public owner service, query-kind predicate or immutable Stage is mocked.

### Expected Baseline Failures (not execution results)

All decorators specify `strict=False`; no collection-level future imports.
Prefixes below are full node prefixes; bracket values are pytest parameter IDs.

| File / node suffix | ID | Expected failure on 88a849e |
| --- | --- | --- |
| PM `test_trusted_cli_matches_public_inspect_preview_and_confirmation` | D-1 | ModuleNotFoundError: proposed project_lists module |
| PM `test_cli_refuses_unsafe_paths_authority_flags_and_raised_limits_without_io` | D-1 | same missing command, not a malformed constructor |
| PM `test_cli_lower_limits_reach_real_online_resolver_not_a_separate_budget` | D-1 | same missing command |
| PM `test_cli_exact_replay_precedes_file_profile_and_online_admission` | D-2 | same missing command |
| PM `test_partial_capture_retains_full_membership_and_valid_item_snapshot[missing,denied,detail-budget]` | D-4 | AccessError CAPABILITY_UNAVAILABLE |
| PM `test_partial_worker_stops_before_analysis_but_valid_accepted_item_reuses` | D-4 | initial real capture CAPABILITY_UNAVAILABLE; later current.complete reuse guard is independently discriminating |
| PM `test_offline_approval_binds_first_verified_source_and_rejects_next_principal` | D-5 | initial real capture CAPABILITY_UNAVAILABLE |
| PM `test_qualified_capture_preserves_local_series_and_original_attempt_cancellation` | D-6 | real capture CAPABILITY_UNAVAILABLE after allowed local config |
| PM `test_qualified_frozen_workspace_preserves_local_authority_and_jql_controls` | D-6 | initial real capture CAPABILITY_UNAVAILABLE |
| Provider `test_fixed_population_500_long_ids_uses_real_markers_and_exact_missing_partition` | D-3 | open_capture CAPABILITY_UNAVAILABLE |
| Provider `test_per_id_metadata_cannot_fabricate_or_substitute_a_member[wrong-id,missing-updated]` | D-3 | open_capture CAPABILITY_UNAVAILABLE |
| Provider `test_final_verification_reloads_owned_metadata_principal_and_all_markers` | D-5 | open_capture CAPABILITY_UNAVAILABLE |
| Provider `test_final_drift_never_completes_original_lease[marker,principal,endpoint,profile-disabled,missing,denied]` | D-5 | open_capture CAPABILITY_UNAVAILABLE |
| Provider `test_final_checks_spend_original_request_budget_without_reset` | D-5 | open_capture CAPABILITY_UNAVAILABLE |
| Provider `test_online_approval_principal_cannot_be_rebound_on_first_capture` | D-5 | assertion sees CAPABILITY_UNAVAILABLE, not a binding-drift refusal |
| Provider `test_unqualified_provider_and_foreign_owner_refuse_before_credentials` | D-6 | assertion sees kind CAPABILITY_UNAVAILABLE instead of provider PART_CONTRACT_UNQUALIFIED |

PM = `project_management/tests/test_provider_list_capture_proposal.py`;
Provider = `provider_sync/tests/test_frozen_capture_proposal.py`. These are
expectations for parent verification, not evidence that the oracle collected.
There are24 expanded proposed nodes, all referenced individually by the patch.

## Exact C5 Succession Proposal (NOT Applied)

Patch base SHA256:
`af14fdbdf48321f6ab558b8b89abdadbcfc2d829782966a177712a15780875f6`.
The patch replaces `/features/11` (LISTS-C-5) with LISTS-D-6 and appends D-1
through D-5: **17 active entries**, not an incompatible append leaving C5 active.
Seven SUMMARY and C1-C4 objects remain byte-identical. Reject changed base/ID.
No actual manifest or C test/support changes occur in this drafting packet.

The same human checkpoint must explicitly authorize the following later
implementation-time retirement, only as D's replacement oracle becomes qualified:

| Current C5 node in test_provider_list_approval_proposal.py | Historical treatment and successor |
| --- | --- |
| test_cli_preflight_precedes_every_runtime_composition_boundary | Retire whole phase-specific function from active collection; D-1/D-2 command authority plus D-6 actual qualification/HTTP admission replace generic frozen-kind refusal. |
| test_source_operations_refuse_without_business_or_external_effects | Retire whole function; D-3/4/5 positive capture and D-6 real unqualified-provider boundary replace unconditional all-frozen refusal. |
| test_local_bootstrap_series_and_workspace_remain_available_without_capture | Retire whole function, not only its false-predicate assertion; D-6 local series/archive/cancel and qualified Jira workspace preserve owner/CSRF/policy and JQL clauses without converting kind facts into provider qualification. |

Preserve the complete pre-succession C test and support bytes as historical
evidence (Git `88a849e`, approval `b66dbdb`, implementation through `ec896e7`/
`f8ba135`; parent records their hashes in the succession receipt). Do not alter
those historical bytes. C1-C4 function bodies and SUMMARY files are unchanged.
Do not xfail, skip, delete assertions piecemeal or silently reinterpret those
three current nodes now. At succession, remove exactly their whole functions
from the active module with the approved receipt; retain the shared support and
other functions unchanged. No runtime branch exists solely to keep old tests green.

This is a scoped C5 retirement, not whole-topic closure. Existing implementation
tests with phase-specific assumptions also need explicit owner edits at that
time: `test_provider_list_admission.py` frozen predicate case;
`ui_web/tests/test_provider_list_workspace.py` frozen-Jira bound-error case;
`ui_web/tests/test_provider_list_workspace_browser.py` corresponding visible
refusal assertions. Preserve general owner/CSRF/local-config/dynamic cases.
The old C support `source_calls` is historical after retirement, not a new D
oracle. Its `check_workspace` helper retains C's historical False-frozen-kind
expectation and is not reused as a D oracle, including for unqualified HSD.

## Gates, Residual Coverage And Safety

Selected profile: **governance**, with feature producer/consumer and feature-ui
checks for affected workspace admission. Reason: approval/source authority,
cross-module capture and oracle succession. No browser/runtime or release claim.
Do not run the unrelated Jira/Grafana historical sweep to qualify this packet.

Parent-only first focused command, inside the original creator-owned Job:

```powershell
& D:\AIGC\d12-1202\venv-r2\Scripts\python.exe -I -B scripts\validation\run_report_authoring_tests.py project_management\tests\test_provider_list_capture_proposal.py::test_trusted_cli_matches_public_inspect_preview_and_confirmation -q -rx --tb=short --xfail-tb -o asyncio_default_fixture_loop_scope=function -p no:cacheprovider
```

Then select the two explicit D test paths, non-strict for proposal verification.
Observe every reason, not just skipped counts. Parent supplies synthetic
SQLite/archive, denied network, no-dotenv, nonhost lane; no input edits during
run. Estimate (not measured): CLI node 5-30s including setup, D baseline 30-180s;
implemented archive/reuse/HTTP cases may require separate 30-180s selectors.
Keep each authorized operation within300s plus5s failed cleanup; never extend it.
This agent ran no tests, Django imports, candidate imports or native test child.

Before review parent runs:
`python scripts/check_file_size_limits.py --include-untracked`,
`python scripts/check_diff_whitespace.py --include-untracked`,
and `openspec validate add-provider-neutral-project-reporting --strict`.
Selected-interpreter `-I -B` applies where supported. Verify nonzero coverage and
separate unrelated dirty files. Module-boundary gate follows fetched origin;
isolated Django check is required when command/container/product wiring changes.
Implementation closure additionally removes only approved xfails, runs strict
acceptance with fresh JUnit and compute_done on the approved successor manifest,
plus affected producer/consumer checks and one delta review. No approval here.

Safety: L0/L1 synthetic ORM/temporary workbook/transport tests; archive, baseline,
cancel and HTTP cases include local Git children via the existing archive
repository, so require the parent's retained creator Job and owned temp cleanup.
No host/ai_host process, installed runtime, real provider/model,8017, L2
PID/console control, scheduler or service. Pytest owns tmp_path and DB rollback;
leases close in context managers, responses are checked closed. Failed Job
cleanup is a separate parent conclusion; test exception handling cannot prove it.

Explicit residuals/triggers:
- File ancestor/reparse replacement race and zero/negative CLI limits need
  implementation-owner focused negatives before D1 closure; no privileged
  junction creation is required by this proposal fixture.
- Final download/response/deadline accounting shares CaptureSession; D5 directly
  falsifies request-budget reset, D1 byte lowering. Preserve session owner tests;
  changed session accounting triggers those exact negative tests, not just D DTOs.
- Ordinary JQL queue/display admission is exercised by the focused D6 HTTP node;
  actual dynamic JQL lease regression still requires
  `provider_sync/tests/test_jira_capture_contract.py` selected drift/detail cases
  after the parent qualifies its pinned Node parser child. No new fake parser.
- Qualified workspace rendering, bound-error language/CSRF details and browser
  disabled/enabled controls require the third increment's UI owner/browser checks.
  This packet proves no rendered browser outcome.
- New analysis for partial sources is not promised; only unchanged verified-item
  reuse is proposed. Parent/human must accept this precise D4 narrowing, rather
  than presume new partial worker scheduling.
- Original-key cancellation is exercised on a legitimate D-created attempt,
  without capability withdrawal. Reopen F1 only if a legitimate D producer/import/
  capability-withdrawal path actually creates that state; no fake provider
  capability, mutated immutable Stage or monkeypatched kind predicate.

Docs impact: proposal only now; current docs unchanged because product unchanged.
On implementation update current project-reporting/API, provider authority and
CLI/operations docs, including the reuse/worker distinction; parent records the
current-doc reason in the sole ledger. Supersession is C5 -> D6 **proposed only**.
Blocking authority: the one explicit scope/oracle succession checkpoint, plus
parent validation of this unexecuted oracle. Nothing here approves D.
