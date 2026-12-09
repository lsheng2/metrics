# INPUT-G: authorized retained supplemental summary input

Status: implemented and scoped technically qualified, 2026-12-10. Owner: PM acceptance owner.
R1/R2/R3 amendments are implemented and independently signed off. Default4, operator
commands and guarded startup are qualified on synthetic/installed-runtime evidence.
Active34/original19 business assertions remain unchanged. This is not real deployment,
old-store enrollment, live-provider qualification or human acceptance.
Current behavior: ../../docs/current-baseline/supplemental-input-grants.md and
../../docs/current-baseline/receiver-maintenance.md. Preparation sections below retain
historical decisions and evidence; `tasks.md` records final bindings and remaining scope.
R2: new use permission, public contract and cross-boundary evidence acceptance.
Attachment to the existing change; `tasks.md` is the only execution state.
The parent's continuing technical delegation applies; no additional user stop.
Execution authority comes from the owner decisions recorded in `tasks.md`.

## Decision and limits

E grants collection and local retained reads, **not model use**. This is explicit in
`supplemental-input-approval.md`, current `supplemental-input-grants.md`, and
`app/domain/input_grants.py`. F historical custody grants neither collection nor AI use.
Chosen narrow proposal: a second, explicit, revocable **use consent** on an active E
grant, authorizing one-hop retained facts/comments/history for `metrics.project_summary@4`
and its exact definition digest, with the selected configured runtime's provider/model.
Use consent also permits current owner summary review and transient report-source reads.
It does not permit report-authoring AI, persistent editorial copies, publication or export.
No old grant is upgraded. Capture and use revisions remain distinct; revoking either
blocks new use. Revoking only use does not remove E's local collection/read permission.

Alternatives: (a) silently reinterpret E custody as model consent: rejected;
(b) explicitly add consent to an existing E grant: selected by parent technical review;
(c) recipient endpoint/tenant-specific consent: requires an additional qualified runtime
recipient identity contract and is **unsupported here**. Current `TaskRunAdmissionMetadata`
exposes provider/model/runtime version, not endpoint/tenant/store identity. Provider/model
labels are not an endpoint allowlist. Consent here explicitly targets the locally configured
embedded summary runtime on this installation, including installation-admin gateway
reconfiguration AFTER the R1 safe lifecycle boundary, not an arbitrary remote endpoint. Never
present it as endpoint-scoped consent. Endpoint/tenant scope remains unsupported, not an
implicit follow-on implementation requirement or another user approval checkpoint.

No live ACL claim: E capture verifies actual principal/current relation through its selected
lease; local prepare/dispatch/read recheck current owner, local source eligibility, retained
latest complete capture, principal binding, E revision and use consent. A historic capture
alone is not a new live permission check. Live provider/model qualification remains an
external gate; changed/unresolved local source or principal cannot dispatch.

## Exact API and wire decision

Extend `project_management.app.api.supplemental_inputs`, retaining all E signatures:

```python
@dataclass(frozen=True, slots=True)
class SummaryUseGrantRequest:
    request_id: str
    grant_id: str
    expected_grant_revision: int
    profile_revision: str
    profile_definition_sha256: str
    model_provider: str
    model_name: str

@dataclass(frozen=True, slots=True)
class SummaryUseSelection:
    use_id: str
    expected_revision: int
    capture_id: str

# Methods on the existing SupplementalInputService:
grant_summary_use(actor, project_id, stage_id, request, *, expected_project_revision)
revoke_summary_use(actor, project_id, use_id, *, request_id,
                   expected_revision, expected_project_revision)
```

Return `SummaryUseGrant`: frozen/slotted `use_id`, `revision`, `state` (active/revoked),
`grant_id`, `grant_revision`, `project_id`, `stage_id`, `owner_subject`,
`profile_revision`, `profile_definition_sha256`, `model_provider`, `model_name`,
`request_id`, `previous_revision_hash`, `revision_hash`. Source scope is derived by
joining the E grant, never supplied by the caller. Request model fields describe the
owner's permitted destination selection; they are not evidence of configured runtime identity.
Compare them to `TaskRunPort.admission_metadata()` before preparation and dispatch, and
to returned `TaskDispatch` before acceptance. Missing/different metadata denies.
One consent per grant/profile/destination; no renewal or reactivation in this increment.
Same-key/different-request rejects; exact owner-gated replay returns current state.
Use current+append-only rows in PM's existing database/repository seam, Project CAS and
atomic `input_summary_use_granted` / `input_summary_use_revoked` audit. No new store.
E revoke need not rewrite old use records: every eligibility check joins current E state.
Trusted local entry is the existing command host described below; no new UI or HTTP route.

`SummaryAnalysisService(..., supplemental_inputs=None)` gains the optional trusted
composition keyword. `prepare(..., supplemental_uses=())` takes zero or one
`SummaryUseSelection`; its capture must be the current parent target capture and contain
the exact E supplemental record. Missing authority denies nonempty selection.
No caller text, URL, boolean authorization, grant callback or provider client.
Propagate selection/authority through archive prepare/claim/accept/rebuild at existing
PM seams; do not implement a wrapper that only protects preparation.
Existing request/attempt DTOs remain: exact input bytes bind selection through input hash.
No selection uses v4 with `supplemental: []`, never an implicit lookup of all grants.

