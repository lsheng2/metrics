# Metrics Dashboard

A Django-based team velocity and task tracking dashboard that connects to JIRA and Azure DevOps to provide insights into your development process.

## Project Management And Reporting

**Selected Jira delivery closed (2026-12-31):** the owner accepted e2 and its disclosed
limitations, REAL A5 completed normally, and the reporting change was merged and archived.
See the [closure record](openspec/docs/reporting-closure-2026-12-31.md) and
[independently open follow-ups](openspec/docs/reporting-retained-followups-2026-12-31.md).
This is not full-provider qualification, a newly proved live fragment-to-editor journey,
or permission to start persistent services or publish business data. The earlier staged
implementation/qualification descriptions below retain their historical scope.

Generic project/stage management is being implemented in this Dashboard checkout.
Chiplet is a project instance, not the application boundary. The first slice provides
a local `project_catalog` CLI and authenticated desktop project/stage forms with English
and Simplified Chinese labels. The synthetic capture-to-HTML/data-Git workflow,
restart and unchanged-summary reuse passed actual full-stack qualification.
WYSIWYG-only editing is implemented with locally bundled Milkdown 7.23.0.
Hash-ID completion is implemented behind default-disabled provider qualification.
The visual template library supports versioned blocks/slots, pinned report
creation, manual filling and explicit finalization. Its scoped synthetic
desktop workflow is qualified. Explicit AI filling follows the
[Authoring V2 design](openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/report-authoring-v2.md),
with the earlier scoped delivery recorded in the reporting ledger.
The current embedded-runtime migration and its Windows qualification are tracked
in [MDB-2](openspec/changes/embed-ai-base-runtime-in-process/tasks.md).
Editor save/reopen and lifecycle scenarios passed scoped desktop Chrome tests;
the full-week/cross-week authoring and pending-gap workflows are qualified with
synthetic sources. [The evidence](openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/week-delivery.md)
records the original presentation and request-latency gaps. New **Concise daily/weekly
standup** templates now keep effective notes, source status and ARs in the body;
a separate **Audit bundle (ZIP)** retains the original publication files.
Legacy templates and report downloads are unchanged. Request latency remains open.
A single coordinator owns this lane; Outlook/native-client acceptance remains pending.
The proposed [continuity design](openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/report-continuity.md)
adds per-ticket stable rows, source-status date prefixes, preserved human rich-text
edits, cumulative daily notes and weekly carry-forward. Daily preparation is manual
by default; optional scheduling remains disabled and never finalizes reports.
The continuity backend has scoped three-day/next-week data-Git qualification,
and the matrix editor, explicit series/weekly views and linked corrections have
scoped desktop qualification. Manual daily preparation has a qualified two-day
chain. Derived Markdown/Excel downloads and browser formatted-copy readback have
a separate qualified sample. The full-week/cross-week gate is recorded in the
[week packet](openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/week-qualification.md).
Scheduling is still deferred and disabled. This is not complete product qualification.
Jira/HSD-ES source
definitions are previewed and frozen. Live reporting and the full delta pipeline are
not yet qualified.
See the [current guide](openspec/docs/current-baseline/project-reporting.md) and
[execution plan](openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/tasks.md).
Legacy standalone source, unpublished work and local history are preserved in a
verified private archive outside the code repository. Use the [retirement and recovery guide](docs/migration/legacy-workspace-retirement.md)
for the source locator and deletion prerequisites; retirement does not close
the remaining product migration or deployment tasks.

