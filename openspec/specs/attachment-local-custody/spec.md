# attachment-local-custody Specification

## Purpose

定义显式主附件正文的本地保管工作流，将每次获取、读取与保留绑定到当前已观察的来源身份和有效授权。通过受限二进制传输、原始请求与预算保全、撤销边界和来源校验，防止重放、失败或旧读取路径绕过正文权限。

## Requirements

### Requirement: Explicit primary attachment custody has a usable local workflow

The system SHALL provide trusted-local observed selection, owned grant, capture,
exact original-byte read-file and revocation for one primary-parent Jira attachment.
Custody SHALL NOT grant a model purpose, population membership or recursive access.

#### Scenario: H1 owned local workflow and exact replay
- **GIVEN** a genuine complete primary capture with explicit attachment ID metadata
- **WHEN** the owner lists, grants, captures, replays, reads a chosen file and revokes
- **THEN** exact bytes are returned once under current authority, audits are atomic,
  replay never downloads again or reactivates, and revoked output creation is denied.

### Requirement: Attachment grants derive only from observed current owned identity

The system SHALL derive source scope and explicit attachment identity from owned
primary metadata, never URI parsing, same-host trust or a linked-item grant.
Unqualified HSD SHALL fail closed without provider or credential access.

#### Scenario: H2 missing foreign or mismatched authority does no target IO
- **GIVEN** an unobserved ID, foreign owner, non-primary parent, HSD source,
  mismatched capture selection, or a provider service without current authority
- **WHEN** grant creation or attachment capture is attempted
- **THEN** the typed refusal occurs without unauthorized IO or authority mutation.

### Requirement: Current source relation and revocation fence every custody boundary

The system SHALL require the same verified principal, selected profile and exact
current parent/attachment metadata before body GET and finalization, and current
local authority before every retained read, including historical raw-page reads.

#### Scenario: H3 current metadata source drift and in-flight revocation
- **GIVEN** an active grant and optionally an earlier successful attachment capture
- **WHEN** metadata/ID/relation/source changes, or the grant is revoked during streaming
- **THEN** changed metadata prevents target GET; admitted revocation is honestly
  partial and denies old evidence/raw reads as well as subsequent capture.

### Requirement: Direct binary transport qualifies only a bounded supported subset

The system SHALL use the exact observed same-origin/context HTTPS URI through its
original lease, request identity encoding, reject redirects/range/resume and accept
only fully framed 200 content whose actual bytes match current metadata and budgets.
These restrictions SHALL be application policy, not universal provider guarantees.
The system SHALL validate the complete transport-delivered body, without claiming
to detect socket bytes that the HTTP parser excludes from a correctly framed body.

#### Scenario: H4 exact original bytes or explicit incomplete unsupported failure
- **GIVEN** a metadata-authorized direct resource
- **WHEN** complete identity bytes or redirected, encoded, partial, oversized,
  interrupted, inconsistent-size or quota-failing responses are received
- **THEN** only exact complete bytes become locally readable custody; failures
  remain explicit and no bytes enter summary v4, execution or population membership.

### Requirement: Original capture intent and budgets survive replay and failure

The system SHALL bind attachment selection to the original capture/request and
shared request/response/download/deadline limits, without resets or hidden retries.
Download exhaustion SHALL report CAPTURE_DOWNLOAD_LIMIT when the remaining shared
allowance binds; response exhaustion SHALL report CAPTURE_RESPONSE_LIMIT when its
independent response cap binds. Previously consumed JSON bytes SHALL remain charged.
An unresolved pre-IO intent SHALL forbid another download under that original key.

#### Scenario: H5 original budget exhaustion and lost caller receipt
- **GIVEN** finite original budgets or a finalized capture whose caller lost its receipt
- **WHEN** attachment work exceeds a budget or the exact request is replayed
- **THEN** exhaustion cannot publish success; exact replay makes no new GET or commit,
  altered deadlines conflict, and revoked replay cannot return authorized custody.

### Requirement: Binary provenance cannot be bypassed through legacy raw reads

The system SHALL bind binary role, page intent, grant revision, parent metadata and
raw bytes to immutable capture admission and current authority at both new and
existing application read boundaries. Possession of a hash SHALL NOT be permission.
All such guards and the persisted no-redownload intent SHALL exist before first
binary GET/retention activation; later increments SHALL NOT defer these safeguards.
Default capture/read-file command activation SHALL follow their qualification.

#### Scenario: H6 rehashed unattributed or unconfigured raw access is denied
- **GIVEN** genuine archived binary custody
- **WHEN** its index is rehashed for another parent, loses attribution, or an
  unconfigured or source-disabled reader attempts ordinary raw-page access
- **THEN** both attachment evidence and legacy raw reads refuse rather than leaking
  bytes; intact currently authorized custody remains readable.
