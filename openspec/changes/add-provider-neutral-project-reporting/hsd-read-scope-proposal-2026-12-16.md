# Proposed finite HSD metadata read scope

**Scope reference, not a standing execution grant.** The owner first requested this proposal
on 2026-12-16, later authorized real transport/native authentication, and explicitly approved
the Kerberos-only compatibility trial and its ordinary system-cache/UNKNOWN effects.
That single observation is now recorded in `evidence/hsd-bounded-metadata-observation-2026-12-16.json`;
it does not establish complete provider readiness or authorize another operation. Current
execution state belongs only to `tasks.md`; this document itself grants no permission.
The local Dashboard instance remains stopped under the owner's separate decision.

## Goal and highest possible conclusion

Resolve a small, explicitly selected saved-query metadata/transport contract gap without
executing the saved query or retrieving work-item bodies. At most this packet can establish
its exact bounded metadata observation and named contract assertions. It cannot establish
complete HSD provider qualification, paging/part coverage, authenticated principal identity
from HTTP200 alone, production ingestion, model-use authority or Checkpoint2.

## Facts checked without execution

- The isolated CLI7.2.2 build/offline receipt is retained at
  `evidence/hsdes-cli-local-readiness-2026-12-13.json`; it does not qualify live transport.
- CLI `src/features/query/commands/show.ts:planShow` describes
  `GET /query/MetaData` with query parameter `id`. **`--count` adds a POST to
  `/query/execution/...`; it is forbidden in this proposal.** No CLI command was run here.
- CLI `src/core/constants.ts:HTTP_MAX_RETRIES` is2; `http.ts:runWithTransientRetry`
  can dispatch again for transport/5xx/429 failures. `executeOnce` adds a separate
  Negotiate-challenge replay outside that retry budget. Setting generic retries to0 alone
  therefore does not establish a one-send bound.
- `http.ts:runAttempt` supplies a timeout per attempt. `createAxiosTransport` does not
  explicitly configure this packet's redirect/streaming/body-budget controls. Output
  projection happens too late to serve as a transport-byte limit.
- Dashboard `provider_sync/app/api/hsdes.py:HsdesHttpClient.execute_saved_query` is a
  query-execution route, not the metadata operation. Do not substitute it just because
  it uses a GET or an existing authentication implementation.
- These source observations are not the provider's authoritative contract. The official
  reference remains `docs/development/provider-source-authority.md`; endpoint base,
  authentication, response interpretation and any supported projection require that authority.
  No official site, credentials or private response was accessed during this proposal.

## Proposed scope, if explicitly approved later

| Dimension | Proposed bound |
| --- | --- |
| Target | Exactly the single previously owner-selected saved query, on the explicitly confirmed environment/base URL. No enumeration, alternate query, article or fallback host. |
| Private target binding | Freeze exact base URL, route, query identifier, environment and auth mode in an owner-approved private local record before dispatch. Public records use an independently assigned opaque label, not a value derived from the identifier/URL. Target and raw-content digests stay private; hashing a numeric ID does not anonymize it. A placeholder or guessed target is not executable. |
| Method/operation | Only the contract-confirmed metadata GET; no query execution, `--count`, pagination, totals fetch, article, attachments, comments, token-management or mutation endpoint. |
| HSD sends | At most2 physical HSD HTTP sends to the identical approved metadata target: initial GET plus at most1 contract-supported401 Negotiate challenge response. The second send is optional, not a retry entitlement. Debit before dispatch. |
| Retries/redirects | Zero transient/network/5xx/429 retries, zero redirect following, zero alternate auth/host/transport fallback. A301/302/307/308 response stops even if it names the same host. |
| Time | One30-second monotonic operation budget including authentication, connect/TLS, headers, body and local validation; at most5 additional seconds for owned cleanup. Every send/read uses remaining time; no per-attempt reset. |
| Response body | At most65,536 application-delivered raw body bytes across ALL responses, including challenges/errors. Request identity encoding; refuse other Content-Encoding before decoding. Count before retention/parsing. No automatic larger-cap retry. |
| Response headers | Separate aggregate16KiB parser-input admission ceiling across all accepted header blocks: informational responses, challenges, final responses and accepted trailers. No header values are printed or exported. Checking normalized headers after parsing is not enforcement; if the selected framing/stack cannot bound input before unbounded parsing, it is not admitted. |
| Boundary meaning | These are application-layer response bounds, not a promise to cap TCP/TLS overhead, kernel buffering, server work or arbitrary native authentication traffic. Do not advertise them as wire-byte or cost guarantees. |
| Auth | Only the explicitly selected existing Windows integrated identity, if official contract and implementation support it. System-managed Negotiate message generation is part of authentication, not permission to create/rotate service API tokens. No password/cookie/token extraction, credential-store writes, auth-doctor/login or new identity selection. |
| Native auth limits | Before admission, identify the selected native mechanism/binding, possible mechanism fallback, ticket-cache reads/writes and auxiliary network work. System ticket-cache mutations are credential-state effects, not automatically exempt from the no-write restriction; unresolved or necessary unapproved effects keep readiness OPEN. Killing an owned helper does not prove cancellation in shared authentication services, which must not be killed. If the actual scope/deadline/observable settlement cannot be established without unauthorized initialization, do not initialize it experimentally or infer readiness from synthetic auth/CLI installation. |
| Storage | A new explicitly approved, ACL-protected local evidence directory outside code Git and model input. No raw response/body/header/query ID/auth material in chat, public logs, code Git, crash dumps or external reports. No existing raw files are read into the model. |
| Permitted report | Only owner-approved status category, dispatch count, elapsed/cleanup facts, byte counts, schema-check booleans and an independently assigned opaque target label. A digest may cover only the sanitized receipt AFTER allowlist validation, never the raw target, private response or authentication material. Private evidence paths must not embed the real query ID. Sanitization fails closed; deleting a known password substring or publishing a plain hash of a query ID is insufficient. |
| Stop | Oversize, deadline, schema ambiguity, unsupported auth/encoding, unexpected destination/operation, cleanup uncertainty or any budget mismatch stops the packet. Retain failure; no second target, tool substitution or expanded scope. |