New `ProjectError` codes in the E owner: `INPUT_MODEL_USE_REQUIRED`,
`INPUT_MODEL_USE_REVOKED`, `INPUT_MODEL_USE_SCOPE_MISMATCH`,
`INPUT_MODEL_USE_REVISION_CONFLICT`. Existing E/source/owner errors remain exact.
Malformed profile is `ANALYSIS_CONTRACT_INVALID`; unresolved/mismatched citation is
`ANALYSIS_EVIDENCE_INVALID`; stale selection is `ANALYSIS_SOURCE_CHANGED` or the existing
`INPUT_DEPENDENCY_INCOMPLETE`. No catch-all success, empty summary, or permission boolean.

The exact proposed profile is the deterministic RFC6902-style operations in
`review-fixtures/supplemental-ai/summary-profile-v4.patch.json`, applied to the
canonical @3 definition SHA256 `328c72f3e47dbf647e792d680c0d088c353d6e5fdf050f0d275e1aa0e5814fd6`.
`supplemental_ai_schema_support.proposal_profile` materializes it for offline tests.
This is a proposal fixture, not another runtime loader. Implement by adding one immutable
v4 profile and selecting it explicitly; preserve v3 bytes for existing receipts/history,
not as a fallback that can consume supplemental text. Report-authoring@1 stays unchanged.
`ai_host/package.py` already delivers app-owned `TaskProfile` schemas generically.
dev12 remains the candidate. Generic construction proves shape only, not host registration,
dispatch or retained-store admission; the separate qualification selector below is required.
No whole AIB upgrade or new SDK engine follows from a profile version.

v4 retains the real `fixture_version/binding/baseline/required_parts/coverage/delta/evidence`
shape; it is **not** donor native `tickets` input. Add required `supplemental` array, max1.
Each entry binds E/use IDs, revisions and hashes, capture, parent, full target source key,
snapshot digest and model selection. Full `SnapshotInput` canonical hash is diagnostic
integrity plus binding, not permission. Each supplemental evidence value is the exact
retained facts/comment/history object, with its normal pointer and value hash; ref syntax:
`supplemental:<grant_id>:<capture_id>:fields|comment:<id>|history:<id>`.
The three primary kinds stay unchanged. Bind each prefix to exactly one manifest entry.
Current and archived primary ref syntax remains; old supplemental captures are not admitted.
Total input/output byte limits stay65536, evidence count64 shared with primary, no truncation.
Metadata is data, never permission or instructions; linked target status is not parent status.
No dependencies/attachments-body evidence kinds and no recursive expansion.

## Authority matrix and smallest discriminating checks

| Owner / producer | Changed authority | Consumer and check |
| --- | --- | --- |
| E `services/input_grants.py`, `out/input_grants.py`, PM ORM | Explicit use scope and current revisions | G1 positive consent/revoke, zero model calls without consent; I1 audit/CAS/replay owner tests |
| Existing `ProjectCaptureService`, `DependencyArchive`, `read_dependency` | No E authority change; qualified evidence producer | p01 genuine one-hop capture; E22 retained unchanged, no rerun |
| `summary_journal.prepare_analysis`, `summary_input`, `summary_delta` | v4 bounded selection and complete data pack | G2 actual input then real acceptance; G6 foreign/stale refusal |
| `summary_validation`, `task_contracts` | Namespace membership, exact response binding | G3 positive then syntax-valid wrong parent/capture/target/hash, duplicate and all4 citation arrays |
| `summary_analysis.advance`, `claim_analysis_dispatch`, `accept_analysis` | Current authority fences | G4 before-dispatch/source-revoke/during-result; unknown original-key observation |
| `summary_material.verified_accepted_material`, `_trusted_analysis_baseline` | Current eligibility vs historical integrity | G5 no-work denial; I3 adopted/delta/empty-selection sibling checks |
| `summary_journal_reads` review/trust/attempt, `summary_adoption` | Reads/adoption do not resurrect authority | G5 review/trust/public attempt denial; I3 adopt/replay boundary checks |
| `report_sources._accepted_material`, `read_from_repository`, `_row` | Current report source is not merely pinned Git bytes | G5 revoked row has no summary/text/evidence; primary status preserved |
| `report_drafts`, `report_authoring_drafts`, `report_linked_revisions`, preparations | No persistent propagation under summary-only consent | G7 `create` rejects before mutation; I3 common admission and sibling negative tests required |
| `report_assists` / `build_assist_input`, exports, publication reads and period views | No secondary AI/export permission | Deny supplemental-derived admission; no such artifacts may be created. Future support requires explicit scope and read/revoke tests, not a silent non-goal bypass |
| `project_inputs`, `project_run`, default container and local task-port factory | Explicit selection and operator authority enter the same summary journal | G8 command discovery/default composition; only external port substituted |
| `ai_host/package.py`, local runtime, installed dev12 store | Current profile registration and exact retained-key semantics | Separate same-store @3→@4 installed-host selector; pending, no runtime claim from L0 |

