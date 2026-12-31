---
name: lsheng2-agent-router
description: Use when Codex needs to select an existing focused project role; not a default orchestration step.
argument-hint: independent question or delegated scope
---

# Project Role Routing

This is a Codex-only adapter. Canonical roles remain in `.github/agents/*.agent.md` and
`.github/custom-agents.md`; do not mirror these adapters into `.github/skills/`.

| Need | Role adapter |
| --- | --- |
| Architecture/contract or fresh source review | `architect-planner-reviewer` |
| Scoped implementation through verification | `implementation-engineer` |
| Unclear evidence, test ownership or isolation | `validation-engineer` |
| Concrete failure needing causal diagnosis | `dashboard-debugger` |

Use one executor by default. Load only the role relevant to a distinct question; role names are
not a compulsory pipeline or R2 trigger. A delegated brief names scope, needed inputs, exclusions
and expected result, not the whole history. Preserve the current frontier and actual tool/model
policy; no role or handback can supply user authorization.
