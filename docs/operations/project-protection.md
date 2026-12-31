# Manual project protection — staged inactive restoration

## Current scope

Manual protection is **disabled by default**, Windows trusted-local only, and
limited to projects owned by `local_operator`. The implemented workflow is
explicit target preview/approval, a project-only SQLite/archive capsule, custody
verification, protected command status, inactive restore/audit and nondeleting
retention preview. The registered CLI uses the same protected services.
Nothing starts MetricsHost or the SDK.

This is not a complete disaster-recovery release. Ordinary and D/E/G/H/F restored
reads, including template/series/meeting histories, are qualified separately from
current permissions. There is no deletion, scheduler, remote transport or runtime
activation. Scope qualification is not installation-wide recovery or an adoption
approval.
A `verified` backup establishes custody. API `verified_inactive` additionally
requires restored public business reads, not current provider/model authority.

## Configuration and authority

Configure explicitly:

- `METRICS_PROJECT_PROTECTION_ENABLED`: defaults to `False`.
- `METRICS_PROJECT_PROTECTION_CONTROL_ROOT`: independent absolute local directory;
  no default or discovery. First approval can exclusively create it.
- `METRICS_PROJECT_PROTECTION_SOURCE_COMMIT`: full lowercase checkout HEAD SHA.
  Stale values refuse source composition. No source commit is required offline.

CONTROL must remain independently available. The current token SID must own its
protected, noninherited DACL, granting only that SID, System and administrators.
Creation retains the original `NtCreateFile(FILE_CREATE)` directory handle;
subsequent IO pins native directory and leaf identities. No path-based cleanup,
overwrite, hardlink/reparse admission or broad-parent ACL changes are performed.
CONTROL contains owner, target and finite command records, not an installation
registry or runtime journal. Losing it or changing SID returns
`PROTECTION_OWNER_UNAVAILABLE`; a loose target receipt cannot recreate authority.

Use an operator-provisioned, access-controlled **encrypted volume** for real
evidence. This code neither provides encryption nor certifies the volume.
PM source evidence can be sensitive. The capsule excludes installation/auth/session,
provider credential and SDK stores; it is not an installation backup.

## Manual workflow

After the existing receiver-maintenance process has genuinely established
`safe_transition`, use the same configured source instance:

```text
python manage.py project_protection preview --project UUID --target ABS --purpose backup
python manage.py project_protection approve --project UUID --target ABS --purpose backup --preview-hash SHA256
python manage.py project_protection backup --project UUID --command-id UUID --approval-hash SHA256 --max-bytes N --max-files N --timeout-seconds N
python manage.py project_protection verify --project UUID --backup-command UUID
python manage.py project_protection status --project UUID --command-id UUID
python manage.py project_protection preview --project UUID --target RESTORE_ABS --purpose restore --backup-command BACKUP_UUID
python manage.py project_protection approve --project UUID --target RESTORE_ABS --purpose restore --backup-command BACKUP_UUID --preview-hash SHA256
python manage.py project_protection restore --project UUID --backup-command BACKUP_UUID --command-id RESTORE_UUID --approval-hash SHA256 --max-bytes N --max-files N --timeout-seconds N
python manage.py project_protection retention-preview --project UUID --backup-command BACKUP_UUID
```

Preview creates nothing. Approval binds the observed target, actor, project,
source physical identities, schema and profiles. API receipts are consistency
references; each command resolves the protected owner record again.

An unbound or dirty receiver refuses backup. Do not reset/enroll a store to obtain
a convenient proof. Backup retains the ordinary/local-start receiver lock and
records its exact safe-transition generation/profile binding. Lock order is
CONTROL → receiver → selected Django SQLite no-change Project UPDATE →
archive root → sorted stages. SQLite uses bounded nonblocking admission and
restores the connection's previous busy timeout. No provider/model IO is made
under those locks.

Maximum bounds are 512 MiB, 10,000 files and 300 seconds. Metadata/copy IO and
terminal-receipt reservations consume the original bounds. There is no free-disk
admission heuristic. Same-command replay observes the original outcome without
source recapture, changed limits or a restarted copy deadline. Partial/unknown
evidence is retained, not overwritten or automatically retried.
After CONTROL can be reacquired, an abandoned prepared/copying backup is reported
as `unknown`, not as an active background task. Replay returns that original
uncertainty without recopying or extending its deadline. Verified lost-return
replay resolves the protected original outcome.

Backup preview/approval and backup use source composition. Verify, restore
preview/approval, restore, status and retention-preview use offline composition;
they do not run source-dependent Django system checks. Errors are redacted JSON
envelopes with nonzero integer command exits. There is no receipt-file, actor,
force, overwrite or delete flag.

Retention preview always returns `delete_allowed=False`, no deletion candidates,
and blockers explaining retained originals/unfinished evidence. It verifies the
owned capsule but cannot turn a backup receipt into deletion authority.

