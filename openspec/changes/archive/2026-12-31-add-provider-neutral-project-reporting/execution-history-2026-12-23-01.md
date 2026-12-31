# Reporting Execution History: 2026-12-23
## Approved W3.LISTS.C Milestones

- [x] C1 / LISTS-C-1: projection, parser/B binding, owned persistence and review fixes qualified.
- [x] C2 / LISTS-C-2: exact owner-bound replay without current-source IO qualified.
- [x] C3 / LISTS-C-3: transactional failure and independent-connection convergence qualified.
  Exact owned paths, commands, native-cleanup amendment, input hashes, counts and original failures:
  `df13084:openspec/changes/add-provider-neutral-project-reporting/tasks.md`, this section.
  C1 header149 versus88 actual nodes remains unresolved attribution, not extra coverage;
  C3 cleanup-only oracle amendment is not mislabeled globally marker-only. No evidence deleted.
- [x] C4 / LISTS-C-4: exact codec, reader integrity and compact catalog binding.
  Depends on C1; verify both C4 nodes and affected serialized/signature consumers.
  Final independent delta signoff: no blocker; oversized stored approval is isolated
  as FROZEN_LIST_INVALID/unavailable, while new-input LIST_METADATA_LIMIT is retained.
  Earlier awaiting-review statements below describe packet handoff, not current status.
  Implemented PM actor/project-bound catalog with verified stored-list metadata,
  shared compact descriptor construction and current/unavailable list status.
  Owners:out/dashboard_scope_catalog.py,out/provider_lists.py,app/spi/catalog.py,
  app/domain/{service,validation,provider_list_values}.py; no cross-module writer.
  Updated exact PM fake/callback/direct-catalog signatures; no legacy overload.
  Baseline30 pass/2 xfail; --runxfail exposed2 missing-resolve-signature failures.
  After fix2 actual strict XPASS; only then removed2 C4 markers. C3 cleanup intact.
  Initial consumer packet exit4:wrong HTTP test class selector,0 executed nodes;
  retained unchanged, then corrected only selector in a fresh bounded packet.
  Final95 unique/95 stdout passed; JUnit header103 is inconsistent,not count authority.
  Baseline32 actual nodes/header36 similarly differs;2562 inputs stable,empty stderr.
  Original300s/5s Job normal complete-empty in27.885s; all failures safely settled.
  Exact shared-fake consumers plus C1-C4/foundation/catalog/scope/CLI/signed HTTP
  and locale descriptor-byte regression qualified; no browser/SUMMARY/C5 run.
  Django/migration consistency and module1492/62 baseline/0 new passed.
  Scoped compute_done:LISTS-C1..4 done; exit1 for missing SUMMARY/C5 only.
  Evidence:D:/AIGC/lists-c4-20261208-0739/run-report.json and .md.
  Parent owns architecture/API truth-sync and independent signoff; checkbox open.
  Review cd6be56b delta:stored projection >1MiB leaked LIST_METADATA_LIMIT;
  real ORM regression RED proved reader/catalog/detail failure without rehash.
  Normalize only stored decode to FROZEN_LIST_INVALID; new-input limit unchanged.
  Files:app/domain/provider_list_values.py,tests/test_provider_list_foundation.py.
  Regression1 GREEN,then52 unique/stdout passed(header56 discrepancy retained);
  Job normal complete-empty in11.813s,2562 stable inputs,empty stderr.
  RED exit1 retained with owned emergency complete-empty/error-free.
  Prior95 proof remains historical; only unchanged dynamic CLI/HTTP/other consumer
  paths carried,not a blanket current95 claim. C3 cleanup/C4 markers unchanged.
  Delta Django/module1492/62 baseline/0 new passed; C5 plan preserved,not executed.
  Evidence:D:/AIGC/lists-c4-fix-20261208-0754/run-report.json and .md.
  Current list status is not capture permission; C5 credential guards remain open.
