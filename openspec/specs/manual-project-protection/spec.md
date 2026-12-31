# manual-project-protection Specification

## Purpose

定义包含数据库和项目材料的人工保护与非激活恢复边界，要求明确的所有者、目标、快照权限、完整材料和一致性验证。限定原始命令与失败处理，只允许已资格化的物理重新绑定，并将保留预览与删除行为明确分开。

## Requirements

### Requirement: P1 Database-inclusive inactive business recovery
The system SHALL provide default-disabled manual protection of one complete owned
project and all stages, including schema-qualified PM relational state and original
archive bytes. A successful restore SHALL prove actual business reads, not merely
file/hash equality, and SHALL NOT activate runtime or provider authority.

#### Scenario: P1 original source unavailable
- **GIVEN** an owned project with a real capture, accepted summary, saved draft,
  template, two publications and unfinished capture evidence
- **WHEN** an approved capsule is verified and restored into a separately approved
  exclusively owned empty target, with both original catalog and archive unavailable
- **THEN** public Project, capture, summary, draft, template and publication readers
  return the same business records and original bytes from the restored database
- **AND** source status is honestly unavailable and runtime activation is false
- **AND** the default trusted-local CLI completes backup, verify, restore and status
  using independently retained protected owner approvals, never source ORM fallback

#### Scenario: Retained reads require a live approved custody scope
- **GIVEN** a genuinely verified inactive restore and separately retained protected
  CONTROL/SID/project/target/command authority
- **WHEN** `open_restored_catalog(actor, project_id, restore_command_id=...)` is
  entered under a fresh bounded read-only observation budget
- **THEN** ordinary report and F historical-only reads may use the matching native
  catalog/archive identities only during that context, without source fallback
- **AND** arbitrary RO/query-only databases, wrong actor/project/catalog/archive,
  and borrowed readers after exit or exception cannot obtain historical permission
- **AND** nested scopes restore the prior live scope without renewing its budget,
  and G/H current grant/model-use refusals remain unchanged
- **AND** initial restore readback uses the same private validated scope under its
  retained original mutation capabilities before publishing verified success

### Requirement: P2 Explicit owner target and snapshot authority
The system SHALL bind preview/approval to actor, project, purpose and canonical
destination identity, and SHALL hold owned writer quiescence, archive locks and a
consistent database fence. Preview SHALL be nonmutating.
The global snapshot order SHALL be retained receiver capability, SQLite/Project
write fence, archive root, then sorted stage locks; an occupied database SHALL
refuse before any archive lock. Independent local writers SHALL remain fenced.

#### Scenario: P2 deny changed authority before copying
- **GIVEN** a valid preview and a real protected source
- **WHEN** actor, purpose, path identity, emptiness or quiescence differs, or a
  source member is hardlinked, a destination overlaps, aliases or escapes
- **THEN** backup refuses without altering source or overwriting target content
- **AND** the trusted-local CLI preview transports the same service authority
- **AND** production composition SHALL supply the non-starting retained owner
  capability rather than requiring an injected test protection service

### Requirement: P3 Complete material and verified restore admission
The system SHALL require project catalog closure, all reachable Git/object/history
material and a verified original receipt. Rehashed incomplete inventories SHALL
NOT become proof, and historical custody SHALL NOT imply current authorization.

#### Scenario: P3 missing dependencies or unproven state
- **GIVEN** a capsule with a missing catalog or required object even after its outer
  manifest hash is recomputed, or a copied/unknown/partial/failed receipt
- **WHEN** restore is requested
- **THEN** restore refuses and no verified inactive result or activation is issued
- **AND** complete material SHALL include all nineteen specified PM model families
  with genuine populated-producer qualification, including E/G/H grant and use
  history, revoked states, binary custody, series/meetings and F-import commands
- **AND** retained G/H custody verification SHALL NOT bypass current grant,
  provider-profile or model-use checks; revoked and unavailable reads still deny

### Requirement: P4 Consistent original snapshot fence
The system SHALL revalidate source identity, database generation, heads and
inventory before and after copying under the same bounded owner fence.

#### Scenario: P4 source changes during copy
- **GIVEN** a held owner fence and a snapshot whose catalog has begun copying
- **WHEN** a source object changes before verification
- **THEN** the operation refuses rather than publishing a verified mixed snapshot

### Requirement: P5 Bounded original command and explicit failure
The system SHALL preserve original command/request/approval/deadline/limits and
partial or unknown evidence. It SHALL use actual byte/file quotas and IO errors,
never disk-free heuristics or automatic retries with new keys.

#### Scenario: P5 lost return replay and failed writes
- **GIVEN** an original persisted verified command or an operation encountering
  byte/file exhaustion or a replaced IO target
- **WHEN** the caller observes status or repeats the same command
- **THEN** verified replay returns the original receipt, a changed request conflicts,
  and partial/unknown failure cannot become success or a refreshed budget

### Requirement: P6 Physical only qualified rebind
The system SHALL preserve logical identity and original history/receipt bytes.
Only copied root canonical path and validated empty-hooks configuration MAY change
under an explicit old/new owner-transition record; originals SHALL be retained.

#### Scenario: P6 no overwrite or historical rewrite
- **GIVEN** a verified capsule and approved empty restore target
- **WHEN** restore rebinds physical metadata or another restore targets the result
- **THEN** only the exact metadata allowlist changes with old/new hashes
- **AND** all history bytes remain identical and a different command cannot overwrite

### Requirement: P7 Nondeleting retention preview
The system SHALL expose only retention preview in this scope. It SHALL NOT delete
original, unfinished, unbacked or sole backup evidence.

#### Scenario: P7 no deletion authority from a backup receipt
- **GIVEN** originals, unfinished capture evidence and a verified capsule
- **WHEN** retention is previewed
- **THEN** delete authority is false and all source and backup bytes remain unchanged
- **AND** future deletion still requires current immutable-original proof and
  separate scope approval; MIG-17 remote and scheduling remain conditional
