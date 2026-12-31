# Supplemental input grants

## Current implementation boundary

Project Management owns durable permission for **one observed Jira stable item
linked from one captured parent**, scoped to the project, stage, owner and captured
source identity. A link is not permission by itself. Wildcards, URLs, display keys,
attachment IDs and unobserved targets are rejected. HSD supplemental grants remain
unqualified and are rejected before credential or provider access.

Explicit `dependency_reads` can capture one hop through the existing selected Jira
lease and retain local supplemental evidence. The target is not a stage member or
normal source-chain entry. Default captures still retain link metadata only.
Attachment bodies, recursive targets, new HTTP/UI routes and body admission into
`metrics.project_summary@3` are not supported. Local implementation is not release,
live-provider qualification or permission to activate an existing user instance.

## Public owner API

### Primary attachment metadata authority

The trusted-local metadata workflow lists actual captured primary-parent attachment
metadata and grants or revokes one explicit attachment ID. It does **not** download
or read attachment bytes. The list and grant require an explicitly named latest
complete capture, primary membership, consistent facts/comments/history and actual
attachment metadata. Missing IDs are never inferred from a URI or filename.
IDs are positive ASCII decimal strings of at most 64 digits without leading zero.
Filename is data, not a filesystem path.

`AttachmentMetadata` is a frozen/slotted owner value exported by both
`app.api.supplemental_inputs` and `app.api.capture_archive`; provider consumers
must reuse it rather than create another metadata shape. The supplemental service
provides `list_attachments`, `grant_attachment(AttachmentGrantRequest(...))`,
`revoke_attachment`, `attachment_history` and `require_current_attachment`.
The five captured metadata fields determine `metadata_sha256`; callers cannot
substitute their own metadata as permission. Current checks join stage/profile,
endpoint and retained principal resolution with the latest consistent primary
metadata, including partial captures; they never fall back past relation loss.
Offline checks do not establish current upstream permission.

Migration `0009_attachment_grant_kind` extends the existing current/append-only
grant tables with a separate attachment kind and command/relation namespace.
The Project CAS and `input_attachment_granted` / `input_attachment_revoked`
audit commit atomically. Strict integer revisions reject booleans. Exact owner
replay returns current state, including revoked state, without another audit;
changed payload under that key conflicts and revoked lineages cannot be renewed.
An attachment grant ID cannot satisfy E linked-item or G summary-use consent.

```text
manage.py project_inputs list-attachments --project-id P --stage-id S
  --evidence-capture-id C --parent-id I
manage.py project_inputs grant-attachment --project-id P --stage-id S --request-id R
  --evidence-capture-id C --parent-id I --attachment-id A --expected-project-revision N
manage.py project_inputs revoke-attachment --project-id P --grant-id G --request-id R
  --expected-revision N --expected-project-revision N
```

The default command uses actual container composition and `local_operator`,
without credential/provider IO. List output omits `content_uri`; grant/revoke
output contains identity, revisions and hashes, not metadata URLs or payloads.
Commands use the existing versioned JSON result/error envelope.

`ProjectCaptureService.capture(..., attachment_reads=(AttachmentRead(...),))`
supports one explicit internal binary custody selection and rejects combined
dependency/attachment selections. It uses the original service-created provider
lease, principal, request/deadline/byte counters and selected requests session.
Current parent metadata and the explicit attachment metadata endpoint must agree
with the grant before GET; parent metadata is checked again after the body.
Only the exact returned HTTPS URI under the configured origin/context is eligible.
Redirects, range/resume, encoded paths, ambiguous framing and content decoding
are unsupported. A complete identity body must match current metadata size.
Response and cumulative download limits remain distinct; failed responses retain
only their bounded diagnostic prefix. Response/session cleanup failure prevents
successful publication. These restrictions are not universal Jira guarantees:
size/hash/MIME cannot identify every same-length erroneous HTTP 200 response.

