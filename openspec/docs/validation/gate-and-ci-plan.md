# Gate And CI Plan

## Gate Classes

This catalogue distinguishes repository-wide completion claims from Jira/Grafana domain examples.
Use [ai-validation-operating-model.md](ai-validation-operating-model.md) to choose evidence for the
actual owner/consumer, then resolve its current interpreter and isolation. A `governance` or
`runtime` label does not authorize or require the Jira/Grafana suites for an unrelated task.
The Full Local Gate specification remains binding; focused documentation checks are not that gate.

| Gate Class | When To Run | Required Commands | Blocks Merge |
| --- | --- | --- | --- |
| Focused owner gate | Changed behavior or contract in the named owner. | Relevant checks through its selected environment/entry. | Yes for that behavior claim. |
| Jira/Grafana MVP governance gate | Claiming closure of that domain, not generic instruction cleanup. | Its current scoped suites, Grafana validator and isolated Django check. | Yes for that domain claim. |
| Browser gate | For chart, htmx, template, evidence interaction, or visual rendering changes. | `ui_web/tests/test_browser_bug_trend_dashboard.py`. | Yes when UI behavior changed. |
| Runtime evidence gate | When claiming local C0/C1 runtime closure. | C0/C1 checker scripts after evidence docs are updated. | Yes for runtime closure claims. |
| Full local gate | Before broad local closure claims. | Plain pytest lane, no-dotenv runner lane, Django check, hygiene scripts. | Yes. |
| Release gate | For product/release claims when merging to default or release branches, or claiming broad release readiness. | Full local gate plus applicable Grafana artifact, browser, and runtime evidence gates for the declared release scope. | Yes for that product/release claim. |
| Exact-pass review gate | Explicitly selected by the user/approved workflow or required safety policy. | `lsheng2-coding-review` with its unchanged pass contract. | Yes when selected; ordinary review is different. |

## Owner-Approved Windows Convergence Gate

