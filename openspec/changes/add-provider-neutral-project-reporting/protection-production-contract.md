# P: production ownership, catalog closure and source loss

Implemented and scoped technically qualified. This refines P1–P7; no installation/all-W7
closure or actual runtime activation is implied. Baseline statements below describe proposal-time gaps.
Current operations and limitations are documented in `docs/operations/project-protection.md`;
`tasks.md` binds the final review and shared raw-read budget repair.
No donor code, existing receiver contract or approved G/H oracle is changed.

## 1. Feasible missing production seam, explicitly inside P.I1

Existing evidence: `ai_host.receiver_binding.guarded_runtime` acquires
`receiver-binding.lock` before initialization; ordinary and local runtime owners
use it. `authorize_receiver_transition` + actual guarded exit writes
`safe_transition` only after final inventory and confirmed flushed stop.
`receiver_maintenance drain` supplies the existing prior-catalogue drain path.
There is currently **no non-starting protection context**. Do not pretend
`OwnedStoppedFixture`, lockfile existence or a supplied StopResult is one.

Implement `ai_host/protection.py::build_default_protection_service(*, mode)`
and `StoppedProtectionSource.acquire(actor, project_id, deadline_at)`:

1. The default-disabled setting `METRICS_PROJECT_PROTECTION_ENABLED=False` gates
   every command, including preview. Windows trusted-local only, actor is exactly
   `ProjectActor('local_operator')`, matching existing local project commands.
   No username/actor flag, Basic-Auth secret lookup or owner-subject remapping.
   Other-owned projects are outside this first production slice.
2. Explicit `METRICS_PROJECT_PROTECTION_CONTROL_ROOT` is an independent absolute,
   local, protected directory; no default, discovery, code-origin or environment
   traversal. Require current token SID ownership, protected noninherited ACL
   permitting only that SID/System/admins, no reparse/aliases and handle identity
   pinning. Parent/directory handles stay held without delete sharing during IO.
   Minimal implementation is a PM-local Windows protected-receipt adapter,
   following already qualified same-handle/ACL rules (not importing private
   `bug_metrics.provider_connections.windows_files` or credential contents).
   Existing attachment NativeLeaf is precedent, not a directory-ownership API.
3. Source mode lazily resolves current `DATABASES['default']` SQLite file,
   `archive_config_from_settings`, `build_project_api`, and
   `Path(METRICS_STATE_DIR)/'ai-base'`; no `MetricsHost()` or runtime initialization.
   Acquire the existing receiver-binding lock nonblocking and retain its handle
   for the **entire** snapshot. Under that capability, validate binding root hash,
   generation/epoch, profile/receiver identity and `safe_transition`; recheck the
   exact raw binding before/after. Missing/unbound/dirty state refuses, never auto
   enrolls or fabricates prior identity. Existing normal same-config restarts and
   local task commands must conflict on this same lock before recovery.
   Source identity uses required `METRICS_PROJECT_PROTECTION_SOURCE_COMMIT`
   (full SHA, checked against the owned checkout HEAD), admitted runtime artifact
   version, and exact current G4 package profile digest. Receiver digest comes
   from the held prior binding, not fabricated current credentials. No model key
   is read to fingerprint a backup; this does not authorize a receiver change.
4. Then enter the selected Django SQLite connection with `busy_timeout=0` and
   `transaction.atomic`; acquire its write fence by the existing no-change
   `Project ... UPDATE revision=F('revision')` before any archive lock. This has
   the required SQLite reserved-writer effect of BEGIN IMMEDIATE without mixing
   a second raw transaction manager with ORM savepoints. Validate owned Project
   and stable revision/all 19-family rows; THEN acquire
   archive root + sorted stage locks (nonblocking). Never root -> DB. Keep the
   selected SQLite snapshot and archive locks through source-after verification.
   Independent G/H local commands cannot write Project while held; archive-only
   writers cannot append. Snapshot rows use this same captured connection, not an
   unrelated read transaction. Restore prior busy timeout on reverse-order release.
   Source mode requires a file-backed SQLite database; the injected PM ingredient
   tests may use the runner's owned in-memory SQLite through the same ORM fence.
   Q1 uses another actual connection to the same file for the competing writer.
   Internal owner seam is `project_management/storage/protection_snapshot.py`:
   `hold_snapshot(project_api, archive, actor, project_id, *, deadline_at)`,
   a context manager, not another engine. Under an independent DB write lock it
   must return `PROTECTION_BUSY` **before any archive lock acquisition**.
