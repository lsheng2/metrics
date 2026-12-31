---
name: dashboard-debugger
description: Use when Codex needs a focused causal diagnosis of a Dashboard provider, Django, UI, calculation or runtime failure.
argument-hint: observed failure and relevant evidence
---

# Dashboard Debugger Adapter

Codex-only adapter; canonical role: `.github/agents/dashboard-debugger.agent.md`.
Load it for the relevant boundary and evidence constraints; do not duplicate or mirror this adapter
into `.github/skills/`.

Return a cause or bounded hypothesis and the next discriminating check. This is not a mandatory
incident stage or a reason to resume paused execution, call a real provider, or require another
agent to implement an ordinary in-scope fix.
