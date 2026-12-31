# Bounded AIB intended-consumer qualification contract

Status: **BOUNDED APP QUALIFICATIONS / held-dispatch SOURCE accepted**, 2026-12-12.
Current consumer identities and evidence are in the
[consumer matrix](consumer-qualification-matrix.md); the sole ledger remains `tasks.md`.
Sample/RCA Appdev3 with SDKdev14 have scoped installed/HTTP/browser evidence.
SDKdev15/SoCdev1 remains installed project-only; SoC session source6277399 has28
strict checks and independent finding closure. Separate Appdev2/SDKdev15 installed28
and independent28 are integrated atd7bea33; no existing consumer is upgraded.
Material source46c605e and separate Appdev3/SDKdev15 installed47+independent47 are
integrated at9be753f; current7 storage/local producer leases are qualified only
within that private artifact boundary. Real producers and model-input authority remain open.
The [session decision](evidence/aib-soc-session-decision.json) records the bounded
completed App-only artifact increment and material-authority preparation. No SDK
rebuild, blanket upgrade or real migration is implied.
The dev13 selection, missing-App and pending-wheel statements below describe the
earlier preparation stage; they are superseded for those exact consumers, not new tasks.

SDK16 tasks-only is separately qualified; held/release exists only in source
`e4814cd` (RG4/4, strict36, final143 checks and independent finding follow-up50).
No SDK17 or consumer upgrade follows. An initial parallel positive-control
pre-intent timeout is retained with unresolved full RCA; serial success is not
universal performance proof. The SoC execution/consent consumer is now frozen at
92de8c4 with the exact91cf9e0 amendment, but the36-path extraction candidate has no
final source acceptance or combined installed qualification. The owner's original-delivery
priority preserves it as separate follow-up; current execution order is only in `tasks.md`.

## Historical qualification preparation and retained constraints

New-App installation misdirected51 distributions into the previously read-only M13
base interpreter. [Incident evidence](evidence/aib-new-app-environment-incident.json)
stopped use of that tree. [Replacement evidence](evidence/aib-independent-environment-replacement.json)
now admits independent build/Sample/RCA lanes after targeted review; the old tree remains unadmitted.
This is not full App or topic acceptance. [SoC evidence](evidence/aib-soc-truth-repair.json)
binds owner/consumer checks; [RCA and mounted evidence](evidence/aib-legacy-rca-repair.json)
binds59 unmarked cases, independent review and actual SoC/RCA browser journeys.
Independent SoC verification/new App, selected new App wheels and external/human gates remain open.
Parent authority remains `tasks.md`; this is a contract, not an execution ledger.
Source feedback, active47 and AIB active features remain unchanged.
Identity receipt: [aib-consumer-identities.json](evidence/aib-consumer-identities.json).
Scenario index: [aib-consumer-oracles.proposed.json](aib-consumer-oracles.proposed.json).
Executable refinement: [aib-consumer-executable-preparation.json](evidence/aib-consumer-executable-preparation.json).

## Findings and decision

1. **SoC F3's confidence-only verdict defect is repaired at its source owner.**
   The previous default legacy pipeline passed empty collateral; `VerificationAgent.run` called ports >=.9 and parameters >=.85
   verified using extraction citations, and ports <.7 disputed without contrary
   evidence. Confidence, a prompt requesting independence, and zero-token output
   are not an independent check. The smallest safety repair uses existing
   `unverifiable`; this repair now covers all five property families, leaves extraction
   confidence unchanged and explicitly reports checker unavailability. It does not implement verification.
2. **Legacy RCA's conditional P0 was applicable; its scoped safety repair is qualified.**
   `config/app-profiles.json` enables `reportWorkflow`; default `Settings.app_profile`
   is `report_creator`; `app.main.create_app` constructs `ReviewAgentService` and
   mounts `review_router`. Previously, review failure fabricated findings, persistence
   failure fabricated an id, and finalization did not validate a review. This is source
   reachability, not evidence that a user's running deployment enables it.
   Export/phase previously finalized independently. The qualified candidate now binds
   complete current input/latest attempt and gates finalization atomically; export
   remains ordinary draft export. Qualification uses synthetic external model boundaries.