For the Dashboard/AIB Windows convergence directed on 2026-12-07, use the
[recorded Windows merge profile](../../../.github/ai-governance/references/reporting-windows-qualification.md#recorded-windows-merge-profile)
and its separate process-control L0/L1/L2 classification. This named profile replaces
whole historical test-count sweeps for that work, not its changed-product regression
obligations. The sole task ledger and G1 selector inventory define the exact scope.

Before G2 publication/integration require changed-code L0/L1 tests, the actual ordinary
serve/StopFile witness, module boundaries, size, whitespace and isolated Django check.
Use released-dev12 for release-pinned checks, the repository no-dotenv runner and
separate host/nonhost processes. Unchanged-code L2 gaps are recorded post-merge;
changed-code L2 remains a blocker unless safely hardened to retained-target L1.
No old native/profile manifest or aggregate count substitutes for these results.

Native budget bookkeeping, per-packet READY/activation and immutable candidate
preparation are not new gates for this profile. Source/result provenance and
the G1 total-time ceiling remain required. Historical results below stay historical;
their command examples are not automatic permission to run unsafe tests locally.

## Local MVP Governance Gate

For this domain, validate its producer/consumer, artifact and runtime claims with current applicable
commands. Resolve `ui_web` through the selected no-dotenv lane in
[reporting validation](../../../docs/development/reporting-delivery.md); keep host isolation.
The following block records the 2026-08-21 selection/result only. Its legacy interpreter and mixed
UI command are not current execution instructions and must not override the selected lanes.

```powershell
# Historical 2026-08-21 evidence only — do not execute this legacy block as a current gate.
& .venv\Scripts\python.exe -m pytest bug_metrics\tests\test_api_bug_trend_contracts.py bug_metrics\tests\test_api_scope_config.py bug_metrics\tests\test_api_scope_audit.py bug_metrics\tests\test_api_bug_trend_data_health.py bug_metrics\tests\test_bug_trend_page_query_state.py bug_metrics\tests\test_api_evidence_export.py bug_metrics\tests\test_api_chart_catalog.py bug_metrics\tests\test_api_ai_chart_governance.py bug_metrics\tests\test_grafana_data_surface_contract.py ui_web\tests\test_bug_trend_views.py ui_web\tests\test_bug_trend_scope_config_views.py ui_web\tests\test_bug_trend_scope_audit_views.py ui_web\tests\test_bug_trend_fact_table_ui.py ui_web\tests\test_bug_trend_chart_selector_views.py ui_web\tests\test_bug_trend_api_contracts.py ui_web\tests\test_data_health_views.py ui_web\tests\test_api_bug_trend_facade.py -q
& .venv\Scripts\python.exe -m pytest jira_history\tests\test_api_scope_audit_facts.py jira_sync\tests\test_api_jira_sync_data_health.py jira_sync\tests\test_sync_jira_scope_command.py bug_metrics\tests\test_c0_validation_evidence_checker.py bug_metrics\tests\test_c1_evidence_link_checker.py bug_metrics\tests\test_grafana_bug_trend_parity.py -q
& .venv\Scripts\python.exe scripts\validate_grafana_artifacts.py --artifact-root ops\grafana --allowlist openspec/docs/current-baseline/grafana-approved-data-surfaces.json
& .venv\Scripts\python.exe manage.py check
```

Current observed result on 2026-08-21: first pytest command `113 passed`; second pytest command `37 passed`; Grafana validator PASS; Django check PASS.

## Browser And Runtime Gate

Use the selected `$reportingPython` defined in [Full Local Gate](#full-local-gate).

```powershell
& $reportingPython -I scripts\validation\run_report_authoring_tests.py ui_web\tests\test_browser_bug_trend_dashboard.py -q -p no:cacheprovider
& $reportingPython -I scripts\check_c0_validation_evidence.py --evidence openspec\docs\validation\c0-validation-closure-evidence.md
& $reportingPython -I scripts\check_c1_evidence_link_evidence.py --evidence openspec\docs\validation\c1-evidence-link-validation-evidence.md
```

Current observed result on 2026-08-21: `4 passed`, C0 checker PASS, C1 checker PASS.

## Full Local Gate

Define `$reportingPython` as in the Environment section of [reporting-delivery.md](../../../docs/development/reporting-delivery.md#environment); every command below uses it.

```powershell
& $reportingPython -m pytest tasks\tests forecast\tests velocity\tests bug_metrics\tests jira_history\tests jira_sync\tests metrics\tests provider_sync\tests pull_requests\tests scripts\tests -q
& $reportingPython -I scripts\validation\run_report_authoring_tests.py ui_web\tests project_management\tests -q --tb=short -p no:cacheprovider
& $reportingPython manage.py check
& $reportingPython scripts\check_file_size_limits.py --include-untracked
& $reportingPython scripts\check_diff_whitespace.py --include-untracked
```

The two pytest commands are the test lanes. Every module test root belongs to exactly one lane: `ui_web` and `project_management` run through the no-dotenv runner, and every other root runs in the plain lane. A change that adds a module test root adds it to the matching lane in the same change. List the current roots with:

```powershell
git ls-files '*/tests/test_*.py' | ForEach-Object { ($_ -split '/')[0] } | Sort-Object -Unique
```

Current observed result on 2026-11-13: plain lane `932 passed, 2 skipped` in 242.90s (the skips are the two env-gated `provider_sync` live smoke and performance cases); runner lane `1700 passed` in 6869.90s (1:54:29); Django check PASS; file-size and diff-whitespace gates PASS.

### File-Size Gate Semantics

`scripts/check_file_size_limits.py` reads `.github/file-size-limits.json`:

- Rules are ordered and the first matching glob wins. Globs are segment-aware: `*` stays inside one path segment and `**` spans directories.
- Every tracked file must match a rule or an exemption. An unclaimed file fails, so a new file type cannot bypass the gate silently; a run that checks no file also fails.
- Exemptions cover only generated, vendored, cache, lock, binary, locale and separately validated artifacts (Grafana dashboard exports, OpenSpec CLI output). Each needs a reason.
- Legacy allowances name already-oversized files with an owner and split plan. They apply only in changed-file mode, only while the base revision (`HEAD`) is already over the limit, and allow zero added lines. Explicit paths and `--all` are strict.
- `scripts/tests/test_check_file_size_limits.py` keeps the matcher, ratchet and whole-repository coverage honest. `scripts/tests` is outside `pytest.ini` defaults; run it explicitly.

### Module-Boundary Gate Source Isolation

Direct execution of `scripts/check_module_boundaries.py` disables bytecode writes
before importing repository-local helpers, including when called with `-I` alone.
This does not alter gate assertions, explicit baseline writes or output validation.
Qualification callers still use the pinned interpreter with `-I -B` and verify
closed source inputs before and after execution; the CLI safeguard is not a
general permission to import other tools from a frozen source tree.

## Release Gate

Use this for product/release claims when merging to the default or release branches, or claiming
broad release readiness. Pure governance docs-only changes use their declared static/mirror
validation; a focused PASS is never a Full Local Gate. For the declared product/release scope,
run the complete [Full Local Gate](#full-local-gate) first, then the applicable gates below:

```powershell
& $reportingPython -I scripts\validate_grafana_artifacts.py --artifact-root ops\grafana --allowlist openspec\docs\current-baseline\grafana-approved-data-surfaces.json
& $reportingPython -I scripts\validation\run_report_authoring_tests.py ui_web\tests\test_browser_bug_trend_dashboard.py -q -p no:cacheprovider
& $reportingPython -I scripts\check_c0_validation_evidence.py --evidence openspec\docs\validation\c0-validation-closure-evidence.md
& $reportingPython -I scripts\check_c1_evidence_link_evidence.py --evidence openspec\docs\validation\c1-evidence-link-validation-evidence.md
```

Windows qualification still requires the selected interpreter, explicit owned
execution scope, separate host lane and process-control safety classification in
[validation lane policy](../../../.github/ai-governance/validation-lane-policy.md).
This command catalog grants no unbounded/native run or use of the retained legacy
environment. Static artifact/evidence checkers alone do not complete Release Gate.

## Proposed CI Jobs

No `.github/workflows/` files are currently present in this repository. When CI is added, use these jobs.

### Job 1 - Python Unit And API

Trigger: every PR and push to protected branches.

Commands: run both test lanes of the [Full Local Gate](#full-local-gate) as written there.

### Job 2 - Django And Hygiene

Trigger: every PR.

Commands:

```powershell
& .venv\Scripts\python.exe manage.py check
& .venv\Scripts\python.exe scripts\check_file_size_limits.py --include-untracked
& .venv\Scripts\python.exe scripts\check_diff_whitespace.py --include-untracked
```

### Job 3 - Grafana Artifact Governance

Trigger: every PR that touches `ops/grafana/`, `scripts/validate_grafana_artifacts.py`, `openspec/docs/current-baseline/grafana-approved-data-surfaces.json`, `bug_metrics/app/api/`, or `ui_web/views/bug_trend_view.py`.

Commands:

```powershell
& .venv\Scripts\python.exe -m pytest bug_metrics\tests\test_grafana_data_surface_contract.py bug_metrics\tests\test_grafana_bug_trend_parity.py -q
& .venv\Scripts\python.exe scripts\validate_grafana_artifacts.py --artifact-root ops\grafana --allowlist openspec/docs/current-baseline/grafana-approved-data-surfaces.json
```

Run-selected reference parity is a local/runtime gate unless CI seeds a known `BugTrendCalculationRun` id. The script uses the provided run as the expected reference and rejects mismatched API payload `calculation_run_id` or chart data:

```powershell
& .venv\Scripts\python.exe scripts\compare_grafana_bug_trend_parity.py --calculation-run-id <run-id> --artifact ops\grafana\bug_trend_dashboard.json --begin <begin> --end <end>
```

### Job 4 - Browser UI

Trigger: every PR that touches `ui_web/views/`, `ui_web/templates/`, `ui_web/static/`, `bug_metrics/app/api/`, or chart/evidence tests.

Commands:

```powershell
& .venv\Scripts\python.exe -m pytest ui_web\tests\test_browser_bug_trend_dashboard.py -q
```

### Job 5 - Runtime Evidence Document Gate

Trigger: every PR that changes C0/C1 evidence documents or checker scripts.

Commands:

```powershell
& .venv\Scripts\python.exe -m pytest bug_metrics\tests\test_c0_validation_evidence_checker.py bug_metrics\tests\test_c1_evidence_link_checker.py -q
& .venv\Scripts\python.exe scripts\check_c0_validation_evidence.py --evidence docs\c0-validation-closure-evidence.md
& .venv\Scripts\python.exe scripts\check_c1_evidence_link_evidence.py --evidence docs\c1-evidence-link-validation-evidence.md
```

### Job 6 - Optional Grafana Runtime Automation

Trigger: nightly or manually dispatched after Grafana service setup is automated.

Requirements:

- Grafana installed or service container available.
- Infinity datasource plugin installed.
- Django backend seeded with Bug Trend demo data.
- `ops/grafana/bug_trend_dashboard.json` imported.

Commands:

```powershell
& .venv\Scripts\python.exe scripts\regenerate_c0_c1_runtime_evidence.py
& .venv\Scripts\python.exe scripts\check_c0_validation_evidence.py --evidence docs\c0-validation-closure-evidence.md
& .venv\Scripts\python.exe scripts\check_c1_evidence_link_evidence.py --evidence docs\c1-evidence-link-validation-evidence.md
```

`scripts\regenerate_c0_c1_runtime_evidence.py` is a planned script, not a current repository file. Until it exists, this job is a design target rather than an executable CI gate.

## Exact-Pass Review Gate

Use this protocol when explicitly selected by the user/current approved workflow or required safety
policy, not merely because a task is architectural or called governance. Ordinary independent review
may close blockers and disclose justified residuals; it is not an exact-pass result. In this strict
protocol, a clean pass still means:

- configured reviewer agent returns `VERDICT: PASS`;
- P0/P1/P2/P3 counts are all zero;
- the gate script records the PASS;
- no pending finding remains open;
- required consecutive clean passes are reached.

For each FAIL, the next review result must include a closure ledger for all pending findings. Do not claim review closure from chat prose alone.