The existing object store retains original bytes. `attachments.json`, the original
admission and page intents bind the exact parent, metadata, grant revision and binary
role; selected captures place the designated binary diagnostic last in `pages`.
No selection changes ordinary capture serialization, and binary pages are not
snapshot/source-chain members or summary evidence. `read_attachment` and existing
`read_page` both hold/recheck current local authority; unconfigured readers deny
binary access. Missing role/provenance cannot downgrade bytes to ordinary JSON.
A later recorded relation loss fences earlier successful custody, including when
the later capture is partial. This does not recall already-written user files.

Original request/capture/context/selection records precede provider work. Exact
finalized replay rechecks authority without another GET or commit; changed keys'
payloads/deadlines conflict. An unresolved attempt returns
`INPUT_ATTACHMENT_CAPTURE_UNCERTAIN`, never an automatic download retry.
Do not delete the retained runtime request/admission records to retry or bypass
authority; missing original custody bindings fail closed.

The trusted-local command uses the real default capture/container composition:

```text
manage.py project_inputs capture-attachment --project-id P --stage-id S --grant-id G
  --expected-revision N --parent-id I --attachment-id A --capture-id C --request-id R
  --deadline-at ISO_ABSOLUTE --expected-stage-hash H --execute-local
manage.py project_inputs read-attachment-file --project-id P --stage-id S --capture-id C
  --grant-id G --expected-revision N --output EXPLICIT_LOCAL_FILE
```

Capture checks the current stage hash before provider IO and retains the supplied
IDs/deadline and normal CaptureLimits defaults. Read-file never derives a path from
downloaded metadata. The qualified Windows writer pins physical parent directories
against write/delete sharing and holds the exclusive-creation leaf handle with
write/delete access and read-only sharing through write, flush, publication and
the final authority check. It rejects network/traversal/reparse/symlink/hardlink
paths. `FileRenameInfo` publishes without replacement; failure cleanup uses
`FileDispositionInfo` on that same retained handle before parents are released,
never a pathname ownership check followed by unlink or a reopened leaf.
Existing files, including a racing foreign winner, are not overwritten or cleaned.
Current authority is held/rechecked through publication; native acquisition,
flush and CloseHandle failures are surfaced rather than certified as success.
Unsupported native platforms refuse with `INPUT_ATTACHMENT_OUTPUT_UNSAFE`.
Output is only capture/grant identity, SHA256 and byte count, never bytes, URLs or
credentials. Explicit local output already received by an operator cannot be recalled.

Both binary and ordinary raw page reads verify original admission/page provenance.
Copying a binary hash into an older ordinary manifest cannot grant another context
permission; genuinely recorded ordinary JSON remains readable. Keep the original
local admission/page records, not just content-addressed objects.

H1–H6 local synthetic qualification is complete; focused parent review remains
open. This is not whole-topic or deployment acceptance: protection, AI Base,
external qualification and human acceptance remain separate gates.
No attachment model purpose, extraction, rendering or recursive access is granted.
Provider references describe the narrow Jira Server/Data Center **9.12** metadata
contract; the separately retained mutable 10.3-family reference identifies **10.3.29**.
See [original source references](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/evidence/attachment-provider-reference.json).
Direct-200/identity/no-redirect restrictions are application policy, not universal
Jira behavior; real deployment permission/login/proxy behavior remains unqualified.

### Linked-item authority

Import from `project_management.app.api.supplemental_inputs`:

- `SupplementalInputService(project_api, archive)`.
- `LinkedItemGrantRequest(request_id, evidence_capture_id, parent_stable_id,
  target_stable_id)`.
- `grant_linked_item(actor, project_id, stage_id, request,
  expected_project_revision=...)` returns an immutable `InputGrant`.
- `revoke(actor, project_id, grant_id, request_id=..., expected_revision=...,
  expected_project_revision=...)` returns the revoked revision.
- `history(actor, project_id, grant_id)` returns immutable revisions in order.
- `read_dependency(actor, project_id, stage_id, capture_id, grant_id=...,
  expected_revision=...)` returns `DependencyEvidence` only for complete,
  intent-bound supplemental evidence under current authority.
- `require_current_dependency(actor, project_id, stage_id, grant_id=...,
  expected_revision=..., parent_source_key=..., target_stable_id=...)` implements
  `InputGrantAuthority`: success returns `None`; denial raises `ProjectError`.