3. New Sample/RCA already call the post-D11 public `RunSubmit(timeout_seconds=...)`.
   Their dev5 dependency declarations and dev1 browser identity checks are stale
   qualification inputs, not evidence of an installed dev5-compatible application.
   No missing App business implementation is inferred merely from those pins.
4. The frozen private environment contains neither App, nor `setuptools`/`wheel`.
   A source import or RCA resource ZIP import cannot qualify an installed App.
   Source runtime metadata still says dev12: rebuilding HEAD as dev12 is forbidden.

**Decision:** legacy SoC truth and default legacy RCA P0 safety gates are satisfied
in the qualified source lane. Next select the existing private dev13 wheel
for Sample followed by new RCA; do not rebuild the SDK absent an actual runtime-code fix. Dashboard stays dev12. Qualify
fresh-scoped new Apps, not existing desktop installations. Default legacy RCA/SoC
deployment/migration readiness is not silently inferred from those new Apps or these source checks.

## Intended consumer / entry / engine / artifact matrix

Paths below are relative to `D:\AIGC\Report_creater_agent`, except Dashboard paths.
`L` = `services/app-service`; `R` = `packages/runtime`.
All original Dashboard, RCAP/RCA, Sample and SoC requirements remain retained.

| Intended consumer | Actual selected entry and producer | Engine and artifact | Concrete consumers / disposition |
| --- | --- | --- | --- |
| Dashboard embedded reporting | Dashboard `ai_host/local_runtime.py:local_task_run_port` -> admission/`receiver_binding.guarded_runtime` -> `MetricsHost`, `METRICS_APP`, blocking task facade | Installed admitted dev12; source de8c0079958111dc13cc325ed3c0df5a6955bdbe; wheel c90b1a7d… | `ai_host/task_runs.py`, reporting acceptance/save/publication. **Unchanged, no promotion or new run**. Trigger: separate candidate/pin/receiver change, with host/nonhost checks. |
| New Sample AppPackage | `apps/sample_agent/src/ai_base_sample_agent/app.py:create_app`; `routes.start_brief_task`/`observe_task_result`; test host `tests/serve_sample_app.py` calls `create_runtime` | Public `ai_base_runtime`, OpenAI-compatible Pydantic backend with scripted endpoint for qualification; existing dev13 private wheel | App routes/store/assets; packaged Runtime UI approval; accept/edit/export/reload. **First new-App qualification**, not default desktop readiness. Factory is not an installed console entry. |
| New RCA/RCAP AppPackage | `apps/report_creator/src/ai_base_report_creator/app.py:create_app`; `workflow.py`, `materialization.py`, `writes.py`; test host `tests/serve_report_creator_app.py` | Same dev13 private runtime; scripted endpoint; independent App wheel | Generate/review/context/durable content, approval/finalize/export, UI transport. **Second**, reuse unchanged runtime evidence, not Sample business proof. |
| Legacy Sample desktop profile | `scripts/start-minimal-chat-dev.ps1 -Profile sample_agent` -> `dev-stack.common.ps1:New-BackendWindowCommand` -> uvicorn `app.main:app`; desktop `App.tsx` profile navigation | `L/template_runtime/services/agent_runtime.py:AgentRuntimeService` -> `AgentBackendRegistry`; default `pydantic_ai`, separate optional `copilot_sdk` | Shared chat/drafts/workspaces, RAG profile. **Not in private App-wheel release**; no existing-deployment readiness claim. Trigger: selecting this entry for release or retiring it under W4.REMOVE. |
| Legacy RCA desktop profile | Same launcher, `-Profile report_creator` (also Settings default) -> `app.main.create_app` -> review/workflow/draft services | Legacy `template_runtime`, not `ai_base_runtime` wheel | Review/finalize/direct/export/phase safety repair and mounted failure journey **qualified**. This is not new App wheel, legacy deployment migration or human acceptance. |
| Legacy SoC desktop profile | Same launcher, `-Profile soc_ai_driver` -> `app.main` ip_completion -> `PipelineOrchestrator` -> extraction/verification/compliance/synthesis | Domain pipeline is stub/heuristic Python, **not a runtime task-profile execution**; top-level chat separately uses legacy `AgentRuntimeService` | Auto/explicit analyze -> analysis GET, synthesis/DTO and actual unavailable-summary rendering **qualified**. Independent verification remains unavailable. |
| Proposed new SoC App | Existing `extract-embeddable-agent-runtime/soc/soc-execution-packet.md` names `apps/soc_ai_driver`, `ai_base_soc_ai_driver.create_app` | No such App directory at inspected HEAD; no selected wheel | Model-backed extraction/verification/compliance, durable project/session, patch review/apply/ack/bridge remain **missing implementation**, not qualification-only. Excluded from this finite artifact release, retained as a whole-topic blocker; trigger: separate bounded SoC construction packet. |
| Dashboard Query desktop sidecar | `-Profile dashboard_query_agent` -> legacy app-service; `app_chat_registration.py` metrics-dashboard binding, `dashboard_capabilities.py`, connector and desktop query surface | Legacy `AgentRuntimeService`, not Dashboard embedded dev12 nor new Sample | Metrics connector/Grafana operations and chat. **Not selected for this private App-wheel release**. Trigger: explicit sidecar user journey/real connector qualification; no provider/Grafana access here. |