- [x] C5 / LISTS-C-5: operation-specific admission and retained local configuration.
  Depends on C1/C4; split PM, provider_sync and UI consumer subpackets before coding.
  Serial owner split, not parallel writers or new acceptance criteria:
  Backend execution owns PM app/domain/{validation,captures,summary_contracts,
  report_contracts}.py,app/api/__init__.py,management/commands/project_run.py;
  services/{project_runs,report_preparation,capture_archive,source_resolution,
  summary_analysis,report_assists,report_completion}.py and private
  services/capture_admission.py for existing archive intent/admission extraction.
  Provider subpacket owns only provider_sync/app/api/access.py; no UI writes.
  Test-fake ownership will be refined from actual admission consumers before edits;
  frozen backend nodes only, third C5 workspace node remains pending.
  Exact nonfrozen test owners:tests/test_project_cli_runtime_port.py;
  tests/test_summary_analysis.py MemoryJournal and its direct consumers
  tests/{test_analysis_cancellation,test_dev12_admission,test_summary_observation_budget}.py.
  New tests/test_provider_list_admission.py qualifies predicate/local manual bounds.
  Historical pre-edit blocker:exact --runxfail packet had2 failures.
  CLI reaches get_project_runtime before admission; source-operations cannot enter
  its call table because frozen support:308 constructs kw-only TaskPrincipal
  positionally. Requires acceptance-owner frozen-byte correction,not DTO fallback.
  That packet preceded product/helper/marker edits; parent then authorized the
  support constructor-only amendment recorded in Current Owner Decisions.
  Original300s/5s Job exit1,emergency complete-empty/error-free in7.087s;
  2563 stable inputs. Evidence:D:/AIGC/lists-c5-backend-20261208-0803.
  Resume source --runxfail reached real owner RED; CLI and both backend nodes then
  strict XPASS before removal of exactly their2 markers. No other oracle edits.
  Predicate/operation guards and coherent capture_admission extraction implemented.
  Completed packets:38 backend/provider/CLI/archive,43 summary fake consumers and
  2 frozen worker-deadline nodes passed; all83 unique,normal Job complete-empty.
  Combined64-node SUMMARY packet timed out at300s; narrowing historical settlement
  to4 parameters also reached300s. Both retained,emergency complete-empty/error-free;
  no JUnit/no credited passes from either timeout,2565 inputs unchanged throughout.
  Stopped without an equivalent retry; coordinator subsequently identified
  overpacked execution groups from original JUnit, as recorded above.
  Remaining SUMMARY and run/report consumers,
  isolated Django check and independent backend signoff remain unqualified.
  Evidence:D:/AIGC/lists-c5-backend-resume-20261208-0810/run-report.json.
  Third workspace marker/UI packet and whole C5 acceptance remain open.
  Follow-up timing re-plan is recorded in Current Owner Decisions; prior timeouts
  remain failures, not product hangs. Prepared measured shards are not executed.
  Reviewer cd6be56b assist-continuation delta owns only services/report_assists.py
  and nonfrozen tests/test_report_assist_recovery.py; no fixture/oracle amendment.
  Ordinary stored unknown/observing continuation now refuses before principal,
  exchange reservation or runtime IO; owner refusal,settle_cancel and local reads remain.
  RED:4 failed/4 control passes,11.334s emergency complete-empty; first32 green retained.
  Corrected new regression's noncanonical frozen_list input to frozen_work_items;
  final32 unique assist consumers passed,30.012s normal complete-empty.
  All native packets retained2565 stable inputs; no assertions weakened.
  Evidence:D:/AIGC/lists-c5-assist-fix-cd6be56b/run-report.json.
  Independent delta review cd6be56b accepted the four-line fix; original P1 closed.
  Coordinator verified raw final32 JUnit/normal Job and exact source diff; this
  is scoped assist evidence, not full backend signoff or canonical-input RED.
  Approved next execution:19 missing SUMMARY nodes in8 sequential shards and
  71 PM consumers in6, then isolated Django check. Exact selectors and original
  timing/source pins:D:/AIGC/lists-c5-prepared-20261208-0840/preparation.py.
  Estimated test work2276.390s plus startup/cleanup; largest shard213.250s.
  Each keeps300s/5s original creator Job; no input edits while any shard runs.
  Stop at the first failure/drift; do not retry, extend bounds or start UI.
  Prior83 and final32 remain dependency-qualified separately; do not repeat them.
  All remaining14 shards and check were NOT_RUN at authorization. C5 stays unchecked.
  Authorized missing coverage now settled:19 SUMMARY/8 shards+71 PM/6 shards passed;
  isolated Django check passed separately. All15 original300s/5s Jobs normal
  complete-empty,2567 stable inputs; aggregate Job elapsed2210.134s,max214.870s.
  Actual unique union205=90 newly qualified+83 dependency-reused+32 canonical assist;
  no timeout/RED/duplicate counts credited. New JUnit headers agree with90 actual nodes.
  Evidence:D:/AIGC/lists-c5-prepared-20261208-0840/run-report.json.
  Prior failures remain preserved; no production/test/fixture/oracle edits in this
  execution packet. Workspace/UI,whole C5 acceptance and parent truth-sync remain open.
  PM predicate/API and CLI: app/domain/validation.py, app/api/__init__.py,
  management/commands/project_run.py; preflight before every runtime lookup/composition.
  Provider: provider_sync/app/api/access.py; reject unsupported query kinds after
  owned Stage admission and before credential/adapter work.
  PM services: project_runs,report_preparation,capture_archive,source_resolution,
  summary_analysis,report_assists,report_completion; guard source operations only.
  Keep archive bootstrap, series/policy, reads and stored cancellation semantics.
  capture_archive.py is at400 lines: split its admission concern if needed,
  never raise caps or compress unrelated code. Refine exact helper paths before edits.
  First backend packet verifies frozen CLI/source-operations nodes plus affected
  provider/PM consumers; workspace node remains pending, so C5 stays unchecked.
  UI packet: ui_web facades project_reports/report_controls/report_daily, views
  report_daily, stage_run/daily_preparation/preparation templates and report_daily.js.
  Derive top-level capability facts from owned Stage, separate runtime readiness.
  Carry facts through partial/error contexts; JS must not re-enable unsupported
  choices after a bound refresh/changed_items error. Local series controls stay usable.
  The same JS initializes reprepare forms: preparation.html must receive the
  owned-Stage facts too, preserving supported dynamic-source reprepare behavior.
  UI writer may add focused ui_web/tests/test_provider_list_workspace.py
  and test_provider_list_workspace_browser.py; update only directly dependent
  daily/query/run test fixtures if the required context contract needs them.
  New visible copy owns locale/zh_Hans/LC_MESSAGES/django.po and compiled .mo.
  Parent retains current-doc truth-sync and final ego-browser visual review.
  Native UI/HTTP/browser/QA groups stay sequential300s/5s; size each from measured
  costs, keep source frozen per group, and preserve existing frontend/.qa evidence.
  Backend205-node proof is not repeated for UI-only edits without changed dependencies.
  Owner directive2026-12-08 09:49: converge one complete visible UI slice with
  capability/bound-error/dynamic-source/browser/QA proof; no style or architecture
  expansion,no backend205 rerun absent dependency change. Preserve300s/5s ownership.
  UI technical closure targets Dec8 without deadline extension or guarantee.
  Deliver stopped reusable preview recipe for parent's ego review,then one focused
  delta review/local commit and mandatory five-group replan; no automatic D/live work.
  UI RED exposed existing CSRF multipart stream reread in daily_request_data;
  refine UI owner to ui_web/report_daily_responses.py, consumed by daily create/
  reprepare and meeting skip. Preserve64KiB admission; qualify those consumers.
  First browser launch failed because isolated USERPROFILE lacked AppData shell
  directories; test-owned Chrome environment will follow existing owned_ui_launch
  layout,without runner/policy/deadline changes. Failed packet remains retained.
  UI implemented owned-Stage facts in full/control contexts; daily and reprepare
  retain dynamic selected-value behavior but hard-disable unsupported capture/AI.
  Frozen workspace strict XPASS preceded its sole marker removal; C3 cleanup and
  C5 constructor exception remain byte-unchanged. All10 C nodes pass normally.
  Focused UI/consumer/design union55 pass; Chrome actual bound-error/htmx/dynamic
  reprepare checks pass. Isolated Django and manifest static collection pass.
  Read-only real-response preview QA:20 checks,light/dark1440/390,zero failures;
  original QA retained,server/browser stopped normally. Parent owns ego review.
  Evidence/preview recipe:D:/AIGC/lists-c5-ui-20261208-0948/run-report.json and README.md.
  Final npm/i18n/assets/interface/OpenSpec/size/whitespace gates pass; fetched module
  graph1496 files,62existing/0new. Composed compute_done12/12 uses freshC10 plus
  unchanged qualifiedSUMMARY21; it is not visual or whole-program closure.
  Final disposition2026-12-08 supersedes the pending statements above:
  independent cd6be56b UI review found no blocking delta; coordinator verified197
  artifact/13 source hashes,55 raw unique cases,C10 and9 normal/5 failed Job outcomes.
  Coordinator viewed10 original Chrome screenshots across all five routes,
  light/dark and desktop/390px,plus the independent ego desktop image.
  Ego390px screenshot failed twice with PageUnresponsiveError; stopped without
  a third retry,using verified Chrome rendering evidence rather than claiming ego PASS.
  Parent read-only preview StopFile exited0 normally at160.003s,complete-empty;
  TaskSpace3 finished with keep:[],no owned server/browser left running.
  Current reporting guide and frontend recipe12.1 now describe the shipped behavior.
  Final receipt:evidence/provider-list-c5-ui-proof.json; whole C technical group done.
  No list-upload UI, D capture or live activation is authorized by this split.
  Verify three C5 nodes, each owner regression set and required rendered UI gates.