Falsifiable hypothesis: an active exact E+use pair admits real retained text, while
revocation or unresolved binding prevents dispatch/acceptance/current reads even with
valid JSON and hashes. Deny-all is refuted by G2; hash-only by G3/G6; custody-as-permission
by G1; stale accepted reuse by G5. G6's intent-tamper case also exercises the existing
attempt-ID/input-hash defense; it alone is not proof against a fully forged archive.
Existing D source/reuse and E archive integrity tests remain discriminating within their
old scope. Existing metadata-only summary tests and schema-only PASS cannot qualify G.

## Observable acceptance examples

### Requirement: Supplemental summary use has independent current authority

The system SHALL require explicit current use consent in addition to the E collection
grant, and SHALL bind exact source, profile and selected configured runtime identity.

#### Scenario: Collection permission is not model permission
- **GIVEN** an owner has a complete E-captured linked item but no summary-use consent
- **WHEN** INPUT-G-1 selects it for summary, then grants and revokes explicit use
- **THEN** no-consent/revoked selection makes zero model calls; use-only revocation preserves E local reads.

#### Scenario: Authorized retained text reaches a real summary candidate
- **GIVEN** a real parent101/linked201 capture and active exact E/use consent
- **WHEN** INPUT-G-2 prepares and accepts a scripted external-boundary response
- **THEN** v4 contains exact linked text and bound refs,201 stays outside membership, and trust is system_validated, not human_adopted.

### Requirement: All evidence and lifecycle consumers enforce the same scope

The system SHALL reject unresolved, foreign, stale or revoked supplemental authority
at dispatch, acceptance, reuse and current read boundaries, not only during preparation.

#### Scenario: Syntax-valid citations still require resolved membership
- **GIVEN** a valid producer-derived v4 projection and response
- **WHEN** INPUT-G-3 changes a binding, hash, duplicate or one of four citation arrays
- **THEN** the valid positive is accepted by the pure validator and every unresolved negative is rejected.

#### Scenario: Revocation has honest dispatch and acceptance fences
- **GIVEN** a prepared authorized request with its original key and deadline
- **WHEN** INPUT-G-4 revokes before dispatch, during result, or after an unknown dispatch
- **THEN** pre-fence revocation prevents start, later revocation prevents acceptance, and unknown stays observation-only without a new POST or cancellation proof.

#### Scenario: Previously accepted bytes do not remain current permission
- **GIVEN** a genuinely accepted supplemental candidate, then revoked use
- **WHEN** INPUT-G-5 invokes reuse, review, trust, public attempt or report-source reads
- **THEN** authority-bearing reads deny and report rows contain no revoked summary or evidence while preserving captured primary facts.

#### Scenario: Foreign stale and rehashed input cannot acquire authority
- **GIVEN** the real E/archive target rather than a fabricated accepted record
- **WHEN** INPUT-G-6 uses another owner, an old capture, or altered rehashed intent text
- **THEN** the owning boundary refuses before model dispatch.

#### Scenario: Summary consent is not editorial or secondary-model consent
- **GIVEN** a valid currently readable supplemental summary
- **WHEN** INPUT-G-7 creates a persistent report draft under only that consent
- **THEN** REPORT_SUPPLEMENTAL_USE_UNSUPPORTED is returned before mutation; no later export or authoring model can inherit those bytes through that path.

#### Scenario: Trusted local commands use the same durable summary workflow
- **GIVEN** the real E capture and the configured trusted local command host
- **WHEN** INPUT-G-8 grants explicit use, starts and observes one selected summary, then revokes use
- **THEN** actual command discovery/default composition yields one durable attempt and one POST, observes the same key/deadline, and refuses revoked content without creating a report draft.

## Existing host entry and exact command decision

Extend `project_inputs` with `grant-summary-use` accepting the request fields above as
kebab-case flags plus `--project-id`, `--stage-id`, `--expected-project-revision`;
`revoke-summary-use` accepts `--project-id`, `--use-id`, `--request-id`,
`--expected-revision`, `--expected-project-revision`. Retain schema1 JSON `{result,error}`,
trusted `ProjectActor('local_operator')`, strict parsing and default public service factory.

Extend `project_run` with `summary-start` and `summary-observe`; common required flags:
`--project-id`, `--stage-id`, `--execute-local`, `--wait-seconds` (positive, at most60).
Start additionally requires `--expected-stage-hash`, `--capture-id`, `--stable-id`,
`--deadline-at` (absolute, current task ceiling), and exactly one of
`--without-supplemental` or `--use-id` paired with `--use-revision`. Derive the full source
key from the retained capture/stage, not caller URL or ambient grants. Observe requires
only `--attempt-id` beyond common flags: no replacement capture/use/key/deadline.
Success result is exactly `{attempt_id,state,summary_id,deadline_at}`; normalize the
persisted deadline consistently. No input/response bodies in command output.
Current revoked reads return the same typed JSON permission error as the public service.

