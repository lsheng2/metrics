# HSD next-step contract clarification

Status: **documentation-only; no live operation admitted**. The prior single metadata
operation is consumed. This is a contract request, not another execution ledger or grant;
`tasks.md` remains the execution owner. It does not authorize another metadata, identity,
query/count/page, token, impersonation or model operation.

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

## Minimum material needed

A provider-maintainer contract excerpt or current authoritative schema should specify:

1. For integrated Kerberos with no impersonation/app-key header, which `/user` response
   field identifies the **effective authorization principal**, its type and stability,
   and how human/app/impersonated identities are distinguished. A query owner, Windows
   label, schema-valid body or HTTP200 alone is not the required identity proof.
2. The exact `/user` response schema and required/optional fields. Clarify the verbosity
   type/encoding only if that parameter is needed; do not request personal/manager/group
   expansion merely to discover a principal.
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