Profile registration is not execution proof. The launcher has machine-wide
discovery/port cleanup paths: do not run it for these checks. A new App test host
is a scripted qualification entry, not an automatic desktop migration.
Runtime `spi.LEGAL_PROVIDERS` excludes `copilot-native`; keep it disabled.
Legacy `copilot_sdk` is a separate chain, not qualified by that classification.

## Changed-authority / falsification matrix

| Owner and authority | Producer -> consumers | Falsifiable hypothesis / first check | Required gate |
| --- | --- | --- | --- |
| App package identity/pin | App pyproject and built wheels -> resolver, installed module origin, browser EXPECTED_PACKAGES | Offline dependency-resolved install plus `pip check` accepts both exact new App versions with exact dev13; no checkout product import | `artifact`, then `feature` + bounded `runtime` for UI claims |
| Runtime admission/schema/provenance | `R` public task/chat and backend -> each App request, result/store, shared UI | Replayed intent keeps key/deadline; schema invalidity and unknown dispatch never become successful business acceptance | Existing focused owner and App selectors below; `governance` for acceptance authority |
| SoC verdict/adjustment/summary | `L/app/services/soc/pipeline/verification_agent.py` -> orchestrator, synthesis, DTO/analysis GET, visible summary | High/low confidence without independent evidence yields only unverifiable, no copied verification evidence or confidence boost | `test_soc_verification_truth_proposed.py` and `test_soc_verification_consumers.py` pass; `feature-ui` and bounded `runtime` remain required for visible truth |
| Legacy RCA accepted/finalized state | review agent + workflow store -> review/finalize, export, phase PATCH, UI | Failed/unbound/stale review cannot produce accepted/finalized state through any sibling writer | First proposed route regression in existing `test_rca_workflow_api.py`; `governance` + `runtime` for desktop claim |

The original preparation changed no business authority. Its gate was **artifact**
(identity/JSON/syntax/links/hygiene), not runtime or release. Broader governance
selection above belongs to actual fixes; it is not permission for full historical
Dashboard/Grafana or AIB suite sweeps.

## Exact candidate and environment contract

- Current new-App interpreters are the separate `build-env`, `sample-env`, `rca-env`
  under `D:\AIGC\m13-replacement-1210\candidate-01`, using the authenticated independent
  `python` base. Each has52 admitted distributions; source/wheel/App qualification
  remains separate. The common pre-start scanner and normal `-I -B` target/wheel
  guards are mandatory; never reuse either witness venv or the contaminated base.