The current-authority method checks the exact source key, current owner, revision,
stage and current profile/endpoint eligibility without selecting credentials.
It does not prove live provider permission or today's parent relation. Capture
verifies those through its retained provider lease and consistent current parent
snapshot; historical grant provenance alone cannot authorize a removed link.

Source fields are derived from the owned retained capture, never caller URLs or
principals. Current authority and append-only revision records share the Project
revision/CAS transaction with `input_granted` / `input_revoked` audit events.
An audit failure rolls back the command, authority transition and project revision.
The same project/request key with different payload or expected revisions raises
`INPUT_GRANT_REVISION_CONFLICT`. Exact replay is owner-gated and returns **current**
authority, including revoked state; replay creates no audit or revision.
There is no renewal/regrant operation. A new request cannot reactivate a revoked
parent/target relation.

## Explicit capture and retained reads

`ProjectCaptureService(..., supplemental_inputs=authority).capture(context,
dependency_reads=(DependencyRead(grant_id, revision, parent_id, target_id),))`
preflights the exact selection before credentials, provider requests or archive
mutation. The existing PM capture/run factories inject the same real authority
into PM and `ProviderAccessService(..., grant_authority=authority)`.
Unconfigured provider authority denies with `CAPABILITY_UNAVAILABLE`; configured
authority rejects a missing grant with `INPUT_GRANT_REQUIRED`.

`capture_dependency(lease, grant_id=..., expected_revision=...,
parent_marker=..., target_stable_id=...)` accepts only that service's own retained
lease. It derives source identity from the verified selected connection, not a
caller principal, URL or authorization callback. The current same-lease parent
must still contain the exact link. No target request is made when it does not;
the main snapshot remains retained and the capture is partial.
An item already in the current main population cannot also take a supplemental
role. That selection returns partial `INPUT_GRANT_SCOPE_MISMATCH` before extra
target reads, preserves the main snapshots and permits the next capture.

The existing session, connection, page sink, request/detail/byte limits and original
deadline cover dependency transport too. Authority is checked before each
dependency/final-verification request and after responses; denied response bytes
are diagnostic only. Finalization and evidence reads hold the project's authority
transaction boundary and recheck the revision/source. A revoked grant denies
reads of earlier complete evidence as well. Offline reads verify current local
source resolution/profile eligibility, not live upstream permission.

The existing archive stores `captures/<capture_id>/supplemental.json`, with an
explicit supplemental role, exact input selection/intent hash, grant revision/hash,
parent source hash, target identity, snapshot coverage and original raw page refs.
Admission binds the selection before capture. Missing/tampered intent or role
cannot silently become an ordinary capture. No supplemental snapshot is inserted
into `CaptureManifest.snapshots`, membership or source-chain enumeration.
Raw bytes remain in the existing object store and are available through the
existing audit `read_page` boundary; audit access is not AI/export eligibility.
Partial captures cannot be read as supplemental evidence.

Without `dependency_reads`, input hashes, archive schema-1 bytes, required parts
and summary behavior are unchanged. Existing manifests/objects are not rewritten.
Without an explicit summary-use selection, initial and delta summary inputs still
exclude these supplemental bodies. The independent consent and purpose fences below
are required to use them; collection alone never opts them into a model request.

## Trusted local command

### Explicit summary-use consent

Collection and local reading do not authorize a model call. The public service also
provides `grant_summary_use` and `revoke_summary_use` for a separate, revocable
summary-use record. `SummaryUseGrantRequest` binds an existing E grant/revision,
the exact `metrics.project_summary@4` definition digest, and the permitted configured
model provider/name. Source scope comes from the current E grant, not caller metadata.
This targets the configured installation; provider/model labels do not identify an
endpoint or tenant and are not an endpoint allowlist.

The commands share Project CAS and atomic audit with append-only consent revisions.
An audit failure rolls back all mutations. Exact owner-gated replay returns the
current state without reactivation, another revision or audit; a conflicting request
or stale revision refuses. Use-only revocation leaves the E collection/local-read
grant intact. Current-use checking also joins current E authority, so E revocation
cannot be bypassed by an old use record. Contention returns `PROJECT_BUSY` and an
uncertain caller must retain its original request key and revisions.

