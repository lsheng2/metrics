# summary-recovery-trust Specification

## Purpose

定义摘要在原始 deadline 内的恢复观察、历史日志结算和可信接受边界。缺失执行证据继续保持未知，候选有效性与可信基线分开处理，显式 adoption 必须绑定原始身份并追加记录，不能重写历史候选或制造新权限。

## Requirements

### Requirement: Observation is bounded by the original deadline
The application SHALL separate polling from durable observation capacity. It SHALL
retain the original admitted request, key and deadline, use bounded waits rather than
a busy loop, and not submit a second execution while observing that attempt.

#### Scenario: Delayed result within the original deadline
- **GIVEN** a valid task whose controlled clock reaches success after 25 seconds
- **WHEN** more than 16 running observations precede success within its original 60-second deadline
- **THEN** the same business run produces its draft, submits once and reads the result once
- **AND** all runtime requests retain the original identity and deadline
- **AND** only the bounded wait boundary advances the controlled clock; reads cannot manufacture elapsed time

#### Scenario: An unresolved task reaches the original deadline
- **GIVEN** a task that never reaches a terminal state
- **WHEN** bounded observation waits consume its original time budget
- **THEN** the worker stops at that deadline with a partial operation, no accepted content and no second dispatch

### Requirement: Historical full journals retain a settlement path
The application SHALL retain a bounded, durable terminal settlement path independent
of exhausted ordinary observation slots. It SHALL preserve historical observations
and request bytes. Cancellation acknowledgement alone SHALL NOT count as settlement.

#### Scenario: Full historical journal receives authoritative settlement
- **GIVEN** 16 running, unknown or indeterminate observations, or 17 observations including unresolved cancellation
- **WHEN** the archive is reopened and an original-key lookup or bound run read returns authoritative settled evidence
- **THEN** the valid result is accepted only within its original deadline and capture binding, or cancellation is recorded as settled
- **AND** no start or duplicate cancel is sent, historical observations remain unchanged and at most one settlement observation is added
- **AND** a subsequent reopen exposes that terminal observation and repeated reconciliation does not change Git HEAD

#### Scenario: Settlement does not bypass content acceptance fences
- **GIVEN** a full historical journal and a succeeded runtime snapshot
- **WHEN** the original deadline has been reached or a newer capture exists
- **THEN** terminal execution evidence is persisted but content acceptance fails under the existing deadline or capture-conflict result

#### Scenario: An owner recovers a dispatched attempt after its operation ends
- **GIVEN** a terminal operation containing an unresolved dispatched analysis attempt
- **WHEN** its owner supplies the exact operation revision and attempt identity
- **THEN** recovery observes the original request through its exact historical contract without reopening the operation or dispatching again
- **AND** expired succeeded execution can settle durably but cannot contribute accepted content
- **AND** an absent lookup remains unknown, while foreign owners, stale revisions, unrelated attempts and undispatched intents are refused before runtime calls

### Requirement: Missing execution evidence remains unknown
The application SHALL NOT convert an absent lookup, missing run, conflict, timeout,
expired local wait or cancellation acknowledgement into proof of nonexecution.

#### Scenario: Absent lookup with a full unknown journal
- **GIVEN** a dispatched attempt with 16 durable unknown observations
- **WHEN** original-key lookup returns no snapshot
- **THEN** the result remains unknown without another start, accepted summary or duplicate durable observation

### Requirement: Candidate validation and trusted baselines are separate
The application SHALL distinguish deterministic provider facts, system-validated
candidates and human adoption. A system-validated candidate SHALL NOT become a trusted
narrative baseline without explicit adoption. Candidate CAS revision SHALL remain
separate from trusted-baseline identity. Human adoption SHALL NOT certify objective
truth or override deterministic provider facts.

#### Scenario: Unadopted narratives do not become trusted baselines
- **GIVEN** a structurally valid unadopted candidate containing unsupported, contradictory, overgeneralized or plan-as-completion narrative
- **WHEN** the next source capture is analyzed
- **THEN** the candidate is classified as system_validated and is not supplied as the trusted baseline
- **AND** its candidate revision remains the revision used for concurrency checks
- **AND** the actual runtime request contains no trusted baseline text and the next valid candidate can still be accepted with the next revision

### Requirement: Explicit adoption is bound and append-only
Adoption SHALL bind the current candidate revision and canonical candidate SHA256.
The application SHALL record adoption separately without rewriting existing candidate
records, and SHALL make exact adoption replay write-free.

#### Scenario: Review exposes exact verified content without adopting it
- **GIVEN** a persisted candidate and its original evidence
- **WHEN** the current owner requests a review projection
- **THEN** the projection contains the verified candidate, canonical candidate SHA256, revision, original evidence and existing trust classification
- **AND** reading or mutating the returned projection does not write or alter stored records
- **AND** a foreign owner is rejected before archive access, and corrupted candidate material is not exposed as validated
- **AND** the projection's revision and hash bind the existing explicit adoption command without rewriting the candidate

#### Scenario: Adoption selects a durable trusted baseline
- **GIVEN** a candidate and an explicit adoption command matching its revision and content
- **WHEN** the archive is reopened and another unadopted candidate is generated
- **THEN** the adopted candidate remains the trusted baseline with human_adopted classification
- **AND** candidate revision advances independently, exact adoption replay leaves Git HEAD unchanged and original candidate blobs remain unchanged
- **AND** the model receives the adopted candidate's actual text, and a later valid candidate can be accepted while its revision differs from the baseline revision
- **AND** replay of an old adoption after later adoption and reopen neither writes a record nor reselects an obsolete baseline

#### Scenario: Stale adoption fails without advancing trust
- **GIVEN** an unadopted candidate
- **WHEN** adoption supplies a superseded candidate's own old revision, a mismatched content SHA256, or a candidate whose capture is no longer current
- **THEN** ANALYSIS_ACCEPTANCE_CONFLICT is returned and no trusted baseline is advanced
- **AND** a foreign owner cannot adopt or read trust metadata through the existing project-ownership boundary

### Requirement: Historical candidate history remains verifiable
The application SHALL retain the ability to verify and replay immutable historical
automatic-baseline records. It SHALL NOT require retrospective adoption to make
those records readable, or classify them as human-adopted.

#### Scenario: Historical automatic baselines remain historical
- **GIVEN** the immutable two-revision native-Git fixture generated by source419d377
- **WHEN** both original acceptances are replayed and a new capture is prepared
- **THEN** historical blobs, original requests and Git HEAD remain unchanged during replay
- **AND** historical candidates remain system_validated, with no future trusted baseline and candidate CAS revision2
