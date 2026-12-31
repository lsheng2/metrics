# W3.ATTACHMENTS / MIG19: bounded original-byte custody

Status: **implemented, scoped technical qualification and focused review passed**, 2026-12-10.
`tasks.md` binds the actual implementation, H4 setup amendment and native output repair;
this attachment retains the proposal contract and is not a second ledger.
R2 triggers: permission, public API, durable binary custody and cross-module capture.
The approved six-row append is active in the 40-feature parent manifest. Prior34
assertions remain unchanged. Current behavior is documented in
`openspec/docs/current-baseline/supplemental-input-grants.md` and `project-reporting.md`.
This is local synthetic qualification, not real provider/deployment or human acceptance.

## Outcome, evidence and supported subset

One explicitly selected attachment of one **primary captured parent**, not an E
linked target: list observed metadata, grant, capture, read exact bytes to a chosen
local file, revoke. No UI, provider writes, model purpose, parsing, PDF/text
extraction, recursion, population expansion, ZIP extraction or automatic execution.
E remains one-hop item custody; G remains separately consented summary text.
`metrics.project_summary@4` and report-authoring contracts are unchanged.

`evidence/attachment-provider-reference.json` retains the original research stop
and the superseding narrow decision. Official 9.12 issue JSON has
`fields.attachment[]`; AttachmentJsonBean exposes string ID and content/size/MIME/
filename; Attachment.getIssue identifies its parent; metadata GET returns a
download URI and can refuse permission. The REST example omits ID: require the
actual explicit ID, never recover it from a URI. The later mutable 10.3-family
OpenAPI identifies **10.3.29**, not the earlier 10.3.26 receipt.

Our policy, NOT a universal Jira guarantee:
- Selected configured HTTPS origin and context, exact provider-returned URI only;
  no guessed `/secure` path, URL input, broad same-host grant, userinfo, fragment,
  ambiguous encoded separators/dot segments or context-prefix confusion.
- GET with `Accept-Encoding: identity`, no Range, redirect or resume.
  Accept absent/`identity` Content-Encoding; reject other codings before decoding.
- Accept only complete HTTP 200. Require valid unambiguous Content-Length framing
  or successfully terminated chunked framing; reject close-delimited/ambiguous
  framing. Reject simultaneous Transfer-Encoding and Content-Length. Transfer
  framing is removed, content is never decompressed or interpreted.
- Actual content bytes must equal current metadata size and fit remaining original
  response/download budgets. Consume the entire transport-provided body and validate
  its framing; reaching a declared size alone is not application success.
  Bytes beyond a correctly framed Content-Length body may not be exposed by the
  HTTP parser; no universal detection of excess socket bytes is promised.
  Oversize detection must not retain more than the remaining budget.
- TLS verification, selected authentication and actual verified principal remain.
  Check current parent and attachment permission before the body request.
  Size/hash/MIME cannot distinguish an arbitrary same-length erroneous 200 body
  from legitimate content. Known HTTP errors deny; selected-deployment login/proxy
  behavior remains external qualification. HTML as a legitimate attachment is not
  categorically unsafe MIME and is never rendered inline.

## Exact public owner API and values

Extend `project_management.app.api.supplemental_inputs`; implementation may split
domain/service files without creating a new product module. All new DTOs are
frozen/slotted; tuple results are immutable. Preserve every existing E/G signature.

