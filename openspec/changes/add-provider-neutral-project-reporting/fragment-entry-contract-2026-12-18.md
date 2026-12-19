# Explicit fragment entry in ordinary Project Run

Contract artifact for the owner's 2026-12-18 entrypoint choice, not another execution plan.
`tasks.md` owns progress. The existing nine fragment scenarios,56-feature manifest, original
assertions, immutable records,1MiB/16-fragment+1-merge bounds and per-task65536-byte limits stay
unchanged. No automatic fallback from a failed/unknown single task is introduced.

## Selected boundary

- Ordinary Stage Run gains an explicit `summary_fragments_v1` choice. Omitted/default choice
  remains the current single-task workflow and emits the exact old four-field request bytes.
- Daily preparation's `manual_only` and `changed_items` requests remain unchanged in this
  packet; fragment fields on those requests are refused, not silently dropped. This does
  not introduce automatic large-input selection, supplemental-body selection or scheduling.
- The form accepts a recipe selector, not caller-controlled principal, model, profile or
  profile-hash fields. The server resolves and pins the existing declared profile pair.
- A distinct frozen/slotted fragment request contains the ordinary four business fields,
  the supported recipe name and an effective `FragmentBudget`. The wire shape has request
  `schema_version:3`, `recipe` and `budget` in addition to the four ordinary fields. Budget
  has exactly `max_starts` and `max_total_tokens`; the existing budget validator owns bounds.
- Fragment admission uses schema4 and `analysis_binding`, not a forged single `task_binding`.
  Existing ordinary/Daily admission remains schema3 byte-for-byte. Reject mixed versions,
  unknown fields, malformed budgets and mismatched request/binding kinds before dispatch.

## Identity and ownership

A distinct fragment binding holds the actual fragment and merge `TaskRunBinding` values,
recipe name and projection-schema identity. Child bindings must agree on principal,
configured model and admitted runtime, while keeping their own exact profile identities.
No fake parent profile is added to `TaskRunBinding`, whose strict codec stays unchanged.
The existing `load_fragment_recipe()` verifies the packaged projection against a fixed
SHA256 and resolves the declared pair; the existing `read_fragment_plan()` rebuilds the
plan against that recipe. Reuse those owners rather than a second schema/plan registry.

Use a shared typed operation/attempt check in worker advance, cancellation and terminal
recovery. Bind actor/project/stage/source, the real recipe pair and projection, stored budget,
plan identity and the original deadline. Single-bound operations continue refusing fragment
attempts; a recipe label alone cannot upgrade an old operation's authority.

Preparation delegates to the existing summary service with the selected recipe/budget.
Advancement/cancel/recovery remain in the existing fragment service and journal. Preserve
one new dispatch per advance, original child/merge keys and requests, UNKNOWN observation,
no deadline/budget reset, current authority checks and the worker's shared cancellation phase.
An operation's item cap and the separately approved live-call ceiling are not replaced by
the per-attempt17-start ceiling. Recovery does not silently recreate an operation or draft.

## Entry acceptance before product changes

| ID | Observable acceptance and negative boundary |
| --- | --- |
| ENTRY-01 | Explicit fragment request survives parse/normalization/hash/replay; changed recipe/budget under one command conflicts. Default ordinary and both Daily modes retain their original payload/admission identities. |
| ENTRY-02 | Server-generated dual binding round-trips in a fragment-only admission; unknown recipe/version, forged pair/projection, wrong actor and single/fragment cross-shapes refuse without a new model call. |
| ENTRY-03 | Ordinary submit and worker use the existing real fragment plan/journal/acceptance path, produce a readable accepted summary and unfinalized draft, and preserve no-work/default-path behavior. |
| ENTRY-04 | Restart, UNKNOWN and terminal recovery retain the original attempt and child keys/request/deadline. Cancellation, expiry, source/authority changes and exhausted budgets cannot start further children or merge; original uncertainty stays honest. |
| ENTRY-05 | Authenticated/CSRF-protected Stage Run UI offers explicit selection and preserves it in stored operation identity and recovery. Missing selection stays single-task; unsupported Daily fields and foreign owner remain refused. English/Chinese presentation uses the existing UI primitives. |

New focused tests provide these additional entrypoint witnesses. Do not rewrite the frozen
56/242 to make the new mode pass. Before release, run affected old consumers plus the new
entrypoint witnesses, independent changed-scope review, and the preserved fresh final gate.
The baseline smoke at58d13f7 passed the existing exact-replay and capture-to-draft cases in
one normal exit0/complete-empty Job (8.652s), with no emergency cleanup or live calls.

## Independent design input and non-goals

The bounded independent source review identified normalization/replay selection loss and
single-request assumptions in worker/recovery as integration blockers, not baseline defects.
It recommended distinct fragment identity/schema, old-byte preservation and shared typed
validation; the coordinator verified the existing immutable recipe/plan resolver separately.
This artifact is not a formal exact-pass review receipt or human Checkpoint2.

No HSD work, new runtime engine, runtime upgrade, expanded Jira authentication, changelog
endpoint invention, editable derived weekly views, attachment-body AI, project assistant,
scheduler, automatic mail/remote publication, old-data migration or final human acceptance
is added. Real Jira/model operations remain governed only by the separate finite owner grant.
