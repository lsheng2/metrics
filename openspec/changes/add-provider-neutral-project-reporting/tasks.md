# Provider-Neutral Reporting: Current Execution Ledger

This is the sole execution authority. Historical checkboxes are not current tasks.
Prior records: [original history](execution-history.md) and the
[verbatim pre-directive volume](execution-history-2026-12-07-01.md), plus
[completed G1 preparation](execution-history-2026-12-07-02.md).

## Now / Next / Blockers

Now: D1 backup and archive tag verified; the consolidated G1 package has completed
its read-only review and original finding corrections. No product implementation yet.
The 2026-12-07 D1-D6 directive was received at 09:18:53.475 +08:00 and is the current owner decision.
Next: obtain one approval of the exact G1 commit, including the 10,800-second total
implementation/verification ceiling, then execute steps 3-4 without repeated subpackage approvals.
Blockers: G1 implementation approval is pending. No push, main merge or deletion is authorized.
Product baseline remains `b8a21b2`; preparation alone has not repaired ordinary serve.

## Current Owner Decisions

- Source: `executor-directive-2026-12-07.md`, SHA256
  `5c36b425777aa70563c0198e00ab4162ff554d62a4f0037ab12d7cf9938e5bec`.
- D1-D6 supersede earlier isolation-only and native-budget/packet restrictions for this closure.
  Historical receipts, failures, budgets and evidence files remain unchanged.
- L0 and properly retained-target L1 may run locally; L2 may not.
  Console L1 requires an owned group in an owned private console.
- Retain `ControlSession` and shared Job/console scaffolding needed by serve tests.
  Remove unused owner/wire and product bootstrap-profile code only after G1.
- Product and F1 evidence uses released-dev12, not private-dev13 substitution.
  Repository `scripts/validation/run_report_authoring_tests.py` owns merge evidence.
- H1 is closed by owner disposition: attribution remains unknown and is accepted.
  This is not a technical PASS or a no-impact finding; no further H1 investigation.
- Checkpoint2 is not wholly closed: actual product acceptance, including manual Ctrl+C,
  remains separate. Parent reporting/F17/AIB acceptance is not inferred.
- Two gates: G1 approves implementation and its finite time cap; G2 approves publication/integration.
  System changes, real provider/model/data actions, shared environments and other worktrees
  still require their separately stated authorization.

## G1: One Contract And Execution Package

- [ ] G1.APPROVAL - Present the exact local commit for one owner approval.

## Implementation And Verification After G1

- [ ] FIX.ENTRY - Turn strict ordinary-entry regressions green, preserving real startup
  argument consumers, self-Job observation and exit/resource failure semantics.
- [ ] FIX.SCOPE - Forward-delete approved unused modules, exports, exclusive helpers/tests;
  mark retired manifests deferred/superseded with the archive tag and exclude their gates.
  Preserve all historical evidence; update current reader docs and broken spec references.
- [ ] FIX.CHECKS - Pass focused tests, module boundaries, size, whitespace and isolated
  Django check in the appropriate lane; then create and verify a new bundle.
- [ ] VERIFY.L0-L1 - Run the approved current-diff selectors through the repository runner.
  Changed-code failures on released-dev12 are blockers, not permission to switch runtimes.
- [ ] VERIFY.F1 - Export a candidate with `git archive`; verify absence of `.env` in
  the export and each ancestor without reading contents. Run ordinary dev12 serve
  under a self-owned Job harness, with a whitelist environment and no console events.
  Require HTTP readiness, StopFile exit 0, clean reports and no unexpected Job members.
- [ ] VERIFY.REVIEW - One read-only final-candidate review; then refresh the verified bundle.
- [ ] VERIFY.PUBLICATION - Reproducibly scan all new commit content `419d377..candidate`
  for credentials using redacted local tooling; never expose findings' secret values.

## G2: Publication, Integration And Safe Removal

- [ ] G2.REQUEST - Present final candidate, lane results, F1 receipt, credential scan
  and remaining limitations. Recheck main; any advancement requires owner direction.
- [ ] MERGE.PUBLISH - After G2, push branch and archive tag, fast-forward main, push main
  and verify remote SHAs. No rebase, squash, reset, cherry-pick or amended commits.
- [ ] MERGE.RETAIN - Preserve referenced worktree and session artifacts, including
  JUnit, helpers and original receipts. Git bundles do not contain session files.
- [ ] MERGE.HANDOFF - Confirm a responsive main-side session and no required consumer
  still depends on this worktree. Do not delete underneath the active coordinator.
- [ ] MERGE.CLEAN - Only after explicit authorization, retention and handoff, remove
  the exact integration worktree/branch and verify main remains intact.