![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)
![Python 3.14.11](https://img.shields.io/badge/python-3.14.11-blue.svg)
![Django 6.0+](https://img.shields.io/badge/django-6.0+-green.svg)
![HTMX](https://img.shields.io/badge/htmx-2.0.11-blue)
![Chart.js](https://img.shields.io/badge/Chart.js-4.6.1-orange)
![chartjs-plugin-annotation](https://img.shields.io/badge/chartjs--plugin--annotation-3.1.0-orange)
![Meridian design system](https://img.shields.io/badge/UI-Meridian%20design%20system-3e63dd)

## What It Does

Transform your JIRA or Azure DevOps data into actionable development insights:

- **📋 Current Tasks**: Real-time view of active work with completion forecasts and configurable per-field filters (priority, release, assignee, health, …)
- **🚀 Team Velocity**: Track story points and delivery trends over time with rolling averages
- **👨‍💻 Developer Velocity**: Individual velocity metrics with seniority-level thresholds, rolling averages, and unfinished task inclusion
- **🔮 Task Forecasting**: Predict completion dates based on team velocity, with completed vs remaining work breakdown
- **🔀 Pull Requests**: Open PRs with per-reviewer approvals (split into Main vs Additional reviewers and labelled by vote state), Internal & Required review gates, linked tickets sorted by priority, and a per-person activity rollup

<details>
<summary>📸 View Screenshots</summary>

### Current Tasks Dashboard

<img src="screenshots/current_tasks.png" width="600" alt="Current Tasks">

### Team Velocity Tracking

<img src="screenshots/team_velocity.png" width="600" alt="Team Velocity">

### Task Forecasting

<img src="screenshots/task_forecast.png" width="600" alt="Task Forecast">

</details>

## Quick Start

Choose your preferred setup method:

### Option 1: Docker (Recommended for Non-Python Users)

#### 1. Clone Repository

```bash
git clone <repository-url>
cd metrics
```

#### 2. Configure Environment

Copy the example environment file:

```powershell
if (-not (Test-Path -LiteralPath '.env')) {
    Copy-Item -LiteralPath '.env.example' -Destination '.env'
}
```

Edit `.env` with your configuration (see [Configuration Guide](#configuration-guide) below).

#### 3. Build and Run with Docker

**Quick Start with JIRA (Single Command):**

```bash
# Build the image
docker build -f ops/docker/Dockerfile -t metrics-dashboard .

# Run with minimal JIRA configuration (replace with your values)
docker run -p 8000:8000 \
  -e METRICS_TASK_TRACKER=jira \
  -e METRICS_JIRA_SERVER_URL=https://your-company.atlassian.net \
  -e METRICS_JIRA_EMAIL=your-email@company.com \
  -e METRICS_JIRA_API_TOKEN=your-api-token \
  -e METRICS_PROJECT_KEYS=PROJ \
  metrics-dashboard
```

**Quick Start with Azure DevOps:**

```bash
# Build the image
docker build -f ops/docker/Dockerfile -t metrics-dashboard .

# Run with minimal Azure configuration (replace with your values)
docker run -p 8000:8000 \
  -e METRICS_TASK_TRACKER=azure \
  -e METRICS_AZURE_ORGANIZATION_URL=https://dev.azure.com/your-org \
  -e METRICS_AZURE_PAT=your-personal-access-token \
  -e METRICS_AZURE_PROJECT=YourProject \
  metrics-dashboard
```

**Using Environment File (Recommended for Multiple Variables):**

```bash
# Run the container with environment variables from file
docker run -p 8000:8000 --env-file .env metrics-dashboard
```

#### 4. Access Dashboard

Visit http://localhost:8000 in your browser.

### Option 2: Windows Python Development Setup

#### 1. Clone and Setup

```powershell
git clone <repository-url>
cd metrics
```

Prefer a **new** Python 3.14.11 Windows environment using the verified interpreter,
locked wheelhouse and [qualified installation guide](docs/development/python-314-qualification.md).
Install the verified `ai-base-runtime` wheel by file path before the named
requirements. A requirements-only installation does not establish the runtime
provenance required by `serve`. Keep existing Python 3.13 release-pinned environments
and any retained legacy `.venv` unchanged; select the new interpreter explicitly.
The linked guide distinguishes the checks passed by this candidate from unchanged
release-specific and production qualification.

Linux/container definitions above are retained for later qualification. They
are not validated installation paths for the current embedded-runtime candidate.

#### 2. Configure Your Task Tracker

Copy the example environment file:

```bash
cp .env.example .env
```

**For JIRA:**

```bash
# Edit .env file
METRICS_TASK_TRACKER=jira
METRICS_JIRA_SERVER_URL=https://your-company.atlassian.net
METRICS_JIRA_EMAIL=your-email@company.com
METRICS_JIRA_API_TOKEN=your-api-token
METRICS_JIRA_AUTH_MODE=cloud_basic
METRICS_PROJECT_KEYS=PROJ,TEAM
METRICS_STORY_POINT_CUSTOM_FIELD_ID=customfield_10016
```

For Jira Server/Data Center with a personal access token, set `METRICS_JIRA_AUTH_MODE=server_pat`, omit `METRICS_JIRA_EMAIL`, and use the PAT as `METRICS_JIRA_API_TOKEN`. If your corporate TLS chain is not trusted by Python, prefer `METRICS_JIRA_CA_BUNDLE=C:/path/to/corporate-ca-bundle.pem`; set `METRICS_JIRA_VERIFY_SSL=false` only for local troubleshooting.

Bug Trend scope management is available from `Bug Trend` -> `Scope Library`. The library lists scopes and provider profiles, creates archived drafts, duplicates existing scopes, archives scopes without deleting history, exports/imports scope JSON packages, and opens the Scope Config editor. In the editor, use `Refresh metadata` to load Jira project/type/status/field candidates for the current draft without saving it. `Save Draft` creates an archived draft for new or duplicated scopes, `Save Changes` preserves the current enabled state for existing scopes, and `Enable Scope` makes a scope selectable after deployment validation. A detailed new-user walkthrough is available at `docs/onboarding/metrics-dashboard-new-user-onboarding.zh.md`.

**For Azure DevOps:**

```bash
# Edit .env file
METRICS_TASK_TRACKER=azure
METRICS_AZURE_ORGANIZATION_URL=https://dev.azure.com/your-org
METRICS_AZURE_PAT=your-personal-access-token
METRICS_AZURE_PROJECT=YourProject
```

### 3. Configure Your Team

```bash
# Add to .env file
METRICS_MEMBERS={"John Doe": {"level": "senior", "member_groups": ["Team A"], "stages": ["Development"]}, "Jane Smith": {"level": "middle", "member_groups": ["Team B"], "stages": ["Testing"]}}
```

#### 3. Run the Application

```powershell
& $reportingPython manage.py migrate
if ($LASTEXITCODE -ne 0) { throw 'Migration failed' }
& $reportingPython manage.py check
if ($LASTEXITCODE -ne 0) { throw 'Configuration check failed' }
$env:METRICS_DASHBOARD_PYTHON = $reportingPython
.\scripts\local_start_backend.ps1 -Port 8000
```

Stop this owned instance with `.\scripts\local_stop_backend.ps1 -Port 8000`.
The profile and service lifecycle records determine ownership; the stop command
does not adopt another listener by port.

#### 4. Access Dashboard

Visit http://localhost:8000 in your browser.

## Unified Metrics Workbench

The Workbench uses the embedded AIB runtime in the Dashboard process. Install the
fixed development candidate described in `docs/development/reporting-delivery.md`,
then start the combined host:

```powershell
python manage.py serve --host 127.0.0.1 --port 8002
```

Open the Dashboard-owned Workbench:

```text
http://127.0.0.1:8002/workbench/
```

In the workbench, the top chart pane shows the Metrics-owned reference chart and a compact Grafana single-panel preview. Clicking an evidence-backed chart bar, such as `new_critical_high`, refreshes the ticket evidence pane below with the matching Jira or HSD-ES rows. Grafana stock panel links route through `/workbench/grafana-selection/` so a Grafana click can update the workbench selection instead of moving the user to a separate Grafana workflow.

Charts that do not support point-level evidence declare `range_only`, `summary_only`, or `unsupported`; the evidence pane clears stale rows and shows the scoped state.
The AI pane is `ready`, `not_configured`, or `not_running`. Configure the three
`METRICS_AI_MODEL_*` variables to enable chat; missing settings are shown by name
only. Unresolved scope bindings link to Scope Library. Chat uses a same-origin
iframe and one persisted session per authenticated principal and provider profile.
Range/chart changes bind fresh server-owned context without reloading that iframe.
Grafana remains separately configured. Publication and the remaining launcher
migration are still tracked by MDB-2; this candidate is not full joint acceptance.

## Configuration Guide

### Basic Team Configuration

Configure team members with skill levels for accurate velocity calculations:

```bash
METRICS_MEMBERS={
  "John Doe": {
    "level": "senior", 
    "member_groups": ["Team A"], 
    "stages": ["Development"]
  }, 
  "Jane Smith": {
    "level": "middle", 
    "member_groups": ["Team B"], 
    "stages": ["Testing"]
  }
}
```

**Skill Levels**: `junior`, `middle`, `senior` — drive the velocity multipliers (see [Seniority Level Multipliers](#seniority-level-multipliers)) and the PR Main/Additional reviewer split.

**Stages** (optional): the workflow stages a member works in, using your `METRICS_STAGES` keys (e.g. `Development`, `Validation`). Used to scope the Current Tasks "Available Members" table — see [Current Tasks Page](#current-tasks-page).

### Status Code Customization

Match your team's workflow by customizing status mappings:

```bash
METRICS_IN_PROGRESS_STATUS_CODES=["Analysis", "Active", "In Progress", "In Development", "QA", "Validation", "Testing", "Review"]
METRICS_PENDING_STATUS_CODES=["Blocked", "On Hold", "Pending", "Waiting"]
METRICS_DONE_STATUS_CODES=["Done", "Closed", "Resolved"]
```

### Advanced Configuration

#### Performance & Calculation Settings

```bash
METRICS_WORKING_DAYS_PER_MONTH=22
METRICS_IDEAL_HOURS_PER_DAY=4.0
METRICS_STORY_POINTS_TO_IDEAL_HOURS_CONVERTION_RATIO=1.0
METRICS_RECENTLY_FINISHED_TASKS_DAYS=14
```

#### Seniority Level Multipliers

Adjust velocity multipliers based on experience levels:

```bash
METRICS_SENIORITY_LEVELS={"senior": 1.0, "middle": 2.0, "junior": 4.0}
```

#### Filtering Options

Filter data by task types, teams, or epics:

```bash
METRICS_GLOBAL_TASK_TYPES_FILTER=["Story", "Bug", "Task"]
METRICS_GLOBAL_TEAM_FILTER=["Team A", "Team B"]
```

#### Custom Member Group Filters

Override default assignee-based filtering with custom queries per member group:

```bash
# JIRA example - filter by parent epic
METRICS_MEMBER_GROUP_CUSTOM_FILTERS='{"TeamA": "parent in (PROJ-123, PROJ-456, PROJ-789)"}'

# Azure DevOps example - filter by parent work items
METRICS_MEMBER_GROUP_CUSTOM_FILTERS='{"TeamB": "[System.Parent] IN (174641, 176747, 179803)"}'
```

#### Merge Unassigned Tasks Into Filtered Group

When filtering by a specific member group, unassigned tasks normally appear under a separate "Unassigned" header. Enable this to relabel them under the filtered group's header instead:

```bash
METRICS_MERGE_UNASSIGNED_INTO_FILTERED_GROUP=true
```

This only applies when viewing a specific member group — the "All Groups" view is unaffected.

#### Current Tasks Page

The Current Tasks page (`/current-tasks/`) loads lazily by default: it paints the structure (member groups → stages → counts) immediately, then fetches each stage's rows (health + spent time) only when you expand that stage, and loads the "Available Members" table in the background. This keeps cold loads fast by deferring the expensive per-task history fetches to the stages you actually open.

```bash
# Restrict the "Available Members" table to people working in these stages
# (matched against each member's "stages"). Empty (default) shows all unassigned members.
# Useful to hide non-developers like managers (who sit in Analysis/UAT) from capacity tracking.
METRICS_AVAILABLE_MEMBER_STAGES_FILTER=["Development", "Validation"]

# Set to false to disable lazy loading and restore the previous eager behavior:
# one full fetch up front, stages rendered expanded, members table rendered synchronously.
METRICS_CURRENT_TASKS_LAZY_LOADING=true
```

#### Filtering on Current Tasks

The Current Tasks board shows a row of filter dropdowns — pick values across several and click **Apply** to narrow the board in a single request. Choose which fields are filterable (and the order they appear) with `METRICS_TASK_FILTER_FIELDS`:

```bash
# Ordered list of filter dropdowns on the Current Tasks page.
# Supported: priority, release, assignee, member_group, parent, stage, status, story_points, health
# Default (omit the variable to use this):
METRICS_TASK_FILTER_FIELDS=["health", "priority", "release", "assignee", "parent"]
```

Each dropdown lists the distinct values present for the current member group; filtering runs server-side and combines with AND. Filtering by **health** loads full task data for that one request (health needs the per-task history that lazy loading otherwise defers), so it costs the same as expanding every stage.

#### Release Column on Current Tasks

The Current Tasks table can show a "Release" column populated from a per-backend field. Set the field name for whichever tracker you use; set to empty to hide the column.

```bash
# JIRA: defaults to fixVersions; override to a custom field id if needed
METRICS_JIRA_RELEASE_FIELD=fixVersions

# Azure: defaults to System.IterationPath (renders the iteration leaf, e.g. "Sprint 12").
# Point to a custom field like Custom.Release for plain version strings (e.g. "2026.015").
METRICS_AZURE_RELEASE_FIELD=Custom.Release
```

Multi-value fields (e.g. JIRA `fixVersions` with two versions) and comma-separated string values (e.g. `"2026.015, 2026.016"` in a custom field) are split per release with whitespace trimmed, and stacked one per line in the column.

#### Task Sorting Configuration

Customize how tasks are sorted within each workflow stage. The criteria is a comma-separated
list applied left to right (first criterion is primary, the rest break ties):

```bash
# Default sorting criteria (applied to all stages unless overridden)
# Built-in criteria: priority, assignee, health, spent_time, story_points
# Use '-' prefix for descending order (e.g., "-health" for worst health first)
METRICS_DEFAULT_SORT_CRITERIA=-health,-spent_time

# Stage-specific sorting (overrides default for specific stages)
# Example: Sort "Ready for Dev" stage by priority first, then assignee
METRICS_STAGE_SORT_OVERRIDES='{"Ready for Dev": "priority,assignee,-health"}'
```

**Built-in sort criteria:**

- `priority` - Task priority (ascending: 1, 2, 3...)
- `assignee` - Assignee name (alphabetical, case-insensitive)
- `health` - Health status (ascending: GREEN → YELLOW → RED)
- `spent_time` - Time already spent on task
- `story_points` - Story point estimate (ascending: smallest first, unestimated last)

**Sort by any tracker field (no code changes):**
Any criterion that isn't built-in is treated as the **exact field reference name** on the
work item, fetched and ranked automatically. Nothing is hardcoded — point it at whatever
field your process uses:

```bash
# Azure: bugs on top, then by a custom "Priority Level" picklist, within each priority
METRICS_DEFAULT_SORT_CRITERIA=priority,System.WorkItemType,Custom.PriorityLevel

# Sort by title or id
METRICS_DEFAULT_SORT_CRITERIA=System.Title      # or: System.Id
```

- **Azure** uses reference names like `System.Title`, `System.Id`, `System.WorkItemType`,
  or a custom field `Custom.PriorityLevel`.
- **JIRA** uses field ids like `customfield_10050` (custom fields have opaque ids).

**Natural ordering:** field values are sorted naturally (alphanumeric), so numbers inside
text order by value, not by character:

- `1 - High` before `2 - Medium` before `11 - Low` (not `1, 11, 2`)
- Release versions `2026.022` before `2026.022.01` before `2026.023`; padding-independent
  (`2026.2` before `2026.10`)
- Comparison is case-insensitive; tasks missing a custom field sort to the bottom

**Sort direction:**

- No prefix = ascending (e.g., `priority` for 1, 2, 3)
- `-` prefix = descending (e.g., `-health` for RED, YELLOW, GREEN, or `-Custom.PriorityLevel`)

#### Pull Requests Page

The Pull Requests page (`/pull-requests/`) lists open PRs with per-reviewer approvals, two
review gates, and each PR's linked ticket (rows sorted by the same `METRICS_DEFAULT_SORT_CRITERIA`).
PRs come from your git host, selected automatically by `METRICS_TASK_TRACKER`:

```bash
# Azure tracker -> PRs from Azure Repos (reuses METRICS_AZURE_* + METRICS_PROJECT_KEYS).
# The PAT must include the "Code (Read)" scope.

# JIRA tracker -> PRs from Bitbucket Cloud:
METRICS_BITBUCKET_WORKSPACE=your-workspace
METRICS_BITBUCKET_USERNAME=your-bitbucket-username
METRICS_BITBUCKET_APP_PASSWORD=your-app-password     # scope: Pull requests: Read
METRICS_BITBUCKET_REPOSITORIES='["repo-one", "repo-two"]'
```

Approvals are split into **Main** and **Additional** columns by reviewer `level` (from
`METRICS_MEMBERS`), and each reviewer chip shows the Azure vote state (`✓` approved,
`✓~` approved with suggestions, `⏳` waiting for author, `✗` rejected):

```bash
# Levels shown in the Main column; everyone else lands in Additional
METRICS_PR_MAIN_REVIEWER_LEVELS='["lead", "arch"]'

# "Internal gate" passes once this many distinct Additional reviewers approve
METRICS_PR_MIN_DEVELOPER_APPROVALS=2
```

- The **Required gate** uses Azure's branch-policy required reviewers (`is_required`) — no config; shows `—` when a PR has no required reviewers.
- The sidebar member-group tabs filter the list by the **PR author's** group. Bot/CI accounts only appear if you add them to `METRICS_MEMBERS`.
- An **Author** dropdown above the table further narrows the list to one person's PRs (author only, not reviewers).
- A page-top **PR Activity by Person** table rolls up PRs created, approved, and changes-requested per person.

#### Default Values

Configure fallback values when data is missing:

```bash
METRICS_DEFAULT_STORY_POINTS_VALUE_WHEN_MISSING=3
METRICS_DEFAULT_SENIORITY_LEVEL_WHEN_MISSING=middle
METRICS_DEFAULT_HEALTH_STATUS_WHEN_MISSING=GREEN
METRICS_MEMBER_GROUP_WHEN_MISSING="Unassigned"
```

## Troubleshooting

### Common Issues

#### Configuration Problems

**Error: JIRA connection failed**

- Verify `METRICS_JIRA_SERVER_URL` is correct (include https://)
- For Jira Cloud/basic auth, check `METRICS_JIRA_EMAIL` matches your JIRA account
- For Jira Server/Data Center PAT auth, set `METRICS_JIRA_AUTH_MODE=server_pat`
- Ensure `METRICS_JIRA_API_TOKEN` is valid and has proper permissions
- If SSL verification fails on a corporate network, prefer `METRICS_JIRA_CA_BUNDLE` over disabling verification
- Test connection: `python manage.py check`

**Error: Story points not showing**

- Find your custom field ID in JIRA → Settings → Issues → Custom Fields → Story Points → View (ID in URL)
- Update `METRICS_STORY_POINT_CUSTOM_FIELD_ID=customfield_XXXXX`

**Error: Azure DevOps connection issues**

- Ensure your PAT has "Work Items (Read)" permissions
- Verify `METRICS_AZURE_ORGANIZATION_URL` format: `https://dev.azure.com/your-org`
- Check `METRICS_AZURE_PROJECT` matches exact project name (case-sensitive)

#### Data Issues

**No tasks appearing**

- Check `METRICS_PROJECT_KEYS` includes your project(s)
- Verify `METRICS_GLOBAL_TASK_TYPES_FILTER` includes relevant task types
- Review status code mappings match your workflow

**Velocity calculations seem wrong**

- Verify team member levels in `METRICS_MEMBERS`
- Check seniority multipliers in `METRICS_SENIORITY_LEVELS`
- Ensure `METRICS_STORY_POINTS_TO_IDEAL_HOURS_CONVERTION_RATIO` fits your team

**Team members not showing up**

- Add members to `METRICS_MEMBERS` with proper levels and groups
- Check member names match exactly (case-sensitive)
- Verify `METRICS_MEMBER_GROUP_WHEN_MISSING` is configured

#### Performance Issues

**Dashboard loading slowly**

- Reduce `METRICS_RECENTLY_FINISHED_TASKS_DAYS` for faster queries
- Consider using `METRICS_GLOBAL_TEAM_FILTER` to limit data scope
- Check your task tracker API rate limits
- Current Tasks loads per-stage on demand by default; if you previously set `METRICS_CURRENT_TASKS_LAZY_LOADING=false`, removing it (or setting `true`) restores the faster lazy loading
- Trim the "Available Members" table (and its 30-day workload fetch) with `METRICS_AVAILABLE_MEMBER_STAGES_FILTER` to exclude non-developers

**Memory issues**

- Increase server memory allocation
- Review `METRICS_GLOBAL_TASK_TYPES_FILTER` to exclude unnecessary task types

### Configuration Validation

After making changes, verify everything works:

```bash
python manage.py check
```

If issues persist, check Django logs for detailed error messages.

### Getting Help

- Review configuration examples in `.env.example`
- Check the [Architecture Overview](#architecture-overview) for technical details
- Verify all required environment variables are set

## Production Deployment

### Security Configuration

#### HTTP Basic Authentication

Protect your dashboard with username/password authentication:

```bash
METRICS_BASIC_AUTH_USERS='{"admin": "your-secure-password", "viewer": "another-password"}'
```

If not set, the dashboard will be publicly accessible.

#### Environment Security

- Set `DEBUG=False` in production
- `ALLOWED_HOSTS` defaults to loopback only (`127.0.0.1`, `localhost`, `[::1]`) so DNS-rebound pages cannot
  reach the dashboard; set it to your domain when serving under another hostname:
  `ALLOWED_HOSTS=your-domain.com,www.your-domain.com`
- Use strong, unique passwords for `METRICS_BASIC_AUTH_USERS`
- Store API tokens securely and rotate them regularly

### Windows Candidate Deployment

Production qualification of the embedded host is still tracked in MDB-2.
This is the single candidate entrypoint to validate, not a release approval.
Linux/container definitions remain deferred and unqualified.

1. **Prepare State And Static Assets**

   ```powershell
   & $reportingPython manage.py migrate
   & $reportingPython manage.py collectstatic --noinput
   & $reportingPython manage.py check --deploy
   ```

   This candidate uses committed vendor/editor bundles and ordinary static tags;
   its exported templates contain no compression nodes. Do not require a successful
   `manage.py compress` when there is nothing to compress. Reintroduce that step only
   for a candidate whose templates actually use compressor blocks. Keep any
   `check --deploy` warnings visible; a loopback HTTP check is not TLS/public-hosting qualification.
2. **Start The Owned Host**

   ```powershell
   $env:METRICS_DASHBOARD_PYTHON = $reportingPython
   .\scripts\local_start_backend.ps1 -Port 8000
   ```
3. **Stop The Same Instance**

   ```powershell
   .\scripts\local_stop_backend.ps1 -Port 8000
   ```

### Performance Optimization

- **Configure Caching**: The app uses Django's cache framework for task search results
- **Monitor Memory Usage**: Large datasets may require additional memory
- **API Rate Limits**: Be aware of JIRA/Azure DevOps API rate limits
- **Static File Serving**: Use a reverse proxy (nginx) for static files in production

### Environment Variables for Production

Essential production settings:

```bash
DEBUG=False
ALLOWED_HOSTS=your-domain.com,www.your-domain.com
METRICS_BASE_URL=https://your-domain.com
METRICS_BASIC_AUTH_USERS='{"admin": "secure-password"}'
```

## Architecture Overview

The application follows a **Modular Monolith** pattern with **Hexagonal Architecture** principles, providing deployment simplicity while maintaining clean architectural boundaries.

### Modular Monolith Structure

```
metrics/
├── tasks/          # Task management and tracking
├── velocity/       # Developer and team velocity calculations  
├── forecast/       # Task completion forecasting
├── ui_web/         # Web interface and data federation
└── metrics/        # Django project configuration
```

**Core Principles:**

- **Module Independence**: Each module is self-contained with its own domain logic
- **API-Only Communication**: Modules communicate exclusively through public APIs in `app/api/`
- **Hexagonal Architecture**: Clean separation between domain logic and external concerns
- **Federation Gateway**: UI module orchestrates data from other modules

### Module Communication Pattern

Modules communicate through the **API Repository Pattern**, ensuring loose coupling:

```python
# forecast/out/tasks_api_repository.py
class TasksApiRepository(TaskRepository):
    def __init__(self, task_search_api):
        self._task_search_api = task_search_api

    async def search(self, criteria) -> List[Task]:
        return await self._task_search_api.search(criteria)
```

### Dependency Injection

The application uses a simple, manual dependency injection (DI) pattern. Each module defines a `Container` class (e.g., `TasksContainer`) that is responsible for instantiating and wiring together the services within that module. A singleton instance of the container is created and imported by other modules to consume its public APIs, which are exposed as properties on the container.

This approach avoids complex DI frameworks and makes the dependency graph explicit and easy to trace.

### Data Flow Architecture

The **FederatedDataFetcher** orchestrates concurrent data collection for `views`:

```python
tasks = await (
    FederatedDataFetcher
    .for_(lambda: self._get_all_tasks())
    .with_foreach_populator(self.forecast_api.populate_estimations)
    .with_result_post_processor(self._sort_tasks_by_health_status)
    .fetch()
)
```

### Frontend Architecture

The UI is a server-rendered application with no client-side framework or runtime bundler. A small
Node toolchain in `ui_web/frontend/` runs only during development to generate design tokens,
vendor pinned libraries and enforce the frontend quality gates:

- **Meridian design system**: DTCG design tokens built with Style Dictionary generate `theme.css`; `css/foundation/` provides the primitives and `css/shell/` plus `shell.js`/`command-palette.js` the app frame with sidebar, command palette and light/dark/system themes. `ui_web/static_assets.py` is the single ordered list of stylesheets and scripts. Every UI change follows the binding [frontend design requirements](openspec/docs/current-baseline/frontend-design-requirements.md).
- **HTMX**: The core of the UI's interactivity. HTMX is used to perform AJAX requests and update parts of a page directly from HTML, enabling a dynamic, single-page application feel.
- **Chart.js**: Powers all data visualizations; `DashboardCharts` maps every chart color to the active theme tokens.
- **Quality gates**: Stylelint, WCAG contrast checks over token pairs, and Playwright + axe-core browser QA across themes and viewports.

### Core Implementation Classes

#### Module Structure Pattern

Each module follows identical structure:

```
{module_name}/
├── app/
│   ├── api/                    # Public interfaces (ApiFor{Domain})
│   ├── domain/                 # Business logic
│   │   ├── model/             # Domain models and config
│   │   └── {domain}_service.py # Core business services
│   └── spi/                   # External dependencies
├── out/                       # External integrations
├── config_loader.py           # Module configuration
└── container.py              # DI container and module interface
```

#### Key Classes by Module

**Tasks Module**

- `TaskService`: Core task operations and business logic
- `ApiForTaskSearch`: Public interface for task queries
- `JiraTaskRepository` / `AzureTaskRepository`: External data access
- `TasksConfig`: Module configuration and settings

**Velocity Module**

- `VelocityService`: Orchestrates velocity calculations
- `ApiForVelocityCalculation`: Public interface for velocity metrics
- `UserVelocityCalculator`: Individual developer metrics (from sd-metrics-lib)
- `GeneralizedTeamVelocityCalculator`: Team-wide metrics (from sd-metrics-lib)

**Forecast Module**

- `ForecastService`: Business logic for forecasting algorithms
- `ApiForForecast`: Public interface for completion predictions
- `TaskEstimationCalculator`: Completion time predictions
- `CapacityPlanningService`: Resource allocation recommendations

**UI Web Module**

- `FederatedDataFetcher`: Core data orchestration across modules
- Component-based facades: `TeamVelocityFacade`, `TaskHealthFacade`
- Data classes: `ChartData`, `MemberGroupData`, `TaskHealthData`
- Convertors: Transform domain objects to UI-specific data structures

### Domain-Driven Design

Domain models use nested objects reflecting business concepts:

```python
@dataclass(slots=True)
class Task:
    id: str
    title: str
    assignment: Assignment
    time_tracking: TimeTracking
    system_metadata: SystemMetadata

@dataclass(slots=True)
class Assignment:
    assignee: Optional[User] = None
    team: Optional[Team] = None
```

### Integration with sd-metrics-lib

The application leverages **sd-metrics-lib** using the **Calculators + Sources** architecture:

1. Configure `TaskProvider` (JIRA/Azure via `JiraTaskProvider`, `AzureTaskProvider`)
2. Configure extractors (`StoryPointExtractor`, `WorklogExtractor`)
3. Provide to calculators (`UserVelocityCalculator`, `GeneralizedTeamVelocityCalculator`)

This ensures battle-tested metric calculations while maintaining clean architectural boundaries.

## Requirements

- Python 3.14.11 preferred for new Windows development environments; the runtime package minimum remains 3.13. See [version selection and qualification scope](docs/development/python-314-qualification.md).
- Node.js 26.13.1 for JQL and frontend tooling; see the [Node toolchain guide](docs/development/node-toolchain.md)
- JIRA or Azure DevOps access with API permissions
- Virtual environment (recommended)

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

Built with Django 6.0, sd-metrics-lib 7.1, and modern web standards for sustainable software development metrics.
