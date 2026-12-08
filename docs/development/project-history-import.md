# Owned historical audit imports

`project_management.app.api.history_import.HistoryImportService` imports a verified
historical closure into an existing stage archive. It does **not** create current
captures, adopt summaries, change a project revision, edit reports or publish them.
Every imported summary, including English, remains `historical_only`. A non-English
summary flags the issue as needing a separately generated and accepted English
baseline; neither translation nor import grants acceptance.

## Authority and storage

The target must be an owned active Jira frozen-list stage with a complete current
capture, an enabled matching profile and every imported issue in its fixed population.
Current PM source identity is checked independently of old workspace/principal metadata.
An explicit source binding grants custody of original bytes, not provider permission
or correspondence between an old actor and a current user.

Preview writes an immutable `ProjectHistoryImportPlan` row, not target archive bytes.
Apply persists `ProjectHistoryImportCommand` with the exact request digest and original
acceptance/deadline. It copies original bytes through the stage's existing ObjectStore
and publishes only `history_imports/<import_id>/manifest.json` under existing locks and
expected-head CAS. Publication, not an ORM pointer, is success authority. Original
capture times, raw byte hashes and source commit/path provenance are retained.

List/get/item/read-file recheck the owner and current target binding. They verify the
committed manifest and copied objects; they never fetch missing originals or repair
history from the source. A source-hidden item is not exposed as historical evidence.
Archived projects remain readable by their owner but cannot accept new imports.

## Trusted local command

Deployment settings must explicitly provide `METRICS_PROJECT_HISTORY_SOURCES`:

```python
METRICS_PROJECT_HISTORY_SOURCES = [
    {"source_id": "archive-a", "root": "/owned/read-only/workspace",
     "source_workspace_id": "workspace-a"},
]
```

Each root contains `archive/` (native Git repository with original bootstrap/workspace
metadata) and `artifacts/`. No directory scanning, source installation bootstrap,
provider/model calls or donor runtime execution occurs. The default composition uses
the normal PM archive configuration and current profile registry. Operators must
provision the new ORM migration through their separately authorized deployment process.

Commands use the existing `local_operator`; no actor override is accepted:

```text
project_history preview --project-id P --stage-id S --source-id archive-a --source-commit SHA --capture-id RUN --expected-project-revision N
project_history apply --project-id P --stage-id S --plan-id PLAN --plan-hash HASH --request-id KEY
project_history list --project-id P --stage-id S --limit 50
project_history get --project-id P --stage-id S --import-id IMPORT
project_history item --project-id P --stage-id S --import-id IMPORT --item-id ITEM
project_history read-file --project-id P --stage-id S --import-id IMPORT --file-id FILE
```

Use the normal Django management entry in an authorized deployment. Capture flags may
repeat. Preview expires within ten minutes; the command assigns apply an original
deadline of at most 120 seconds. Retry uses the same key and payload, never a new budget.
Responses use `{schema_version,result,error}`. CLI plan/item projections omit private
source metadata and paths; item includes safe file IDs for read-file. Read-file emits
the requested **original bytes as base64**, which may contain historical sensitive
material: treat the output as owned audit data, not a sanitized report.

## Current supported format and remaining qualification

F.I1 supports the plain complete chronological capture prefix, source markers, exact
snapshot/fields bytes, baseline English/zh-CN historical summaries, raw empty-ticket
model inputs and policy, accepted-decision/report references within the same result,
and report artifacts. A selected later capture includes all earlier captures. Native
hashes are checked against original bytes, never fabricated by reserializing originals.
Comment projections must match their raw records.

Unsupported native formats fail closed. Segmented Jira/model inputs, nonempty
history/attachment projections, populated model-input ticket references, delta,
comparison, source-header/supersession, partial captures, reentry and linked-result or
non-baseline summary closure require the F.I2 semantic verification work. This is not
full donor-format parity. Binary attachments and new provider destinations are not
implicitly admitted.

The immutable command/committed-manifest structure supports target-only reconciliation,
but F.I3 fault-injection, source-loss, concurrency, deadline and recovery qualification
remains separate. Do not equate F.I1 workflow evidence with F2/F3 completion, real
provider/model qualification, human acceptance or permission to migrate user data.
The [approved contract](../../openspec/changes/add-provider-neutral-project-reporting/history-import-approval.md)
records rationale; the [original task ledger](../../openspec/changes/add-provider-neutral-project-reporting/tasks.md)
records current evidence and remaining obligations.