Migration `0008_summary_use` adds the current/append-only consent tables. The current
code registers **summary v4 by default**; immutable v3 remains available for historical
reads and replay, not fresh v3 dispatch. Pure v4 validation checks supplemental reference membership,
source identity, hashes and all citation arrays. These checks do not prove current
permission by themselves.

Explicit v4 primary-only initial and cumulative builders now emit the required
`supplemental: []`; exact v3 serialization is unchanged. An explicitly injected
v4 contract can accept a new semantic revision on the same capture after v3.
An adopted v3 narrative is omitted rather than relabeled as v4; primary evidence
is rebuilt while revision CAS and historical adoption remain intact. Historical
accepted replay selects its persisted contract before validating the result.

The `services.summary_supplemental` reconstruction seam builds a bounded
selection from actual current E/use owners and retained snapshots. It compares
target identity, revision hashes, model selection, snapshot digest and evidence
bytes against those owners, not caller-rehashed metadata. It performs no provider
or model IO and writes no attempt itself. Historical reconstruction uses the exact
persisted contracts and original consent revisions without treating historical
integrity as current permission. Dependency closure includes every original selected
input and inherited adopted baseline, even when the candidate cites only primary fields.

The `SummaryAnalysisService(..., supplemental_inputs=authority)` accepts
`prepare(..., supplemental_uses=(SummaryUseSelection(...),))` with an explicitly
loaded v4 contract. Zero or one selection is allowed; no selection discovers ambient
grants. The supplied authority also protects that archive's current reads. Missing
authority denies supplemental use. Runtime admission metadata and returned dispatch
must match consent; provider/model labels remain installation-scoped, not tenant proof.
Default archive/capture/run composition supplies the owner authority. The optional
`expected_capture_id` preparation fence pins the CLI's requested capture under the
same Project/archive boundary; a stale selection cannot silently prepare a newer capture.

Current use checks and the durable dispatch claim share the Project authority
transaction, acquired before the archive lock. No database transaction spans model IO.
Revocation committed before claim prevents POST; claim winning may still allow one
POST, but revocation then prevents acceptance. This is not provider recall.
Principal-gated internal recovery observes the original key/deadline after revocation;
public attempt/review/trust/adoption and reuse do not disclose revoked content.
Revoked or incompatible adopted narrative is omitted for independent clean input,
without rewriting history or permanently poisoning subsequent summaries.

Summary-only purpose blocks stage report writes while the current summary has
supplemental dependencies. Normal/authored/linked/period drafts, preparation and
secondary AI share the pre-mutation archive gate. Artifact admission additionally
checks referenced original summaries, so a later clean summary cannot launder an
older supplemental snapshot. Transient report-source reads are allowed while
current; revoked rows retain primary status but omit summary text, references and
evidence with `summary_authority_revoked`. Persistent export is not authorized.

Trusted local `project_inputs grant-summary-use` / `revoke-summary-use` commands
use the same authority. `project_run summary-start` / `summary-observe` use the
same journal and external task port, never the report worker. Start requires exactly
one of `--without-supplemental` or `--use-id` with `--use-revision`, along with
project/stage, expected stage hash, capture, primary stable ID and absolute deadline.
Both commands require `--execute-local --wait-seconds N` (0 < N <= 60).
The wait option bounds additional queued/running polling after the service's initial
bounded exchange; it is not a wall-clock cap on startup or local archive work.
Unknown work is observation-only under its original key/deadline. Output contains
only attempt ID, state, summary ID and persisted deadline, never input or response text.
CLI exit promises neither continued background execution nor cancellation of unknown work.
An occupied resident store returns `RUN_BUSY`, not a second state directory.

