# Impact-First Test Resumption

Status: required coordinator workflow, adopted by owner direction on 2026-12-16.
Authority: `AI_CONTRACT.md`; execution state remains in the current change's `tasks.md`.
This is a test-selection gate, not another human approval checkpoint or execution ledger.
It applies to the current agreed test universe, not every test in every repository.

## Why and when

After a failed run, a fix can invalidate earlier PASS results and affect cases that have
not run yet. Re-running only the failed case misses regressions; immediately restarting
the whole suite repeatedly discovers consequences at the most expensive layer.

A failure-related change to product code, tests, shared helpers/fixtures, profiles,
configuration, runners, installed dependencies or environment closes the resumption gate.
An ordinary RED reproducer or a separately bounded diagnostic may run while that gate is
closed. Do not launch post-fix qualification, resume the remaining queue, or start a new
full suite until its applicable gate below passes. A predeclared safe failure-aggregation
run with unchanged inputs is a different activity; it remains FAIL and supplies no fix proof.

## G1 — Actual-fix impact review, before post-fix regression

Record a compact impact section in the existing ledger or a linked evidence artifact:

1. **Failure:** exact selector, original result/artifacts, failing boundary and known versus
   unknown cause. Preserve cleanup/ownership failures separately from business assertions.
2. **Candidate:** failed baseline and actual current diff, including uncommitted changes;
   identify code, tests, helpers, fixtures, runner, configuration and environment changes.
   Bind the review to their content identities and the selected test-universe identity.
   A prospective analysis must be checked against the actual fix before use; HEAD alone
   is insufficient for a dirty candidate.
3. **Semantic change:** which producer, consumer, contract and failure class changed?
   Inspect callers, alternate implementations/wrappers and similar implementations of
   the same rule. Include history/replay, authorization, concurrency/CAS, error mapping,
   unknown/recovery behavior and resource scope/lifetime where applicable.
4. **Complete classification:** account for every exact selector in the agreed universe,
   including already-passed, failed, not-run and skipped cases. Add relevant consumers
   outside that universe separately; do not silently expand the product scope.
5. **Next commands:** select the smallest sufficient regressions and unknown-impact probes;
   retain the existing interpreter, isolation, safety class, assertions and operation limits.
   Give an elapsed-cost allowance and stopping conditions, not a new deadline for an old request.

Use separate columns for result history and change impact:

| Field | Values / obligation |
| --- | --- |
| Previous result | PASS, FAIL, NOT_RUN, SKIPPED; retain candidate and receipt identity |
| Impact | direct, indirect/shared dependency, supported-unaffected, unknown |
| Evidence | changed owner/branch, call path, fixture/runtime dependency, or a concrete non-intersection argument |
| Next action | rerun, bounded probe, iteration-only reuse, or explicitly scoped deferred owner action |

Groups are allowed, but enumerate their selector membership so coverage is checkable.
Do not write hundreds of repetitive essays. Unknown is never an alias for unaffected.
A missing graph edge, unchanged test file, small patch or earlier green run alone does not
prove non-impact. Check graph gaps and dynamic paths with source evidence where material.
When proving non-impact costs more than a cheap isolated regression, conservatively classify
that consumer as affected and run it; analysis must reduce cost, not become a new bottleneck.

**G1 passes only if:** the actual candidate is bound, every scoped selector has a disposition,
relevant unmapped consumers are named, the semantic failure-class check is recorded, and
bounded next commands cover the direct/indirect cases and any unknowns they intend to resolve.
Unresolved contract/authority questions block execution, not merely documentation.
G1 permits only these selected regressions/probes, not the unreviewed remainder.

## G2 — Regression evidence, before resuming the remainder

Execute in this order, adjusting only for documented lane/isolation needs:

1. Original failed behavior and its smallest causal control.
2. Changed-owner negative cases and same-class sibling/alternate-consumer checks.
3. Affected previously-passed cases: their old PASS is invalidated for this fix.
4. Affected not-yet-run cases and required out-of-manifest consumers.
5. Bounded probes for unknown impact, or conservatively selected affected coverage.

Keep ordinary qualification separate from instrumentation and synthetic mutations.
Do not count collection, skips, emergency cleanup or a diagnostic PASS as qualification.
A later PASS does not explain an earlier failure.

**G2 passes only if:** required selected checks passed on the reviewed candidate, inputs stayed
stable, resource/cleanup rules passed, and impact uncertainties relevant to the next batch
are resolved or conservatively covered. Record the decision and exact next selectors.
Only then resume the unaffected remainder, reuse supported prior evidence for iteration,
or proceed directly to the agreed final suite when that avoids running the same tail twice.
Never call iteration-only reuse a fresh final result.

## G3 — Invalidate, narrow or finalize

- Any subsequent execution-relevant diff or environment change invalidates G1/G2 applicability.
  Revisit the impact delta before another post-fix launch; do not carry a helper-only analysis
  over a production/storage change. Metadata-only deltas need an explicit non-execution rationale.
- A new failure class returns to diagnosis and impact review. After two equivalent failures
  without new information, change the hypothesis/instrumentation instead of retrying to green.
- Preserve existing cleanup/ownership, frozen-oracle, external-authority and budget stop rules.
  A gate PASS does not authorize a provider call, migration, stronger process control or oracle edit.