A large Content-Length causes refusal before body read. With absent/chunked length, read
only within the remaining body allowance. If completeness cannot be established at the
boundary without consuming additional payload, report incomplete/limit-exhausted rather
than peeking beyond the cap or treating a truncated prefix as valid metadata.
If this metadata cannot fit, the next action is a documented server-side reduced response
or an owner-supplied sanitized contract extract—not a guessed projection parameter or a
silent quota increase. The proposal does not promise the existing target will fit64KiB.

## Required offline readiness before ANY live admission

The current CLI is **not admitted** to execute the live portion as-is. Reuse the existing
transport/ownership boundary where it can enforce the contract; do not fork the CLI,
rewrite product HSD semantics, add a second provider engine or use an unchecked fallback.
The implementation choice remains conditional on these demonstrated capabilities.

Use controlled local synthetic endpoints and synthetic auth; never real credentials or
private captured bodies. Before testing, name the exact counting/admission boundary and
any library read-ahead/buffering outside it. A callback that receives64KiB when only1KiB
remains has already broken a delivery cap even if it discards the chunk. Do not relabel
that as bounded delivery or silently redefine the cap as retained/projected bytes.
The selected stack must enforce bounded delivery and parser admission at the stated seam;
otherwise it remains inadmissible, and a different bound needs an approved revision.
Synthetic challenge tests cannot qualify real native-auth effects or shared-service cleanup.
Required controls must cover the actual HTTP-dispatch/read seam:

1. Exact method/route/parameter/host allowlist; attempts to execute/count/page or redirect
   are refused before any disallowed send. Same-origin redirects are negative cases too.
2. A successful one-send response; one permitted challenge/response; refusal of a third
   challenge leg; generic retries disabled independently of authentication replay.
3. 429/5xx, connect failure and unknown outcome do not trigger another send or refund a debit.
4. Slow authentication/headers/chunks share the original deadline; no read/parse/cleanup
   phase silently obtains a fresh operation budget. Owned watchdog/cleanup must be real.
5. Oversized declared/streamed bodies and headers, unexpected compression, an exactly full
   but unproved-complete body, and malformed/incomplete JSON fail closed without oversized
   retention or a fabricated schema pass. Content-Length alone is not the complete guard.
6. Canary secrets/IDs/challenge tokens in success, error, exception and logging paths do not
   reach the public receipt. Only the proposed non-content result fields may escape.
7. Candidate/helper/fixture/environment changes reopen the impact-first gate. Complete
   normal cleanup and original-key/request accounting are part of the result, not postscript.

Do not weaken the existing app's frozen assertions or build a production adapter from a
synthetic HSD payload. Offline transport controls prove the bounds, not real HSD semantics.
Record the exact candidate and implementation/test receipts before requesting live admission.
If no existing transport satisfies the controls, report the precise implementation gap and
its bounded proposal; no live call is the fallback.

## Required owner inputs and approval boundary

Before live admission, the owner must explicitly approve this fully specified new scope,
including the optional authentication replay, precisely disclosed native integrated-auth
and ticket-cache effects (if any are to be permitted), body/header/time bounds, protected
local evidence destination/retention and the public sanitized-receipt policy. The selected target/environment record and
authoritative metadata/auth contract must resolve; no guessed URL or unresolved placeholder
can be approved by implication. Approval may be staged: offline readiness only, then a
separate bounded live decision. A reviewer's favorable opinion is not that approval.

Actual response fields must be checked against the supplied contract. Query ownership,
Windows account labels, schema validity or HTTP200 do not prove the service-authenticated
principal. If the contract does not provide sufficient principal evidence, keep that clause
OPEN instead of adding an undocumented identity endpoint. Full query/paging/coverage/live
capture qualification requires its own later scope and observations.

This proposal does not authorize using the local Dashboard Basic password for HSD, reading
its private configuration for this purpose, restarting the deferred local instance, model
calls, report sending, migrations, data remotes or human acceptance.
