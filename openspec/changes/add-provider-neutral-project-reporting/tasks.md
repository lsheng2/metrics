# Provider-Neutral Reporting: Current Execution Ledger

This is the sole execution authority. Historical checkboxes are not current tasks.
Prior records: [original history](execution-history.md) and the
[verbatim pre-directive volume](execution-history-2026-12-07-01.md), plus
[completed G1/G2 execution](execution-history-2026-12-07-02.md).

## Now / Next / Blockers

Now: The actual v1 Ctrl+C attempt failed with terminal exit -1 and empty output files.
The old runbook incorrectly redirected native output, enabling PowerShell's
pipeline-cancellation kill path. Failure artifacts are preserved; no clean exit is proved.
The corrected unredirected v2 packet has its own synthetic database and static assets;
three setup Jobs settled normally. No v2 server has been started.
Next: follow [manual instructions](../../../docs/validation/ordinary-serve-manual-acceptance.zh.md)
to use v2, check the page, manually press Ctrl+C once and copy output AFTER exit.
Blockers: Checkpoint2 remains failed/pending a new user attempt; 11 native L2 functions are deferred.
No VM/CI/system changes, existing services, real data/provider calls or parent-work restart.
Evidence: `evidence/manual-ctrlc-diagnosis-2026-12-07.json`; earlier preparation is unchanged.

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
- G2: approved 2026-12-07T13:38:01.157+08:00 (`5176548`), owner "Approved".
  Scope includes publication, fast-forward main, retention, main-side transfer and
  conditional removal of this integration worktree/branch, not manual acceptance.
  Steps 3-4 ended at 13:25:45 +08:00 before their 13:28:23 deadline;
  the G2 approval wait and publication are outside that completed time box.
- G2 cleanup: explicit main-side ownership transfer `msg_47d364e17001` accepted
  2026-12-07. Verified idle/done coordinator, clean merged source, retained payloads
  and scoped consumers before non-force Orca removal of the exact approved worktree.
  Deleted only its merged local branch and exact-SHA-guarded origin branch.
  No service, shared runtime, other worktree or manual acceptance was changed.
- Post-merge preparation: owner requested plan adjustment and execution at
  2026-12-07T14:09:44.820+08:00. Scope is exact safety classification, unchanged
  safe tests and an isolated synthetic manual acceptance packet, not actual
  human acceptance or permission to run real L2 on the shared desktop.
- Preparation result: exact classification separated 111 L0, 3 L1 and 11 L2
  functions. L1 used an original owned Job with a 90-second operation bound and
  five-second failure cleanup; all jobs settled normally. No L2 or automated
  Ctrl+C ran. The manual package tests ordinary foreground startup, not legacy
  launcher recovery or whole-product acceptance.

## G1: One Contract And Execution Package

Checkpoint 1: approved 2026-12-07T10:27:55.550+08:00 (`1056548`), owner "approved".
The 10,800-second ceiling includes implementation, diagnosis, validation and evidence work.

## Completed G1/G2 Scope

Implementation, selected validation, publication, retention, handoff and exact
cleanup are recorded in [execution history](execution-history-2026-12-07-02.md).
This does not close Checkpoint2 or the parent OpenSpec. Docs impact of this cleanup
is none: only repository lifecycle metadata changed; current user/runtime guides
already describe the approved ordinary serve behavior.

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
  fakes; run the 11 native functions in `postmerge-lifecycle-selection.json`
  there, never on the shared desktop. Existing modeled proofs are not native coverage.
- [ ] POST.GIT - Track the pre-existing Git stall independently (H4).
- [ ] POST.HUMAN - Perform actual user acceptance, including manual Ctrl+C, using
  `D:\AIGC\m13-1207\checkpoint2-0b4f3b8-v2`. Preserve failed v1; use no startup
  redirection/pipeline/transcription. Record the user's page/interaction
  confirmation and technical reports separately; an automated check cannot sign it.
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
