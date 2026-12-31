# HSD next-step contract clarification

Status: **documentation-only; no business/data operation admitted**. The prior single metadata
operation is consumed. This is a contract request, not another execution ledger or grant;
`tasks.md` remains the execution owner. It does not authorize another metadata, identity,
query/count/page, token, impersonation or model operation.

The owner later separately authorized one bounded `GET /user` structure observation.
[Its receipt](evidence/hsd-user-structure-observation-2026-12-17.json) records one successful
send and normal cleanup: the observed root is an object with `user: string`; remaining
withheld-name properties also had string values. No raw values or unknown names were
retained/exported. This supplies a candidate structural observation, not a complete
field contract or effective-principal proof. That new single-operation grant is also
consumed; neither this document nor the observation authorizes another request.

## Checked local references

The supplied CLI repository contains two cached representations; neither was refreshed
from a live service during this lookup. The following differences prevent silently treating
them as one current, unambiguous server contract.

| Question | Cached Markdown | Cached Swagger sibling |
| --- | --- | --- |
| Requester self-information | `GET /user`, `whoAmI`, “get information about yourself”; optional identity/app headers and `verbose`/`expand`; no response schema | Same route/operation ID; explicit200/401/500 descriptions, but no response schema. No operation/global security declaration establishes effective-principal semantics. |
| Saved-query execution | `GET /query/execution/{id}`, operation ID `getQueryWithSimpleSearch`; `id` shown as optional long | Same route, operation ID `executeByID`; `id` is required integer. |
| Paging | `start_at`: “Start Row”; `max_results`: “End Row”; no listed defaults | `start_at` has default1. `max_results` still means “End Row”, with no default or maximum supplied. Inclusivity and completion/continuation semantics are not defined by these fields. |
| Verbosity | Boolean parameter | Boolean type with the string enum entry `'Y'/'N'`; do not guess its wire encoding. |

References in `D:/AIGC/applications.ai.agent.tools.hsdes/docs/platform/`:
- `HSD-ES API.md:4599–4619` and `2695–2722`;
  SHA256 `f6346d029722cec37a4d9c9bb569850a13ac10082efa733ab879b6db1cda3a9c`.
- `hsdes-api-swagger.json:13266` (`/paths/~1user/get`) and `7744`
  (`/paths/~1query~1execution~1{id}/get`);
  SHA256 `5b576ff64bced0fe0ddbf19e27917fb444f51c03155ad1b0312dba7a44e6bd51`.

The earlier bounded Markdown read was incomplete: the Swagger sibling does add a paging
start default and explicit `/user` status descriptions. It still does not fill the decisive
schema/identity/range gaps. These are observations about the inspected cached materials,
not a universal assertion that HSD has no authoritative contract elsewhere. Research files,
private response captures, private targets and credential files were not used for this lookup.

## Authorized live Wiki consultation

The owner subsequently explicitly authorized opening the official Wiki in ego lite,
for documentation/schema lookup only. The Wiki opened without a login prompt. No
business API link, token operation or executable example was invoked.