```python
AttachmentMetadata(attachment_id: str, filename: str, size_bytes: int,
                   mime_type: str, content_uri: str)
AttachmentGrantRequest(request_id: str, evidence_capture_id: str,
                       parent_stable_id: str, attachment_id: str)
AttachmentRead(grant_id: str | None, expected_revision: int,
               parent_stable_id: str, attachment_id: str)
AttachmentEvidence(grant_id: str, grant_revision: int, capture_id: str,
                   parent_source_key: SourceChainKey, metadata: AttachmentMetadata,
                   raw_page: RawPageRef, payload: bytes)

# Additional methods on existing SupplementalInputService(project_api, archive):
list_attachments(actor, project_id, stage_id, *, evidence_capture_id,
                 parent_stable_id) -> tuple[AttachmentMetadata, ...]
grant_attachment(actor, project_id, stage_id, request: AttachmentGrantRequest,
                 *, expected_project_revision: int) -> AttachmentGrant
revoke_attachment(actor, project_id, grant_id, *, request_id, expected_revision,
                  expected_project_revision) -> AttachmentGrant
attachment_history(actor, project_id, grant_id) -> tuple[AttachmentGrant, ...]
read_attachment(actor, project_id, stage_id, capture_id, *, grant_id,
                expected_revision) -> AttachmentEvidence
require_current_attachment(actor, project_id, stage_id, *, grant_id,
                           expected_revision, parent_source_key: SourceChainKey,
                           attachment_id: str, metadata_sha256: str) -> None
```

`AttachmentGrant` fields: `grant_id:str`, `revision:int`, `state:active|revoked`,
`project_id`, `stage_id`, `owner_subject`, `profile_id`, `provider_id`, `endpoint_id`,
`principal_id`, `stage_definition_hash`, `parent_stable_id`, `attachment_id`,
`evidence_capture_id`, `parent_source_hash`, `metadata:AttachmentMetadata`,
`metadata_sha256`, `request_id`, `previous_revision_hash:str|None`, `revision_hash`.
Unannotated fields are strings. Metadata digest is existing canonical `content_hash`
of the DTO's five fields, not caller-supplied permission. IDs are nonempty ASCII
decimal strings without leading zero, max64, never keys/URLs; size is a nonnegative
integer (not bool). Filename is data, never a path; content URI is never printed by
the command. Missing/malformed fields are unsupported, not empty success.

Derive grant from owned **latest complete primary-parent capture**, explicit
attachment ID and exact metadata, plus current stage/profile/source resolution.
List only complete consistent primary metadata; no credential IO. Grant does not
authorize every attachment on the parent. Use existing Project CAS, transactional
ORM current/append-only revision and command-digest patterns; separate attachment
kind prevents an ID collision with E or accidental G use-consent lookup.
Atomic audits: `input_attachment_granted`, `input_attachment_revoked`.
Same command/payload/revisions replays current state without audit or reactivation.
Different payload under the key conflicts; no renewal or regrant of a revoked
lineage. No replacement of the metadata bound to an existing grant.

## Capture, binary SPI and provenance

`ProjectCaptureService.capture(context, *, cancel_requested=None,
dependency_reads=(), attachment_reads=()) -> CaptureReceipt`; max one attachment,
and reject simultaneous nonempty dependency/attachment selections in this slice.
No selection leaves original intent/manifest/snapshot serialization unchanged.
Existing trusted constructors inject the same real supplemental owner into capture,
provider access and raw reads. No per-call authorization boolean/callback/client.

`ProviderAccessService.capture_attachment(lease, *, grant_id, expected_revision,
parent_marker, attachment_id) -> AttachmentObservation` accepts only its own lease.
Preflight current grant before credentials or archive admission; then verify actual
principal, same-lease primary membership and consistent current parent metadata.
Fetch `/rest/api/2/attachment/{explicit_id}` through that original session, with no
body; match its explicit ID, filename, size, MIME and content URI against the parent
and grant. Permission failure denies. Recheck grant after metadata and immediately
before target GET. Recheck current parent metadata after the body under the same
budgets and before finalization, in addition to existing final source verification.
Historical source hash is provenance, not permission for today's different metadata.

New SPI DTOs in `provider_sync.app.spi.capture`:
- `AttachmentBinaryTarget(parent_stable_id:str, attachment_id:str, content_uri:str,
  size_bytes:int, mime_type:str, metadata_sha256:str, grant_id:str, grant_revision:int)`.
  Construct internally from checked current metadata and authority, never public
  request JSON. No generic arbitrary-URL fetch method.
- `RawBinaryResponse(status_code:int, content_type:str, body:bytes, partial:bool,
  error_code:str|None, content_encoding:str|None, content_length:int|None,
  final_url:str)`. No headers/credentials persisted. Complete requires transport
  framing verification; content_length is diagnostic, not proof.