5. Existing stages may contain unfinished journals; preserve them as inactive bytes.
   Do not hold/model/provider IO, run inventory against old PIDs, pause another
   process or start runtime to get a receipt. Binding/state races refuse. Q1 must
   prove current guard contention and real two-connection SQLite/Project contention,
   plus archive-lock contention, not merely assert a lock-order event list.

`safe_transition` alone is historical evidence; the **currently retained receiver
lock**, validated binding generation and current DB/archive fences give exclusion.
For prior unbound stores, enrollment/drain provenance remains an external adoption
blocker. The local adapter is still implementable/testable with existing genuine
receiver guard + external runtime SPI double; no model/native process witness here.
P.I1 includes this adapter and default composition, not a later optional TODO.

## 2. Offline owner authority without source DB or secret recovery

Control layout: `CONTROL/owner.json`, `targets/<approval_hash>.json`,
`commands/<command_id>/request.json`, immutable outcome receipts. One retained
control lock serializes approval/command updates; finite receipts, not task engine.
`owner.json` binds schema1/current OS SID and control-root physical identity.
No installation list/daemon/automatic scanning. First source approval may
exclusively create this root; existing unknown contents refuse.
Preview never creates it. Owner record fields are exactly `schema_version:1`,
`kind:"metrics.project-protection.owner"`, `os_owner_sid:str`,
`control_root:str` (canonical absolute) and `control_root_identity:str`
(native volume/file identity). The actual held handle/DACL is revalidated, not
accepted from JSON. The control lock is outermost, before receiver -> DB -> archive;
other product writers do not acquire this control lock.

Backup target approval is created only while source Project ownership is proven.
It records project UUID, actor/SID, source-root identities/schema/profile digest,
target directory identity, purpose and preview hash. Immutable command request
binds that approval, original limits/deadline and source identity before any copy.
Durable verified outcome binds manifest hash and backup bytes. Persist the same
receipt at the target, but authority is the **configured protected control record**.
Protection control records are outside the source catalog/archive and capsule;
operators must retain them independently. This is not complete installation DR.

Offline verify/restore/status resolve only configured control root + current token
SID + exact recorded project/command/target capability. No original ORM query,
provider profile loader, source archive access or `MetricsHost` construction.
`--backup-command` is an identifier into this owner store, never arbitrary JSON.
Restore preview/approval bind that verified backup command and a different empty
target. Path/hash alone, a copied receipt from another control root, foreign SID,
missing approval or mismatched purpose refuse. No `--receipt FILE` admission path.

Threat/trust statement: this is trusted local same-owner operation; OS owner/admin
can tamper with their own protected records. Hashes establish integrity, not hostile
same-user authenticity. Lost control root, changed OS owner or only a loose backup
receipt => **PROTECTION_OWNER_UNAVAILABLE**. No automatic trust reconstruction.
Alternative retained for later explicit adoption: independently preserved protected
owner records plus a separately qualified SID/root transfer. Not part of P.

## 3. Exact public API, DTOs and default CLI