Both branches use default archive/current-use composition and `SummaryAnalysisService`,
not an injected business service or a new queue. Reuse/extract the bounded polling rule
in `ProjectRunWorker._advance_attempt`: original attempt deadline and monotonic operation
budget, queued/running only, observation-only after claim. No `ProjectRunWorker.execute`
or daily preparation: those continue into report drafting, outside summary-only consent.
The existing `open_local_task_run_port` owns startup/stop and closes before return.
CLI exit does NOT promise continuing background execution or cancellation of unknown work.
If the ordinary `serve` host owns that same store, return existing `RUN_BUSY`: the
process-global runtime registry is not IPC. The supported entry is a maintenance/local
execution window after the ordinary host has drained/stopped, then restart that host.
Do not silently start a second state root. Resident-host IPC/UI is a future separate need,
not invented in this increment. G8 substitutes only the registered external task-port
factory; commands, owner checks, container, journal, archive and acceptance remain real.
Implementation-owned `project_management/tests/test_summary_use_cli.py` must additionally
reject omitted/multiple selections and wrong paired revisions, and exercise explicit
`--without-supplemental` through this same composition. The one frozen host node selects
one use; empty-selection builder guards alone do not prove command parser behavior.

## Profile migration and exact consumer impact

Current `load_task_profiles()` feeds only current profiles to import-time `METRICS_APP`.
Select immutable v4 for all NEW preparation, including `supplemental:[]`; keep exact v3
available to the business loader for historical reads/replays, not new dispatch fallback.
Do not add `supplemental:[]` when reconstructing v3 bytes. An adopted v3 baseline is not
relabeled v4: omit its narrative for a new v4 preparation, rebuild retained primary
evidence under existing bounds, preserve accepted revision and human-adoption history.
If the retained chain cannot fit, return the existing explicit limit error, not truncation.
Already claimed attempts retain original request/key/deadline and observation semantics.
An old unclaimed v3 intent cannot become a fresh v3 POST after promotion; deny it without
changing its bytes/key, and use explicit fresh v4 preparation only when lifecycle permits.

`summary_journal.accept_analysis` currently validates supplied current contract BEFORE
accepted replay lookup. Change that order for existing accepted records: use their exact
persisted contract, still checking original request/result/owner. Frozen SUMMARY-7 passes
the current scenario contract for historic replay; fixing this producer/consumer seam,
not pinning its shared scenario to v3, is the selected migration. `summary_material` already
selects exact persisted contracts; preserve that behavior and all immutable legacy bytes.

| Exact affected selectors / setup owner | Required impact; no edits in preparation |
| --- | --- |
| Frozen `test_summary_recovery_proposal.py`, `test_summary_trust_proposal.py` (SUMMARY1–6) | Dynamic `SummaryScenario`/`ManualRunEnvironment` use new default4; preserve assertions and upstream fixtures |
| `test_summary_legacy_proposal.py::test_prechange_two_revision_history_remains_readable_and_replayable`; `::test_prechange_automatic_baselines_are_not_retroactively_human_adopted` (SUMMARY7) | Exact historic replay first; subsequent preparation4. No frozen SETUP amendment identified |
| `test_provider_list_capture_proposal.py::test_partial_worker_stops_before_analysis_but_valid_accepted_item_reuses` and D report-services fixture consumers | Dynamic current contract and output copied from input; v4 empty-selection producers, no D fixture rewrite |
| E `test_supplemental_input_proposal.py` explicit @3 builder callers and E22 | Remain historic metadata-only; no edit/rerun. Unmarked `test_current_summary_profile_still_excludes_and_rejects_supplemental_bodies` names a stale “current” proxy; its explicit3 assertion remains historical only |
| F `history_import_proposal_support.seed_current_summary`, `test_history_import_proposal.py` current-summary cases | Genuine current prepare/accept becomes4; donor/native/legacy receipt and all F100 paths unchanged |
| `test_ai_profiles.py::test_profiles_are_metrics_owned_versioned_data_without_sdk_wire_pack`; `::test_profile_revisions_use_new_exact_business_identity` | Unfrozen current-version/schema literals3 must intentionally move to4 |
| `test_typed_task_contracts.py::test_contract_validates_new_owned_records_without_http_sdk_pack`; `::test_v2_request_preparation_admits_metadata_without_optional_body_evidence` | Unfrozen current-version3 assertions/instruction expectations migrate, not broad fixture replacement |
| `test_summary_delta.py::TestSummaryDelta::test_shouldBuildCumulativeInputAcrossRetainedBodyNotRequestedMetadata` | Unfrozen default-derived input assertion moves3→4; explicit historic `test_summary_input.py` remains3 |
| `test_summary_profile_history.py::test_trust_reader_selects_persisted_contract_after_current_profile_upgrade` | SETUP-only unfrozen synthetic “next4” must become next5/derived-next, preserving exact-history assertions |
| `test_embedded_run_factories.py::test_runtime_factory_composes_real_services_with_the_supplied_task_port`; `test_ai_profiles.py::test_metrics_package_registers_the_owned_profiles`; `ai_host/tests/test_local_runtime.py::test_registered_local_port_uses_installed_runtime_and_releases_owned_thread_and_state` | Generic prior assertions are insufficient for selected4; the new installed-host selector below closes that gap |
| `daily_restart_process_support`, `test_daily_preparation_terminal.py`, `test_daily_reprepare_backend.py`, `ui_web` readonly/daily/meeting fixtures | Dynamic empty-selection producers; focused consumer checks at implementation, no browser claim from preparation |