- `CapturedBinary(raw_page_id:str, page_key:str, request_fingerprint:str,
  sha256:str, size_bytes:int, content_type:str)`.
- `AttachmentObservation(metadata:AttachmentMetadata, raw_page:RawPageRef,
  usage:RequestUsage)`, exposed through `provider_sync.app.api.access_contracts`
  for PM consumers. No cross-module import of private SPI or new boundary edge.
  No attachment in `SnapshotInput` or membership.

`BoundCaptureReader.read_binary(target, *, timeout, max_bytes) -> RawBinaryResponse`
uses the existing selected requests session and bounded stream/close discipline.
`CaptureSession.get_binary(target, *, item, page_key) -> CapturedBinary` shares
request/byte counters, deadline, service-created guards and sink with JSON.
No reset, refunded budget, hidden retry or alternate network service.
For positive remaining allowance, the binary budget oracle exercises a bounded GET
and retains its consumed partial prefix. Total-limit failure is CAPTURE_DOWNLOAD_LIMIT
when original remaining download allowance binds; response-limit failure is
CAPTURE_RESPONSE_LIMIT when the per-response cap binds. Prior JSON bytes are charged.
The total case uses response65536/download8192/payload20000; the response case uses
response8192/download262144/payload20000. Both assert actual body GET and bounded
prefix, not interchangeable errors or a metadata-only preflight surrogate.
`ArchivePageSink` gains optional `append_binary=None` (old constructors unchanged),
receiving `AttachmentPageInput(raw:RawPageInput, grant_id:str, grant_revision:int,
attachment_id:str, metadata_sha256:str)` from the existing public PM
`app.api.capture_archive`. Parent identity is raw.item, not an unscoped hash lookup.
The real archive adds `append_attachment_page(actor, intent, page) -> RawPageRef`;
ordinary append_page cannot declare a binary page as unguarded source JSON.

Use existing `objects/sha256/<digest>/payload`, quota admission and capture Git.
Under `captures/<id>/attachments.json` retain exactly:
`schema_version:1`, `role:"attachment_binary"`, `intent_hash`, `input` (original
context/resolution/required_parts/attachment_reads), `grants` (exact grant DTOs),
`entries` (zero or one). Each entry has `role`, `grant_id`, `grant_revision`,
`grant_revision_hash`, `parent_stable_id`, `parent_source_key`,
`parent_source_hash` (current primary snapshot), `metadata`, `metadata_sha256`,
`page_id`, `sha256`, `size_bytes`, `complete`, `failure_code`, `entry_sha256`.
Entry hash excludes only itself. All identities/hashes join the immutable admission
and actual main snapshot/current owner; rehashing forged metadata is insufficient.
Record binary role/grant revision in page intent before retention, including partial
diagnostics. Admission binds attachment selection and designated binary page IDs;
missing sidecar/entry/role cannot downgrade a binary page to legacy JSON.
Do not alter schema-1 old manifests; new selected captures bind the sidecar through
admission and original_input_hash, without adding attachment source-chain entries.

## Current reads, replay and failures

Both `read_attachment` AND existing `CaptureArchiveService.read_page` require the
same current owner/grant/revision/profile/source and latest retained primary
relation, including old successful captures. Hold the existing authority boundary
through checking and local byte read, and validate after read before release.
No live permission claim for offline reads. Changed local principal resolution or
metadata denies until a new qualified capture, never an old-cache fallback.
Use latest consistent retained primary observation even when the containing capture
is partial because its attachment failed; do not fall back past observed relation loss.
Unconfigured raw authority denies binary reads. Shared hashes do not confer rights:
authorize the exact capture/page role and provenance, not hash possession.
Unattributed/aliased binary page refs fail manifest validation. Legitimately separate
ordinary JSON provenance is unchanged; no global hash-based revocation policy.
Low-level ObjectStore is trusted storage, not a new public hash-read API.
OS access by the installation owner and already-written user output cannot be recalled.

