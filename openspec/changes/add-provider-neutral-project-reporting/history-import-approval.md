---
status: proposed
owner: project_management
created: 2026-12-08
docs_impact: none
human_docs: []
implemented_by: []
---

# MIG-11 / W4.IMPORT: history-only import approval

**Human checkpoint required.** This is one contract attachment, not another ledger.
`tasks.md` remains execution authority. No product implementation, manifest activation,
publication, real migration, donor execution or human acceptance is authorized here.
R2 triggers: public API, durable history, cross-repository provenance and recovery.
`docs_impact:none`: proposal/tests only; current human docs must not advertise this API.

## Outcome, choices and existing authority

One owned local workflow: preview an explicitly selected native source checkpoint,
apply its verified closure, list/get/item/read it, retry by the same command key,
and read/reconcile from a fresh target service after actual source-directory loss.
Original capture/result times, identities, paths, bytes and SHA-256 remain original.
**Every imported summary, including English, remains `historical_only`.**
Non-English requires a separately generated/currently accepted English baseline,
not translation, adoption, or a flag granting acceptance.

Current target: `app/api/capture_archive.py` exposes `CaptureArchiveService`;
`ApiForProjectManagement` uses real `OrmProjectRepository`. Storage has real Git,
objects, CAS `StageRepository.append_record`, quotas and safe paths.
`storage/repository.py:NAMESPACES` has **no history import namespace**.
No current `app/api/history_import.py` or `project_history` host exists.
`services/archive_reads.py` enumerates current captures/source chains;
`summary_journal_reads.py` and `report_sources.py` own accepted analysis/read material.
Do not pass old snapshots to `prepare/append_snapshot/finalize`, current source-chain
resolution, accepted summaries, report publication, or profile acceptance.

**Proposal choices, not previously approved truth:**

1. A trusted local operator supplies an explicit source-ID -> owned read-only native
   workspace root binding. This is custody of historical bytes, NOT a correspondence
   between old actor/principal/instance and current user/provider. No such mapping exists.
2. The destination must be an owned active Jira frozen-list stage with a complete
   existing current capture and all imported issue IDs in its fixed population.
   The selected current provider profile must still be enabled and match the stage.
   This first workflow deliberately rejects dynamic/HSD/uncaptured targets. Widening
   that destination set needs a separately approved oracle, not inferred HSD schemas.
3. Keep the donor's full chronological prefix through selected captures, even when
   only the last capture was selected. Evaluate source visibility at the inspected
   HEAD, not just the old selected commit. Hidden sources remain provenance-only.
   Destination current source binding is independently derived; source metadata
   never authorizes a GET, grants input access, or becomes a current source key.
4. Preview may persist an immutable plan in new PM-only ORM rows but writes no target
   Git/object bytes and no current Project/Stage revision. Import intent is durable,
   while Git publication is the success authority. No second runtime/operation engine.

## Authority matrix and rejecting hypotheses

| Owner / producer | Changed authority | Concrete consumer and rejecting check |
| --- | --- | --- |
| Proposed PM public API + `history_import/` reader | Exact source selection, closure, role and hashes | preview/apply/item/read_file; F1 + F2, not opaque byte access alone |
| Existing PM API/ORM + current frozen-list/profile/capture APIs | Owner, stage, revision, current target population/source fingerprint | preview/apply/query/replay; F2 drift, F3 foreign-owner family |
| Existing archive/ObjectStore/CAS SPI, new `history_imports` record | Atomic committed manifest with copied closure | fresh list/get/item/retry, F3 before/after commit and object-copy faults |
| Existing current archive readers, summary journal and report namespaces | Unchanged current authority | exact ORM/current tree + captured source-chain comparison in all successful imports |
| Proposed `project_history` trusted management command | User transport only, no authority override | F1 CLI uses real service and produces redacted envelope |
| Separate proposed manifest patch | 23 -> 26 features only after checkpoint | raw-byte hash guard, RFC6902 tests, exact node inventory |

Hypothesis: a same-key retry returns one verified historical receipt even without a
source, while neither a foreign owner nor changed source/target binding can create
current authority. Both a deny-everything implementation and a hash-only copier fail.
Gate profile: **governance** (approval/durable evidence), targeted reporting adaptation;
first focused check is the cheap future-API test selection in `tasks.md`.
No Jira/Grafana broad gate, browser or release claim is made by this proposal.

## Ten Given / When / Then examples

Prefix test names with `test_`; full parametrized node IDs are in the append proposal.
P = `project_management/tests/test_history_import_proposal.py`;
R = `project_management/tests/test_history_import_resilience_proposal.py`.