All use the approved ten frozen nodes/support, not rewritten assertions.
Native packets retain explicit original ownership/bounds and synthetic-only state.
Five-group budget ends in independent scoped review and re-plan, not automatic
parent closure. Record each verified commit in this ledger; no second plan.

## Post-C Budget Replan: Fastest Credible Closure

Recorded2026-12-08 after f8ba135. This replaces the open-ended execution sequence,
not the retained requirements. Source: existing FC3's72RA/39parent classification,
current-frontier deltas, the consumer matrix and C1-C5 receipts. No new repository-wide
audit or native run was required. FC3's historical missing-C finding is superseded;
its other unreviewed clauses are neither new defects nor passes.

### External F1-F3 Disposition,2026-12-08

Source: review-feedback-2026-12-08-dashboard-aib.md, unchanged. This is the
coordinator's bounded source/contract review, not another independent signoff.
No application imports, native tests, credentials or user database inspection.

**F1: conditional control-flow finding accepted; current reachable-product
classification not established. No speculative fix.**

- summary_analysis.py:recover/advance check source capability before inspecting
  stored cancellation. Given a valid unsupported-source dispatched attempt, the
  reported refusal follows. The cancellation-retention contract is not disputed.
- The missing premise is a supported producer of that record. Before C1,
  app/domain/validation.py:validate_descriptor admitted only Jira jql or HSD
  saved_query; both remain in supports_capture_query_kind. Verified against the
  actual e6a6c66 parent, not inferred from current tests.
- out/orm_repository.py:add_stage rejects definition changes; _stage verifies
  stored descriptor/hash. app/domain/service.py:get_project changes source_status
  only, never the stored query_kind. Archival, missing scope or registry drift
  therefore cannot turn a dispatched jql/saved_query Stage into frozen_work_items.
- Current submit, capture and prepare refuse frozen/unknown sources before
  dispatch. Even before C5, the production JiraScopeResolver.resolve rejected
  non-jql; ProviderAccessService.open_capture resolves before returning a lease,
  and ProjectRunWorker.execute requires a complete capture before _analyze.
  C1-C4 added immutable lists/catalog, not a production fixed-list capture producer.
- The exposed low-level archive/summary APIs had fewer guards before ec896e7.
  Therefore this review does NOT prove that arbitrary custom producers, manually
  written state or future imports can never supply the condition. It establishes
  no supported application producer in the inspected current/pre-C5 path, and
  makes no assertion about actual user databases or all historical deployments.
- A fake provider that newly supports frozen capture, a patched predicate or a
  rewritten Stage would introduce the disputed premise, not prove current product
  reachability. None was used. If an authentic supported producer/immutable input
  is supplied, reopen this exact branch, reproduce without editing its identity,
  and route cancellation under original contract/key/budget while retaining ordinary
  unsupported recovery refusal. D/import/capability withdrawal must explicitly
  carry this recovery case when their contract makes it reachable.
