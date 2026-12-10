# Manual project protection — staged I1

## Current scope

Manual protection is **disabled by default**, Windows trusted-local only, and
limited to projects owned by `local_operator`. The implemented workflow is
explicit target preview/approval, a project-only SQLite/archive capsule, custody
verification, and protected command status. Nothing starts MetricsHost or the SDK.

This is not yet a restore or disaster-recovery release. Restore/rebind, ordinary
restored business readback, populated D/E/G/H and F families, and complete
source-loss CLI qualification remain P.I2/P.I3 gates. Retention and restore
commands refuse; no deletion, scheduler, remote transport or runtime activation
is available. A `verified` backup means the recorded capsule's catalog/foreign
keys, retained Git/object dependencies and inventory passed custody checks,
not that restored business behavior or current provider permission was proved.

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

## Capsule and staged verification

The schema fingerprint pins exactly the nineteen reviewed PM models, including
all selected raw columns, PK/FK values, timestamps, stored JSON text and workbook
bytes. Other projects/modules are not exported. Unknown schema/content and foreign
relations refuse. Selected project directories, loose Git objects/history,
original object payloads and unfinished evidence are retained; only explicitly
classified shared-root siblings and lock files are omitted.

The current Git validator admits the **loose-object format emitted by PM** (PM
disables automatic GC). Imported Git packs and unrecognized layouts refuse;
there is no hash-only fallback or implied format qualification. Empty directories,
including the empty-hooks directory, are inventoried as well as files.

Offline verify/status use CONTROL and the approved target, not original ORM,
archive, provider configuration or runtime. They do not bypass G/H current/raw-read
guards, revive revoked grants, or provide Save/Apply authority. Restore business
readback and the populated-family permission audit remain separate gates.

Ownership registration, 2026-12-10: the protection facade, two service files,
snapshot fence and capsule coordinator use the existing PM capture owner.
No allow edge or baseline allowance was added.

Contract history: [production refinement](../../openspec/changes/add-provider-neutral-project-reporting/protection-production-contract.md).