PM facade `project_management.app.api.protection` exports `build_protection_service`,
the DTOs below and `ProtectionError(code: str)`. Factory kwargs:
`project_api: object|None`, `archive: CaptureArchiveService|None`,
`identity: ProtectionIdentity|None`, `quiescence: object|None`,
`control_root: Path`, `owner_subject: str`. First four are None in offline mode;
they must never be dereferenced there. Only host composition selects source mode.
Tests may inject owner SPIs, but Q2 injects no service or protection factory.

All DTOs are frozen slots dataclasses; strings never contain credentials. Python
paths are canonical absolute `Path`, times aware UTC `datetime`, UUIDs canonical
lowercase strings, hashes lowercase SHA256 (source commit full Git hex).
Wire schema1 recursively encodes paths as strings, UTC as `YYYY-MM-DDTHH:MM:SS.ffffffZ`,
tuples as JSON arrays, optional values as null. Parsing rejects naive times,
bool-as-int, nonfinite values, relative paths and unknown fields.

| DTO | Exact fields / types |
| --- | --- |
| ProtectionLimits | `max_bytes:int`, `max_files:int`, `timeout_seconds:int`; positive, <=512MiB/10000/300 |
| ProtectionIdentity | `source_commit:str`, `runtime_version:str`, `profiles_sha256:str` |
| TargetPreview | `preview_hash:str`, `canonical_path:Path`, `purpose:Literal['backup','restore']`, `project_id:str`, `actor_subject:str`, `backup_command_id:str|None` |
| TargetApproval | same fields except `preview_hash` replaced by `approval_hash`; stable protected owner-store lookup is required |
| ProtectionReceipt | `command_id:str`, `request_hash:str`, `state:Literal['prepared','copying','copied','verified','partial','unknown','failed']`, `capsule_path:Path`, `manifest_sha256:str|None`, `deadline_at:datetime`, `error_code:str|None` |
| MetadataChange | `path:str`, `old_sha256:str`, `new_sha256:str` (relative archive metadata path) |
| RestoreReceipt | `command_id:str`, `state:Literal['verified_inactive','partial','unknown','failed']`, `root:Path`, `catalog_path:Path`, `archive_root:Path`, `manifest_sha256:str`, `activation_performed:Literal[False]`, `changed_metadata:tuple[MetadataChange,...]` |
| RetentionPreview | `delete_allowed:Literal[False]`, `candidates:tuple[str,...]`, `blockers:tuple[str,...]` |
| MaterialAudit | `state:Literal['verified_custody']`, `catalog_rows_sha256:str`, `member_sha256:dict[str,str]`, `current_authority:Literal[False]` |

`actor: ProjectActor`, `project_id: str` lead every service method:
`preview_target(*,path,purpose,backup_command_id=None)` -> TargetPreview;
`approve_target(*,preview,expected_hash)` -> TargetApproval;
`backup(*,command_id,approval,limits)` and `verify(*,receipt)` -> ProtectionReceipt;
`restore(*,command_id,receipt,approval,limits)` -> RestoreReceipt;
`status(*,command_id)` -> ProtectionReceipt|RestoreReceipt;
`retention_preview(*,receipt)` -> RetentionPreview;
`audit_restored_material(*,restore_command_id)` -> MaterialAudit.
`open_restored_catalog(actor, project_id, *, restore_command_id)` ->
`ContextManager[RestoreReceipt]` is the sole public retained-read scope entry.
Returned receipts passed back to methods are consistency references, never authority:
re-resolve protected command record and actor/SID before trusting any field.

Default command: **`ai_host/management/commands/project_protection.py`**.
No duplicate PM command and no cross-module private import. Additions to the
existing boundary map for new PM owner files require the normal boundary gate,
not a relaxed allow edge. Output `{schema_version:1,result,error}`, redacted errors.
Offline dispatch disables source-dependent Django system checks; explicit source
admission validates SQLite/schema only in source mode. It must not accidentally
create a replacement source database during normal command bootstrap.

