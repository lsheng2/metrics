# P: manual project protection

Status: implemented and scoped technically qualified; default operation remains disabled.
R2 trigger: durable recovery data and public API. Parent `tasks.md` binds execution and evidence.
The approved P1-P7 append is active in the 47-feature parent manifest; prior assertions remain frozen.
This is a contract delta, **not** old-format parity or W7 completion.
Baseline-gap descriptions and preparation results below are historical. Current operation,
ownership, limits and exclusions are in `docs/operations/project-protection.md`.
Parent pre-freeze corrections are normative in
[production composition and catalog closure](protection-production-contract.md).

## Demonstrated gap and smallest decision

Retained authority: `migration-catalog.md` MIG-16/17 and
`integration-execution.md` W7.DEPLOY/PROTECTION require lossless history,
explicit destination authority, bounded storage/actual IO failure and separate
activation. MIG-17 data remote remains conditional, not deleted.

At df13084, `windows_migration_rehearsal._copy_snapshot` actually verifies
source-before, destination and source-after inventories. Its new-copy/old-restore
protocol deliberately preserves obsolete owner material separately and rebinds
only physical metadata. It is a rehearsal-run protocol, not a project backup API.
`ai_host.receiver_enrollment` checks independent backup bytes, prior identity and
full StopResult before enrollment; it neither creates a product backup nor proves
PM database/report recovery. Neither boundary offers project-scoped target
approval, database closure, original-command backup receipts or business readback.
The proposed API and CLI paths do not exist (static inspection, no product import).

Decision under delegated planning authority: protect **one complete owned Project,
all its stages and PM relational state**, for offline business-read recovery only.
Do not export a stage alone: project templates, series, grants, history-import
commands and audit are shared dependencies. Do not copy the whole installation DB:
it contains unrelated owners/modules and potentially credential/session state.
The capsule contains a schema-qualified **project-only SQLite catalog**, not a
JSON-only archive export. Non-SQLite source is unsupported in this packet.
No runtime restart, signing-secret recovery or provider reconnection is promised.

## Authority matrix and first falsifier

| Owner / changed authority | Producer | Concrete consumer and rejecting check |
| --- | --- | --- |
| PM `app/api/protection.py` (proposed): actor/project/purpose/target approval | trusted-local CLI and `preview_target` | approve/backup/restore/status reject foreign actor, changed target/purpose (P2) |
| PM ORM catalog: complete project closure | existing PM APIs/models, protection SQLite export | `ApiForProjectManagement`, template reads and catalog equality (P1/P3) |
| PM archive: commits, objects, drafts, accepted summaries/history | `CaptureArchiveService`, report draft/publication APIs | actual capture/report/summary/publication reads and original-file bytes (P1/P3/P4) |
| SQLite/Project write fence THEN archive root/sorted stage locks | proposed non-starting host protection adapter plus existing owned drain | independent local writer contention, source drift and lock loss reject (P2/P4, Q1) |
| PM backup receipt: original command, limits, outcome | bounded synchronous service, no worker/daemon | CLI/status/replay reject changed request and incomplete/unknown promotion (P5) |
| Physical destination owner, never logical history | qualified new-copy physical rebind transition | independent public readers of restored catalog/archive; exact metadata allowlist (P1/P6) |
| Retention preview | inventory of proposed capsule and current immutable original proof | P7 returns no delete authority; source/unfinished bytes remain |
| Receiver identity | existing ai_host binding/enrollment/drain | unchanged; runtime adoption excluded, prior-receiver/secret inputs remain external gates |

Falsifiable hypothesis: a verified capsule, with original catalog/archive unavailable,
restores the same owned project, capture, accepted summary, saved draft, publication
history and original payload bytes through real PM readers, without granting current
provider/runtime authority. A ZIP/hash receipt alone cannot satisfy this hypothesis.
This positive applies to ordinary reporting. G/H current reads retain their existing
permission checks and may explicitly refuse offline; custody verification is separate.
Q2 must prove actual whole-source loss and default CLI composition, not just P1's
ordinary archive-reader check. Q3 must prove retained G/H bytes AND current-read denial.

First refinement check: changed proposal nodes only, explicitly deselecting the
unchanged ordinary producer proof; separate host/fileDB Q1/Q2 from PM Q3–Q5.
The original producer call-graph hashes justify p01 reuse, not new restore proof.
Future first RED is P1 with xfail
disabled; a missing API is the present boundary gap, not failed existing behavior.
Gate profile: **governance** (approval/export/recovery evidence); L0/L1 named
Windows profile, not unrelated Jira/Grafana sweeps. Proposal collection/xfail and
hygiene are preparation only, not the implementation governance gate.

## Exact protected closure

Version `metrics.project-protection/1` includes:

- All concrete `project_management` model tables at this schema revision, filtered
  transitively by the selected project: Project, ProjectStage, ProjectAuditEvent,
  ReportTemplate/RevisionRecord/Command/Usage/Use, ReportSeries/PolicyRevisionRecord/
  Command, ReportMeetingChange, ProjectFrozenList, ProjectInputGrant/Revision,
  SummaryUse/Revision, ProjectHistoryImportPlan/Command. Preserve PKs, FKs, revisions,
  timestamps, JSON payload strings and hashes; validate FK and semantic membership.
  Unknown model/table dependency fails closed until this inventory is reviewed.
  The exact 19-model filter/FK inventory and populated-producer qualification are
  in the production contract; a count of empty tables is not qualification.
