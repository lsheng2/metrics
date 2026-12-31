# W3.LISTS.C Proposed Acceptance Packet

Status: APPROVED FOR IMPLEMENTATION at scoped Checkpoint1,2026-12-08T06:30:48.575+08:00,
for `b66dbdb2638b3fa424ffb2f7da83865aa0215b9d`. This is not feature qualification.
`tasks.md` remains the only ledger.
Implementation update,2026-12-08: C1-C5 are technically qualified; see
[C5 closure receipt](evidence/provider-list-c5-ui-proof.json) and the current
[reporting guide](../../../docs/current-baseline/project-reporting.md#固定列表审批基础).
The approval-time results below are historical. The five-group budget is spent;
this is not D, real-state activation, Checkpoint2 or parent closure.
This narrows the C portion of `provider-lists.md`; A/B remain unchanged and D
remains separate. The exact proposed tests and append-only manifest patch are
the approved C oracle, not replacements for the existing SUMMARY oracle.

## Outcome, Non-goals And Budget

An owner can inspect a supplied workbook, preview a complete identity projection,
confirm one immutable list and Stage atomically, replay that command, and read
the approved population without treating it as permission to capture or run AI.

No list-upload UI or `project_lists` command, fixed-population capture, dependency
or attachment bodies, historical importer, HSD online qualification, real-data
migration, runtime promotion, scheduler or external activation is included.
Source-independent local archive and report configuration retain their existing
authorization; C is not an inspection-only lock on every Stage operation.

Approved implementation budget: five acceptance-group milestones, then re-plan.
Each milestone first identifies its exact producer/consumer files and focused
checks; split module-crossing consumer work before execution. No old validation
deadline is extended. Real-state actions retain their separate permission gates.

## Public Contract

The proposed API module is `project_management.app.api.provider_lists`.
Values are framework-free `@dataclass(frozen=True, slots=True)`; ordered values
use tuples. No caller-supplied descriptor or approval object is write authority.

```text
WorkbookSelection(sheet: str, column: str, first_row: int = 2)
SafeListProfile(profile_id, provider_id, endpoint_url, endpoint_id,
                enabled: bool, decoder_revision)
ListParserPolicy(schema_version=1, parser_revision, openpyxl_version,
                 bounds: SpreadsheetBounds, max_items: int)
SelectedRawRow(row: int, cell: str, raw_value: str | int | float, token: str)
ApprovedIdentity(provider_id, endpoint_id, stable_id,
                 display_key: str | None, row: int, cell: str)
ApprovalProjection(schema_version=1, project_id, profile: SafeListProfile,
                   principal_id: str | None, workbook_sha256, workbook_size,
                   parser_policy: ListParserPolicy, selection: WorkbookSelection,
                   selected_rows, diagnostics, identities)
```

`diagnostics` preserve A's complete bounded row/cell/code/severity/value/
value_truncated/duplicate_of values. Inspection returns project/profile/source
SHA/size/sheets. Preview also returns selection, raw rows, diagnostics, candidate
identities, optional B resolution observation, optional approval projection/hash
and population hash, and `can_confirm`. Invalid input never returns an approvable
subset. Metadata returns list/project/Stage identity, Stage key/name, stored
profile/principal, hashes, selection/policy, source SHA/size, count and created_at;
population adds its ordered identities, not workbook bytes or credential metadata.

```text
build_project_list_input_service(*, registry_loader, resolver_factory,
                                identity_resolver=None) -> ProjectListInputService
build_frozen_list_reader() -> ProjectFrozenListReader

inspect_workbook(actor, project_id, profile_id, load_bytes, *, bounds=SpreadsheetBounds())
preview_spreadsheet_list(actor, project_id, profile_id, load_bytes, *,
  selection, source_sha256=None, online_resolution=None,
  bounds=SpreadsheetBounds(), max_items=500)
confirm_spreadsheet_stage(actor, project_id, *, key, name, profile_id, load_bytes,
  selection, expected_source_sha256, expected_approval_hash,
  online_resolution=None, bounds=SpreadsheetBounds(), max_items=500) -> StageSummary

metadata(actor, project_id, frozen_list_id) -> FrozenListMetadata
read_population(actor, project_id, frozen_list_id) -> FrozenListPopulation
read_artifact(actor, project_id, frozen_list_id) -> bytes
```

`online_resolution` is the existing B `ProviderRequestContext`, not a boolean or
new credential store. A new approval checks owner/project/profile before invoking
`load_bytes`, at most once. Factory construction performs no workbook/credential IO.
Exact DTO/error expectations are bound by the proposed test and support files.

## Canonical Data And Persistence

Reuse `capture_values.canonical_bytes`: UTF-8, sorted keys, compact JSON, finite
numbers. Hash original bytes for workbook identity, the explicit projection for
approval identity, and ordered identities for population identity. Keep A's
`raw_value` type and duplicate-row provenance; identities follow first occurrence.
Do not add duplicate archive/profile/policy fingerprints to the new projection.

Policy records actual bounds/max_items, `openpyxl==3.1.5` and
`provider-list-parser-v1`. Decoder revisions distinguish `jira-stable-id-v1`
from offline-only `hsdes-numeric-unverified-v1`. Canonical metadata is bounded
at 1,048,576 bytes without truncation. Source-byte and A limits remain enforced.
The profile projection is an explicit safe whitelist, never a serialized
connection object. Credentials, usage, verified_at and issue updated values
do not enter the approval hash. B retains its stricter transport/drift checks.

Offline numeric identities have no verified principal or display key. Jira keys
require complete verified B resolution. HSD online remains refused before
credential access. Formula/error/partial/duplicate-resolved identities do not
become a confirmed subset. Invalid parsed input refuses confirmation with
`INVALID_SELECTION`; changed otherwise eligible source/projection uses `SOURCE_CHANGED`.

Confirm checks owner-bound existing Stage key before current source access.
Exact stored replay survives archive/profile/file loss without new IO, revision
or audit; conflicting fields remain immutable. A new command reconstructs its
projection, checks expected hashes, and uses the existing owned-project lock and
one transaction for list, Stage, audit and revision. Recheck owner/archive/limit/
safe metadata at commit; network IO stays outside the lock. Failure rolls back
all effects. Equal concurrent commands converge on one winner; different
projections refuse, with bounded existing busy semantics and no hidden retry.

`ProjectFrozenList` links project and Stage, stores approval JSON/hashes and
original workbook bytes, and offers no mutation/deletion API. No real database
migration is authorized here. Reader checks approval/population/Stage binding;
metadata/population queries omit the BLOB. A damaged BLOB only prevents artifact
retrieval; corrupted approval/population/linkage fails closed.

## Catalog And Operational Exposure

Add optional `ScopeSelection.frozen_list_id`; it is exclusive with `scope_id`.
One codec preserves the exact existing profile_id/scope_id layout and omits the
new key when None. Preserve stored Jira/HSD descriptors and hashes, not parallel
legacy runtime call paths. Catalog resolution takes actor and project_id.
Its list branch verifies owned storage, not caller-provided hashes or query text.
Use a compact `frozen_work_items` descriptor containing list ID, approval/
population hashes and count; it must fit the existing query bound for500 long IDs.

The pure necessary predicate `supports_capture_query_kind` is not a permission
check for archive/series APIs or a substitute for provider/principal qualification.
Existing local archive bootstrap, series/policy CAS and workspace configuration
remain available under their existing guards. They do not prove source coverage.
Refresh/capture/AI/summary/completion operations remain unsupported until D.
Refuse them after valid owner/Stage admission but before subordinate state,
credential/provider/model effects; stored cancellation retains its own semantics.
The actual CLI preflight must precede local runtime acquisition/composition,
not merely run inside `submit`. Existing dynamic-source behavior is unchanged.

Workspace availability is derived from the owned Stage as top-level
`source_capture_supported`, `refresh_supported`, `ai_supported`; runtime readiness
remains separate. These are display facts, not mutable configuration or authority.
No blanket page denial or hidden feature flag is introduced.

## Frozen Oracle And Approval

| Group | Observable requirement | Nodes |
| --- | --- | --- |
| LISTS-C-1 | Exact projection/bytes/complete identities; safe refusals | 2 |
| LISTS-C-2 | Owned immutable replay without current-source IO | 1 |
| LISTS-C-3 | Atomic rollback and independent-connection convergence | 2 |
| LISTS-C-4 | Exact codec, owned catalog, compact population and tamper distinction | 2 |
| LISTS-C-5 | Early operation admission with allowed local configuration retained | 3 |

Tests: `project_management/tests/test_provider_list_approval_proposal.py` and
`provider_list_approval_proposal_support.py`. Each node is non-strict xfail with
its exact group reason. The exact append in `provider-list-approval-manifest.patch.json` was approved and
applied; the seven existing SUMMARY entries are unchanged.
All five scenario names are in the change's project-reporting delta spec.

Current results demonstrate intended missing-API XFAILs, not exercised business
assertions. Shared test-DB concurrency is not file-backed/crash durability.
Stored assist continuation, command/signed-preview affected consumers and actual
rendered-browser qualification retain the triggers in the acceptance-owner report.
Implementation later requires strict xfail, affected-consumer checks and
`compute_done` against the human-approved actual manifest.

Source design: external contract SHA256
`021f2a22f30cdca721a54a737ebc5f12a9ef3578fdbb539adb6ec35f6c5553c5`;
acceptance-owner mapping SHA256
`8d36fefc5af85392f8e8b5d174e19ea9940544e18899ffe06aac8aafe6af180f`.
The acceptance-owner amendments and executable tests refine the older draft.
The owner approved their exact scoped Checkpoint1 before implementation.
Docs impact now: proposal only; current product behavior is unchanged. Future
implementation must update the human API/architecture/CLI guide, not this draft alone.