| Action | Required flags (all include `--project UUID`) |
| --- | --- |
| preview | `--target ABS --purpose backup`; or `--purpose restore --backup-command UUID` |
| approve | preview flags + `--preview-hash SHA256` (recompute observation; persist approval) |
| backup | `--command-id UUID --approval-hash SHA256 --max-bytes N --max-files N --timeout-seconds N` |
| verify | `--backup-command UUID` |
| restore | `--backup-command UUID --command-id UUID --approval-hash SHA256` + all three limits |
| status | `--command-id UUID` |
| retention-preview | `--backup-command UUID` |

Preview/approve restore, verify, restore, status, retention-preview use offline
composition; source backup preview/approve and backup use source composition.
No default destination, actor, secret, receipt-path, runtime-start or remote flags.
Q2 uses exactly this CLI path, surviving both removed catalog and archive. The
control root's original deadline is not restarted by a new command process.

## 4. Exact catalog and permission closure

Copy **all columns**, including PKs, timestamps, revisions, binary workbook and
stored JSON text (no parse/re-serialize normalization). Emit dedicated SQLite PM
schema with full constraints and versioned model/schema fingerprint. No auth,
profile-secret, provider-scope or ai_host tables. All project IDs and every FK must
resolve within the selected closure; raw UUID cross-links in payloads receive
owner validators as well. Unknown model/field/schema fails, not silent omission.

| Model(s) | Exact selection and required populated producer |
| --- | --- |
| Project | `id=P AND owner_subject=actor`; real create_project |
| ProjectStage, ProjectAuditEvent | `project_id=P`, all stages/audit rows; add_stage/real command audits |
| ReportTemplate | `project_id=P`; template create/save |
| ReportTemplateRevisionRecord | `template_id IN selected templates`; all revisions |
| ReportTemplateCommand, ReportTemplateUsage, ReportTemplateUse | `project_id=P`; real create/save/use and usage accounting |
| ReportSeries | `project_id=P`; real create_series |
| ReportSeriesPolicyRevisionRecord | `series_id IN selected series`; all revisions |
| ReportSeriesCommand | `project_id=P`; real series command |
| ReportMeetingChange | `series_id IN selected series`; real skip/restore/change commands |
| ProjectFrozenList | `project_id=P`; D approve workbook/stage, retain original workbook bytes |
| ProjectInputGrant | `project_id=P`, **both linked_item and attachment kinds**, active/revoked |
| ProjectInputGrantRevision | `project_id=P`; reject a grant outside selected grants; all E/H grant/revoke commands |
| SummaryUse | `project_id=P`; reject a grant outside selected grants; G consent and revoke |
| SummaryUseRevision | `project_id=P`; reject a use outside selected uses; all consent history |
| ProjectHistoryImportPlan, ProjectHistoryImportCommand | `project_id=P`, stage/plan FKs local; real F preview/approve/import flow |

Exactly **19** concrete models. Attachment has no separate table; it uses the two
grant tables with `kind='attachment'`. Empty sibling projects/foreign rows must not
leak. Compare source/restored rows (not only row counts) and immutable archive bytes.
Mandatory populated-family qualifiers Q3 (D/E/G/H), Q4 (template use/series/meeting),
Q5 (F plan/command/originals) are named in the source-closure JSON. Each must use
the existing real public producer flow, not direct model inserts or dummy inactive
rows. These are implementation gates within P.I2, not optional follow-ups.

### Offline meanings are deliberately different

- Ordinary Project/capture/accepted-summary/report/template/history reads remain
  positive P1/Q2. Standard `DashboardScopeCatalog` with absent provider registry
  may mark ordinary stages unavailable; frozen-list descriptors may still resolve
  historical membership. Neither result grants live provider/model capability.