```text
manage.py project_inputs grant-summary-use --project-id PROJECT --stage-id STAGE
  --request-id REQUEST --grant-id GRANT --expected-grant-revision GRANT_REVISION
  --expected-project-revision PROJECT_REVISION --profile-revision metrics.project_summary@4
  --profile-definition-sha256 EXACT_V4_DIGEST --model-provider CONFIGURED_PROVIDER --model-name CONFIGURED_MODEL

manage.py project_run summary-start --project-id PROJECT --stage-id STAGE --execute-local
  --wait-seconds 5 --expected-stage-hash STAGE_HASH --capture-id CAPTURE --stable-id PRIMARY_ID
  --deadline-at ABSOLUTE_DEADLINE --use-id USE --use-revision USE_REVISION

manage.py project_run summary-observe --project-id PROJECT --stage-id STAGE --execute-local
  --wait-seconds 5 --attempt-id ORIGINAL_ATTEMPT

manage.py project_inputs revoke-summary-use --project-id PROJECT --use-id USE --request-id REQUEST
  --expected-revision USE_REVISION --expected-project-revision PROJECT_REVISION
```

Each command is wrapped for readability. Use `--without-supplemental` instead of
the paired use flags for primary-only preparation. Do not pass URL, API key,
replacement key or deadline to observation.

The internal `ai_host.receiver_binding.guarded_runtime` primitive now holds an
exclusive binding lock before calling a runtime factory. It stores only receiver/
profile digests, marks the binding dirty before initialization, and refuses changed
configuration unless the prior guarded owner established paused, empty public work
inventory followed by normal flushed stop. A normal stop without drain is insufficient.
Same-configuration recovery is allowed; a nonempty store with no binding is refused.
Credential-bearing URLs are rejected and API keys are never read for fingerprinting.
Key rotation can still change a tenant: this is installation-admin trust, not tenant
identity verification.

Both ordinary `serve` and the local task-port entrance now enter this guard before
the SDK factory. Ordinary maintenance drain still closes HTTP/project producers
and uses the original StopBudget before authorizing the final receiver transition.
Pre-factory refusal does not pretend a runtime producer started. Public installed-runtime
checks cover same-receiver queued recovery, changed-URL pre-factory refusal, and retained
v3 result observation under v4. These synthetic checks are not deployment or live-model approval.

Old nonempty unbound stores require explicit, independently preserved prior identity
and stop/backup evidence; they are never auto-enrolled from current settings.
See [receiver maintenance](receiver-maintenance.md) for the exact receipt contract,
`receiver_maintenance enroll` / `drain`, bounds and fail-closed cases.
No real user database migration, adoption or service restart is performed by this code change.

### Collection command

`project_inputs` uses the real PM container composition by default and derives
`ProjectActor('local_operator')`. It is not a multi-user authentication interface.
Use the existing isolated archive root and its exact configured Git author identity.
No token, URL, actor override, recursive option or alternate provider is accepted.

```text
manage.py project_inputs grant-linked-item --project-id PROJECT --stage-id STAGE
  --request-id REQUEST --evidence-capture-id CAPTURE --parent-id 101 --target-id 201
  --expected-project-revision REVISION

manage.py project_inputs revoke --project-id PROJECT --grant-id GRANT
  --request-id REQUEST --expected-revision GRANT_REVISION
  --expected-project-revision PROJECT_REVISION
```

Each example is one command, wrapped here for readability. Supply the observed
durable `Project.revision`; grant revisions are returned by the API/command.
Successful mutations increment the project revision once. Keep the original
request and revisions when retrying an uncertain result. Output uses the redacted
`{schema_version: 1, result, error}` envelope, consistent with `project_lists`.

Migration `0006_project_input_grants` registers the two PM tables. Validation applies
it only in isolated test databases; this increment does not authorize migration of
an existing user database or activation of real provider/model access.

## Evidence and remaining work

Focused implementation tests are `project_management/tests/test_input_grants.py`,
`test_input_grant_schema.py`, `test_dependency_capture_owners.py` and
`test_dependency_archive_reads.py`. Frozen E1-E6 acceptance is in
`test_supplemental_input_proposal.py` and `test_supplemental_provider_authority_proposal.py`.
The third increment qualifies in-flight revocation, original request/byte budgets
and source drift against the unchanged oracle. This is local synthetic qualification,
not independent live-provider validation or eligibility for a supplemental AI profile.
Current outcome and any release/gate blocker
belong to the [sole task frontier](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/tasks.md).
The [approved contract](../../changes/archive/2026-12-31-add-provider-neutral-project-reporting/supplemental-input-approval.md)
records the approved contract and remaining qualification/non-goals.
