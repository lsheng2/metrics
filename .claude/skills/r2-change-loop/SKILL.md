---
name: r2-change-loop
description: Use for OpenSpec changes affecting public contracts, durable data, security/permissions or cross-repository contracts, and explicit governance changes. Session length or using another agent alone is not a trigger.
---

# R2 Change Loop

Deliver the approved change with applicable evidence and human acceptance. `AI_CONTRACT.md`
selects the lane; this skill does not add runtime, data, publication or spending authority.
One owner keeps one current `tasks.md`. Use the OpenSpec CLI for its declared schema.

## Start Or Resume

For a new change, agree the goal, non-goals, meaningful acceptance examples and constraints before
implementation. Follow `openspec status` / `openspec instructions <artifact>` for the schema's
required and conditional artifacts; create design only when it resolves an actual design question.

Product behavior changes have delta specs and acceptance-owner tests/`feature_list.json`. Pending
acceptance tests remain xfailed/skipped honestly until implemented; never encode expected failure
as a passing feature. Obtain the human's approval of that contract, record its actual scope and
approved source/plan identity, and preserve the frozen oracle. Do not invent approval from an
agent's review or from an unrelated earlier change.

Docs/tooling-only changes may set `skip_specs: true` when product spec behavior is unchanged.
They use their declared document/tool checks and approved scope, not fictional product specs,
feature lists or failure tests. Respect skipped/conditional artifacts rather than treating them
as missing prerequisites. Record plan approval as such, not as approval of an unreviewed commit.

For an in-flight change, keep its existing approved contracts, acceptance and task-specific limits.
An updated skill is not a reason to repeat old approval phases. Inspect the working tree, preserve
pre-existing changes, and read only the current frontier and evidence needed for the next step.
A smoke check is useful when its environment/behavior is uncertain, not merely because a new
message or session began.

## Implement And Verify

Choose a small complete milestone with an observable consumer. Implementation and relevant
verification stay with its execution owner; no mandatory role handoff or one-acceptance-id limit
is imposed on a coherent change.

- For changed behavior, start from a discriminating failure and check the direct/affected paths.
  Use the repository's selected interpreter, explicit selectors and isolation—not generic commands.
- Apply impact-first resumption after a fix. Keep the map compact for ordinary scope; retain full
  grouped accounting for an explicitly agreed qualification universe. Unknown is not unaffected.
- Reuse unchanged valid evidence with its applicability reason. A related input change invalidates
  that evidence; a chat-message or phase-label change does not. Run the agreed fresh final acceptance
  once the engineering inputs are frozen; one run may satisfy multiple gates.
- For product changes, `compute_done.py` reports aggregate progress from the supplied JUnit.
  **OPEN features outside this milestone are expected progress, not a failed milestone.** The
  milestone's own acceptance/regression must pass now; aggregate exit0 is required at final closure.
  Pytest product-acceptance runs use `-o xfail_strict=true`; remove an implemented test's expected-
  failure marker before counting it as passed. An unexpected strict XPASS is not acceptance.
- Do not edit the acceptance owner's frozen tests/feature list except the expected-failure marker
  of an implemented feature and imports used only by that marker. Contract changes require the
  owner's decision; a test PASS does not grant that decision.
- Update related docs and the current frontier. Check scoped size/whitespace, applicable boundaries
  and `openspec validate <change> --strict`. Documentation alone does not trigger product/native/UI
  suites. Explicitly selected release, exact-pass or safety gates retain their requirements.

Commit only within applicable authority. An R2 implementation commit includes its owned changes
and task state, with `OpenSpec-Change: <id>`; stage an allowlist. Do not silently mix another owner's
work or infer code/data publication authority from validation.

## Failure And Recovery

Preserve failures and cleanup results; do not repeat equivalent attempts without new information.
Change the hypothesis, instrumentation or scope when a line of attack stops producing evidence.
If rollback is necessary, undo only deltas owned by this milestone. A file containing pre-existing
edits must not be restored wholesale. If the owned delta cannot be safely isolated, retain the
state and report the limitation. Never reset data, deadlines, usage or frozen assertions to get green.

## Review And Coordination

Use another agent for sizeable independent work, a necessary fresh view or a permission boundary.
Define its owned scope, inputs and result; keep one coordinator/frontier. Shared interfaces and
integration checks matter more than a mandatory role table. Use isolation when concurrent writers
need it; never discard another session's work.

Before human acceptance, obtain the required independent review. Give it the relevant contract,
diff and evidence, not a conclusion to endorse. Respect the selected model policy and actual
reviewer tools: a source-only reviewer cannot rerun tests. Arrange independent execution only when
it is required and separately available; do not invent cross-vendor/model telemetry.

Ordinary review closes blockers and discloses justified remaining observations. Explicitly
selected exact-pass, safety review and human acceptance are different contracts and remain intact.

## Frontier And Close

Keep current goal, verified state, next action, blockers and evidence links in `tasks.md`.
History belongs in Git/evidence, not an ever-growing resume prompt. Record a pause as paused;
automatic reminders cannot resume it or manufacture completion. No fixed context-percentage
handoff is required when the host can compact safely.

Product closure requires applicable complete acceptance JUnit/`compute_done` exit0, unchanged
frozen oracle except permitted markers, and human acceptance. Docs/tooling closure requires its
approved checks and honest scope. Neither a counter nor source review establishes runtime or
business acceptance on its own. Archive only when its acceptance and authorization are satisfied;
do not merge main or archive another change implicitly. Report done, not done and blockers plainly.