- G/H current reads retain `SupplementalInputService._authority_boundary` and
  `require_current_*`: revoked grants/use deny before profile checks; active grants
  with no admitted provider still deny `SOURCE_UNAVAILABLE`/`SOURCE_CHANGED`.
  `CaptureArchiveService.read_page` is also fenced for attachment binary pages.
  A read-only DB itself refusing the no-change Project write is **not** sufficient
  evidence of permission semantics. Q3 tests current permission on an owned writable
  scratch clone, with the real catalog and unavailable registry; no fake catalog.
- PM's new bounded `audit_restored_material` verifies catalog/FKs, object reachability,
  attachment attribution/index/admission and preserved original hashes under the
  approved custody context. It returns counts/hashes only, no content-read capability.
  It does not call normal `read_attachment` and suppress its denial, reconnect
  providers, mutate grants or resign history. Source loss cannot revive authority.
- Production default archive construction installs SupplementalInputService as
  current factory does. Never omit it to make old binary `read_page` work. Ordinary
  history may be readable while selected supplemental bodies remain denied.

## 5. Frozen qualification and finite increments

Q1: new host source guard vs ordinary/local guarded start; actual DB and archive
lock contention; release and no-start proof. SDK operation/stop doubles are allowed
only at the external SDK boundary and clearly not runtime qualification.
Q2: default enabled local CLI preview/approve/backup/verify -> close and remove source
catalog plus archive -> independent offline preview/approve/restore/status -> real
read-only destination PM consumers, no source connection/profile/runtime fallback.
Default-disabled and forged/missing owner records must reject. Same-owner OS
protected-receipt creation uses actual owned filesystem primitives, not a fake service.
Q3: genuine E capture/grant + G consent/revoke + H metadata/binary custody/revoke,
restore equal rows/bytes; audit-only proof and public current-read denial both required.
Q4/Q5 run separately with their actual producer oracles; no one giant fixture.
The default CLI and these new family fixtures have not executed past their
missing-future-import boundary during preparation. Their bodies specify mandatory
implementation qualification, not fresh G/H/host business proof.

I1: default host composition, protected approvals, correct fence order (P2/P4/Q1).
I2: complete catalog/archive capsule, physical rebind, ordinary positive and
populated-family closure (P1/P3/P6/Q3–Q5).
I3: source-loss default CLI, replay/failure/retention (P5/P7/Q2).
Each selector has its own owned <=300s Job/cleanup5; replan if a genuine fixture
cannot fit without weakening its assertions. Estimate remains 3–5 engineering days,
not a closure date. No missing default adapter/qualifier can be deferred past P.
Stop for inaccessible owner proof, lost control root, history rewriting, unsafe
native path capability or a scope exceeding these three increments.
MIG17/network/schedules/automatic deletion/installation restore remain unimplemented.

## 6. Retained-read authority amendment (2026-12-10, within P)

Read-only storage is a restriction, **not authorization**. `mode=ro`, `query_only`,
database name/path, a constructor, a prior restore return or arbitrary JSON cannot
select historical report/F behavior. This corrects a concrete authority gap, not
a new feature or permission to relax current G/H reads.

### Exact scope lifecycle

`service.open_restored_catalog(actor, project_id, *, restore_command_id)` SHALL:

1. Re-resolve current protected CONTROL/SID, actor/project, original command hash,
   `purpose=restore`, target approval and durable `verified_inactive` outcome.
   Reject partial/unknown/foreign/missing authority; never query the source DB,
   original archive or provider/credential configuration to reconstruct it.
2. Hold original control/target capabilities and pin the approved restored root,
   native catalog identity and archive identity. Validate retained material and
   physical rebind proof before enabling historical reads. Open an actual read-only
   SQLite connection and install it as the current default only for this context.
   An inner read-only connection to the same catalog (for example Q5's existing
   `catalog_connection`) is admissible only after its actual main database's native
   identity matches the held file. Matching URI text alone is insufficient.
3. Install a **private dynamic scope**, bound to actor, project, command, native
   catalog/archive identities and the retained capabilities. Every historical
   branch checks the live scope, actual current catalog and archive, and budget;
   direct `read_retained` calls cannot bypass this check. No public registration
   function, caller boolean, serialized capability or permanent path whitelist.