- Full selected project tree beneath the approved archive root: every stage Git
  object/ref and validated configuration, raw ObjectStore payload, capture/accepted
  summary/publication history, draft revisions, command/recovery evidence,
  unfinished staging and source-closed F originals. No latest-only selection.
- Exact source `archive-root.json` retained in capsule evidence. The shared root's
  other projects and mutable lock files are not project content. Shared immutable
  configuration needed by readers is included with an explicit manifest entry.
  Every omitted path has an enumerated classification; unknown content refuses.
- Profile definitions are referenced by immutable version/digest from current G4;
  require admitted definitions available to offline readers, never rewrite them.

Exclude `.env`, credentials, auth/session tables, provider profile secrets, OS
installation state, active SDK stores, PID/IPC/host leases, code checkout and Git
remotes. Their exclusion is not proof that the installation can be recovered.
PM-stored source evidence may be sensitive: real backup requires an operator-owned
access-controlled encrypted volume (at-rest encryption is operator-provisioned,
not implemented or inferred here). Never log data bodies. Secret/signing-key and
provider/runtime identity reprovision is a distinct adoption gate; old receipts
remain bytes, not newly signed approvals. A new secret cannot validate an old
signed capability. Offline read does not authorize Save/Apply/provider IO.

## Public contract to implement (not present today)

PM owns `app/api/protection.py`, snapshot/catalog storage and bounded audit-only
material verification. The exact factory/method/DTO schema, control receipts and
CLI flags are frozen in `protection-production-contract.md`.
The default command now belongs to **ai_host**, the existing composition owner
allowed to consume PM public APIs and receiver internals. It lazily selects source
or offline mode; offline mode never constructs source ORM/archive/host/runtime.
No PM-to-ai_host import, new SDK, process engine or installation registry.
Constructor-injected service tests remain ingredient coverage only. Q2 requires
`call_command('project_protection', ...)` with no injected protection service.

## Snapshot, path, replay and restore invariants

1. Preview is nonmutating; approval binds actor/project, canonical destination
   identity, purpose and observed empty-directory identity. Recheck at every IO.
   Backup and restore need separate approvals. Limits must be positive integers,
   capped at 512MiB/10000 files/300s, including staging, catalog, receipts and copies;
   use original monotonic deadline and actual bytes/files, no disk-free checks.
2. Stop production admission using the existing owned maintenance path; unknown,
   unfinished host exposure or missing prior identity blocks real use. Acquire
   the retained receiver capability, then SQLite/Project reserved-writer authority
   (the existing no-change Project UPDATE inside the transaction),
   THEN existing archive root and all selected stage locks in sorted order;
   acquisition is bounded/nonblocking, release is reverse order. This matches
   G/H `_authority_boundary` -> archive and fences independent local DB writers.
   Archive-only writers conflict on existing root/stage locks; runtime-starting
   local commands conflict on the held original receiver-binding lock.
   Enumerate PM rows and all stage heads inside the fence; recheck source
   inventory/identity before and after streaming. Loss/drift refuses verification.
   No DB transaction spans model/provider IO (none is permitted).
3. Preserve interrupted/unfinished evidence in the capsule; it is never a resume
   instruction. Preserve original operation keys/budgets, not new runtime leases.
   Stopped SDK store protection is explicitly outside this project capsule.
4. No overlap with source, code root, another backup, database or protected parent.
   Require exclusively owned empty destinations; reject symlink/junction/reparse
   ancestors, aliases, hardlinked members, path traversal/case collisions, unknown
   files, Git alternates/grafts/hooks/remote config and destinations replaced after
   approval. Pin handles/file identity across use; path-string rechecks alone fail.
5. Persist the immutable command binding before writes in the independently
   retained protected control root, with a target receipt copy. It binds actor,
   current OS-owner SID, project, purpose,
   approval, limits/deadline, source/schema/runtime/profile identity. This is a
   finite synchronous receipt, not another persistent task engine.
   States: prepared -> copying -> copied -> verified; partial/unknown/failed are
   not verified. Same key+same request reads/resolves original evidence only;
   changed request conflicts, never refunds budget or recaptures a newer source.
   Loss of the source database does not remove this authority. Hashes or arbitrary
   user receipt JSON are not authentication. Lost return after verified write returns
   the original receipt. Unknown IO does
   not authorize automatic retry. Status requires exact approved target context.
6. Restore requires verified manifest plus all catalog/Git/object dependencies,
   not just matching listed hashes; rehashed but incomplete manifests fail.
   Fresh restore command owns a different empty target. IO/quotas cannot publish
   `verified_inactive`; partial files remain owned evidence, never overwrites.
