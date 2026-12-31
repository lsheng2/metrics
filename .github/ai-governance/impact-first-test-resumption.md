# Impact-First Test Resumption

This is a coordinator decision about evidence after a fix, not another approval workflow,
execution ledger or installed hook. [AI_CONTRACT](../../AI_CONTRACT.md) owns the boundaries.
It applies to the agreed change/test scope, not every test in every repository.

## Scale The Record To The Work

For an ordinary fix, a short note naming the failure, actual delta, affected consumers and next
checks is sufficient. Use grouped exact-selector accounting when the agreed scope is expensive,
cross-boundary or release-pinned, or when results will be reused across partial runs. A group must
identify its members; do not write repetitive essays or create new registries for a small change.
Existing tasks keep any stronger explicitly approved acceptance/identity requirements.

## G1 — Select From The Actual Fix

Before post-fix regression, identify:

- The original failure/result, its relevant input identity, and known versus unknown cause.
- The actual code/test/fixture/environment delta, including owned uncommitted changes.
- Direct consumers, shared fixtures/wrappers, same-rule siblings and relevant unmapped consumers.
- Which scoped previous PASS results are invalidated, which failed/unrun cases need checking,
  and which unchanged evidence can still apply with a concrete reason.
- The smallest sufficient checks/probes, expected cost, isolation and stopping condition.

For grouped qualification, distinguish result history (PASS/FAIL/NOT_RUN/SKIPPED) from impact
(direct/shared/supported-unaffected/unknown), with a check or scoped disposition for every member.
A missing graph edge, unchanged test file or small diff alone does not prove non-impact.
When proving reuse costs more than a cheap isolated rerun, conservatively rerun that consumer.

G1 permits the selected checks; it does not resolve missing authority or authorize a broad
unreviewed remainder. A causal RED or bounded diagnostic can run before G1 to determine the fix.

## G2 — Establish Applicable Regression Evidence

Check the failed behavior and its causal control, changed-owner negatives/siblings, affected
previous passes and unrun consumers, and necessary probes for unknown impact. Results must belong
to the reviewed inputs and obey their cleanup/isolation requirements. Resume the corresponding
remainder only when required selected checks PASS, inputs remain stable, resources/cleanup are
qualified, and relevant unknowns are resolved or conservatively covered. Reuse supported evidence
for iteration, or proceed directly to the agreed final suite under the same conditions.

Do not count collection, skips, emergency cleanup or diagnostic success as qualification.
A later pass does not explain an earlier failure. Preserve original results and unverified scope.

## Invalidate, Narrow Or Finish

Execution-relevant code, fixture, dependency or environment changes reopen the affected decision;
metadata-only changes need an explicit non-execution reason. A new failure returns to diagnosis.
After repeated equivalent failures with no new information, change hypothesis/instrumentation
rather than rerunning until green. If reverting, undo only owned deltas, not whole files with
pre-existing work. Retain the failure evidence.

Freeze engineering inputs for the agreed fresh final acceptance. One run can satisfy regression
and final acceptance if it meets both contracts; do not rerun merely to change the phase label.
Focused passes cannot relabel an incomplete final suite, and unrelated OPEN features are not a
failure of a completed milestone. Scope analysis must remain cheaper than the work it avoids.

## Enforcement And Authority

The existing reporting runner enforces lane isolation, not these semantic judgments. Memory and
this document do not install interception. Any future automated preflight belongs at the existing
owner, needs its own authorized scope and positive/negative tests, and must not block the probes
needed to resolve uncertainty. Do not silently add global hooks or claim untested enforcement.

A valid result does not authorize provider/model calls, migration, altered process control,
changed frozen assertions, renewed deadlines or refunded budget. Preserve those task boundaries.
Historical observations and numerical examples remain in Git/evidence; they are not universal
counts, commands or time budgets for another project.