Original26 manifest rows are unchanged. No unavoidable frozen SETUP-only edit identified;
if implementation reveals one, report the exact setup mismatch to the acceptance owner,
never silently patch an old oracle. New migration guards cover immutable3 bytes, real
initial/delta builders at default4 and the original replay helper under current4.

### Admitted dev12 store and required qualification

Source inspection is of the selected installed dev12, not donor code or a new SDK:
`_internal/domain_store.py::_validate_layout` requires `(1, domain_version=4, app_id)`;
`domain_services.py` binds `runtime.apps[0].app_id`. The store does NOT bind the whole
profile catalogue digest. With `APP_ID='metrics'` and this admitted wheel unchanged,
adding/selecting profile4 does not itself change store schema admission. Keep the same
state path, App ID and immutable v3 definition. Never reset/rebind SQL or rename a key
to make an incompatible retained request appear new.

Exact keys still bind request/profile structural fingerprints
(`task_runs/service.py::_start_locked`, `task_runs/records.py`). Changing semantics on
the same key gives `idempotency_conflict`. A retained exact request can be observed when
its old profile is no longer declared. `admission/task_recovery.py::_restore_request`
cannot requeue an undispatched v3 request without its declared profile; recovery marks
it interrupted/indeterminate. This is NOT transparent queued-work migration.

Safe promotion contract (strengthened by R1 below): use the existing maintenance admission pause; require public
`operations.outstanding_work()` empty for task/chat IDs, admissions, cleanup AND exposed
run IDs, then verified persistent-state flush/complete stop. Retain existing backup/
maintenance receipts and restart same store/App with the new immutable current profile.
An unresolved exposure/queued task blocks this maintenance contract; timeout is not
evidence to resolve exposure. A structural store mismatch remains `storage_invalid`,
requiring diagnosis, not a new store/key. Rollback likewise requires drain/stop and exact
preserved definitions; no promise that old code can accept new v4 business records.

Required separate implementation qualification selector:
`ai_host/tests/test_supplemental_ai_profile_upgrade_proposal.py::test_same_store_upgrade_dispatches_default_v4_and_observes_original_v3`.
It seeds one genuine typed v3 task through the installed public runtime, drains/stops,
reopens the SAME store with actual current `METRICS_APP`/`MetricsHost`, reads the original
key/result without a POST, rejects a changed-profile reuse of that key, dispatches one
independent valid v4 task and verifies delivered output schema, result and clean stop.
Only the existing scripted loopback model boundary is synthetic; no real model, SQL
injection, new SDK testkit, full native suite or AIB upgrade. The initial assert4 runs
before any endpoint/runtime startup, so preparation only records expected failure.
This is a qualification selector, not G9. Host lane/file-backed DB must run separately.
Budget after implementation: one owned Job ≤300s, cleanup5s; expected20–60s, not measured.

## Fence, reuse and unknown semantics

Serialize E/use revocation with the existing Project authority transaction and dispatch
claim (consistent lock ordering with archive). The durable claim is the linearization
point: revoke committed before it => no start; claim wins => one bounded start may still
send bytes even if revocation commits before the network exchange completes. State this
window honestly. No DB transaction across a model call; no retroactive provider recall.
Recheck at acceptance under authority/CAS; late success remains an execution fact, not
accepted content. No accepted revision or human/editorial baseline advances on denial.
An unknown submitted request is observed by original key/deadline; timeout is not cancel
acknowledgement. Internal recovery may access its immutable request for lookup only;
ordinary `read_analysis_attempt` must not expose revoked supplemental text.

Revalidate all input dependencies, not just cited ones. A missing result remains pending;
unresolved execution remains unknown; revoked authority is explicitly denied/masked.
Report pending code is `summary_authority_revoked`; malformed archive is an integrity error,
not an empty/complete row. No latest-primary-hash shortcut: consent set/revision, target
capture, snapshot/profile/model identity also participate in reuse eligibility.
An empty selection cannot launder the old accepted candidate into baseline text.
Do not feed a revoked adopted baseline into delta preparation. Preserve immutable receipts;
deny current eligibility, do not patch history or pretend revoked records never existed.
System validation is not F7 human adoption; adoption itself must check current authority.

## Budget, non-goals and validation handoff

At most3 implementation increments under the existing parent, superseding the earlier
I2-before-I3 activation order:
1. G.I1 DONE — G1/G3: use-consent DTO/repository/CAS/audit and pure v4 validator/profile. Owner tests:
   new `test_summary_use_grants.py` and `test_supplemental_summary_validation.py`.
