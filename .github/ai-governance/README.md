# AI Governance References

[AI_CONTRACT.md](../../AI_CONTRACT.md) is the shared authority. This directory is an on-demand
reference library, not a list to load for every task. A reference remains binding when its
scope applies; it cannot grant a runtime action or override the latest user instruction.

| Reference | Load when |
| --- | --- |
| [Repo context](repo-context.md) | Needing the module map or validation entrypoints |
| [Context loading](context-loading-policy.md) | Deciding what information is needed |
| [Behavior principles](behavioral-first-principles.md) | A nontrivial implementation/debugging choice needs clarification |
| [Shell execution](shell-execution-policy.md) | Choosing shell syntax, interpreter or an execution boundary |
| [Closure verification](closure-verification-policy.md) | Making completion/review claims |
| [Validation lanes](validation-lane-policy.md) | Selecting tests with process, fixture or environment effects |
| [Impact-first resumption](impact-first-test-resumption.md) | A fix may invalidate prior results or affect the remaining scope |
| [Frontend contract](frontend-contract.md) | Changing UI, templates, CSS, browser JavaScript or charts |
| [Code comments](code-comment-policy.md) | Writing/reviewing production comments |
| [Backlog management](backlog-management-policy.md) | Recording or promoting deferred work |
| [Reporting Windows qualification](references/reporting-windows-qualification.md) | Working inside its existing approved reporting/native qualification lane |

Product architecture/specifications live in README and OpenSpec. Reporting commands and
selected environments live in [reporting validation](../../docs/development/reporting-delivery.md).
[AI validation profiles](../../openspec/docs/validation/ai-validation-operating-model.md) select evidence;
their Jira/Grafana examples are not universal commands. The human-facing
[BKM](../../docs/development/llm-coding-bkm.zh.md) is background, not another mandatory read.