- Reused control evidence: lists-c5-prepared-20261208-0840/pm-run/junit.xml has
  six passing attempt-recovery cases, including both cancel-write-repair outcomes,
  owner/revision/membership, absent lookup/original budget and undispatched refusal.
  This file/its service inputs are unchanged. These six are not a reproduction
  of the unsupported-source crossing; no new pass or full-consumer claim is made.

**F2 accepted: integration is an earlier gate, not a runtime defect.**

- .github/module-boundaries.exceptions.json has12 SUMMARY entries expiring
  2026-12-09 and4 C1/OWN entries expiring2026-12-10.
  check_module_boundaries.py:143-152 uses today <= expires_on for validity:
  the first failure dates are Dec10 and Dec11 respectively, not the expiry dates.
- Current local origin/main is0b4f3b880128bbcaacd68d385850f9898f7d45df;
  HEAD33fb6c7 is36 commits ahead. No fetch was performed for this read-only
  disposition, so this is not an assertion about the live remote.
- Put the explicit integration decision before D product execution. When
  publication is authorized, fetch/reconcile origin, run the current boundary
  gate, integrate the approved candidate, then remove only transition exceptions
  made unnecessary by that actual base. Do not pre-delete them against an old
  base, extend dates, broaden a baseline or treat old G2's scoped approval as
  permission to publish the36 later commits. Until authorized, integration stays
  pending; a passed Dec8 gate cannot be carried across the expiry boundary.

Follow-up after the14:20 resume: a fresh noninteractive `git fetch origin`
confirms origin/main0b4f3b880128bbcaacd68d385850f9898f7d45df, an ancestor
of88a849e with0 remote-only/37 local-only commits. Its module-boundaries config
already contains the SUMMARY ownership/edge changes and the OWN edge. The exact
config diff to HEAD has only the3 C1 file/public registrations.
Therefore the13 older exceptions are genuinely post-integration debt and can
be removed now without publishing the37 later commits, extending dates or
loosening rules/baseline. The remaining3 C1 exceptions must stay until their
actual integration; their first failing date is Dec11. The16-entry/Dec10
failure statement above describes the pre-cleanup state, not the new frontier.
No product behavior or current runtime evidence changes through this cleanup.
Validation: the fetched-base boundary gate passes1499 files/62 baselined
violations/0 problems. JSON comparison proves the3 retained exception objects
equal the original first3 entries, including their original dates. Module
rules and violation baseline are byte-unchanged; no product suite is warranted
for removing these already-obsolete waivers.

**F3 accepted: existing SoC semantics remain misleading, not fixed here.**

- AIB orchestrator.py passes empty collateral to extraction/verification.
  verification_agent.py marks ports >=0.9 and parameters >=0.85 as verified
  using their original extraction citation; its prompt does not create an
  independent evidence lookup, and token usage is0.
- The selected Dashboard candidate does not promise SoC independent verification
  or inherit SoC/AppPackage/profile qualification. The legacy field is only a
  heuristic result and must not enter trusted fact acceptance.
- This is an explicit capability exclusion for the narrow candidate, not a fix
  to the still-existing SoC response or removal of the whole-topic finding.
  A promised SoC entry needs a separately bounded semantic correction at the
  producer and its consumers, or actual independent evidence. No RAG platform,
  API rename, blanket App upgrade or AIB product edit is introduced in this packet.

### Existing Dynamic-Source Candidate

Candidate33fb6c70961b0d3ee8e6aa6dbf2e4dd637eab7dd, product delta through f8ba135;
admitted ai-base-runtime0.1.1.dev12/source de8c007, wheel SHA256
c90b1a7d6332ebbb701ae7fe9fd03d574983596d14abbe9f8de3c34c7d3639b9.
Status PREPARED_NOT_ACCEPTED: selected identity and evidence scope, not a new
packaged release, installation, live run or human acceptance.

Its narrow user journey is existing Jira dynamic source -> report preparation ->
editing/Save/reopen -> explicit Finalize -> next-day/week continuity.
Retain original week/Save/RA68/inactivity evidence and the C5 changed-consumer
checks under their existing composition limits; no new whole-week execution claim.
Remaining actual provider/model, Outlook and human checks require named
environments/targets and their own valid authority. No service starts here.
D, attachments, historical import, M13 and all-App upgrades are not prerequisites
for evaluating this narrow candidate; they remain requirements for their own
promised scope and cannot disappear from whole-topic closure.

### Remaining Work By Kind (Post-C Historical)