- Runtime: `0.1.1.dev13+qualification.cc42b7a`,
  `D:\AIGC\m13-1202\private-cc42b7a-v1\wheels\ai_base_runtime-0.1.1.dev13+qualification.cc42b7a-py3-none-any.whl`,
  SHA256 `ea372942b14475c8fe874cc2520c7719b027724136df646856a4ec0eb63f0fbf`.
- Historical pre-incident preflight interpreter (**not currently admitted**):
  `D:\AIGC\m13-1202\cpython-31310-qualification\venv\Scripts\python.exe`,
  CPython3.13.10. The earlier preflight established178 wheel/install runtime files and144 recorded
  matching versions. Their continued equality after the incident does not clear the changed base.
  Four source files differ only in line endings; exact bytes are
  **not** identical. AIB2570cab differs from6738dc8 only in its coordination tasks.
- Dashboard's CPython3.13.7 `D:\AIGC\d12-1202\venv-r2\Scripts\python.exe`,
  dev12 package/store/receiver and existing resources are untouched.
- Later propose **new**, separate CPython3.13.10 build/install environments under
  `D:\AIGC\aib-consumers-qualification\`; create none now. New App candidate versions:
  `ai-base-sample-agent==0.1.1.dev2+qualification.aibconsumers1` and
  `ai-base-report-creator==0.1.1.dev2+qualification.aibconsumers1`, each pinning
  `ai-base-runtime==0.1.1.dev13+qualification.cc42b7a`. These are proposals, not
  existing artifacts; reserve/check uniqueness before building.
- Resolve locked build requirements `setuptools>=84.2.1`, `wheel>=0.48.0`,
  `build`, test extras, uvicorn and runtime dependencies from an approved offline
  wheelhouse. Current private env has build1.6.1/pytest9.2/asyncio1.5/uvicorn.55,
  but lacks setuptools/wheel and both Apps. Never install into either frozen env.
- Build only the two new App wheels from an owned frozen source copy. Update their
  browser identity expectations and manifest together. Install normally with
  `--no-index --find-links <manifest-wheelhouse>`; **no `--no-deps` shortcut**.
  Record wheel/METADATA/RECORD/module-origin hashes, dependency lock, `pip check`,
  Python origin, assets and read-only before/after identities.
- Source qualification explicitly names source paths and the dev13 runtime.
  Installed qualification forbids App/runtime source injection and PYTHONPATH.
  RCA tests legitimately import frozen `rca-contracts/rca_contracts` blueprint:
  retain/hash it as a test oracle, not as an installed product dependency.
- Legacy backend requires a **separate** resolved environment: its pyproject pins
  copilot-sdk1.0.29 (private runtime env has1.0.35), and declares full pydantic-ai,
  logfire/markdown/nh3/document dependencies. Do not pretend the144-version runtime
  env is a compatible legacy installation. No SDK upgrade is needed for a SoC
  source-owner regression or a legacy RCA repair.
- Use fresh synthetic store directories, not old dev5 stores. v4->v5 migration
  tests prove only that version transition. Unknown old schema/data/exposure needs
  an authentic inventory, stopped deployment and separate migration decision.
  No reset/new key/discard of pending state is a migration. Fresh qualification
  does not require all existing deployment migrations first.

## Reuse exact discriminating oracles, not old PASS counts

Prefixes: `S=apps/sample_agent/tests`, `C=apps/report_creator/tests`,
`T=packages/runtime/tests`. Select nodes explicitly; run in separate App/runtime
processes with fresh state. These are **future selectors, NOT_RUN here**.

| Consumer/claim | Existing first and affected checks |
| --- | --- |
| Sample public package/reload | `S/test_sample_app_slice.py::test_actual_package_contract_context_validation_and_persisted_reload`; `::test_app_routes_render_html_and_create_context_bound_chat_link` (ASGI/WSGI) |
| Sample schema/result/accept/export | Same file `::test_task_result_acceptance_draft_edit_export_and_negative_cases`, `::test_stale_accept_preview_cannot_commit_draft`, `::test_context_bound_chat_approval_accepts_draft_through_previewable_tool` |
| Sample persisted authority/idempotence | `S/test_async_store.py::test_task_result_uses_persisted_run_workspace_link_as_authority`, `::test_task_result_rejects_same_user_model_workspace_mismatch`, `::test_unlinked_task_result_cannot_self_select_workspace`, `::test_task_result_wrong_principal_cannot_use_owner_run_link`, `::test_task_result_replay_mismatch_is_rejected_and_preserves_original`, `::test_concurrent_accept_is_one_draft_and_one_duplicate` |
| Sample cancellation/assets | `S/test_async_assets.py` (five parameterized cases including detached result snapshot); `S/test_async_runtime.py` (both responsive asset and owned approved-write stop cases). These are threads/async IO, not native process-control tests. |
| RCA actual workflow | `C/test_report_creator_app.py::test_full_runtime_backed_rca_vertical_slice_reloads_and_exports`, `::test_negative_cases_preserve_admitted_truth_and_authority` |
| RCA admission/unknown/key | Same file `::test_unknown_admission_replay_preserves_original_snapshot_and_key`, `::test_admission_link_interruption_retries_original_real_run`, `::test_unknown_admission_stays_unknown_after_retry_refusal`, `::test_undetermined_admission_refusal_stays_unknown`, `::test_cross_task_same_run_key_and_exact_replay_without_policy_recompute`, `::test_no_model_refusal_is_durable_and_does_not_erase_intent` |
| RCA business evidence/finalize | Same file `::test_invalid_generated_content_creates_no_success_rows` (source/quote/section/duplicate/shape), `::test_same_draft_late_review_cannot_restore_approval`, `::test_finalize_preview_binds_exact_human_decision`, `::test_pending_approval_cannot_finalize_replaced_review`, `::test_export_repeat_keeps_provenance_and_duplicate_tool_result`, `::test_materialized_result_survives_core_result_retention` |
| RCA content/UI transport/assets | `C/test_content_contract.py::test_full_review_content_and_reopen_without_core_retention`, `::test_current_review_must_describe_the_current_draft`; `C/test_ui_transport.py::test_real_runtime_finalize_export_have_finite_successful_continuations`; `C/test_package_resources.py` only in admitted owned build lane |
| Runtime schema producer | `T/test_output_schema_delivery.py`: trusted schema positive, invalid-output/no paid repair, schema-budget-before-dispatch, concurrent-contract isolation; schema-less chat when chat is selected |
| Runtime changed admission/deadline/cancel | `T/acceptance/test_deadlines_and_codes.py` EXP33-37; `T/acceptance/test_admission_and_cancel.py` EXP6-10 (both EXP6 replay cases); backend failure EXP2 and disabled-Copilot EXP5 in `test_backend_failures.py` |
| Runtime actual provenance consumers | `T/test_provenance_public_proposal.py::test_b2_1_requested_and_reported_identity_are_separate`, `::test_b2_2_unusable_identity_is_not_configuration`; `T/test_provenance_semantics_proposal.py::test_output_rejection_preserves_valid_response_identity`; `T/test_provenance_projection_proposal.py::test_b2_7_public_projections_preserve_the_same_facts` |

Runtime tests inspect execution facts; RCA quote membership and current-draft
checks inspect business admission. Neither proves that a model's RCA is true or
that SoC independently checked hardware. `test_execution_provenance.py` alone is
a value-object proxy; schema literals or `check_app_package` alone are insufficient.
Reuse earlier runtime proof only when exact producer/test/helper/environment
dependencies match; selected changed consumer checks still need new installed proof.
No automatic433/1282/whole44-feature repeat. No acceptance id is newly green here.

Missing qualification-only checks: Sample's lost admission-response -> same
request/key -> one stored run/draft is not directly covered by its existing App
route tests (RCA's analogous case and Core EXP8 do not substitute). Add a bounded
public route fault-injection case during qualification if no equivalent exists;
observe actual behavior before calling it missing production code. Similarly
exercise cancellation through each installed App's actual shared Runtime UI.

### Bounded browser and process classification

App pin/wire changes justify only: Sample desktop approve/reload + phone375 deny;
RCA desktop approve + pending-approval reload + durable download. Reuse the exact
named tests in `sample-workflow.spec.ts` and `rca-workflow.spec.ts`, not all widths
or all Dashboard UI. A legacy SoC repair needs one visible unverifiable-summary
journey; legacy RCA repair needs one failed-review/refused-finalize journey.

Existing browser helpers pin dev5/dev1 and launch `-E -s -B`, not the requested
`-I -B`. They use test-only sibling imports and PID liveness observations.
Before execution, adapt only the owned harness/identity inputs to an isolated
test-helper loader and retained own Job; never inject product source in installed
mode. Classify actual setup/teardown, not just test bodies. Socket-based scripted
models use owned loopback; deny external network. Resource wheel tests spawn
bounded build/import children: L1 only inside retained own Job, no shared build.
Legacy fixture disables dotenv in pytest_configure but imports app.config first:
use a frozen no-dotenv source/ancestor scope and whitelisted env before import.
Native machine-discovery/console L2 remains **NOT_RUN_L2**; an outer Job does not
authorize targeting other processes. No8017, real providers/models/credentials.

## Original three-increment proposal (historical; status is in the parent ledger)

Parent must commit exact proposal/oracle bytes and record cross-repo checkpoint
before product execution. No new reviewer/agent or automatic broad upgrade.

1. **SoC truthful refusal, R0 boundary repair.** Prepared
   `L/tests/test_soc_verification_truth_proposed.py` directly loads the real
   `VerificationAgent` owner, avoiding unrelated `app.services` bootstrap.
   Four real assertions fail under `--runxfail`; default run records four xfails.
   Keep confidence out of verdict/evidence/boost or artificial dispute penalty.
   Check orchestrator -> synthesis -> analysis DTO and visible summary.
   No new RTL compiler, RAG migration or purported independent verifier.
   Stop with independent-verification requirement still open.
2. **Legacy RCA default P0 repair.** Actual default reachability is confirmed.
   The existing AIB change now contains `legacy-review-authority.proposed.md`,
   `legacy-review-feature-append.proposed.json` and
   `legacy-source-environment.proposed.json`; executable tests live at
   `L/tests/test_rca_review_truth_proposed.py`,
   `L/tests/test_rca_finalization_truth_proposed.py` with `rca_review_truth_support.py`.
   Freeze real current-revision/full-input bindings, failed review, all sibling
   writers, races and explicit old-test succession. Collection is ready; the
   actual default producer witness is **BLOCKED_ENVIRONMENT**, not business RED.
   Resolve the declared legacy lock in a new owned env and run that witness
   before activating product work. Do not pretend a fabricated fixture is ready.
3. **One selected artifact, Sample then new RCA qualification.** Prepare new isolated
   build/install envs and exact new App pins/versions; source smoke before wheels;
   dependency-resolved offline install, focused matrix, then bounded UI checks.
   Sample failure stops RCA spend on shared causes. Existing SDK wheel retained;
   a proven runtime fix instead requires a new immutable candidate/replan.
   Legacy repair does not migrate the new Apps or qualify their wheels. If an
   increment exceeds its boundary, retain its blocker and replan within the
   original three-increment budget, not an automatic fourth implementation wave.

Whole-topic neutral-backend/SoC/legacy-removal requirements do not close after
these increments. New SoC construction, legacy desktop migration, Query/live
connectors, real data migration, D10 native provenance and human acceptance stay
explicitly outside this artifact release, with the triggers above.

## Commands and closure boundaries

Initial preparation used selected Python `-I -B`, static AST/JSON/TOML/hash reads and original
`scripts/validation/owned_qualification_job.py` operation300s/cleanup5s.
Raw `command.json`, `job.json`, stdout/stderr and identities live under
`D:\AIGC\aib-consumers-plan-1210`. First preparation was static-only; the refinement
adds actual four-case SoC RED/pending JUnit and RCA collection-only JUnit.
That preparation claimed no RCA body/browser or full-suite execution. Later source and
mounted safety qualification supersedes this readiness status through the receipts above.

Before review, scope both repository gates to owned Dashboard proposal files:
`python -I -B scripts/check_file_size_limits.py --include-untracked <paths>` and
`python -I -B scripts/check_diff_whitespace.py --include-untracked <paths>`.
Do not edit unrelated feedback if an unscoped gate reports it.

Later commands, under original retained Job and approved **new** interpreter:
`python -I -B -m pytest <exact selector above> -q -p no:cacheprovider
--junitxml=<owned unique path>` in the corresponding frozen test root, preserving
its pyproject settings/fixtures. No source-product path injection in installed
mode; record imported origins before test bodies. `pip check` follows offline
normal installation. Browser commands use existing focused Playwright config
and named selectors only after the harness fixes above.
AIB legacy governance additionally requires its declared backend regression
gate; this packet selects first owner/sibling checks, **not** a waiver of that
gate or permission to run unsafe/unprepared tests. TypeScript changes require
`npm run build`; visible claims require the focused browser journey.

Django check/boundary/runtime-host gates are not triggered by this proposal-only
Dashboard edit. They become required if Dashboard consumers/config change.
Preparation verdict cannot mean release-ready, installed App PASS, F3 closed,
independent verification, or all tests passed.

Docs impact **none now**: proposed scope only. Later SoC/RCA fixes update current
profile behavior/API docs and desktop wording; pin changes update install/run
guides and manifests in the same increment. Historical evidence is not rewritten.

### Executable refinement: consumers and safety

SoC owner tests cover confidence0/.69/.7/.89/.9/1 ports,0/.84/.85/1 parameters,
real citations, empty/unrelated collateral, original-input preservation and
unhandled clock/reset/interface families. Summary must explicitly disclose
independent verification unavailability; the existing unverifiable state and
neutral adjustment1.0 avoid both unsupported approval and dispute penalties.
No independent checker or modern SoC App is thereby implemented.

After owner repair, affected existing selectors are
`L/tests/test_soc_routes.py::TestSocPipelineAgents::test_synthesis_uses_analysis_key_and_patch_path`,
`::TestSocSessions::test_create_session_auto_analyze`,
`::TestSocSessions::test_trigger_analyze`, `::TestSocSessions::test_pipeline_status`,
and the two existing pipeline-failure selectors. They do not currently assert
truthful verification: add an actual pipeline/analysis GET assertion using
synthetic RTL AST ports and real synthesis/AnalysisResult, covering both analyze
entries. Patch confidence must not gain verification boost; all serialized
verification items remain unverifiable/empty evidence. One bounded
SocSessionsPage journey must render the unavailable summary; no frontend redesign.

RCA executable contract freezes exact nullable schema additions, canonical full
input, DTO/error mirror changes and old-review `legacy_unbound` classification.
Default positive setup retains real composition/SQLite/draft/workflow; only the
external model-backend SPI is doubled. Failed storage uses a real SQLite trigger,
not a fake business store.31 collected nodes comprise30 inactive behavior cases
and one environment-gated actual-producer witness; collection proves no producer.
The unsafe finalize-without-review test's exact counterreplacement is explicit
in the inactive append. No current test assertion was silently removed.

Readiness result: root legacy CPython3.14.0 environment has18 direct dependency
mismatches, including copilot-sdk0.3.0 instead of1.0.29; private144-version runtime
env and two known source envs also fail declared legacy requirements.
Use existing `L/requirements/windows-py314-dev.txt` in a fresh, separately hashed
environment with normal offline dependency resolution; no installation occurred.
All metadata used `-I -B -S`/explicit Distribution.discover; no `.pth` execution.
Source copies have no dotenv files/ancestors; guards precede imports. Original
SoC attempt blocked asyncio's Windows socketpair and is preserved as a harness
failure, not RED. Corrected guard admits only creator-owned loopback listeners.