4. Yield the independently verified `RestoreReceipt`, not a new grant DTO.
   A fresh observation budget is at most the recorded restore limits
   (512MiB/10000 files/300s hard ceilings). Bound cumulative reads and checks;
   never change persisted command/receipt bytes or renew a mutation deadline.
5. Close the owned read connection/handles and reset the dynamic scope on normal
   exit and exceptions; restore the previous connection reference without opening
   its database. Escaped readers and copied dynamic contexts lose authority when
   the retained lease closes. They cannot regain it by reopening the same RO path.
6. Same-bound nested scopes borrow validated retained capabilities, recheck
   identity, and use the remaining outer budget; no deadline reset or duplicate
   owner acquisition. Inner exit/exception restores the outer scope. Different
   actor/project/catalog/archive bindings refuse without disturbing the outer.

No model, provider, mutation, activation or renewed grant authority is conveyed.
Normal writable-catalog/current-authority behavior remains unchanged. Without a
matching scope, RO report historical entry refuses with
`ReportSourceError('REPORT_SOURCE_CHANGED')`; F historical entry refuses with
`ProjectError('IMPORT_SOURCE_UNAUTHORIZED')`, before any attempted write.
Read-context owner mismatch uses `ProtectionError('PROTECTION_NOT_AUTHORIZED')`.
These must not be accidental SQLite read-only errors masquerading as permission.
Existing live F reads already admitted through their current owner/profile boundary
remain valid; this amendment controls the restoration/offline historical branch,
not an unrelated rewrite of the accepted F producer workflow.

### Producer/consumer propagation and initial restore

| Authority owner | Consumer requiring this exact validation |
| --- | --- |
| Protection service + CONTROL/NativeTree | Public scope entry and audit observation |
| Private live read scope | `ReportArchiveReads.read_report_material`, direct `ReportSourceReader.read_retained` and ordinary-only retained acceptance branch |
| Same private scope | F `retained.load`, `retained.listing`, `protection_read` and repository's read-only no-write ownership path |
| Existing current grants/use | Supplemental dependency/attachment/raw reads and model-use checks: unchanged, never bypassed by this scope |

Initial restore readback precedes durable `verified_inactive`, so it cannot call
the public completed-restore entry recursively or publish success first. Within
the already held original restore command/control/target capabilities, after full
copy/catalog/material verification, the restore owner enters the **same private
validator and scope installer** using those retained capabilities and its original
remaining mutation budget. This provisional scope is not constructible from a
request dict/boolean and cannot escape the owner call. Readback failure revokes
it and prevents success. Subsequent audit/readback uses the verified outcome path.
`protection_readback.restored_catalog` by itself supplies no custody authority.
Do not register authority in service construction or leave it active after restore.

### Amendment oracles and artifact roles

P1/Q2 use a real protected service scope with source DB/archive unavailable.
Q4 retains the separately approved pending-after-meetings ordering; its readers
enter this scope. Q5 wraps its existing RO catalog block in the real protection
scope. All existing business assertions remain unchanged. Q3 raw catalog equality
and **writable scratch current-permission denial** remain outside historical scope.

Mandatory inactive `QR1/QR2/QR3` qualifiers cover: arbitrary RO denial vs a real
restored-capsule positive, wrong actor/project/native catalog/archive, nested
exception restoration, exit revocation of borrowed readers, and F get/list/item/
file denial without scope. New tests xfail only at the missing method probe before
genuine producer setup. They are not new active47 rows or business PASS evidence.
The amendment receipt records input hashes, AST whitelist and qualifier mapping;
it is evidence, not another task ledger. Original source-closure and Q4 receipts
remain immutable. Actual scope lifetime/budget/native qualification is required
before PII closure; no source producer or Q4 rerun is implied by preparation.