7. Qualified physical rebind: preserve original logical project/stage/root owner,
   commits, payloads and receipts. In the restored copy ONLY, preserve original
   root marker and each stage Git config under `owner-transition/original/`, then
   change `archive-root.json.canonical_root` and the stage config's empty-hooks
   path using validated `git_safety.write_configuration` semantics. Record exact
   old/new hashes in `owner-transition.json`; no other byte is mutable. This is
   the archive portion of existing rehearsal new-copy/old-restore protocol, not
   permission to copy rehearsal runtime-manifest/Base-owner activation wholesale.
   Keep history-import paths as historical evidence, never retarget old receipts.
8. `verified_inactive` additionally requires actual restored DB/project/template,
   capture, accepted-summary, draft, publication/history and original-byte reads.
   Re-evaluate no live source dependency with source temporarily unavailable.
   Retention is preview-only here: `delete_allowed=False` for every result.
   Originals, unfinished or unbacked evidence are never deletion candidates.
   Future deletion needs current immutable-original proof and independent approval;
   age, matching names, a hash-only copy or prior verified receipt are insufficient.

## Acceptance, budget and remaining gates

P1 positive project recovery; P2 owner/target/quiescence; P3 complete catalog and
objects; P4 source drift; P5 failure/replay bounds; P6 physical-only rebind; P7
no-delete retention. Exact nodes are in inactive `protection-feature-append.json`.
Proposal tests import future API inside bodies and xfail **only ImportError**.
Setup proof is separate: it does not qualify the proposed backup/restore API.

At most three implementation increments: I1 production ownership/approval/fences
(P2/P4/Q1); I2 catalog/capsule/restore/rebind and populated-family proof
(P1/P3/P6/Q3–Q5); I3 source-loss default CLI/replay/IO/retention (P5/P7/Q2).
Planning estimate 3–5 engineering days including
focused qualification, not a completion date or permission to activate.
Stop/replan if PM schema closure cannot be established, quiescence lacks a real
owner, physical rebind needs immutable history changes, credentials become needed
for the claimed offline read, or two equivalent implementation attempts fail.

Implementation closure: remove only approved xfails, focused positive+negative
oracles, CLI consumer checks, own-lock/source-race checks, module boundaries,
isolated Django check, size/whitespace and exact parent review. Full Active40
selection is a later parent gate, not this proposal run. Runtime/browser, actual
data restore, installation rollback/coexistence, cold SDK recovery/enrollment,
encrypted-volume qualification, remote/MIG-17, schedules/DST/autofinalize and
automatic retention remain explicitly unverified and retained. New consumption
of any one triggers its separate scope/oracle/activation gate.

Docs impact: future API/operations/config/migration. Current human docs unchanged
because no product behavior changes. Implementation must update reporting-delivery
and protection operations documentation without changing receiver-maintenance
claims. No supersession of earlier contracts or approved H/G fixtures.

## Preparation validation and limits

Owned dev12/CPython3.13.7 runs, original 300s Job and unchanged cleanup5:
`D:/AIGC/protection-proposal-1210/p01`: existing-producer proof 1 passed plus
16 xfailed, pytest136.05s / Job138.178259s; `p02`: 6 xfailed,
pytest2.99s / Job5.376178s. Both exit0, normal complete-empty, no emergency cleanup.
Inputs were not edited during either Job. Each command is preserved in its
`command.json`; explicit selectors are respectively `test_protection_proposal.py`
and `test_protection_path_proposal.py`, not any active manifest sweep.

The single passing test proves real ORM Project/stage creation, capture/archive,
public accepted-summary admission (synthetic runtime DTO boundary), Save/Finalize,
two publication reads, template DB state and unfinished evidence creation.
It does **not** prove any new backup API, runtime execution or restoration.
Those original 22 proposed acceptance nodes xfailed at missing future API/CLI imports.
Refined current paths, additional mandatory Q1–Q5 nodes and their fresh evidence
are listed in `protection-source-closure.json`; none is a backup business PASS.
JUnit encodes xfails as skipped without traceback: an initial ad-hoc metadata
check incorrectly expected exception text there; corrected verification uses
`pytest.xfail` and the first missing import in each test, not invented tracebacks.
No product/test failure or cleanup failure was hidden by that correction.

Finding-class expansion: archive-only/hash-only/deny-all fail P1; missing catalog
and missing objects fail P3; stale source P4; changed command/IO/quota P5;
overwrite/historical rewrite P6; destructive age cleanup P7. Actor, purpose,
overlap, target replacement, hardlink and nonmutating preview siblings are in P2.
Default CLI transport and complete source loss belong to mandatory Q2.
Existing migration and enrollment tests are useful boundary proofs, but are
wrong-owner proxies for product backup or business restoration. Never rename
their passes as P completion.

Mandatory Q1–Q5 owner tests now freeze concrete default production composition,
independent writer contention, real grant/use/binary custody, series/meetings and
F-import roundtrips. They remain proposal xfails, not newly qualified fixtures.
The minimal p01 producer alone does not populate these families; preserving old
tests cannot catch a backup omission. Native reparse/alias/handle-replacement and
timeout/unknown partial-write observation still require focused owner checks
(owned L1 where possible), not a broad suite or a relaxed current-read boundary.
If they require changing a frozen P assertion, stop for exact oracle succession.