Persist original request/capture/context/selection before body IO in existing capture
admission. Exact finalized replay rechecks current authority and returns the same
receipt without GET, new archive commit, key or budget; changed deadline/limits or
selection is `ARCHIVE_CAPTURE_CONFLICT`. A lost caller receipt uses that same call.
An unresolved persisted in-flight binary request is observation-only:
`INPUT_ATTACHMENT_CAPTURE_UNCERTAIN`, no redownload or automatic new deadline.
It may be finalized honestly partial by bounded recovery; no successful watermark.

Reuse existing owner/source errors, `INPUT_GRANT_REQUIRED/SCOPE_MISMATCH/
REVISION_CONFLICT/REVOKED/TARGET_INVALID/RELATION_CHANGED`, `INPUT_PART_UNQUALIFIED`,
`CAPABILITY_UNAVAILABLE`, `PROVIDER_AUTH_FAILED/PERMISSION_DENIED/
REDIRECT_UNSUPPORTED/NETWORK_ERROR`, `CAPTURE_*` limits/deadline and `ARCHIVE_*`
integrity/quota/conflict errors. New ProjectError codes:
`INPUT_ATTACHMENT_INCOMPLETE`, `INPUT_ATTACHMENT_CAPTURE_UNCERTAIN`,
`INPUT_ATTACHMENT_OUTPUT_UNSAFE`, `INPUT_ATTACHMENT_OUTPUT_EXISTS`.
New AccessError codes: `ATTACHMENT_URI_UNSUPPORTED`, `ATTACHMENT_ENCODING_UNSUPPORTED`,
`ATTACHMENT_RESPONSE_UNSUPPORTED`, `ATTACHMENT_SIZE_MISMATCH`, `PROVIDER_CLEANUP_FAILED`.
Malformed/absent grant preflight refuses without IO/mutation. Current relation loss
after parent IO returns a partial CaptureReceipt (`INPUT_GRANT_RELATION_CHANGED`)
with zero body GET. After admitted IO, limit/status/interruption/revocation returns
partial with the exact failure code, never a qualified blob. If quota/I/O prevents
even partial persistence, raise its typed archive error, leave auditable pending
admission, never fabricate a receipt. Read partial evidence as INCOMPLETE unless
current authority already denies. No diagnostic raw read bypass.
Normal close of response/session is required; failure denies successful binary
qualification with PROVIDER_CLEANUP_FAILED. Forced Job cleanup is failure evidence,
not successful capture or graceful source cleanup.

## Trusted local command contract

Extend existing `project_inputs.Command(supplemental_service=None,
capture_service=None)`; omitted dependencies use real composition, actor remains
`ProjectActor('local_operator')`. No actor/token/URL/recursive/model flags.
All output uses existing `{schema_version:1,result,error}`; failures exit1, success0.
List outputs metadata excluding content_uri; grant/history outputs public grant
identity/revisions/hashes, not source URLs. Capture outputs asdict(CaptureReceipt).
Read-file outputs `{capture_id,grant_id,grant_revision,sha256,size_bytes}`.

```text
project_inputs list-attachments --project-id P --stage-id S
  --evidence-capture-id C --parent-id I
project_inputs grant-attachment --project-id P --stage-id S --request-id R
  --evidence-capture-id C --parent-id I --attachment-id A --expected-project-revision N
project_inputs capture-attachment --project-id P --stage-id S --grant-id G
  --expected-revision N --parent-id I --attachment-id A --capture-id C --request-id R
  --deadline-at ISO_ABSOLUTE --expected-stage-hash H --execute-local
project_inputs read-attachment-file --project-id P --stage-id S --capture-id C
  --grant-id G --expected-revision N --output EXPLICIT_LOCAL_FILE
project_inputs revoke-attachment --project-id P --grant-id G --request-id R
  --expected-revision N --expected-project-revision N
```

Capture uses existing CaptureLimits defaults, never per-attachment budgets. Validate
expected stage hash before opening a provider. File output is exclusive/no-overwrite,
no symlink/reparse traversal, no downloaded filename construction or shell execution;
hold/recheck authority through output publication, remove owned temporary output on
failure. Do not print payload/URLs/auth. Operator-specified output is the only path.