- After engineering inputs freeze, perform the project's agreed fresh final acceptance once
  for that candidate. If it fails, retain that run and return to this loop; targeted passes
  cannot rewrite it. Do not restart full acceptance after every small intermediate edit.
  One run may satisfy both regression and final acceptance if it already meets the entire
  fresh final-candidate contract; do not repeat it merely to change its phase label.
- Bound analysis by the expected avoided work. Prefer a short grouped impact map and inexpensive
  conservative regression to new registries, repeated review ceremonies or universal full reruns.

## Enforcement boundary and automation proposal

**Implemented now:** the project contract requires this decision gate and a recorded G1/G2
before the coordinator selects subsequent qualification commands. Memory is a reminder, not
proof that the gate ran. This document does not install a runner or tool hook, and the current
runner's enforced host/non-host separation must not be misrepresented as an automatic impact gate.

**Proposed machine enforcement:** add a small fail-closed preflight to the project's existing
test orchestration owner, rather than another runner or ledger. Bind one impact receipt to
candidate/input hashes, selected-suite hash, failure receipt, classification membership,
allowed next selectors and current regression receipts. Recheck at each batch admission.
Reject absent/stale bindings, missing/duplicate selectors, unsupported reuse, unresolved
unknowns in a broad-resume request, invalidated prior passes, drift and incomplete cleanup.
Permit only explicitly bounded diagnostic or G1-selected regression lanes while broad resume
is blocked; unknown impact must not deadlock the probes needed to resolve it.

The machine gate checks freshness, completeness and execution eligibility; it cannot prove
that a semantic impact judgment is correct. Before claiming enforcement, add negative tests
showing rejection before test side effects for each condition above, and positive controls
for unchanged valid plans, diagnostics, targeted regression and metadata-only transitions.
If tool-level automatic interception is wanted, configure and verify a project-scoped hook
under separate explicit implementation scope. Do not silently edit global settings/skills,
claim all shell/CI/IDE paths are covered, or install a platform-specific hook into other projects.

## Observed benefit and limits — 2026-12-15/16

The reporting helper incident provides a useful, bounded example:

- The impact map accounted for all242 planned selectors:17 direct consumers comprised
  5 earlier PASS,1 FAIL and11 NOT_RUN. The other225 (3 PASS and222 NOT_RUN) had no
  dependency found within that explicitly helper-only scope;3 additional relevant consumers
  were outside the manifest.
- The selected qualification was30 checks:17 manifest consumers,3 unmapped consumers,
  9 pure guards and1 real recovery control, across22 normal owned Jobs.
  Job time totalled1,889.944 seconds (31.50 minutes); the package through verification took
  49.96 minutes. This wall time excludes earlier impact analysis/authorization.
- This demonstrably changed execution selection: it did not immediately launch all233
  remaining cases, and it rechecked5 old passes that a failed-case-only retry would miss.
  It does not establish an exact net time saving: the alternative was not run as a control.
- Later native timing, another driver's recovery handling, aggregated historical read quotas
  and a pinned-reader capability mismatch still surfaced. The initial call-path analysis did
  not prevent every related or newly introduced defect; same-rule siblings, wrapper contracts
  and resource lifetime semantics need the explicit review above. Git stalls remained unexplained.
- The final frozen242 suite and56-feature result still ran in full. The rule optimizes the
  path to that acceptance; it does not lower its bar or explain environment failures.

Raw evidence remains under `D:/AIGC/reporting-convergence-20261212/`:
`fence-driver-impact-02.json`, `fence-helper-regression-02/final-verification.json`,
`final-candidate-helper-fe44b8e/stopped-verification.json`, fragment read-phase/quota receipts,
and `final-candidate-postreset-8e81589/final-verification.json`.
These measured case counts and Windows bounds are examples, not defaults for another project.

## Portable adoption prompt

> Adopt impact-first test resumption in this project. First inspect its current test owner,
> execution ledger, acceptance rules and safety limits; do not create a parallel plan/runner
> or copy another project's counts, commands, timeouts or platform assumptions.
>
> After a failure-related code, fixture, runner, dependency or environment change, block
> post-fix qualification until an impact review binds the actual diff, execution inputs and test universe.
> Classify every previously passed, failed, unrun and skipped selector as direct, indirect,
> supported-unaffected or unknown, with evidence and a next
> action; identify relevant unmapped consumers. Inspect shared fixtures/helpers, alternative
> implementations/wrappers, similar rules, history/recovery, authority and resource lifetimes.
> Unknown is not unaffected, and a missing graph edge is not proof of independence.
>
> Run the smallest sufficient direct/sibling regressions, affected old passes and affected
> unrun cases. Permit bounded diagnostics to resolve unknowns while broad resume stays blocked.
> Resume only after required checks pass, cleanup is verified and inputs remain unchanged.
> Any new execution-relevant code, fixture, configuration, dependency or environment change
> invalidates the decision. Preserve original failures; do not weaken assertions, reset
> request deadlines or retry until green.
>
> Keep analysis proportional to avoided execution cost; group exact selectors and conservatively
> rerun cheap cases instead of over-investigating them. After engineering freeze, retain this
> project's required fresh final acceptance; do not silently substitute selective reruns.
>
> Add this to the project's existing authoritative workflow and, where supported, its memory.
> Propose minimal machine enforcement at the existing orchestration boundary; implement it
> only within authorized scope, with negative tests for stale/missing/incomplete impact receipts
> and positive controls for legitimate diagnostics/regressions. Do not call a written policy an
> installed automatic gate or alter global hooks/settings by default. Report the actual
> enforcement coverage, measured benefit, limits and remaining adoption work.
