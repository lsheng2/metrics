# AI-Assisted Validation Operating Model

## Purpose

Choose evidence for the changed owner/consumer and the actual completion claim. Profiles are
independent dimensions, not a ranking that picks the largest suite. A compact explanation is
enough for an obvious local change; use a matrix when it makes a complex scope checkable.

This document does not choose an interpreter or grant execution authority. Follow
[AI_CONTRACT](../../../AI_CONTRACT.md), the [lane policy](../../../.github/ai-governance/validation-lane-policy.md)
and the owning domain's current guide. Reporting, `ui_web` and `project_management` use the
selected no-dotenv entry; `ai_host` stays in its own process. Generic skills and old command
examples do not override those boundaries.

## Evidence Selection

Identify the behavior/authority that changed, who produces and consumes it, and the cheapest
check that could reject a wrong implementation. Include affected prior passes, unrun consumers,
shared fixtures and meaningful unknowns after a fix. Reuse valid unchanged evidence with its
reason; do not repeat it for a new message or phase label.

| Profile | Actual claim | Evidence required |
| --- | --- | --- |
| `focused` | One owner's calculation/parser/mapper/utility behavior | Discriminating owner test and relevant negatives |
| `feature` | Public API or producer/consumer behavior | Boundary contracts, real consumers and relevant doubles; isolated Django check when integration changes |
| `feature-ui` | View/template/htmx/chart/editor behavior | Relevant owner/UI tests plus the binding frontend/browser checks for the rendered claim |
| `artifact` | An artifact conforms to its format and declared data contract | Its own validator and producer/consumer checks; no inference of live rendering |
| `governance` | A policy, validation rule, approval or evidence contract | Checks of that policy's actual owner and consumers; source review where needed |
| `runtime` | A named local/live workflow actually works | Authorized isolated execution, endpoint/source ownership, observed behavior and cleanup |
| `release` | Broad release or Full Local Gate completion | The complete explicitly agreed coverage/lanes and all required acceptance |

Combine applicable dimensions, not unrelated test catalogues. For example, rendered chart-data
changes may need feature/UI/artifact/runtime evidence. A prompt-document cleanup needs links,
required-entry/mirror checks and scoped hygiene—not Jira, Grafana, browser or native startup.

## Domain Command Ownership

- [Reporting validation](../../../docs/development/reporting-delivery.md): selected interpreter,
  no-dotenv entry, explicit selectors and host/nonhost separation.
- [Frontend contract](../../../.github/ai-governance/frontend-contract.md): design/assets,
  localization, browser and geometry requirements when the UI claim needs them.
- [Gate and CI catalogue](gate-and-ci-plan.md): its **Jira/Grafana** examples apply only to those
  consumers; they are not every `governance` or `runtime` task's minimum commands. Resolve their
  environment through current guides rather than an old `.venv` example.
- [Repository test gates](../../specs/repository-test-gates/spec.md): normative Full Local Gate
  scope and completion. This cleanup does not change its coverage or lane semantics. A selected
  subset is not a Full Local Gate, even when all of that subset passed.

Before a long run, check that the chosen catalogue actually covers today's required scope and
matches the interpreter/fixture contract. If guidance disagrees, report the concrete gap; do not
weaken a completion claim or silently substitute environments to resolve it.

## Failure-Class Review

Investigate the related boundary, not an unbounded search of every system. Useful examples:

| Failure | Related consumers to consider when present |
| --- | --- |
| Malformed request | Same-contract GET/POST/API/export inputs |
| Changed chart/evidence identity | Producer, rendered chart, drilldown, export and relevant Grafana artifact |
| Missing audit | Actions in the same actual governance family |
| Stale run | Consumers of that run identity/range/cache |
| Over-permissive validator | Positive case and a realistic rejected mutation |
| Wrong UI state | Data owner, facade, full/partial rendering and relevant browser behavior |

Account for these consumers with checks or explicit scope limits. Unknown is not unaffected;
cheap conservative regression may be more useful than an exhaustive impact report. A failed
run remains failed, and later success cannot reconstruct its missing cause.

## Review And Completion

Ordinary independent review closes verified blockers and records justified remaining observations.
Use the formal `lsheng2-coding-review` exact-pass protocol only when explicitly selected by the
user/current approved workflow or required safety policy. Merely saying architecture, governance
or cross-module does not select it. When selected, its counting, unchanged reviewer transcript and
pending-finding rules remain intact; this document cannot relabel its failure as success.

A read-only reviewer inspects source/existing evidence, not tests it cannot execute. Human
acceptance, model/backend identity and live qualification are separate facts. Report the actual
command scope/results and what remains unverified, including unrelated dirty work.

- A focused check proves its touched behavior, not complete branch health.
- A static artifact check is not Grafana/browser runtime proof.
- A machine feature counter uses the provided JUnit. Midway OPEN items outside the milestone are
  expected; whole-change closure still needs complete applicable acceptance and human acceptance.
- Full Local Gate and release claims retain their normative coverage and required current results.
- A written method or memory does not install a hook or prove all execution routes are enforced.

## CI Direction

Prefer existing owner checks and isolated lanes over another orchestration framework. Add a new
checker only for a defined gap with positive/negative controls. Proposed runtime jobs stay marked
proposed until their actual setup and evidence exist. Do not build a new benchmark platform merely
to claim this documentation cleanup is effective; model behavior/cost trials need separate scope.
