# supplemental-summary-input Specification

## Purpose

定义补充资料进入摘要时独立且当前有效的用途授权，并要求各资料消费者与自动恢复路径持续遵守相同边界。区分生命周期围栏与召回承诺，保留摘要专用同意、接收方变化、语义修订和超越语法有效性的来源资格。

## Requirements

### Requirement: Supplemental summary use has independent current authority

The system SHALL require explicit current summary-use consent in addition to the
E collection grant. Consent SHALL bind the owner/project/stage, E grant revision,
exact summary profile definition and configured runtime provider/model selection.
Collection, retained custody and historical import SHALL NOT imply model permission.

#### Scenario: Collection permission is not model permission
- **GIVEN** an owner has a complete E-captured linked item but no summary-use consent
- **WHEN** INPUT-G-1 selects it for summary, then grants and revokes explicit use
- **THEN** no-consent/revoked selection makes zero model calls and use-only revocation preserves E local reads.

#### Scenario: Authorized retained text reaches a real summary candidate
- **GIVEN** a real parent101/linked201 capture and active exact E/use consent
- **WHEN** INPUT-G-2 prepares and accepts a scripted external-boundary response
- **THEN** v4 contains exact linked text and bound refs,201 stays outside membership, and trust is system_validated, not human_adopted.

### Requirement: All supplemental evidence consumers enforce current authority

The system SHALL reject unresolved, foreign, stale or revoked supplemental authority
at dispatch, acceptance, reuse and current reads, not only preparation.

#### Scenario: Syntax-valid citations still require resolved membership
- **GIVEN** a valid producer-derived v4 projection and response
- **WHEN** INPUT-G-3 changes a binding, hash, duplicate or one of four citation arrays
- **THEN** the valid positive is accepted by the pure validator and every unresolved negative is rejected.

### Requirement: Lifecycle fences do not promise recall

The durable dispatch claim SHALL serialize with revocation; a claim that wins may
still send bytes. Revocation SHALL block acceptance and current use, not promise
provider recall. Unknown submitted work SHALL be observed by its original key and
deadline, never resubmitted or called canceled without authoritative settlement.

#### Scenario: Revocation has honest dispatch and acceptance fences
- **GIVEN** a prepared authorized request with its original key and deadline
- **WHEN** INPUT-G-4 revokes before dispatch, during result, or after an unknown dispatch
- **THEN** pre-fence revocation prevents start, later revocation prevents acceptance, and unknown stays observation-only without a new POST or cancellation proof.

#### Scenario: Previously accepted bytes do not remain current permission
- **GIVEN** a genuinely accepted supplemental candidate, then revoked use
- **WHEN** INPUT-G-5 invokes reuse, review, trust, public attempt or report-source reads
- **THEN** authority-bearing reads deny and report rows contain no revoked summary or evidence while preserving captured primary facts.

#### Scenario: Foreign stale and rehashed input cannot acquire authority
- **GIVEN** the real E/archive target rather than a fabricated accepted record
- **WHEN** INPUT-G-6 uses another owner, an old capture, or altered rehashed intent text
- **THEN** the owning boundary refuses before model dispatch.

### Requirement: Summary-only consent excludes further use

Persistent editorial, export and secondary AI admission SHALL deny supplemental
content under summary-only consent. Binary bodies SHALL remain outside this
increment under the separately retained W3.ATTACHMENTS qualification boundary.

#### Scenario: Summary consent is not editorial or secondary-model consent
- **GIVEN** a valid currently readable supplemental summary
- **WHEN** INPUT-G-7 creates a persistent report draft under only that consent
- **THEN** REPORT_SUPPLEMENTAL_USE_UNSUPPORTED is returned before mutation; no later export or authoring model can inherit those bytes through that path.

### Requirement: Trusted local entry preserves summary authority

The system SHALL expose explicit grant/revoke and zero-or-one selection through existing trusted local commands. It SHALL start/observe the same summary attempt without creating an editorial draft, changing its key/deadline, or promising background completion.

#### Scenario: Trusted local commands use the same durable summary workflow
- **GIVEN** a real E capture and trusted local default composition
- **WHEN** an owner grants use, starts and observes the selected summary, then revokes use
- **THEN** one attempt and one POST are retained and revoked observation returns a permission error.

### Requirement: Receiver changes are fenced before automatic recovery

Both host startup paths SHALL hold an exclusive durable nonsecret receiver/profile binding before runtime initialization. Same-config dirty recovery MAY proceed. Changed configuration SHALL require pause, empty public work/exposure inventory, flushed state and confirmed normal stop. Keys and credential hashes SHALL NOT enter the binding. Unbound nonempty stores SHALL require explicit safe adoption.

#### Scenario: Changed receiver cannot recover queued work
- **GIVEN** retained undispatched work and a dirty binding
- **WHEN** provider, model, base URL or profile configuration changes
- **THEN** startup refuses before the runtime factory; unchanged configuration may recover under the same binding.

#### Scenario: Normal stop alone is not safe transition proof
- **GIVEN** a bound host with no verified drain or with incomplete stop
- **WHEN** a different receiver is selected
- **THEN** transition is denied; only empty public inventory plus flush and confirmed normal context exit permits it.

### Requirement: Supplemental activation requires all purpose consumers

The system SHALL keep supplemental dispatch inactive until current read, reuse, adoption and persistent-purpose guards are qualified together. Dependency purpose SHALL derive from original input and inherited baselines, not output citations. Adoption SHALL NOT widen purpose. Revoked history SHALL remain internally integrity-verifiable without preventing independent clean work.

#### Scenario: Uncited supplemental input still denies persistent reports
- **GIVEN** real retained supplemental input with a response citing only primary fields
- **WHEN** a persistent report is requested under summary-only consent
- **THEN** admission fails before mutation or secondary model dispatch.

#### Scenario: Revoked history does not poison independent clean work
- **GIVEN** an accepted supplemental summary whose use is revoked
- **WHEN** a new summary excludes that input and baseline
- **THEN** clean acceptance is allowed under revision CAS while reads of the revoked summary still deny.

### Requirement: Same capture supports distinct semantic revisions

Acceptance SHALL allow the same capture for a genuinely changed profile or selected input while preserving exact historical contracts, revision CAS and input idempotence. Capture order SHALL NOT move backward. Equivalent semantic input SHALL reuse existing acceptance rather than issue a duplicate revision.

#### Scenario: Same capture survives profile and selection changes
- **GIVEN** a real accepted v3 or empty-selection v4 summary
- **WHEN** the same capture is analyzed under v4 or a changed authorized selection
- **THEN** the next revision is readable and replayable without rewriting receipts or forcing recapture.

### Requirement: Retained authority exceeds syntax validation

Current retained resolution SHALL compare every dependency against the real grant, captured snapshot and permitted model binding even when request hashes and envelopes are self-consistent. The Project authority lock SHALL span the check and durable dispatch claim.

#### Scenario: Rehashed foreign target remains unauthorized
- **GIVEN** a valid upstream-produced selected input
- **WHEN** target999, snapshot digest or model binding is substituted and hashes regenerated
- **THEN** retained resolution rejects before dispatch despite valid request syntax.

#### Scenario: Dispatch claim holds the shared revocation boundary
- **GIVEN** a valid selected input and the Project authority boundary
- **WHEN** the durable Git dispatch claim is appended
- **THEN** that same boundary is still held; check then unlock then claim is forbidden.