| ID / feature | Given / When / Then | Node suffix |
| --- | --- | --- |
| EXP-1 / F1 | Owned complete current target and selected source run-3; preview then apply/query; exact A/A+B/A+B+C prefix, report, old summary, times/hashes survive with no current changes. | P `owned_preview_apply_list_item_and_exact_originals` |
| EXP-2 / F1 | Old English or zh-CN summary and a real existing accepted target summary; import/read; original language/bytes stay historical, accepted target review is unchanged, only non-English is flagged for a new English baseline. | P `historical_language_never_adopts_current_summary` |
| EXP-3 / F2 | Valid preview; owner/stage/source HEAD/profile/plan hash/Project revision drifts; apply refuses before archive mutation or provider IO. | P `apply_refuses_drift_without_current_mutation` |
| EXP-4 / F2 | Wildcard capture, path source-ID, provenance principal used as source-ID, or absent capture; preview refuses with source/target untouched. | P `rejects_unbound_source_selection` |
| EXP-5 / F3 | Committed import; rename the actual synthetic source root and build a source-less service; list/get/item/read and same-key retry are target-only and byte-stable, changed key payload refuses. | P `fresh_service_reads_and_retries_after_actual_source_loss` |
| EXP-6 / F3 | A foreign owner requests list/get/item/read_file/retry; every consumer refuses, not merely the write endpoint. | P `all_retained_consumers_recheck_owner` |
| EXP-7 / F1 | Trusted CLI with real service; preview/apply/list/get/item; same public contract and redacted JSON, no supplied actor/URL/credentials. | P `cli_preview_apply_and_query_use_real_service` |
| EXP-8 / F2 | Valid native segmented Jira responses or missing/self/ordered/foreign segment / corrupt report artifact; reconstruct logical snapshots and copy all physical bytes, or refuse the entire closure. | R `segment_closure_is_logical_and_physical_not_just_manifest_hashes` |
| EXP-9 / F3 | Object-copy, pre-commit, or post-commit response fault; no partial success/current movement; recover original key, with source loss after commit, one receipt and no duplicate commit. | R `partial_archive_failure_and_lost_response_replay` |
| EXP-10 / F2 | Source later absence, changed target definition, target ref rollback, or lost copied object; old selected source cannot bypass visibility, target queries refuse rather than expose current evidence or repair history silently. | R `barriers_do_not_turn_retained_bytes_into_current_evidence` |

## Exact proposed public API / DTOs

Only public import: `project_management.app.api.history_import`.
All structured DTOs are frozen slotted dataclasses; tuples are immutable.
All JSON uses UTF-8, sorted keys, compact separators, `ensure_ascii=False`,
`allow_nan=False`; SHA-256 is lowercase 64 hex over these exact canonical bytes.
Original donor SHA-256 is over original bytes, never reserialized bytes.

```python
HistorySourceBinding(source_id: str, root: Path, source_workspace_id: str)
HistoryImportSelection(source_id: str, source_commit: str, capture_ids: tuple[str, ...])

HistoryImportService(project_api, archive, *, source_bindings=(), profile_registry)
preview(actor, project_id, stage_id, selection, *, expected_project_revision) -> HistoryImportPlan
apply(actor, project_id, stage_id, plan_id, *, expected_plan_hash, request_id, deadline_at) -> HistoryImportReceipt
list(actor, project_id, stage_id, *, limit=50, after=None) -> HistoryImportPage
get(actor, project_id, stage_id, import_id) -> HistoryImportReceipt
item(actor, project_id, stage_id, import_id, item_id) -> HistoricalItem
read_file(actor, project_id, stage_id, import_id, file_id) -> bytes
```

`HistoryImportPlan`: `schema_version=1`, `plan_id`, `plan_hash`, `actor_subject`,
`project_id`, `stage_id`, `project_revision`, `stage_definition_hash`,
`target_binding_hash`, `target_capture_id`, `target_archive_head`, `membership_hash`,
`source:HistoryImportSelection`, `source_head`, `source_root_identity_hash`,
`source_metadata_hashes`, `source_manifest_hashes`, `capture_times`,
`dependency_capture_ids`, `issue_ids`, `eligible_ids`, `rejected_ids`,
`files:tuple[HistoricalFile,...]`, `readable_sources:tuple[dict,...]`,
`summaries:tuple[dict,...]`, `english_baseline_required_issue_ids`,
`created_at`, `expires_at`, `can_import`, `verification='historical_only'`.
Times in plan/receipt are timezone-qualified ISO strings; deadline input is aware datetime.
Inventory row shapes retain donor `import_documents` fields; no principal remapping.
Plan expiry <=10 minutes; hash body excludes `plan_id/plan_hash`; `plan_id=sha256(body)`,
`plan_hash=sha256({**body, plan_id})`. Stored root identity binds physical source
archive/artifact root, metadata and HEAD, without exposing local paths in output.