## Stop Rules And Reporting

- After three unsuccessful repairs of the same failure, stop and question the approach.
  Do not use identical retries as diagnosis or erase earlier failures.
- Stop when the approved total time cap is reached; report cause and remaining work.
- New prerequisites default to post-merge. Promote one only with evidence that omitting
  it would regress main, and explain that reason in the next report.
- Report after each step: outcome, evidence paths, passed/failed/skipped by lane,
  remaining work, stop-rule status and whether the next action needs authorization.
- A child milestone is not topic closure. Continue authorized work until a genuine gate.

## Post-Merge Ownership Follow-Ups

- [ ] POST.L2 - Separately authorize an isolated environment or replace unsafe IO with
  fakes; run deferred unchanged-code L2 tests there, never on the shared desktop.
- [ ] POST.GIT - Track the pre-existing Git stall independently (H4).
- [ ] POST.HUMAN - Perform actual user acceptance, including manual Ctrl+C.
- [ ] POST.CONTROL - Consider moving retained ControlSession scaffolding out of the product package.
- [ ] POST.OWNER - Reconsider long-lived/multi-client ownership only for a demonstrated
  requirement; evaluate OS hosting and native peer identity before a custom wire protocol.

## Parked Parent Reporting Work

These remain open, are not merge prerequisites by default, and are not resumed by this directive.
The history volume retains their detailed prior scope and evidence.

- [ ] W3.N1 - Provider-neutral capture with honest provider coverage.
- [ ] W3.LISTS - Safe spreadsheet/frozen-list selection and ID resolution.
- [ ] W3.LISTS.C - Immutable approval/replay/storage and bound catalog integration.
- [ ] W3.LISTS.D - Trusted CLI and fixed-population capture workflow.
- [ ] W3.DEPENDENCIES - External-dependency grants and source chains.
- [ ] W3.ATTACHMENTS - Authorized attachment body capture.
- [ ] W3.HSD - HSD-specific identity/query/coverage qualification.
- [ ] W3.R - Synthetic capture, pagination, permission and failure verification.
- [ ] W3.REPLAN - Archival/delta compatibility and historical import contract.
- [ ] W4.N1 - Provider-neutral archival/delta/evidence behavior.
- [ ] W4.INDEX - Source-version index and reconstructable state.
- [ ] W4.DELTA - Accepted-baseline cumulative delta and unchanged detection.
- [ ] W4.EVIDENCE - Identity/reference/quote validation.
- [ ] W4.IMPORT - Source-closed historical import preserving original bytes.
- [ ] W4.R - Retained-version and incomplete/revoked-source verification.
- [ ] W4.REPLAN - Runtime/profile version admission and consumer closure.
- [ ] W5.N1 - Strict summary candidate acceptance and no-change reuse.
- [ ] W5.APP - Versioned Metrics AI profile data and package validation.
- [ ] W5.MIGRATE - Existing embedded-runtime consumer migration confirmation.
- [ ] W5.INPUT - Bounded input preparation and fragments.
- [ ] W5.CLIENT - Durable task-run identity, unknown-result lookup and usage.
- [ ] W5.ACCEPT - Semantic/evidence/CAS acceptance and no-call reuse.
- [ ] W5.CHAT - Optional disabled-by-default read-only project assistant.
- [ ] W5.R - Usage/identity/evidence checks; real-model actions separately authorized.
- [ ] W5.REPLAN - Publication formats and expected reports.
- [ ] W6.N1 - HTML-first reports and required English projections.
- [ ] W6.RENDER - Generic DTO/rendering and safe provider links.
- [ ] W6.PUBLISH - Confirmed immutable publication and original-byte downloads.
- [ ] W6.HTML.R - Bounded authoring and actual desktop/copy/Git review.
- [ ] W6.AUTHOR.R - Remaining authoring applicability, review and external acceptance.
- [ ] W6.AUTHOR.REPLAN - Remaining W6/W7 scope; no automatic implementation restart.
- [ ] W6.R - Stable bytes, links, language independence and atomic failure.
- [ ] W6.REPLAN - Manual lifecycle/deployment/rollback/migration contract.
- [ ] W7.N1 - Manual trigger/status/cancel and isolated deployment.
- [ ] W7.RUN - Owned manual operation log and shared-service controls.
- [ ] W7.DEPLOY - Installation, identity, coexistence and recovery.
- [ ] W7.PROTECTION - Backup/retention/remote/scheduling activation boundaries.
- [ ] W7.SCHEDULE - Optional disabled scheduler; no automatic finalization.
- [ ] CLOSE.R - Parent integration, separately authorized live qualification and unresolved items.