## Authority matrix, gates and bounded increments

| Owner / producer | Changed authority / concrete consumers | First falsifier |
| --- | --- | --- |
| PM input grants/ORM, existing command | Primary attachment custody; list/grant/replay/revoke audit and CAS | H1/H2 local workflow, foreign/unobserved and selection rejection |
| provider access/lease/Jira reader/session | Same-lease exact resource/current relation/original budget | H2 direct missing authority; H3 source/removal/revoke; H4 stream; H5 budget |
| Archive admission/page intents/ObjectStore | Binary role and exact byte provenance, not JSON snapshots | H4 positive exact bytes, H6 rehashed/unattributed index |
| archive_reads.read_page and supplemental read | Current raw/cached access, no hash/legacy bypass | H3 old-page revoke and H6 unconfigured/profile-disabled raw reads |
| PM summary_input, summary_delta, summary_supplemental | No binary model purpose or membership | H4 v4 empty supplemental proof; unchanged E/G oracles retained |
| project_inputs, default container/capture factory | Usable trusted-local workflow, not only API | H1 injected real owners; implementation must separately check default composition |

Gate: **governance** (permission, audit and cross-module archive contract), with
focused producer/consumer L0/L1 first. No runtime/release claim. Six GWT groups and
exact 41 proposed nodes are in the delta and inactive append; the unmarked producer
node and two installed-parser setup cases are not acceptance features.
`length-prefix` retains its ID as an adversarial **delivered-body SPI** check only;
the real urllib3/http.client/BytesIO setup demonstrates complete declared-length
body boundaries (extra socket-stream bytes excluded) and truncation rejection.
Neither is binary-provider or raw-socket-stack qualification. First check: collection then
missing-interface xfails before lazy source setup. One separate real producer Job.
No host lane, dotenv, external test network, real database, L2,8017 or migrations.

At most three implementation increments; these are sequencing gates, not deferred safety:

| Increment | Required before exposure | Verification/activation boundary |
| --- | --- | --- |
| H.I1 | H1/H2 owner/API/CAS/metadata selection and non-network grant/revoke command plumbing | No binary GET, retention or read-file activation |
| H.I2 | H3/H4 custody **together with** H5 original budgets and persisted pre-IO no-redownload intent; H6 binary role/provenance/current-authority guards on attachment AND legacy raw reads | First internal GET/retention only after all guards exist; prove positive bytes plus revoked/unconfigured/raw-role refusal and unresolved-request no-redownload. Default capture/read-file CLI remains gated |
| H.I3 | Focused recovery/adversarial/direct-consumer qualification and default command composition | Activate local capture/read-file only after I2 guards and H1-H6 acceptance; never add essential permission fences after body exposure |

Before implementation closure add focused CAS/audit rollback, unresolved in-flight recovery, metadata
permission denial, framed empty/chunked/truncated responses, path safety, shared-page
alias, default container/CLI and cumulative-summary exclusion checks at their actual
owners. Frozen business assertions must not be weakened to substitute these checks.

Likely affected existing selectors, **unchanged now**: `test_input_grants.py`,
`test_supplemental_input_proposal.py`, `test_supplemental_provider_authority_proposal.py`,
`test_dependency_archive_reads.py`, `test_capture_archive_security.py`,
`provider_sync/tests/test_provider_capture_gateway.py`, `test_jira_capture_contract.py`
and `test_capture_reader.py` (the latter two under `provider_sync/tests/`).
Shared D/E helpers and G oracles are not
edited; new support only overrides HTTP responses. Report/export/UI/Grafana remain
non-goals; any binary exposure there triggers purpose/current-read/runtime gates.
Implementation closure additionally needs isolated Django check, boundary gate
(baseline62/allow edges unchanged), scoped size/whitespace and strict OpenSpec.
Preparation estimates: collection/xfail <30s; one genuine metadata capture <=300s.
Each original owned Job has300s plus original cleanup5s, never extended. Estimates
are not measured acceptance; retain raw command/stdout/stderr/Job/JUnit.
