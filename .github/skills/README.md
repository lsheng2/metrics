# Project Skills

Copilot, Codex and Claude Code discover skills in different directories. This repository keeps
one copy of each project skill and no forwarding adapters.

| Location | Read by | Holds |
| --- | --- | --- |
| `.github/skills/` | Copilot (first) | The `drawio` skill, and project overlays or resources without a `SKILL.md` (`lsheng2-coding`, `lsheng2-ui-design`, the retained DAG project profile) |
| `.agents/skills/` | Copilot (after `.github/skills/`), Codex | Project skills such as `r2-change-loop` and `web-design-guidelines`, the Codex-only role adapters, the OpenSpec skills |
| `.claude/skills/` | Claude Code, Copilot | Byte-identical copies of `.agents/skills/` entries (`r2-change-loop` by hand, the OpenSpec skills by `openspec init`), checked by `scripts/tests/test_skill_copies.py` |

## Rules

- Shared cross-repository skills live once in the user-level `~/.agents/skills/`, which Copilot and
  Codex both read; Claude Code reads the ones the lanes use through junctions in `~/.claude/skills/`.
  Install them with `npx skills add <source> -g` pinned to a tag or commit. Do not add a project
  `SKILL.md` or script wrapper that forwards to a personal skill path.
- Each tool resolves one skill name to one file. A name may appear in more than one project
  directory only as a byte-identical `.claude/skills/` copy or the `drawio` Codex adapter in
  `.agents/skills/` that points at `.github/skills/drawio/`. OpenSpec owns its skills and copies;
  refresh them with `openspec update`, never by hand.
- Every tool turns off the skills that the lanes in `AI_CONTRACT.md` §1 replace (the `openspec`
  router, `openspec-apply-change`, `openspec-explore` and `openspec-update-change`) and the
  Superpowers plugin with its SessionStart hook. Copilot uses `.github/copilot/settings.json`, which
  also turns off the Codex role adapters, and Claude Code uses `.claude/settings.json`, whose
  `enabledPlugins` Copilot also reads; both apply to this repository only. Codex ignores
  `[[skills.config]]` in a project `.codex/config.toml`, even a trusted one (codex-cli
  0.172.0), so each machine lists the absolute `SKILL.md` paths of each checkout and worktree
  under `[[skills.config]]` with `enabled = false` in `~/.codex/config.toml`, where the
  Superpowers plugin is off for every repository. The Superpowers method skills come from
  pinned copies in `~/.agents/skills/`.
- Do not run `sync_agent_adapters.py --mode sync` from the user-level DAG planning skill in this
  repository: it recreates the retired forwarding adapters.
