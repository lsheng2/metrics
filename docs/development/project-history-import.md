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
Raw report/model-input/response files shared by several items are readable only when
all their item owners are visible. Unattributed files conservatively belong to the
whole import; `provenance_only` is never an access grant. The item file list uses the
same rule as read-file, rather than advertising inaccessible mixed-item bytes.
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

## Recovery and original budgets

After a committed import, a fresh service can read and replay from verified target
copies even when the source is gone or the original plan/command has expired. Replay
returns the original receipt; it does not extend the acceptance time or deadline.
Owner and current target binding checks still apply to every read and retry.

An interrupted object copy or precommit write cannot publish a partial import.
A lost postcommit response reconciles against the committed manifest, not a second
publication. Concurrent requests use the winning command's original budget and
archive CAS; transient storage contention may require retry with the original key.
An uncommitted expired command cannot acquire a new budget by retrying.

## Current supported format and qualification boundary

The reader supports the plain complete chronological capture prefix, source markers, exact
snapshot/fields bytes, baseline English/zh-CN historical summaries, original singleton
baseline model inputs and policy, accepted-decision/report references within the same result,
and report artifacts. A selected later capture includes all earlier captures. Native
hashes are checked against original bytes, never fabricated by reserializing originals.
Comment projections match their raw records using native key/accountId/name precedence.
Native workspace DTO support is restricted to dynamic JQL metadata with an empty filter
map; other source/membership definitions or additional reference fields refuse. This
is a source-format restriction, not permission to query that JQL.
Native workspace identity hashes exclude the schema tag. A schema-tagged hash is
invalid; test setup does not define an additional source format.

Model input retains the native `AnalysisInput.document()` shape, including `batch_id`.
Each accepted summary requires exactly one matching ticket for that issue's first
complete capture, with `previous_summary=None`. The reader independently reconstructs
its baseline changes, native change IDs/order, current facts, coverage and source
version from the closed source. Every input evidence reference and value must match
the resulting field/scalar/comment observations; summary evidence must belong to
that verified set. Matching enclosing hashes alone do not establish these bindings.
Empty, duplicate, foreign or extra tickets are not a compatibility format.

`jira-snapshot-refs-v1` can reconstruct snapshots from same-run detail/comment response
envelopes, including `jira-json-segments-v1`. Every referenced part must be in the owning
manifest, in exact contiguous order, with the expected base64 bytes, length and SHA-256.
Envelope origin, instance, principal, capture binding, payload hash and logical source
hash are checked independently. Unused parts refuse. Original descriptors, envelopes
and parts are copied unchanged; item reads reconstruct only from target-owned copies.

The full source HEAD capture history is validated even for an old selection. Later
absence hides old item bytes. Reentry, removed comments, changed comment visibility
or access-loss coverage refuse the import: this workflow does not rebuild projection
anchors. Complete collection counts must match retained records.

Unsupported native forms **refuse the entire import before publication**:

| Family | Current boundary |
| --- | --- |
| Response payloads | `jira-response-payload-v1`, search-response projections and nonempty history/attachment references are not admitted. |
| Model input / policy | Segmented, multi-ticket, multi-capture baseline and nonbaseline inputs refuse, as do previous summaries or mismatched delta/evidence. Policy support is the closed `schema_version`/`output_language`/`prompt_version` form; additional policy references and unconsumed result materials refuse. |
| Capture lineage | Source headers, deltas, comparison proofs, supersession/archive-commit references, partial/pending/denial and reentry formats refuse. |
| Result lineage | Linked reports (including cycles or wrong-run/capture links), cross-result summaries, non-baseline decisions and projection anchors refuse. Only verified same-result references are admitted. |

This intentionally limited parser is not full donor-format parity. A source which
uses an unsupported form needs a separately qualified verifier, not stripped references
or fabricated native hashes. Binary attachments and new provider destinations are not
implicitly admitted. Bound source-root replacement during copying refuses publication;
unreachable already-copied content-addressed objects can remain.

Source-valid synthetic qualification covers the approved 33 workflow/closure/recovery
nodes and 12 source-bound owner checks, using genuine singleton baseline inputs.
The original independent review and its P1 finding follow-up are closed. Earlier
empty-ticket fixture results remain historical evidence only. This qualification is
not full donor parity, real provider/model qualification, human acceptance or permission
to migrate user data.
The [approved contract](../../openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/history-import-approval.md)
records rationale; the [original task ledger](../../openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/tasks.md)
records current evidence and remaining obligations.