2. G.I2 — G2/G4/G5/G6/G7 and R1/R2/R3: exact retained builder, same runtime selection,
   atomic dispatch/acceptance, same-capture history, ALL required current-consumer and
   persistent-purpose guards. Internal scaffolding may commit dormant; no default4 or CLI
   supplemental dispatch before these joint gates. Add the guarded receiver lifecycle.
   Add focused tests in new `test_supplemental_summary_fences.py`; no old oracle edits.
3. G.I3 — final G8 operator/default-composition/runtime qualification and human-doc updates.
   New `test_supplemental_summary_consumers.py` must cover the table's unqualified siblings,
   including empty-selection reuse, supplemental-only change, model mismatch, replay after
   revoke and common draft/authoring/linked/preparation admission. Stop/replan rather than
   extending scope or claiming those cases from the frozen subset.

## Review635fc5f amendments: mandatory before activation

These are accepted finding repairs under the same change, not a new approval/plan.
The external three passing checks are I1 owner evidence, not proof of these lifecycle
and consumer claims. Existing G3 is pure membership validation: target101 tests “not
parent”, not retained-target identity. Preserve its body and genuine E specimen.

### R1: receiver binding fences automatic recovery before initialize

Actual entrances are `serve.Command._run_bound_server` and
`local_runtime.local_task_run_port`, both currently calling `start_blocking` directly.
`MetricsHost.__init__` is not a lifecycle owner. Dev12 `DomainServices.initialize`
starts recovery before yielding the handle; `_restore_request` requeues undispatched
work using current model configuration, outside the Dashboard claim. Checking metadata
after startup or only at a new summary POST cannot close this gap.

Minimal internal host API, proposed in `ai_host/receiver_binding.py`:

```python
guarded_runtime(settings, host, apps, *, start_timeout, runtime_factory=None)
# Context manager yields the original runtime handle; None selects installed start_blocking.
authorize_receiver_transition(handle, *, timeout)
# Calls public pause + inventory; records a candidate proof inside the owning context.
class ReceiverBindingError(Exception):
    code: str
```

Both production entrances MUST use this context, never a parallel runtime/store.
Hold one exclusive, bounded, non-reentrant receiver-binding lock for the canonical
existing state root for the whole context, including factory startup, rollback and
confirmed stop. Use atomic/fsynced host-owned `receiver-binding.json` in that same state directory;
do not modify runtime SQL. Bind schema version, App ID, receiver fingerprint, exact
registered profile catalogue digest, monotonic binding epoch and lifecycle generation.
State is `active_dirty` BEFORE invoking the factory. Crashes, failed startup, ordinary
stop, missing/incomplete proof and uncertain writes stay dirty/fail closed.

Fingerprint only validated nonsecret provider, model and base URL (scheme, normalized
host/default port, exact path; no lossy path normalization). Reject URL userinfo,
query and fragment rather than persisting/hashing credentials. Never access/hash API
key values, passwords, bearer tokens or secret environment values. Raw base URL need
not be logged/persisted; retain only the canonical nonsecret configuration digest.
Identical labels with a different URL MUST differ. Missing-model state is explicit
and must not silently match a configured receiver. Bind profile set/digests separately.

Same-config dirty restart is allowed so the SAME receiver can perform normal runtime
recovery; changed receiver/profile while dirty fails `RECEIVER_TRANSITION_REQUIRED`
BEFORE the runtime factory. Hold/validate the binding before automatic recovery,
not merely before a Dashboard producer context. API key rotation at the same endpoint
is intentionally outside this fingerprint: it can change the real tenant. Consent
is installation-admin trust, NOT tenant proof, and neither hashes nor runtime labels
can establish tenant identity. Tenant-scoped permission remains unsupported.

`authorize_receiver_transition` may only accept a handle owned by this live context;
no caller-supplied boolean/proof JSON. Under one deadline call `pause_admission`, require
empty task/chat/exposed IDs, zero admissions and cleanup via public `outstanding_work`.
Keep admission paused through exit, recheck inventory before stop, and require normal
owner exit plus actual context exit with `completed`, `persistent_state_flushed` and
no unclosed resources. Only then durably write `safe_transition` bound to this generation,
receiver and profile digest. `StopResult` alone is never drain proof; an exception after
the candidate proof invalidates it. The next startup consumes proof atomically by writing
dirty for the new configuration/epoch before factory invocation. Replayed/corrupt/missing
proof cannot authorize a transition. Reconcile this with existing maintenance drain;
do not replace its HTTP/project-producer drain with only a runtime inventory.

