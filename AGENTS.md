# Shared Repository Agent Entry

This is the common repository entry for Claude Code, Copilot and Codex.
Read and follow [AI_CONTRACT.md](AI_CONTRACT.md), the single shared development contract.
Client bootstrap files route here; they do not define separate development policies.

| Client | Shared entry |
| --- | --- |
| Claude Code | Native `AGENTS.md` support; the optional `CLAUDE.md` imports it with `@AGENTS.md` for modes that prefer CLAUDE files |
| Copilot CLI | Native `AGENTS.md`; the `.github` pointer carries no additional policy |
| Codex | Native `AGENTS.md` |

Native loading still depends on the client's version/settings and more-specific instruction files.
The compatibility files are not required by every client and do not create additional contracts.

Start from the latest request, current task frontier and relevant owner/tests. Use
[README](README.md) for product context and the [on-demand index](.github/ai-governance/README.md)
when domain details apply. [Custom roles](.github/custom-agents.md) share this entry and contract;
a narrower module's `AGENTS.md` adds only its applicable local requirements.

Answer this user in Chinese; keep code identifiers, proper names and raw evidence in their
original form. Product/business-output language follows the shared contract, not this reply preference.