| Kind | Retained scope | Smallest next disposition / exit |
| --- | --- | --- |
| Locally implemented and technically accepted | W3.LISTS.D: trusted list CLI and fixed-population capture | D.I1-I3 completed at product candidate73047e0, including current browser/visual proof and independent delta review. Publication and parent human acceptance remain separate; do not schedule another D implementation or broad suite. |
| Contract plus implementation, not evidence-only | W3.DEPENDENCIES/ATTACHMENTS: grants and authorized linked-item/attachment bodies | Reuse existing capture/archive ports; define denied/revoked/partial coverage and limits before bodies can enter evidence. Current BODY_NOT_REQUESTED is honest exclusion, not completion. |
| Contract plus implementation/proof unresolved | W3.REPLAN/W4.IMPORT; W7.DEPLOY/PROTECTION | Isolate source-closed import/original bytes, install/identity/rollback, backup/retention. Demonstrate the exact missing clause before coding; synthetic proof is allowed only under its approved packet. Real migration/remotes/activation remain separate. |
| Existing core; exact evidence gaps or unreviewed wider clauses | W3.N1/R; W4.N1/INDEX/DELTA/EVIDENCE/R; W5.INPUT/APP/MIGRATE/CLIENT/ACCEPT/R; W6 rendering/publication; W7 manual run | Reuse the current bound proof and inspect only named unmatched assertions. Run a selector only for a demonstrably missing/invalidated claim. No automatic full205, full-week or full-family rerun; an unreviewed clause is not assumed implemented or absent. |
| Independent artifact/consumer qualification | M13 and AIB Sample/RCA, SoC, Dashboard Query | Select exact intended consumer and immutable candidate identity first. Dashboard stays admitted dev12/de8c007; never overwrite dev12. Sample/RCA dev5 declarations are not installed proof. Legacy profiles use another engine; SoC stubs/confidence are not independent verification. Qualify or explicitly decide release applicability per consumer, not all-apps-on-HEAD. |
| External authority or human outcome | RA12 HSD reference; RA38/40 Outlook/live; real provider/model/data; Checkpoint2 | Require authorized reference/environment and actual named acceptance. No policy workaround, invented HSD API, synthetic-as-live claim or automated human signoff. Code safe to prepare is distinct from permission to activate it. |
| Explicit optional/deferred scope, still retained | W5.CHAT; W7.SCHEDULE/RA70-72; POST.CONTROL/OWNER | Do not put architecture cleanup before the user workflow. Scheduler/DST/missed work is not implemented by manual midnight. Any release exclusion needs explicit scope disposition; retained requirements do not disappear. |
| Conditional environment proof, not a universal blocker | Remaining9 native L2 functions | Keep NOT_RUN_L2. Qualify in isolation only if the selected release consumes them; no shared-desktop PID/console run, no L2-zero prerequisite or ordinary Ctrl+C repeat. |

### Execution Order And Stop Conditions

1. Dispose F1 by reachability/contract evidence above; fix only if its valid producer
   is established. Prepare the existing dynamic-source candidate and the near-term
   F2 integration decision now, without waiting for D or broader new capabilities.
2. Prepare the D-only contract and its producer/consumer acceptance mapping.
   Keep bodies/import/protection and intended AIB consumers separate rather than
   requiring all their decisions before the existing dynamic-source candidate.
   Proposed next budget is three D increments: trusted CLI, fixed-population capture,
   then joined UI/affected-consumer qualification and one delta review. This is a
   proposal requiring one scope/oracle succession checkpoint; drafting and exact
   safe preparation can continue under current authority without generic reapproval.
3. Deliver retained authorized-body promises through existing capture/archive
   boundaries: ungranted zero-read, revocation, redirects/limits and partial data
   must be explicit before model evidence changes. Stop at missing provider authority;
   do not turn BODY_NOT_REQUESTED into a completion claim.
4. Locate the exact historical-import/data-protection gap, then implement only the
   source-closed bytes/hash/idempotence/offline-read and synthetic restore delta.
   Reuse the existing archive/migration scaffold; no real data or remote mutation.
5. Qualify only intended AIB consumers with their immutable candidate identities;
   keep source/wheel/integration/promotion/migration separate. Freeze the selected
   user candidate, refresh only invalidated/missing selectors, perform one integration
   delta review and the authorized external/human gates. Archive only after retained
   requirements and Checkpoint2; no second runtime/daemon or new frontend.

Resolve exact existing-core evidence gaps inside these packages, not as another
full audit. Stop and replan after the three D increments, an exhausted bound or
two equivalent failures. No unchecked requirement is relabelled deferred to meet
a date; conditional scope exclusions apply only to their named candidate.

Existing300s operation/5s failed cleanup and original creator ownership remain
unchanged. Plan dates do not extend native deadlines. Passed product tests are not
repeated for documentation edits; no new review is needed for unchanged backend code.

### D Proposal Provenance

The completed proposal-only draft/handoff is retained verbatim in this file at
73047e0; its executable oracle originated at d7dc419. Current authority is
provider-list-capture-approval.md and the15:13/16:36 checkpoints above, not that
superseded draft. No additional history file or second ledger is introduced.
Raw proposal packets remain `D:/AIGC/lists-d-proposal-20261208-1420`:
cli-first exit3 before collection; cli-first-env1 one XFAIL; oracle-baseline24
XFAIL; d6-kind-facts one revised XFAIL. These are historical failures/expected
failures, never feature passes. Their commands, hashes and cleanup records remain
in the original artifacts and Git record; no evidence was overwritten or rerun.

### Approved D Execution Increments

The15:13 checkpoint activates this bounded sequence, not another planning gate.
One production writer; no parallel native jobs or input edits during a run.

- [x] D.I1a / LISTS-D-1: implement trusted project_lists inspect/preview/confirm
  via the existing public service, safe local-byte callback, safe JSON errors
  and lowering-only limits. Own the command and narrowly required PM helpers,
  focused implementation tests and current CLI/user docs. Verify the three D1
  frozen nodes plus exact path-race/nonpositive-limit negatives; use original
  Job300s/cleanup5s, no-dotenv nonhost/dev12. Remove only passing xfail markers.