`HistoricalFile`: `file_id`, `source_kind` (`git_blob|artifact`), `source_commit`
(null only for artifact), `source_path`, `sha256`, `size_bytes`, `content_type`,
`role` (`manifest|evidence|summary|provenance_only`), `issue_ids:tuple[str,...]`.
`file_id=sha256([source_kind, source_commit, source_path, sha256])`.
No caller path/metadata override; a file ID is usable only inside its owning import.

`HistoryImportReceipt`: `schema_version=1`, `import_id`, `request_id`, `plan_id`,
`plan_hash`, `project_id`, `stage_id`, `source`, `commit_id`, `parent_commit_id`,
`original_capture_times`, `imported_at`, `accepted_at`, `deadline_at`,
`verification='historical_only'`, `english_baseline_required_issue_ids`.
`import_id=sha256(["pm-history-import-v1", project_id, stage_id, request_id, plan_hash])`.
`HistoryImportPage(items:tuple[HistoryImportReceipt,...], next_cursor:str|None)`:
newest `(imported_at, import_id)` first, limit1..100, head/scope-bound opaque cursor.
`HistoricalItem`: project/stage/import/item IDs, `verification`, source workspace
and selected commit, `imported_at`, `sources`, `summaries`, `files`.
Each source has original `source_commit`, `source_ref`, `snapshot:dict`;
each summary has original `source_result_commit`, `source_path`, `body:dict`,
`verification='historical_only'`. Item sources ordered by original sequence.
For a fully visible single-item import, item `files` covers the entire original
closure (including bootstrap/workspace/capture/result manifests, raw materials and
report artifacts). `read_file` is an owned historical audit read, never a current
evidence capability. Source-hidden item content remains inaccessible; a receipt may
still report provenance-only inventory without exposing those bytes as item evidence.

## Host, persistence and refusal semantics

Proposed `management/commands/project_history.py:Command(history_service=None)`;
default composition uses PM container, existing archive configuration and explicit
trusted source bindings, never environment discovery of old data.
Actor is existing `ProjectActor('local_operator')`. Commands/flags exactly as EXP-7;
also `read-file --import-id --file-id` emits base64 inside the same JSON envelope.
Output `{schema_version:1,result,error}`; no actor, principal, credential, source path,
metadata, endpoint or adoption flags. Host sets original apply deadline <=120 seconds.
No HTTP/Web UI in this bounded workflow; mounting one triggers auth/CSRF + browser gates.

New ORM `ProjectHistoryImportPlan` stores immutable owned plan and binding;
`ProjectHistoryImportCommand` stores exact request digest, original acceptance/deadline,
and committed reconciliation pointer. Request key unique per project/stage/owner.
The canonical command digest binds actor/project/stage/plan/hash, not a retried
caller timeout. A retry never extends the original deadline or creates a new budget.
Current Project revision is observed/CAS checked, not bumped by historical content.
No existing approved fixture/profile/oracle changes. No ORM current summary adoption.

Copy exact objects through existing ObjectStore into the existing stage object root.
Use bounded intent under existing stage runtime; publish one canonical manifest under
`history_imports/<import_id>/manifest.json` via existing `append_record` expected-head
CAS and record fingerprint. Add that exact namespace, not a parallel Git archive.
Preserve old capture sequence and metadata inside the manifest/copies, never mutate them.
Target original current paths remain unchanged; target Git HEAD may advance for import.

Pre-commit copy failure: no visible receipt/list entry/current pointer; unreachable
content-addressed bytes may remain for owned retry/cleanup (not a destructive rollback).
Post-commit response loss: verify manifest + all copied objects at original commit,
reconcile target-only, return same receipt/commit/key even after preview expiry/source
loss; no new source reader/provider/model/installation boot or second append.
First check current owner on EVERY operation including replay. An archived target is
readable by owner but refuses new apply. Do not fetch a missing source object on a read.
Retained reads recheck target binding/visibility; provenance is not provider permission.
Corrupt/rolled-back target must refuse, never reconstruct a success from an ORM pointer.