Error codes: `RECEIVER_BINDING_BUSY`, `RECEIVER_BINDING_UNBOUND`,
`RECEIVER_CONFIG_INVALID`, `RECEIVER_TRANSITION_REQUIRED`,
`RECEIVER_DRAIN_INCOMPLETE`, `RECEIVER_STOP_UNCONFIRMED`; sanitize messages.
Missing binding is fresh ONLY if under the lock the state root is proven absent/empty
(excluding this guard's own lock). Existing nonempty/unbound state refuses before factory.
Safe adoption is an explicit maintenance migration: retain backup/inventory, identify
the actual previous nonsecret receiver/profiles, stop all old owners, then enroll that
EXACT prior configuration under the same binding lock, dirty BEFORE recovery. Do not
permit a proposed changed configuration as the adoption identity. If the previous
identity cannot be established, adoption is blocked, not guessed from current settings.
Recover/observe under the old identity, resolve exposures only with independent evidence,
then drain/flush/stop to authorize a later change. Adoption is outside automatic startup;
its operator command/provenance receipt must be qualified before use on an old store.

New pure boundary-spy qualifiers in `ai_host/tests/test_receiver_binding_amendment.py`
cover same-config queued recovery, changed provider/model/URL/profile zero factory calls,
normal stop without drain, abnormal exit, unconfirmed stop, outstanding work, unbound
stores, lifetime lock and credential handling. They do NOT claim real SDK recovery.
G.I3 additionally requires actual BOTH entrance-to-guard composition witnesses in new
owner tests, alongside the unchanged frozen installed-host same-store selector (which
tests raw runtime compatibility, not this new host fence). A new guarded-context
owned-loopback queued recovery witness must show unchanged config recovery vs changed
config pre-factory refusal. Do not edit the frozen qualifier to disguise this gap.
No real model/new SDK testkit/full native suite is required.

### R2: joint activation, input dependency purpose and shared authority fence

Activation is atomic across G.I2 + required consumer guards formerly deferred to G.I3:
default4, CLI dispatch and ordinary-host registration stay OFF until the gates below.
Adoption cannot widen purpose. Supplemental taint is the union of ORIGINAL input
dependencies and inherited baseline dependencies, even when output cites only `fields`.
Compute/verify that closure from retained original inputs; never infer “clean” from
output refs, rendered evidence, omission of a supplemental narrative, or mere hashes.

Separate historical integrity reconstruction from current eligibility. Immutable revoked
records remain integrity-verifiable internally; they are not public readable/reusable
content. A genuinely new clean preparation may omit revoked/incompatible baseline and
rebuild primary facts, retain revision CAS, and accept on the same capture. It must not
copy old narrative/dependency bytes or permanently poison the whole source archive.
Pending/unknown earlier execution still blocks unsafe new work under existing rules.
Public attempt/review/trust/adoption deny revoked content. Internal recovery may read
the immutable original request solely for principal-gated bounded original-key lookup/get/
result observation; never POST, renew deadline, expose text, or bypass acceptance checks.

The existing `_authority_boundary` no-change Project write is the shared serialization
lock with E/use revoke. Hold it around current-use/grant validation AND the durable Git
dispatch claim; check→unlock→claim is invalid. Use a single lock order (Project authority
then archive); nested helpers must not invert it. Acceptance and dependency-bearing
adoption/persistent admission likewise check under the same authority/CAS boundary.
No database transaction spans a model call; durable-claim-wins remains the honest fence.

| Producer/authority owner | Consumers that MUST pass before activation | Discriminating gate |
| --- | --- | --- |
| Original input + baseline dependency closure / `summary_material` | `summary_journal_reads`, no-work reuse, `_trusted_analysis_baseline`, `summary_adoption` | revoked/current read and adopted/inherited uncited dependency cases; clean-after-revoke amendment |
| `summary_analysis` and `summary_journal` | claim, acceptance, unknown recovery | same Project boundary through Git claim amendment + existing G4 original-key unknown |
| Verified source dependency purpose / `report_sources` | drafts, authoring drafts, linked revision drafts, period view drafts, preparations | common pre-mutation admission; uncited real-producer refusal amendment plus sibling negative selectors |
| Same dependency closure | `report_assists`/secondary AI, publications, export and period reads | no forwarding/persistent copy under summary-only consent; no grandfathered purpose via adoption |

No sibling is waived by one draft test. Before activation the implementation owner must
add focused negatives in `test_supplemental_summary_consumers.py` for every listed
persistent entry, inherited adopted baseline, and secondary AI. The amended eight
nonhost nodes below are targeted counterexamples, not an exhaustive substitute.

### R3: nondecreasing capture order with semantic revisions

`summary_material.verified_accepted_material` currently requires `index > previous_index`.
Replace that assumption with nondecreasing capture order PLUS exact semantic-input
identity, revision CAS and historical contract verification. Same capture with changed
profile or exact selected-use set may create the next revision; backward capture is
forbidden. The source identity stays fixed. Equivalent same-profile/selection/input
returns the existing no-work/acceptance, not an automatic duplicate revision.
Expected revision alone must not manufacture a new semantic request. Derive attempt/key
from the real changed input; never rewrite or randomly re-key an old request/receipt.

New `test_supplemental_ai_review_amendment.py` uses actual E capture/ORM/archive and
real services with only the external model boundary scripted: v3 acceptance then promote4
on the SAME capture, and v4 empty→selected on the SAME capture; both must read/replay
all revisions under their exact persisted contracts without changing old bytes. No forced
recapture. It also checks uncited supplemental→report refusal and revoked uncited
history→independent clean summary (old read remains denied).

Retained-resolution seam proposed in `services/summary_supplemental.py`:
`verify_retained_supplemental_input(archive, authority, actor, project_id, stage_id,
prepared, *, model_identity) -> None`. It resolves every manifest/evidence/baseline
dependency against real current grants and retained snapshots; raises existing typed
scope/evidence/source errors. Call it from prepare/claim/accept/rebuild as appropriate,
inside the enclosing authority boundary for decisions. Tests compare a valid upstream
input, then target999, snapshot digest and model mutations with regenerated canonical
input hash/request/UUID. Syntax/request validation alone must pass; owning retained
resolution must reject. This defeats not-parent/hash-only validators without forging
an accepted record. Pure G3 remains useful but insufficient authority evidence.

### Amendment validation and source binding

Amendments are mandatory qualifiers for G2/G4/G5/G6/G7/G8, not activated feature rows.
First checks are the two new `test_*amendment.py` files through the owned no-dotenv runner,
in separate host/nonhost processes, 300s operation/5s cleanup. New nonhost nodes assert
the missing exact composition signature (or import the decided retained resolver) before
expensive E capture. Host nodes import the decided guard inside the body before any
runtime call. Expected failure is authoring readiness, never acceptance PASS.
Do not run installed-runtime tests in this preparation. Once implemented, run each
storage scenario separately (expected60–180s; same-capture multi-accept may need splitting
if it cannot finish300s, never raise caps). Host pure spies should take under15s; owned
loopback qualification requires its own measured ≤300s packet and clean shutdown.
Bind activation evidence to final product SHA, admitted dev12 manifest, exact3/4 profile
digests, original34/19 oracle identities, new amendment hashes, both startup paths and
per-selector JUnit/Job. Re-run changed consumers if those inputs move. No product,
manifest, parent tasks or frozen fixture modifications are authorized here.

### Original preparation evidence (historical, before G.I1)

The following original measurements/exceptions are retained as history, not claims about
the current I1 tree. Review-amendment closure uses only the new selectors above and keeps
active34/19 unchanged; original26/E22/F evidence is not rerun or rewritten.
Preparation gate profile: **governance**, scoped contract/oracle preparation only.
First focused check: owned runner selecting `test_supplemental_ai_schema_proposal.py`.
Then explicit collection and non-strict xfail execution of dedicated business/consumer/scope
proposal files. Xfails are NOT acceptance; G3 currently raises `AnalysisError`
`ANALYSIS_EVIDENCE_INVALID` at the positive namespace; service oracles stop at the missing
public DTO import, before captures. These are known authoring exceptions, not collection errors.
Producer p01 ran before freezing and validates genuine nonempty v3 input/output/business
candidate, not a native empty-ticket accepted fixture. The checked-in specimen equals its
canonical bytes with one terminal newline; v4 consent IDs in the L0 projection are explicitly
synthetic shape examples, never fake durable authority or accepted summaries.

Use only selected `D:\AIGC\d12-1202\venv-r2\Scripts\python.exe -I -B`
`scripts/validation/run_owned_report_tests.py --python <same> --artifacts <unique-leaf>`
`--timeout 300 -- <explicit-selector> -q --tb=short -p no:cacheprovider`
`-o asyncio_default_fixture_loop_scope=function --junitxml=<leaf>/junit.xml`.
Original Job300s/cleanup5s; isolated no-dotenv nonhost lane. L0 schema checks estimate
5-15s/Job; real E setup p01 measured49.388s Job. Future L1 consumers estimate60-180s
each, **one storage node per packet** until measured. Never batch repeated captures over
300s, extend caps, use donor runtime, real provider/model access, network or L2 during
preparation. The future isolated host qualification alone permits owned scripted loopback.
Retain raw command/stdout/stderr/Job/JUnit under
`D:\AIGC\supplemental-ai-proposal-20261209`. p02 wrong JSON pointer and p05 frozen
mapping/list equality were proposal-authoring errors, repaired before freeze; their
root1/emergency-complete-empty receipts remain, not normal successes.

Required preparation closure: nonzero scoped size/whitespace with `--include-untracked`,
strict `openspec validate add-provider-neutral-project-reporting --strict`, hash-bound
inactive append preserving all26 active rows and original E22/F100 files. No new boundary
exception/relaxation. Implementation additionally needs focused strict G nodes, producer/
consumer negatives above, isolated Django check and fetched boundary gate (baseline62
must not grow). No broad205/D/E/F, full local/release, browser or live-runtime claim here.

W3.ATTACHMENTS is separately retained: exact provider-supplied byte API, redirect/origin,
content-type, byte/request/deadline limits, interruption and revoke proof remain required.
Binary bodies, HSD/newprovider qualification, recursion, frontend/SDK engine, real models,
all-app upgrades, second runtime/store and historical receipt rewrites are non-goals.
Persisted editorial/export/secondary-AI support is intentionally denied, not silently
authorized; expanding it triggers explicit scope and downstream revocation qualification.
Current docs remain truthful because nothing is activated. On implementation update
`openspec/docs/current-baseline/supplemental-input-grants.md`, capture/summary/reporting
guides and profile reference together. Spec status proposed; docs impact architecture,
api/reference/user/operations/migration on implementation, including the maintenance-only
CLI entry and same-store profile promotion contract; current docs unchanged; no supersession yet.