- [x] D.I1b / LISTS-D-2: qualify exact CLI replay before file/profile/deadline IO
  with the fourth frozen CLI node. Keep original Stage/list/revision/audit and
  confirm-byte authority; no compatibility branch or new replay journal.
  This is the second substep of the same first increment, not a fourth increment.
  I1 execution receipt,2026-12-08: code and four frozen assertions qualified
  locally; the initial packet stopped at the module gate described below.
  Evidence root `D:/AIGC/lists-d-cli-20261208/`: smoke1 PASS;
  negatives-red14 failures at missing command in test bodies before production;
  d1-first14 PASS/3 failures exposed Windows lstat/fstat ctime disagreement;
  cross-SPI comparison now uses birthtime, while retained-fd change time is
  checked before/after reading. d1-verified17 PASS; d2-verified1 PASS.
  volume-red1 FAIL/1 PASS demonstrated missing mapped-network-drive rejection;
  the private file loader now also checks Windows drive metadata.
  cli-final29 PASS in6.72s pytest/9.777s Job: D1 three,D2 one,16 file/limit
  regressions,8 foundation and1 unchanged C2 consumer. Each leaf retains
  command.json,stdout.log,stderr.log,junit.xml,job.json. Green Jobs normal
  complete-empty; failed Jobs exit1 with original-Job complete-empty cleanup.
  All test inputs stayed unchanged during each300s/cleanup5s no-dotenv nonhost
  selected-interpreter run; no real source/model/Git archive/console action.
  compute_done on cli-final JUnit exits1: D1,D2 and the selected C2 consumer
  available (3/17); other manifest IDs NOT_RUN in this packet,not regressed.
  Isolated run_report_authoring_tests.py --django-check:0 issues,exit0.
  boundary-first.json after fetch records exactly one new not_allowed edge:
  project_management/management/commands/project_lists.py:17 ->
  provider_sync/app/api/access_contracts.py. That failed packet changed no
  rule/exception/baseline; its evidence remains immutable.
  Initial size gate checked6 files,whitespace and strict OpenSpec PASS.
  Frozen full-module AST differs only by the four xfail deletions; manifest,
  both support files,C oracle and initial governance inputs matched HEAD.
  cli-final JUnit SHA256:
  1b773a9fc799ee10c6a647e11a74233364f2c30b1880ce5db27f3e6e2650e3fe.
  The15:45 parent classification resolved the composition blocker without
  changing product/tests or weakening the approved signature. Exact command
  registration only; helper and all5 other management Python files remain
  outside composition. No blanket allow,DTO re-export or violation waiver.
  Fresh fetched boundary-composition-20261208-1545.json:1502 files,62 violations,
  all baselined,0 problems. Config differs only by that composition path;
  the one exact config_relaxed receipt expires2026-12-15,removable only after
  authorized origin integration. Baseline Git blob039476fa56b46f43c4c9f55fba90861c755e717e
  is unchanged; a raw git/working-byte probe first noticed existing CRLF,then
  canonical Git blob comparison verified no baseline edit.
  Reuse final29 and isolated Django check: only governance/docs changed since
  those results. No product rerun or push. Final8-file size/whitespace and strict
  OpenSpec gate precede the single bounded first-increment commit.