Stable `ProjectError.code` proposal:
`PROJECT_NOT_FOUND` foreign owner; `IMPORT_SOURCE_INVALID` unknown/wildcard/path/
workspace selection, closure/hash/segment/object corruption or missing original;
`IMPORT_SOURCE_UNAUTHORIZED` population/visibility/current-source mismatch on reads;
`IMPORT_PLAN_CHANGED` revision/stage/profile/source-head/root/metadata/frontier/hash drift;
`IMPORT_PLAN_EXPIRED` first apply after expiry;
`IMPORT_CONFLICT` reused request key with different digest;
`IMPORT_NOT_FOUND` no committed import; `IMPORT_STORAGE_UNAVAILABLE` copy/commit IO fault;
`IMPORT_LIMIT` invalid/exhausted bounded closure/query budget.
No current baseline or source bytes may move on refusal. A read may not silently
drop an invalid file, summary, predecessor, or retained reference and claim success.

## Frozen source closure and intentional differences

Source authority is fixed **3d06b7a4a25434ee2fa133c9b4bef5f9c7c1366d**,
read only using `git --git-dir=D:/AIGC/input-f-source-20261208.git show SHA:path`.
`evidence/history-import-source-closure.json` records actual Git blob IDs and cut set.
These are Git SHA-1 object names (`sha1("blob "+len+"\\0"+raw)`), **not SHA-256**.
No `.local`, snapshot, credentials, actual histories or donor import/execution read.
The private source archive is evidence, not a runtime dependency.

| Source family | Retained semantics / target mapping |
| --- | --- |
| `adapters/history_import{,_read}`, `domain/history_import/import_documents/import_validation` | bounded inventory, ancestral selected commit, complete prefix, source change checks, exact metadata/file ownership -> PM reader/DTO/preview |
| `storage/versioning/source_headers/source_projection/visibility`, capture validation | sequence/previous capture, source markers, optional verified headers, current-source barriers -> historical projection only |
| `history_summary`, evidence/snapshot domains | old candidate shape and evidence binding, policy/input/generation-time identity -> read-only historical summary, no current validator widening |
| `jira_snapshot/jira_codec/jira_evidence`, `model_inputs` | logical snapshot + every physical segment; segment order/self/foreign/missing/hash rejection; model-input segment closure -> copied target objects |
| `report_links`, result manifests | linked report capture/summary commits, artifact bytes, raw model inputs/policy and accepted-decision consistency -> retained provenance, not publication |
| `services/history_import{,_queries,_reads,_recovery}`, `storage/import_archive` | owned plan, immutable intent, one committed manifest, target-only fresh reads/reconciliation -> PM API/ORM/CAS, no RunService |
| installation/workspace/runtime/backup/resource services | **do not port** second deployment, owner bootstrap, operation scheduler, token ledger, backup scheduler; adapt owner to PM, storage quotas/deadlines to existing archive, recovery to same immutable command |

Static closure inventory stops at explicitly listed boundaries, not at convenient
names. `domain/delta`, Jira comparison/consistency, capture supersession, denial,
capture reads, path safety and workspace DTO validation are **semantic dependencies**,
not permission to omit their checks: validate any such retained reference transitively
or fail closed with unsupported-format refusal before writes.
Supported deployment registration is intentionally NOT required for a native source
read: source bootstrap/workspace metadata are verified original provenance, not an
imported installation/current owner. Source roots are explicitly injected custody.
Target protection/restore, install rollback, remotes, publication remain W7 scopes.
Rollback here means failed-import atomicity and refusing missing committed history.

Extra mandatory focused implementation obligations discovered during source reading:
linked report/reference cycles and wrong run/capture; source header/identity/delta/
supersession mismatch; comparison proof reconstruction; segmented model-input boundaries;
visibility removal/denial/reentry; source identity/path replacement mid-copy;
duplicate requests/CAS races; query cursor/size/deadline bounds; no unexpected namespace.
They belong in I2/I3 below. The 33 executable proposal nodes are not a claim that every
donor variant already has an executable target fixture. Missing such proof blocks
claiming full donor-format parity; unsupported variants must fail explicitly.

## Allowed paths and finite implementation budget

This authoring packet only adds this attachment, append patch, evidence JSON, new
`project_management/tests/*history_import*proposal*.py`, new source/qualification
support, and edits the **original** tasks frontier/evidence. No active feature list,
approved C/D/E/SUMMARY support, profile, boundary config or exception edits.