## Capsule and staged verification

The schema fingerprint pins exactly the nineteen reviewed PM models, including
all selected raw columns, PK/FK values, timestamps, stored JSON text and workbook
bytes. Other projects/modules are not exported. Unknown schema/content and foreign
relations refuse. Selected project directories, loose Git objects/history,
original object payloads and unfinished evidence are retained; only explicitly
classified shared-root siblings and lock files are omitted.

The validator admits loose objects and the `.pack/.idx/.rev`, packed refs and
server-info files produced by actual Git repacking. Existing bounded Git readers
validate object types/hashes, reachability and loose-ref precedence; there is no
new pack/delta codec. Packed sizes/counts are admitted before complete inspection,
and aggregate decompressed objects share each archive verification bound.
Unrecognized layouts still refuse; this is not a waiver of remaining format
qualification. Empty directories, including empty-hooks, are also inventoried.

Git for Windows uses an internal native short spelling where necessary for deep
capsule paths. Both the original directory and that reader address remain held
and their physical identities must match. This creates no alias and does not
permit user-supplied alias/reparse destinations.

## Inactive restore API

Use the same protected CONTROL and OS owner in offline composition. Obtain the
backup receipt by `status`, preview a **different empty target** with
`purpose='restore', backup_command_id=...`, approve its exact preview hash, then
call `restore(actor, project_id, command_id=..., receipt=..., approval=..., limits=...)`.
The original restore deadline/limits are persisted before copying.

Only copied `archive-root.json.canonical_root` and stage Git empty-hooks paths
change. Their original bytes live outside the archive under
`owner-transition/original/`; `owner-transition.json` and the restore receipt
record old/new hashes. Catalog columns, logical owner/root/project/stage identities,
commits, grants/use histories and F-import plan/source paths are not rewritten.

**SQLite `mode=ro` is not permission.** Historical report/F reads require the live
context returned by:

```python
with service.open_restored_catalog(actor, project_id, restore_command_id=command_id) as verified:
    # Actual readonly catalog is installed here. Use ordinary PM readers
    # with verified.archive_root; constructing a reader alone grants nothing.
    ...
```

Entry re-resolves CONTROL/current SID, the verified restore command, actor/project,
restore-purpose approval, and the recorded native target/catalog/archive identities.
CONTROL lock and native pins remain held throughout the block. An inner readonly
connection must resolve its **actual SQLite main file** to the same native catalog,
not merely advertise a matching settings filename. Foreign scope or byte-identical
replacement files refuse. Normal exit and exceptions revoke borrowed readers.
Same-bound nesting borrows the remaining observation budget, without changing
original mutation deadlines or command receipts.

Archive raw objects (including F original files) and metadata/sidecars read through
the archive file-read port share that budget with Git output. Each file read
reserves its held native file's actual bytes and one read before allocation; an
understated reference cannot authorize a larger read. Reads retain the approved
handle and verify its protected member hash. Failed IO/integrity checks do not
refund reservations, and constructing another reader or nesting the scope does
not reset them. Scoped mapped reads stay on the authorized thread; ordinary
unscoped read pools remain parallel. Byte/file exhaustion raises `PROTECTION_LIMIT_EXCEEDED`, never
empty or truncated content; native chunk reads also check the existing deadline.
F validates its full retained object closure on each read, so its debit can exceed
the size of the requested returned file. CONTROL revalidation and entry/exit
custody inventory retain their separate existing bounded checks; the observation
counter is not a measurement of all filesystem IO.

Initial restore readback uses the same private validator/installer under its held
original restore capabilities and remaining mutation budget, before publishing
verified success. There is no permanent registration, constructor side effect,
path whitelist or RO-only fallback.

Within this scope, ordinary historical material remains readable without
relabeling an unavailable source as current; live report-source admission stays
closed. F historical reads validate the retained owned plan, captured membership
and original bytes, never a recreated provider identity or donor path. Live
writable F admission is unchanged. Nonempty G/H dependencies acquire no exemption.

`audit_restored_material(..., restore_command_id=...)` revalidates custody and
returns hashes with `current_authority=False`. E/H audit invokes retained
admission/index/attribution validators and grant history, not a normal attachment
read with its permission failure suppressed. Current G/H reads remain unchanged;
their negative qualification uses an independent writable scratch catalog.

Offline verify/status use CONTROL and the approved target, not original ORM,
archive, provider configuration or runtime. API restore likewise works after both
source catalog and archive are physically unavailable. These operations do not
bypass G/H current/raw-read guards, revive revoked grants, or provide Save/Apply
authority. Lost CONTROL/SID still needs separate adoption.

Ownership registration, 2026-12-10: the facade delegates through the existing PM
container; readonly cross-consumer readback is root orchestration, while capture
owns restore/custody coordinators. Exact file registrations add no allow edge or
baseline allowance.

Contract history: [production refinement](../../openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/protection-production-contract.md).
