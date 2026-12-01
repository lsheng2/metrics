# Module Boundary Rules

Dashboard is a modular monolith. The enforced ownership, dependency directions,
public paths and composition exceptions are in
[the boundary map](../../.github/module-boundaries.json).
The [AI contract](../../AI_CONTRACT.md) defines development authority.

## Public Values

UI consumers use the owner's public entry point instead of importing its domain,
storage, container or ORM implementation directly. Composition files follow the
explicit exceptions in the boundary map.

| Owner | UI-facing values and entry points |
| --- | --- |
| tasks | `tasks.app.api.model`, `tasks.app.api.task_config` |
| project_management | `app.api.reports`, `report_meetings`, `project_runs`, `factories` |
| forecast | `forecast.app.api.model` |
| pull_requests | `pull_requests.app.api.model` |
| velocity | `velocity.app.api.model` |
| bug_metrics | Configuration constants in `app.api.scope_config`; display sanitizing in `app.api.provider_profile_config` |

The value modules export the original classes and enums, not duplicate models.
The configuration exports add constants and the existing sanitizing function,
not new ORM classes or QuerySet interfaces. Existing business behavior and
stored representations remain unchanged.

## Deletion Impact

`ScopeConfigService` and `ProviderProfileConfigService` retain their existing
impact fields and deletion checks. Downstream tables are counted by their owners:

- `provider_sync.app.api.delete_impact.count_provider_profile_rows` counts fact
  snapshots, facts, aggregate artifacts and cursors by both provider and profile.
- `jira_sync.app.api.delete_impact.count_scope_sync_rows` counts cursors by scope ID.
- Each owner's `AppConfig.ready()` registers its function through
  `bug_metrics.app.api.delete_impact`. Registration performs no database queries
  and can run repeatedly.

The ports accept IDs and return named integer counts. A missing registration,
missing required field, negative count or non-integer count raises an error.
The caller does not return an incomplete preview or proceed with deletion.
An unavailable adapter is never replaced with zero counts.

## Local Gate

Use the selected interpreter from
[reporting validation](reporting-delivery.md) as `$PY`.
Each output must be a new JSON file; the gate itself does not fetch or network.

```powershell
$run = Join-Path $env:TEMP ("dashboard-boundaries-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $run | Out-Null
& $PY -I scripts/check_module_boundaries.py --root . --gate --base-ref HEAD --output "$run/head.json"
git fetch origin
& $PY -I scripts/check_module_boundaries.py --root . --gate --output "$run/origin.json"
```

After removing violations, shrink the baseline with `--write-baseline --base-ref HEAD`.
Renames require explicit `--rename OLD=NEW` mappings for the selected merge-base.
The baseline cannot grow; new violations or relaxed rules need an owner-reviewed,
dated exception. Do not widen exclusions, public paths or size limits to pass.
Remaining baselined debt is not permission to add another violation.

The [F17 design](../../openspec/changes/enforce-dashboard-module-boundaries/design.md)
records the rationale. Milestone and acceptance status stays in its
[single task ledger](../../openspec/changes/enforce-dashboard-module-boundaries/tasks.md).