- [HSD-ES API](https://wiki.ith.intel.com/spaces/HSDESWIKI/pages/954011548/HSD-ES+API)
  confirms integrated Kerberos on Windows as the preferred authentication option.
- [Intro to REST API](https://wiki.ith.intel.com/spaces/HSDESWIKI/pages/1601554698/Intro+to+REST+API),
  section **Paging through the Query results**, states a default of100 results and
  a default `max_results` threshold of150K records. These are documentation facts,
  not permission to retrieve that volume or a guarantee of bounded server work.
- Its Python example uses `page_size=50`, places that value in `max_results`, computes
  `start_page=1 + page_size * page_index`, appends that start to each request, and
  reads `total` and `data` response fields. The sample was parsed as data, not executed.
  Only paging arithmetic was extracted; raw URLs, example query identifiers, auth
  values and response bodies were not exported to chat or code Git.
- This is concrete **count-style paging usage** despite the cached “End Row” wording.
  It narrows the gap, but does not silently establish a complete response schema,
  effective-principal contract, all boundary cases or ordering/completeness guarantees.
- The Wiki-linked [REST documentation](https://hsdes-api.intel.com/rest/doc/) and its
  displayed [Swagger document](https://hsdes-api.intel.com/rest/swagger.json) were then
  read, with28 known business/auth route prefixes blocked in the documentation page;
  no Execute/Authorize control or business endpoint was invoked. The narrowly projected
  documentation receipt is `D:/AIGC/hsd-contract-docs-20261217/current-spec-projection-01.json`
  (observed2026-12-17T07:31:45.312Z). The current document identifies query GET as
  `executeByID_1`, still describes `max_results` as End Row, still has the boolean/Y-N
  verbosity inconsistency, and supplies no response schema for either operation.
  Therefore these remaining gaps are not explained merely by an outdated local Markdown.

The Wiki supplies more information than the earlier cached-only lookup. The request
below is now specifically for resolving the remaining inconsistencies and identity/schema
rules, not for rediscovering the documented default and example progression.

## Offline CLI consumer schema—not another live observation

A subsequent source-only check found a concrete client-side schema that the two cached
API documents did not supply. This narrows the request for owner material; the earlier
claim of insufficient documentation was not an exhaustive search of the CLI implementation.
No CLI command, authentication, provider request or response-capture read was performed.

The downloaded CLI checkout is at `e7506b1a6efca9dab5df240f1b1d6cbfa10a0fcb`.
The three inspected source files have no tracked working-tree changes:

| Source | Git blob | SHA256 of inspected file bytes |
| --- | --- | --- |
| `src/core/types/hsdes/auth.ts:54–64` | `f9eb3b315a2996a90bc95baed7661a6cac1b8f1e` | `fa3e9e1ab84ba757f44737467ea34de577431dbf293aa1c2802ddb14f995fc95` |
| `src/features/auth/projections/user.ts:86–88` | `0a0e7f4e8278f4441612b820d6b91661128c47a6` | `a83050f59bf7aeede84d02dd2135f4ce066d2651e9f9315b3d604413b3289c96` |
| `src/features/auth/commands/whoami.ts:28–99` | `386fe371e16e9d60625f5639a300cee8b1ad9a70` | `57b8b3a65ff4fe3383cafac0540483fbec6bff57eb4830b0ee773c2f49e2d5b8` |

`unwrapWhoAmIResponse` applies `WhoAmIResponseSchema` to the primary `GET /user` result.
The validator requires these five string fields; this is a **client expectation**, not a
newly verified server guarantee of requiredness, completeness, nullability or stability:

```typescript
type HsdWhoAmIBaseCandidate = {
  expand: string;
  original_user: string;
  user: string;
  host: string;
  uuid: string;
};
```

The same schema additionally declares optional `manager`, `personal` and `groups` arrays.
Those expansions were not requested or observed in our authorized bare-user operation.
The command maps `whoAmI.user` to its output `idsid`; that output name is not an additional
response field. It takes `via` from local CLI identity context, not the response body.
Do not infer that `uuid` is a stable person ID, or that `user` is the effective authorization
principal, from these names or the mapping alone.

The CLI `whoami` command also performs a secondary `GET /security/user`, independently
of the primary call. Running it is therefore **not** equivalent to the approved single
`GET /user` operation. It was not run; neither endpoint gains a new grant from this lookup.

The earlier live observation remains unchanged: only `user` was publicly named, other
names were discarded, and their values were strings. We cannot retroactively identify
those withheld names with the five names above or count this source lookup as live proof.

## Owner clarification — 2026-12-17

The owner has now supplied the requested information, rather than only selecting an option:

- Confirmed that the current server adopts the five base field names `expand`,
  `original_user`, `user`, `host` and `uuid`.
- Reported that the identity identifier remains stable across re-login and account rename.
  This is owner-reported stability, not a new runtime experiment or a field-specific
  immutable-identifier guarantee.
- Explicitly remained unsure about the meanings of `user` and `original_user`, suggesting
  that they probably represent the enterprise username. Keep that uncertainty; the reply
  does not identify which field is the effective authorization principal.

Field names are therefore owner-confirmed; the string types and client-requiredness still
come from the inspected CLI schema. The earlier sanitized live observation keeps its own
narrow scope. The supplied account example is omitted from these records, not copied,
hashed or used as a new request target. This reply grants no additional provider operation,
impersonation, deployment activation, data export or human Checkpoint2 acceptance.

## Offline CLI query schema and request boundaries

A bounded follow-up inspected five more source files at the same CLI commit above,
with no tracked changes in these files. No query, count, metadata request or CLI command
was executed. This is consumer implementation evidence, not qualification of the documented
query GET operation or permission to switch methods.

| Source | Git blob | SHA256 of inspected file bytes |
| --- | --- | --- |
| `src/core/types/hsdes/query-execution.ts:32–43` | `46b73279e437143be9e0e0b7d50d27c28db36bca` | `5e7e947aef9c56ade51e3ac8e4afec449e05c700e0fb924045298dcd98ae5ad1` |
| `src/features/query/commands/run.ts:423–460` | `fc05eabb63d9fa8097cde87f20b096f5a6695a35` | `0e18d64adc2d85585b9d7468ae288103d426c6af14d2bea00c3dd68ddcb635d0` |
| `src/features/query/commands/show.ts:59–74` | `8031921dbc99574f2bd020cf5e4df24e883b8797` | `c2150057da9080381932c2b48ceefac0a170c1101a28293062dedd2dfee81f3b` |
| `src/features/query/projections/result.ts:218–235` | `115c3170f4c8850a2638a6661b0f0b77e76356a7` | `f85c6cefbbe2cbfe18c81706ae706b6f7eb27a35ae3a518502c6e60a08913321` |
| `src/core/paging.ts:16–26` | `99b807183b425749f5fdb8ddb0275312be2b3bc4` | `7e72c55c61fc0e479b707f9fd4335c5d6b35916b507e9a204fadce9d6e8aa878` |

The declared client envelope is:

```typescript
type HsdQueryExecutionCandidate = {
  data: Array<Record<string, unknown>>;
  total?: number;
  expand?: string;
  start_at?: number;
  max_results?: number;
};
```

- The declaration requires a `data` array but permits `total` to be absent. It does not
  constrain `total` to a nonnegative integer or specify individual business row fields.
  It therefore does not prove a mandatory count, row identity or selected-part coverage.
- The inspected native saved-query planning branches use **POST** `/query/execution/{id}`
  with an empty object body and default `start_at=1`. The ordinary branch first plans
  GET `/article/{id}` for query metadata. This is not a single metadata GET or a direct
  implementation of the previously inspected query GET contract; other execution paths
  were not exhaustively reviewed.
- `query show` plans GET `/query/MetaData`; `--count` additionally plans a query execution
  **POST** with `start_at=1,max_results=1`. The flag is not a metadata-only inspection and
  supplies no authority for a count probe.
- With a supplied start position, `pagingFields` generates `next_page` locally through
  `computeNextStartAt`. Empty results stop; otherwise next is `startAt + returned`. With
  a known total it continues only when next is at most total; without a total it suggests
  continuation when the returned count reaches the page size passed by the wrapper.
  That size is `effectiveMaxResults ?? SERVER_DEFAULT_MAX_RESULTS`, so the CLI can suggest
  continuation without a caller-supplied total or page size by using its own default.
  This lookup does not establish the default constant's numeric value or server validity.
  The continuation is client-derived, not a server-returned cursor or completeness proof.

These sources reinforce the documented count-style usage but do not settle the GET/POST
contract relationship, the conflicting “End Row” description, server limits, ordering or
snapshot stability. Neither an empty page nor an absent client `next_page` alone is promoted
here to proof of complete, permission-correct provider coverage. No donor implementation
was copied into Dashboard and no acceptance criteria, provider admission or grants changed.

## Actual Dashboard capture requirements

A bounded independent source review checked the selected production factory, capture entry,
principal DTO, final consistency check and existing refusal acceptance. The inspected source,
spec and feature manifest are unchanged from engineering commit `2e72927` at documentation
HEAD `09c2ffd`; this was checked with an exact-path Git diff, not a new test run.

- `provider_sync/app/api/access_contracts.py:157–163` defines a principal as provider,
  endpoint, principal ID, verification time and an optional evidence-page reference.
- `provider_sync/app/api/access.py:65–91` admits an available adapter, checks the selected
  profile/provider/endpoint, verifies its connection identity and rejects a changed retained
  source resolution. `provider_sync/services/capture_lease.py:125–148` rechecks identity
  before completion and compares exactly `(provider_id, endpoint_id, principal_id)`.
- The needed identifier is sufficiently distinguishing and stable **within that scoped
  retained binding**. These inspected contracts do not demand a globally immutable UUID,
  rename-transparent continuity, unchanged timestamps/evidence references or full expanded
  profiles. A changed identity may fail closed rather than silently rebind. The earlier
  request for invariance across account rename was broader than this consumer requires;
  keep the owner's answer as reported information, not an additional acceptance gate.
- The meaning of the selected principal field still matters. A known string field or a
  displayed username alone does not establish whose authority applies to that connection.
  Nothing here chooses `user`, `original_user` or `uuid` by guesswork.
- `provider_sync/app/api/access_factory.py:21–29` registers only Jira in this production
  factory. HSD is not one field mapping away from activation. An admitted HSD adapter must
  implement the existing `verify/resolve/enumerate/capture` SPI (`provider_sync/app/spi/capture.py:79–83`),
  with qualified query resolution, paging, item/part decoding and truthful coverage.
- Existing LISTS-D-6 acceptance and `provider_sync/tests/test_provider_capture_gateway.py:48–55` preserve
  refusal of unqualified HSD or missing adapters before connection resolution. They do not
  prove an HSD positive path, nor require permanently rejecting a subsequently qualified
  adapter. This is an identified readiness gap, not a newly failing test or a scope waiver.

The dedicated official **User Apis** Wiki document (page3016990262) was also opened under
existing documentation-only authority. Initial navigation committed but hit its15s load
wait; the same Page subsequently showed complete state and the expected document identity,
without a reload. A restricted field-name scan found no `original_user`, `whoAmI`,
`impersonation`, `principal` or `uuid` mention in the inspected prose projection; code,
examples and tables were excluded. This was not exhaustive semantic review and supplied
no principal-field proof. No business link or API action was executed; the task finished
with only the documentation result Page retained for the owner.

## Minimum material needed

A provider-maintainer contract excerpt or current authoritative schema should specify:

1. For the selected endpoint and integrated Kerberos with no impersonation/app-key header,
   which `/user` field identifies the **effective authorization principal**, what distinguishes
   `user` from `original_user`, and what scoped stability/reuse rules support the retained
   binding. Global UUID permanence and unselected app/impersonation modes are not added gates.
   A query owner, Windows label, schema-valid body or HTTP200 alone is not that identity proof.
2. The owner has confirmed the five base field names; do not request that same confirmation
   again. The client string-type candidate above remains distinct from a formal server
   required/optional/null contract. Clarify any such remaining rule only when needed for
   admission; do not request personal/manager/group expansion merely to discover a principal.
3. Whether query row positions are zero/one-based, whether the end row is inclusive,
   omitted/invalid-bound behavior and hard maxima. Supply the result schema and a reliable
   completion/continuation indicator. Default `start_at=1` does not by itself settle all of this.
4. The minimal allowed result-field projection and relevant ordering guarantees for the
   already selected query. Use schema names and synthetic examples, not actual query IDs,
   work-item bodies, people, tokens, session identifiers or live response captures.

## Next live boundary—not yet authorized

After the contract is resolved, prepare one exact request packet before asking for a new
owner grant: private target/environment binding, operation/method, fixed parameters/fields,
finite sends/page/row/byte/time limits, Kerberos effects and cleanup/UNKNOWN settlement.
Reuse the demonstrated bounded transport/ownership controls where applicable. Do not
assume the old transport proof qualifies new response semantics or new operation permissions.

No `max_results=1` count assumption, guessed projection, repeated metadata call, token
operation, fallback authentication or diagnostic widening is the fallback for missing
contract material. Keep HSD production admission fail-closed until the required clauses
are actually qualified. Jira and already-qualified engineering/deployment/Outlook evidence
retain their own scopes; this gap must not erase them or imply Checkpoint2.