After human approval, proposed implementation allowlist:
`project_management/app/api/history_import.py`, `app/domain/history_import*.py`,
`history_import/*.py`, `models_history_import.py`, model registration + one migration,
`out/history_import*.py`, `container.py`, `management/commands/project_history.py`,
existing `storage/repository.py`, archive read/admission/path/object owners only for
proved integration gaps; new owner tests. No provider, AI Base, profile or UI changes.
Any boundary-gate registration need must be demonstrated and separately approved;
this packet grants no exception/allowlist edit.

At most **three** increments, then one finite replan if any mandatory proof is open:

1. **I1/F1:** real native inventory, immutable preview, complete happy workflow + CLI,
   real target current-data separation. Verify F1 and unchanged owner fixture baseline.
2. **I2/F2:** complete closure/segmented/visibility/drift refusal class and discovered
   semantic dependency validators; F2 + focused positive/negative format fixtures.
3. **I3/F3:** partial-copy/CAS failure, lost response/source loss, target-only replay/
   reads, query family authorization, default host composition, quotas/deadlines.
   F3 + all approved F nodes strict, targeted affected owners and isolated Django check.

Do not split into indefinite "preview only" or "bytes accessor" slices. Whole bounded
workflow closure requires all three, remaining format obligations explicitly resolved,
and human acceptance. It is not whole reporting/W7/release closure.

## Manifest succession, validation and checkpoint

`history-import-feature-append.json` is a separate RFC6902 array; **do not apply now**.
Before applying, human/tool must compare raw `feature_list.json` bytes:
SHA-256 `327b4a199535d32f8d0170a5962406267f331934b60aa9139c7da4afc0b5ccb5`,
exactly23 features, last `INPUT-E-6`. No newline/BOM/canonical normalization before
this hash. RFC6902 cannot test an external file hash, so this is a mandatory external
precondition plus the patch's change/last-ID tests. On mismatch rebase/reapprove,
never regenerate against an unseen manifest. Append F1/F2/F3 to26; preserve all23.

Actual commands/JUnit/Jobs and failures are recorded in original `tasks.md`.
New future imports are inside tests and precede expensive Git/capture preparation.
Real ORM/list setup runs before admission. The explicitly selected `project_management/tests/history_import_authoring_qualification.py`
checks fixed source JSON schemas/blob IDs and the pre-append manifest without executing
source Python. This non-`test_*` helper is **proposal-only authoring qualification**,
not a durable regression or importer acceptance. It requires the documented local
bare source archive and intentionally fails if that archive or the exact23-feature
raw-hash precondition is absent. After an approved append it is historical evidence,
not a post-append gate; do not skip/xfail it or weaken its approval guard.
Normal discovery retains only the unchanged real shared-target regression in
`test_history_import_fixture_qualification.py`, with no local donor archive dependency.
Earlier commands/results in `tasks.md` retain their original paths as historical receipts.
Explicit pre-append invocation (unique evidence leaf; selected runtime and owned Job):

```powershell
& D:\AIGC\d12-1202\venv-r2\Scripts\python.exe -I -B scripts\validation\run_owned_report_tests.py --python D:\AIGC\d12-1202\venv-r2\Scripts\python.exe --artifacts D:\AIGC\history-import-proposal-20261208\authoring-separated --timeout 300 -- project_management/tests/history_import_authoring_qualification.py -q --tb=short -p no:cacheprovider -o asyncio_default_fixture_loop_scope=function --junitxml=D:\AIGC\history-import-proposal-20261208\authoring-separated\junit.xml
```
The native fixture deliberately uses no donor installation/Runtime/RunService.
Current target fixture uses real PM API/ORM/list/provider adapter/archive Git with only
external synthetic HTTP. Fault tests replace ObjectStore/append SPI, not importer logic.

Rejected proof: collection-only, generic broad pytest, accessor-only byte tests,
source reader mocked into success, historical-green D/E/SUMMARY suites, source metadata
as live permission, xfail counted as feature completion, syntax-only source validation.
Current-tree comparison discriminates accidental capture/accepted/publication writes.
EXP-2 seeds a real accepted target summary through the public analysis service and
archive, with only external task-run SPI scripted; its verified review must remain
identical. Nonempty editorial publication is not exercised: any import integration
with report selection/publication triggers that additional real-storage regression.
Host default wiring still needs I3 proof.
No browser, live provider, real donor history, real migration, Grafana or release gates ran.

Human decisions needed: approve exact F1-F3 oracle/support bytes and raw-hash guarded
append; approve custody-only source binding/current Jira frozen-target restriction;
approve proposed DTO/error/CLI/persistence/replay semantics and three-increment budget.
Then apply only the approved append, freeze this oracle, execute I1-I3. Until then:
**proposal-only, not product PASS and not authorization to migrate data.**