- [x] D.I2: implement fixed lease/population/binding and archive/reuse in the
  approved order D3 -> D5 -> D4, with separately identified owner checks.
  Preserve worker partial stop, immutable principal and shared budget.
  Stage capability succession atomically with its affected consumers; do not
  publish an intermediate false capability or retire C5 before D6 qualifies.
  Final integrated receipt,2026-12-08:
  final-provider44 PASS (13 D producer nodes,8 authority negatives,9 gateway,
  14 JQL adapter regressions),70.35s pytest/74.192s Job.
  final-pm-capture5 PASS (3 partial,1 first binding,1 D6 HTTP),
  153.33s pytest/156.399s Job. final-pm-reuse2 PASS (D4 worker/reuse and
  unchanged complete-source batch reader),127.35s pytest/130.459s Job.
  final-consumers22 PASS (7 C1-C4,6 admission,4 HTTP/form,5 dynamic capture),
  129.93s pytest/132.872s Job. These four fresh strict packets total73 PASS,
  no skips/XPASS. Every Job normal complete-empty, original300s/cleanup5s.
  Parent d6-approved-cancellation5 PASS,93.01s pytest/96.277s Job, reused:
  exact amended D6 plus4 deterministic cancel/budget nodes with --runxfail,
  not XFAIL/XPASS. Product cancellation and its dependencies unchanged since;
  removing the marker and retiring unrelated C5 functions requires no rerun.
  Original d6-first failure remains evidence; the explicit16:36 oracle correction
  removed an unsupported2s storage-settlement assumption, not a product fix.
  authority-reuse-green3 PASS also retained: same product/test bytes for failed
  final binding refusal and permitted missing-other-item reuse. This is carried
  evidence, not added to the73 fresh count.
  D1/D2 four-node evidence from cli-final29 at7e721fa remains valid: command,
  list input/resolution, file helper and dependencies unchanged; no CLI rerun.
  Scoped compute_done uses four final JUnits, parent D6 and cli-final:
  exit1,10/17,C1-C4/D1-D6 available; SUMMARY1-7 NOT_RUN, not failures.
  Thus19 D nodes are fresh in this packet plus1 parent-proven amended D6;
  with4 unchanged CLI nodes all24 D nodes have dependency-bound evidence.
  Only after these checks, retired the exact3 entire C5 functions:
  test_cli_preflight_precedes_every_runtime_composition_boundary,
  test_source_operations_refuse_without_business_or_external_effects,
  test_local_bootstrap_series_and_workspace_remain_available_without_capture.
  Historical bytes remain at7e721fa (and88a849e/C approval b66dbdb); no copy ledger.
  SHA256 of UTF-8/LF def through final AST statement plus newline, respectively:
  d615dab5dec6fdcc0fb947cd71dd4e88a21c98dc3c5babc19dce656c0dc3709c,
  e088f9795ee8a22fda37bad8eaa503b885471f649ed4652f65e8833a4b1fc33b,
  bc078a144dfae6f9c3b048f80bc5c786d781f2a8671d20ac333e4fc87b3748d0.
  Full-module AST comparisons confirm only this retirement, xfail deletions
  and the separately hash-verified approved D6 body. C1-C4/shared support,
  SUMMARY files, manifest, cancellation code and all governance config unchanged.
  Fetched module gate boundary-final.json:1506 files/62 baseline/0 problems;
  isolated no-dotenv --django-check:0 issues. Size23 paths and strict OpenSpec
  pass; first whitespace check found retirement trailing blanks, removed before
  final gate. No new boundary exception or baseline change.
  Docs impact:user/API/reference; current-baseline/project-reporting.md and
  specs/project-reporting/spec.md now explain fixed capture, narrow partial reuse,
  kind-vs-provider admission and pending-vs-canceled. Historical proposals retained.
  Current HTTP HTML exports under final-consumers/pytest/:
  test_supported_bound_error_pre0/workspace-frozen.html,workspace-frozen-zh.html,
  workspace-bound-error.html; test_dynamic_workspace_keeps_c0/workspace-dynamic.html.
  Browser file updated coherently but NOT_RUN. Parent I3 selectors are all3 nodes
  in ui_web/tests/test_provider_list_workspace_browser.py: supported bound error
  on load/swap, dynamic refresh/analysis and dynamic reprepare/manual controls.
  Earlier attempts below are superseded, never relabelled PASS. All raw evidence
  remains under `D:/AIGC/lists-d-capture-20261208/` (command/JUnit/logs/Job).
  smoke15 PASS; d3-first2 XPASS; d3-volume-d5-red4 PASS/3 FAIL/1 XFAIL:
  two intended fresh-profile REDs, plus implementation PartCoverage.reason_code
  omission (not oracle damage). d3-volume-verified1 PASS/1 XPASS after fixing it.
  d5-first9 PASS/10 XPASS/1 XFAIL exposed nullable offline display versus existing
  archive identity contract. Stable-ID display fallback fixed it without changing
  approval or public DTO; observed Jira keys remain actual provider values.
  d5-archive-d4-red2 XPASS/3 XFAIL exposed full-membership/worker propagation gaps.
  d4-first4 XPASS/170.59s established partial worker stop and narrow reuse.
  d6-first1 HTTP XPASS/1 cancellation XFAIL: original test lines278-280 expected
  canceled under2s/1s callback; actual cancel_requested. Retained observation
  00000002.json records runtime_call_timeout, running snapshot,retry=observe,
  no acknowledgement. summary_analysis.py:187-202 budgets local journal work;
  guard193-194 correctly refused exhaustion. No blind rerun/product cancel fix.
  Earlier conservative compute_done was2/17,D5/D6 pending,others NOT_RUN.
  No C5 retirement occurred while blocked; original bytes remain at7e721fa.
  authority-composition-red1 FAIL: unrelated default registry incorrectly caused
  SOURCE_UNAVAILABLE. Original resolver plus PM catalog.registry_loader now owns
  fresh records/settings/credential authority; no public constructor expansion,
  fallback resolver/session or new config. authority-composition-green16 PASS/4.43s.
  authority-reuse-red2 FAIL (DID NOT RAISE AnalysisError): actual final marker/
  principal drift produced partial SOURCE_UNSTABLE/PRINCIPAL_CHANGED yet reused.
  Reuse now allow-lists CAPTURE_DETAILS_PENDING and retains current snapshot,
  complete membership/source key and verified accepted-material checks.
  authority-reuse-green3 PASS/212.71s; both refusals and missing-other-item reuse
  make no new archive/model effects. Strict dispatch/accept source checks unchanged.
  All normal Jobs complete-empty; d3-volume-d5-red and both authority RED Jobs
  retain exit1/emergency complete-empty within original5s. All operations300s.
- [x] D.I3: parent-owned updated UI/browser qualification and one delta review.
  D6 original cancellation/local configuration/HTTP kind facts/provider refusals
  and JQL consumers already qualified in D.I2; approved C5 retirement is applied.
  Run ui_web/tests/test_provider_list_workspace_browser.py, retain real rendered
  page/theme/mobile QA and single independent delta review. No repeat of unrelated
  C/SUMMARY/whole-topic suites; preserve C1-C4/SUMMARY bodies and original budgets.
  Replan after this third increment, retaining body/import/protection/App/live
  requirements rather than declaring parent completion.
  Parent receipt,2026-12-08, product candidate73047e0:
  `D:/AIGC/lists-d-ui-20261208/browser-controls`: all3 exact browser selectors
  PASS35.68s pytest/39.048s Job, no skips/errors; actual report_daily.js load/swap,
  supported frozen bound error and unchanged dynamic/reprepare/manual controls.
  Parent authenticated all four final D.I2 JUnits (44/5/2/22) and normal Job
  outcomes without rerunning them; D6 exact approved definition hash matched,
  other D oracle ASTs changed only by xfail deletion, manifest/support unchanged.
  `npm-check`: token/vendor/Milkdown/stylelint PASS;152 contrast pairs,0 failures.
  `browser-qa` and `frontend/.qa/browser/report.json`:20/20 current-candidate
  checks over5 routes,light/dark,1440x900/390x844; no reported overflow,console,
  same-origin request or serious/critical accessibility failure.
  `preview-data/manifest.json` binds original real Django response bytes/status:
  frozen/en/zh and dynamic200; bound-error/reprepare400. Read-only visual preview
  serves snapshots200 and rejects POST405; it is not end-to-end submission proof.
  ego-lite2.2.1 TaskSpace5 captured all20 route/theme/width combinations without
  screenshot retry; parent inspected every image plus full-page Chrome evidence.
  Forms/error messages remain readable, controls stack at390 and current choices
  remain visible; no candidate-specific visual blocker or styling change.
  Browser-extension overlay in ego is not app UI or product acceptance evidence.
  Own space finished with keep[], preview StopFile exit0 in80.502s, normal-empty.
  All I3 owned Jobs use300s/cleanup5s, normal complete-empty, stable bound inputs.
  Independent Architect Planner Reviewer d80aec6c reviewed d7dc419..73047e0:
  no reachable scoped blocker, no concrete invalidation of carried evidence.
  Its own `independent-review` packet:24 PASS,5.041s JUnit/8.114s Job,
  root exit0,normal complete-empty,no emergency cleanup; parent verified raw files.
  Review is independent-agent, not cross-vendor, and not whole-topic acceptance.
  Pre-review size29 PASS over d7dc419 delta; whitespace and git diff --check PASS;
  fetched boundary-pre-review.json1506 files/62 baseline/0 problems. An initial
  unsupported whitespace --base argument was corrected, not a product failure.
  Current human behavior docs remain correct from D.I2; I3 docs impact:none,
  evidence/status only. No product tests rerun for this ledger update.

Current-doc updates accompany each implemented behavior, not proposal-only
status. D implementation stays local until separately authorized for publication.
No product test is rerun merely for this checkpoint/manifest/status change;
the24 proposal failures and unchanged prior proof keep their recorded scopes.

### Post-P Budget Replan: Bounded Remaining Path

The three P increments and scoped-read/raw-budget corrections are complete atfaa254a;
origin/main was verified atfaa254aa235c37a345f459fa6656c47301661084.
This is the required finite replan, not another P validation wave or full installation DR.
C/D/E/F/G/H/P technical scopes are integrated; retained parent clauses remain open. Continuing
owner authority covers planned decisions, not invented evidence or human outcomes.

| Order / kind | Exact next boundary | Exit and limit |
| --- | --- | --- |
| Completed scope / do not repeat | W3.ATTACHMENTS H: observed primary Jira attachment custody, current raw access, original budgets and chosen-file output. | Integrateddf13084 with H41 and focused repair review; conditional direct-download subset only. No attachment AI purpose, parser, recursive expansion, universal Jira or live qualification inferred. |
| Completed bounded protection / retained broader deployment | P project-only manual backup/inactive restore, CONTROL-bound historical reads, retention preview without deletion. | Integratedfaa254a with P22/Q8/QR3 and focused repair signoff. Installation/SDK-state recovery, actual encrypted target/adoption, network/MIG17, scheduling and deletion are not implied; qualify only if selected scope requires them. |
| 3 / immutable consumer qualification | Intended AIB Sample/RCA, SoC, Dashboard Query and M13; Dashboard candidate stays dev12/de8c007. | Select and record each consumed artifact/engine before its focused check. Keep source/wheel/install/promotion separate. SoC verified semantics remain unresolved; profile presence or another consumer's PASS cannot qualify it. No blanket all-App upgrade or dev12 overwrite. |
| 4 / evidence-only where still valid | Remaining W3-W7 existing-core assertions and SUMMARY1-7. | Reuse bound week/Save/RA68/ordinary-serve and existing consumer receipts at their actual layers. Refresh only a missing or invalidated assertion; final complete manifest is run once on the selected immutable candidate. No full205 rerun for this plan or fake-as-live substitution. |
| 5 / external and human | HSD reference/RA12, actual provider/model/Outlook, named installation and Checkpoint2. | Existing private-reference denial remains a blocker, not a reason to try another access route. Require the permitted reference/environment and actual owner outcome. Automation cannot manufacture human acceptance or an unconditional closure date. |

Each next implementation packet must name its acceptance IDs, owner, direct
consumers, original execution bounds and stop condition before starting. Finish
or return the packet after one implementation/verification/review increment;
replan rather than appending unrelated verification work. Native L2 remains
NOT_RUN unless needed by a selected consumer and explicitly isolated. Optional
chat/scheduler and ownership redesign retain their recorded disposition; no
silent scope deletion to claim overall closure.

Publication is an independent integration action: C/D/E/F/G/H/P are now on origin/main.
The eleven F registration receipts can retire against that actual remote baseline;
none is extended. Previously retired C/D/E receipts stay retired.
No product or environment change in this replan; current human docs need no update.

### Timing And External Dependencies

The Dec18 target and the invented Dec9/Dec10 prerequisite calendar in33fb6c7
are withdrawn. There is no bounded estimate for D/bodies/import/protection from
which that whole-topic date follows. The dates in the immutable prior frontier
receipt are historical planning statements, not current execution authority.
The old F2 Dec10/Dec11 failures are historical: all16 waivers were removed and
published through2c276372. D/E and F registration receipts retired after their
actual origin integration; no transition cutoff is a reason to revive or extend them.
Prepare the dynamic-source candidate now; do not delay it to a guessed date.
Give an engineering window only after the selected scope/oracle and work estimate
exist. External reference, live/Outlook and human availability remain undated and
cannot be replaced by synthetic results or another autonomous completion claim.

Review-packet verification: size checked2 paths (including the untouched external
feedback), whitespace/diff and strict OpenSpec pass. The local-reference boundary
gate passes over1496 files with62 reported baseline/exception-governed violations;
this is not a fetched-remote integration qualification or a post-expiry pass.
Docs impact: none to shipped behavior; only this ledger's assessment/proposed
sequence changes. Product code, frozen oracle and original receipts remain unchanged.
No product/browser rerun, new accepted feature, whole-topic closure or archive.

verbatim from tasks.md, 2026-12-23
