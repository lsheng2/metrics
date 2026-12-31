# Supplemental input: INPUT-E approval packet

Status: **approved for implementation**, checkpoint2026-12-08T20:26:04.886+08:00
at `3a18174`; see `tasks.md`. The authoring receipts below remain historical, not product acceptance.
R2 triggers: durable permission, public API, cross-module capture and revocation.
This is a contract attachment to the existing change, not another execution ledger.
`tasks.md` remains the sole frontier. No active manifest or frozen oracle succession occurs here.

## Outcome and boundary

Let the project owner explicitly grant one observed linked Jira stable item to one
captured parent, then capture it through the existing selected provider connection.
Keep it outside the stage population and current summary input. Default remains metadata only.
An old grant receipt is never current permission. A revoked dependency cannot be read
through the supplemental evidence API, even from an older successful capture.

No actual grant owner exists today. `SourceDependencyDefinition` is JQL resolution,
not permission. `JiraCaptureAdapter.capture` retains `attachment`/`issuelinks`
metadata with `BODY_NOT_REQUESTED`. `BoundCaptureReader` does not admit binary bodies.
Do not infer grants from metadata, endpoint similarity or existing cache membership.

## Authority matrix and falsifiable hypotheses

| Owner / producer | Changed authority | Concrete consumer / check |
| --- | --- | --- |
| PM `app/api/supplemental_inputs.py`, `services/input_grants.py`, `models_input_grants.py` (proposed) | Current owner/project/stage/source/parent/target grant plus append-only revision | `project_inputs` trusted command; E1 durable replay, CAS, foreign owner and audit |
| Same PM service reading the existing archive | Grant target comes from captured link metadata, not a caller URL/principal | E6 malformed/unobserved target and unqualified HSD: no provider or credential IO |
| PM `services/capture.py` + proposed `services/dependency_capture.py` | Explicit dependency reads bound to current revision, original capture intent and current source | E2 preflight denies before provider IO; E3 positive capture; E4 in-flight revoke |
| `provider_sync/app/api/access.py`, existing lease/session, Jira adapter | Composition-injected real PM authority; no per-call authority input; actual principal and shared budgets | E2 direct-provider refusal/current-link removal; E3 exact bytes; E5 exhaustion/source drift |
| Existing archive object store, proposed supplemental index | Role-separated retained dependency snapshot and immutable grant lineage reference | PM `read_dependency`; E3 read actual bytes, E4 old evidence denied; no main-member alias |
| Existing `summary_input.py`, `summary_delta.py`, immutable `metrics.project_summary@3` | **Unchanged** metadata-only summary authority | New current-summary non-regression; full summary integration explicitly deferred |

Local falsifiable hypothesis: only an active exact grant admits a single linked-item
read, and its result never becomes population membership or current-profile AI evidence.
The oracle rejects both "grant everything under the same endpoint" and "check only once
at grant creation"; positive archival rejects an implementation which simply denies all reads.

## Ten Given / When / Then examples

| Example / feature | Given / When / Then | Executable test suffix |
| --- | --- | --- |
| EXP-1 / INPUT-E-1 | Given owned captured metadata, when local CLI grants, replays, rejects stale revoke and revokes, then one durable grant/audit exists per transition; replay returns **current revoked** state without reactivation; another owner cannot inspect it. | `owned_cli_grant_replay_cas_and_revocation_lineage` |
| EXP-2 / INPUT-E-2 | Given absent, revoked, wrong parent/target/project/stage or stale-revision authority, when capture requests a dependency, then reject before credentials/GET/archive mutation. | `denied_dependency_does_zero_provider_io` (7 cases) |
| EXP-3 / INPUT-E-3 | Given a grant for 101 -> 201, when capture runs, then exact raw response bytes and a bound dependency snapshot are retained; 201 is not a stage member, 301 is never read, normal member read cannot expose 201. | `granted_dependency_retains_exact_bytes_without_population_expansion` |
| EXP-4 / INPUT-E-4 | Given an earlier successful dependency capture, when authority is revoked during the next response, then the next capture is honestly partial, neither old nor new dependency is readable as evidence, and no later GET uses the old grant. | `inflight_revocation_denies_old_evidence_and_never_completes` |
| EXP-5 / INPUT-E-5 | Given finite original request/byte budgets, when the dependency consumes the remaining budget or returns an oversized response, then no new budget/deadline is created and capture is partial, not evidence. | `dependency_consumes_original_session_budget` (2 cases) |
| EXP-6 / INPUT-E-5 | Given a grant bound to the original provider/endpoint/actual principal/stage, when principal, endpoint or profile eligibility changes, then the old grant cannot read the target under another source. | `source_drift_never_spends_grant_on_another_source` (3 cases) |
| EXP-7 / INPUT-E-6 | Given wildcard, raw URL or a target not observed in the parent capture, when grant creation is attempted, then reject without provider IO or durable mutation. | `grant_rejects_wildcards_urls_and_unobserved_targets_without_io` (3 cases) |
| EXP-8 / INPUT-E-6 | Given an HSD stage without a qualified body contract, when grant is attempted, then deny before credentials, without inventing HSD fixture semantics. | `hsd_grant_denied_without_credentials_or_fabricated_provider_contract` |
| EXP-9 / INPUT-E-2 | Given a real retained provider lease, when its service has no configured authority (even with a valid grant reference), or its configured real PM owner finds no grant, then the direct provider call denies without target GET, usage debit or archive mutation. | `direct_provider_refuses_unconfigured_authority_or_missing_grant` (2 cases) |
| EXP-10 / INPUT-E-2 | Given an active grant from historical 101 -> 201 metadata, when the current captured parent no longer links to 201, then zero target GET, honest partial capture and no dependency evidence; historical grant state is not rewritten. | `removed_current_parent_link_denies_target_despite_active_historical_grant` |

EXP-1 through EXP-8 live in `project_management/tests/test_supplemental_input_proposal.py`;
EXP-9/10 in `project_management/tests/test_supplemental_provider_authority_proposal.py`.
Prefix suffixes above with `test_`. Future imports are inside test bodies.
Only newly authored helpers moved to `supplemental_input_proposal_support.py` to keep
each new Python file below 400 lines; existing D/C/SUMMARY support is untouched.
Existing `CaptureScenario` is reused without modification: real PM API/ORM, frozen list,
Jira adapter, archive/object store/Git; only its external HTTP SPI is scripted.
Cheap isolated ORM/list setup runs before the missing future import. Real capture is
lazy until that import succeeds, avoiding repeated Git work for a known absent API.
The additional unmarked current-summary test qualifies the same complete metadata-only
capture/storage helper and both initial and two-version delta builders; it is a
non-regression, not INPUT-E acceptance. Missing API xfail does not qualify future bodies.

## Proposed public API and trusted host

Import from `project_management.app.api.supplemental_inputs`:

```python
@dataclass(frozen=True, slots=True)
class LinkedItemGrantRequest:
    request_id: str
    evidence_capture_id: str
    parent_stable_id: str
    target_stable_id: str

@dataclass(frozen=True, slots=True)
class DependencyRead:
    grant_id: str | None
    expected_revision: int
    parent_stable_id: str
    target_stable_id: str

class InputGrantAuthority(Protocol):
    def require_current_dependency(self, actor, project_id, stage_id, *,
                                   grant_id, expected_revision,
                                   parent_source_key: SourceChainKey,
                                   target_stable_id: str) -> None: ...

class SupplementalInputService:
    def __init__(self, project_api, archive): ...
    def grant_linked_item(self, actor, project_id, stage_id, request,
                         *, expected_project_revision): ...  # InputGrant
    def revoke(self, actor, project_id, grant_id, *, request_id,
               expected_revision, expected_project_revision): ...  # InputGrant
    def history(self, actor, project_id, grant_id): ...  # tuple[InputGrant, ...]
    def read_dependency(self, actor, project_id, stage_id, capture_id,
                        *, grant_id, expected_revision): ...  # DependencyEvidence
    # Implements InputGrantAuthority; raises on denial, never returns a permission boolean.
    def require_current_dependency(self, actor, project_id, stage_id, *,
                                   grant_id, expected_revision,
                                   parent_source_key: SourceChainKey,
                                   target_stable_id: str) -> None: ...
```

`InputGrant` is a frozen/slotted DTO containing `grant_id`, `revision`, `state`
(`active`/`revoked`), `project_id`, `stage_id`, `owner_subject`, `profile_id`,
`provider_id`, `endpoint_id`, `principal_id`, `stage_definition_hash`,
`parent_stable_id`, `target_stable_id`, `evidence_capture_id`,
`parent_source_hash`, `request_id`, `previous_revision_hash`, `revision_hash`.
Those source/owner fields are derived from the owned stage and exact retained
capture, not accepted as caller-supplied authority. Target must be a stable ID in
that parent's captured `issuelinks`; no recursive or wildcard grant. Attachment
IDs are not accepted by this linked-item-only API. An attachment grant later needs
its own exact parent + attachment ID and qualified resource binding.

`DependencyEvidence` is a frozen/slotted DTO containing `grant_id`, `grant_revision`,
`source_key: SourceChainKey`, `snapshot: SnapshotInput`. This is local dependency
evidence, **not model-input eligibility**. Retained page reads use the existing
`CaptureArchiveService.read_page` for exact bytes; archive audit access is not an
AI dispatch/export/evidence authorization path.

Proposed existing public `ProjectCaptureService` extensions:
`__init__(project_api, provider_access, archive, clock=None, *, required_parts=...,
supplemental_inputs=None)` and
`capture(context, *, cancel_requested=None, dependency_reads=())`.
No dependency reads without the real grant authority; default behavior is unchanged.
No `actor`, raw URL, token, profile override or new limit supplied through a dependency.

PM owns authorization and orchestrates the existing provider lease. Trusted composition
injects the real PM owner through the proposed optional constructor keyword
`ProviderAccessService(..., grant_authority: InputGrantAuthority | None = None)`.
The trusted factory wires the same owner into PM capture and provider access; `None`
means supplemental capability unavailable, never a permissive fallback.
Public method:
`ProviderAccessService.capture_dependency(lease, *, grant_id: str | None,
expected_revision: int, parent_marker, target_stable_id: str) -> ItemObservation`.
There is **no** caller-supplied callback, boolean decision, actor, principal or source
descriptor. A per-call `authorize` argument is not part of this contract.
Provider access must own the retained lease (a lease from another service is invalid).
It derives actor/project/stage from that lease's context and the parent SourceChainKey
from its actual verified principal, endpoint, parent marker and stage definition.
The injected `require_current_dependency` rechecks the real PM durable authority against
those values before each request and after responses/finalization. Any internal
session guard is service-created from this injected port, not accepted as call input.
The service also requires its same-lease consistent current parent snapshot to contain
the exact target relation before target IO; caller-supplied metadata is not relation proof.
Missing authority raises `AccessError('CAPABILITY_UNAVAILABLE')`; configured authority
rejects missing grants with `ProjectError('INPUT_GRANT_REQUIRED')`.
This does not relax `ProviderCaptureLease.capture_item` membership restrictions.
The existing selected lease's connection, session and `ArchivePageSink` are reused;
no second runtime, alternate provider client or per-target replenishment of budgets.
Provider code may derive the exact Jira issue path only from the validated stable ID.
The retained read checks current PM owner/stage/profile/source resolution and grant
revision. It does not prove live provider permission offline; actual principal is
verified through the selected connection when capturing, and must be requalified at
future AI dispatch boundaries. Neither archived identity nor a same-host URL is live
permission. A removed/changed parent link must fail fresh dependency admission; the
old captured relation is grant provenance, not proof that today's relation still exists.

Host entry is proposed `project_management/management/commands/project_inputs.py`:
`Command(supplemental_service=None)`, default real composition through PM container.
`grant-linked-item` takes only the flags shown in EXP-1; `revoke` takes project ID,
grant ID, request ID, expected grant and project revisions. Host derives
`ProjectActor('local_operator')`; no `--actor`, URL, token or recursive flags.
Output matches `project_lists` `{schema_version: 1, result, error}` redacted envelope.
This proposal uses the injected **real** service for the acceptance host. Default
discovery/composition and revoke-command plumbing need focused implementation tests;
the host is not a web/API or multi-user authentication design.

## Persistence, concurrency and errors

Proposed PM `ProjectInputGrant` current-authority row and
`ProjectInputGrantRevision` append-only lineage belong in `models_input_grants.py`,
registered by `models.py`; repository seam `out/input_grants.py`.
Use the existing Project revision/CAS + DB transaction boundary: owner validation,
command-key uniqueness, current grant transition, revision record and
`ProjectAuditEvent(input_granted/input_revoked)` commit together or not at all.
Immutable command payload digest prevents same-key/different-request replay.
Exact replay is owner-gated, creates no revision/audit/GET, and returns current
authority rather than the obsolete grant receipt. Revocation dominates stale revision.
No regrant/renewal in this first API; a new request cannot bypass revoked lineage.

Archive `RawPageInput` exact bytes remain authoritative. Add a versioned supplemental
index under the existing capture archive (not a new store), binding parent source hash,
target source key, grant revision/hash, snapshot/raw refs and coverage.
Historical schema-1 manifests/objects are not rewritten. Keep dependency snapshots
out of `CaptureManifest.snapshots`, membership, normal source-chain enumeration and
worker analysis population. Use an explicit supplemental index/read path, not a
second entry in the main population disguised as permission.
New supplemental reads join the original intent hash before IO. `required_parts`
for main items stays unchanged; requested dependency failure still makes the capture
partial and cannot advance a successful dependency/evidence or accepted-summary baseline.
Finalize against the same authority revision under the owner/CAS boundary; bytes
received after a revocation are retained only as denied/partial diagnostic data.

Errors are `ProjectError` with explicit proposed codes:
`INPUT_GRANT_REQUIRED`, `INPUT_GRANT_SCOPE_MISMATCH`,
`INPUT_GRANT_REVISION_CONFLICT`, `INPUT_GRANT_REVOKED`,
`INPUT_GRANT_TARGET_INVALID`, `INPUT_PART_UNQUALIFIED`,
`INPUT_DEPENDENCY_INCOMPLETE`, `INPUT_GRANT_RELATION_CHANGED`.
Existing owner/source/provider errors stay intact.
Preflight denial mutates neither archive nor grant; in-flight revocation becomes
partial `INPUT_GRANT_REVOKED`, not a misleading successful capture.
Current-link removal is discovered during original-budget parent capture: retain that
main snapshot, finalize partial `INPUT_GRANT_RELATION_CHANGED`, and perform zero target
GET. This does not pretend that current-relation validation needs no parent provider IO.

## Non-goals, qualification gaps and consumer expansion

| Consumer / promise | This slice / future trigger |
| --- | --- |
| Current initial/delta summary input, no-change reuse, dispatch and candidate acceptance | Bodies remain unsupported; `metrics.project_summary@3` bytes/hash unchanged. New non-regression exercises both input builders. A separately approved supplemental profile must test revocation at prepare/reuse/dispatch/accept, stale old-summary exclusion and dependency-change invalidation **before any body enters AI**. W3.DEPENDENCIES and W5 remain open. |
| Report/export/evidence UI, chart/Grafana links, HTTP API | No new route or publication consumer. Before exposing supplemental evidence, require current-grant checks at each read/export boundary and negative tests; no runtime/UI claim here. |
| Attachment body | Metadata only; no binary read in E. Official Jira 10.3.26 metadata endpoint returns a content URI, not a generic `/attachment/.../content` route. Qualification of exact production URI/binary response is the blocked leaf, not a blocker to E authoring. |
| Attachment transport (future) | Exact authorized provider-supplied URI only; reject redirects, foreign origin/context, userinfo and endpoint substitution; original byte/deadline budgets, interruption/oversize/revocation -> partial, no auto-unpack. Original W3.ATTACHMENTS promises retained. |
| HSD | Unqualified, deny before credentials. No HSD docs retrieval, fabricated response fixture or Jira-semantic substitution. |
| Audit action family | Grant and revoke covered; replay is no-op. Audit rollback and concurrent CAS have implementation-owner follow-up tests, not a blanket audit closure claim. |
| Historical archive/raw access | Retained bytes can be audited by the owner; access is not reuse/model permission. No purge or migration of user data. |

Source authority: [provider API evidence](provider-api-evidence.md) and
[current references](../../../../docs/development/provider-source-authority.md).
Locally verified OpenAPI `.tmp/project-reporting-w3/jira-10-3-openapi.json` SHA256
`c81cfed0b29478254ec342687eccae6e26ea7df591571d763ded9e9c90aa5e1b`, info `10.3.26`.
It describes `/api/2/attachment/{id}`, `/attachment/meta`, `expand/human`, `expand/raw`;
none is permission to invent a content endpoint.

## Budget and checkpoint input

At most **three** implementation increments after human approval:
1. E1/E6 owner persistence, trusted host and strict target admission; ORM/audit/CAS tests.
2. E2/E3 injected-authority provider consumer + role-separated archive; direct-boundary,
   current-relation and original-session tests.
3. E4/E5 revocation/race/source/budget consumer closure and current-summary regression.
Re-plan if a slice needs a supplemental AI profile or binary transport; do not enlarge E.
Estimated focused execution per increment: 30-180 seconds with explicit small selectors;
split the implemented 22-node storage oracle into bounded selector groups rather than
running its repeated Git captures as one long suite. Original hard Job budget is
300 seconds plus cleanup 5 seconds per admitted packet. These are estimates, not acceptance.
No browser, full suite, D/SUMMARY rerun or real model/provider is required for authoring.

Checkpoint asks the owner to approve/revise these exact APIs, ten examples, test bytes,
six feature additions and budget, **not** approve an unseen oracle or whole W3/W5 outcome.
The separate JSON is an RFC 6902 append proposal against the **raw on-disk CRLF-byte**
manifest SHA256 (the checkpoint precondition, not an LF-normalized digest):
`8468ec031dcb5dc9a80aa6b3ad7d31967643f842901554d113e14845571614f6`.
The same manifest normalized by replacing CRLF with LF has SHA256
`89366fc2d50df1f61a3891c5284855d6d52d2777a13685b537179908d65b8b80`.
These label different byte representations, not different feature successions.
Apply only after a human checkpoint; current 17-feature manifest stays untouched.
Keep proposed requirements here until approval; no current delta-spec behavior is rewritten.

Module registration checkpoint input, not a waiver: new PM public
`app/api/supplemental_inputs.py` and `services/input_grants.py`,
`services/dependency_capture.py` need capture-group ownership/public registration;
DTOs in `app/domain/input_grants.py` already match values and
`models_input_grants.py`/`out/input_grants.py` match out. The command needs explicit
composition registration if it assembles cross-group services, as `project_lists` does.
Do not change allowances/baseline now; implementation must demonstrate permitted edges.
New acceptance/support paths already match `project_management/tests/**` with test edges disabled.

## Validation packet

Gate profile: **governance**, because this proposes durable permission and architecture
boundaries. This preparation qualifies only executable expected-failure baseline and
artifact hygiene, not the implementation governance gate or release gate.
The original baseline command below is historical, not a rerun instruction after the
authority correction. Current delta selectors/receipts are recorded below it.
First focused check remains the explicit affected nodes via the owned no-dotenv runner:

```powershell
& D:\AIGC\d12-1202\venv-r2\Scripts\python.exe -I -B scripts\validation\run_owned_report_tests.py --python D:\AIGC\d12-1202\venv-r2\Scripts\python.exe --artifacts D:\AIGC\supplemental-input-proposal-20261208\oracle-final --timeout 300 -- project_management/tests/test_supplemental_input_proposal.py -q -rx --xfail-tb --tb=short -p no:cacheprovider -o asyncio_default_fixture_loop_scope=function -o faulthandler_timeout=0 --basetemp D:\AIGC\supplemental-input-proposal-20261208\oracle-final\pytest --junitxml D:\AIGC\supplemental-input-proposal-20261208\oracle-final\junit.xml
```

Also required now: selected Python `-I -B scripts/check_file_size_limits.py
--include-untracked`, `scripts/check_diff_whitespace.py --include-untracked`,
and `openspec validate add-provider-neutral-project-reporting --strict`.
Inspect JUnit and each xfail origin, root exit and normal `complete-empty` Job receipt.
No strict-xfail override at this frozen proposal baseline. XPASS is not acceptance.

Implementation closure additionally needs discriminating owner/consumer checks,
isolated Django check after model/command wiring, module boundary gate after approved
registration, strict acceptance succession and the applicable governance commands
in `openspec/docs/validation/gate-and-ci-plan.md`. Do not run unrelated broad gates
for this unimplemented proposal. No `compute_done` whole-topic claim from these tests.
Rejected proxies: metadata presence, DTO accessor tests, a mocked grant business service,
green broad defaults, xfail counts without tracebacks, syntax-only JSON validation.
Unverified: future APIs/DB races/audit rollback, production provider qualification,
supplemental AI reuse/dispatch/accept and runtime/UI. Those are not authoring passes.

Docs impact now: **none**, because no current behavior changes; current guides must
continue to state bodies unsupported. Future implementation impacts API/architecture/
operator docs and must update them then. No supersession of prior approved oracles.

### Authoring execution receipt (not product acceptance)

Evidence root: `D:\AIGC\supplemental-input-proposal-20261208`.
`oracle-baseline` exceeded its original 300s after repeated archive setup; retained
Job abort proved `complete-empty` in cleanup, no normal pass or complete JUnit.
`oracle-baseline-lazy` moved absent-API admission before expensive capture; 19 xfails
were missing APIs but its current regression exposed invalid synthetic link IDs
(`link-201` versus Jira's numeric ID contract). Root exit1; owned abort complete-empty.
Only the new fixture IDs were corrected to `2001`/`3001`; no production fix or
frozen fixture change. Neither earlier attempt is relabelled successful.

`oracle-baseline-qualified` first qualified the corrected fixture (1 passed,
19 xfailed, 25.56s; normal-empty Job28.418s). E3 then gained the concrete
post-dependency-capture current-summary consumer check, requiring a fresh final run.
Pre-correction `oracle-final`: pytest **1 passed, 19 xfailed**, 26.20s; JUnit20,
failures0/errors0/skipped19. All 19 future failures originate at missing
`project_management.app.api.supplemental_inputs`, not fixture failures.
The current regression exercises real archive and initial/two-version delta input.
Job elapsed28.947s, root exit0, normal verdict, complete-empty, no emergency cleanup.
This proves the original executable proposal baseline only; future implementation
assertions have not executed beyond the missing import. Historical pre-correction test:
SHA256 `16d1ac18ad51f506294a4fa136d1b03e5c663ab5c2f7d26b49f6f3f8aecf63e6`.
Original JSON-to-JUnit mapping checked: six proposed IDs, 19 distinct future nodes;
all map to their feature-labelled expected failures. JUnit stores xfail reasons;
`stdout.log --xfail-tb` supplies the missing-import origin for each.
Size gate checked5 (including untouched user feedback), whitespace and strict
OpenSpec checks passed. Module boundaries were not rerun or relabelled: only test/
proposal paths are new, and future production registration remains checkpoint input.

Before/after preservation: all 684 tracked test/support Python files aggregate SHA256
`eadd4372a9cd7014aff2955c49c934010f4eb0a63bb897b8e5903b019f8e092c`
(sorted `git ls-files */tests/*.py`, path -> file SHA256, `json.dumps(sort_keys=True)`).
Active manifest SHA256 is the checkpoint precondition above, unchanged.
`app/api/ai_profiles.py` SHA256
`fdff3ac97dbf7bbe09b1a1cde8284a12d0a426c92cd85e77bce83841eef062a5`;
user-owned feedback SHA256
`e328cf2b72d588adbc51b6a0797f16f6c4ac3e92f0a8ce2da1836bf354e9f9cd`.
Parent continuation decision stays intact; only its current frontier is advanced.

### Authority correction receipt, 2026-12-08 18:18 directive

The caller-callback proposal above was replaced, not implemented: trusted composition
injects `InputGrantAuthority`; provider derives context from its own retained lease.
EXP-9 adds two direct-provider negatives (unconfigured owner / missing grant).
EXP-10 adds current-parent-link removal despite historical active permission.
Only INPUT-E-2 gains three nodes: the append proposal now names six features / 22 nodes.
No active manifest, profile, product or pre-existing support edits.

The new proposal-only fixture/helper was split rather than exceeding the requested
400-line Python cap: main test342, direct-boundary test77, support91 lines.
The source/prepare helpers and existing test function bodies retain their pre-move
UTF-8/LF function hashes. Summary's fixture import binding moved, so exactly its
single consumer was rerun under the explicitly allowed narrow exception.
Its function SHA256 remains
`5b5ed3814c53cdf647a448b2844a8f6882810db2fc620e1734cf1d8bb336de3d`.

| Evidence leaf under the same root | Scope / result | Owned Job |
| --- | --- | --- |
| `authority-delta` | New direct-boundary file3 + affected E2(7)/E3(1)/E4(1)/E5(5): **17 xfailed**, 5.37s. All 17 missing future API, no fixture failure; JUnit17, errors0/failures0. | 8.175s, root0, normal complete-empty, no emergency cleanup |
| `summary-fixture-move` | Only current-summary regression: **1 passed**, 21.02s; JUnit1, errors0/failures0/skips0. | 23.639s, root0, normal complete-empty, no emergency cleanup |

Both use original **60s** operation / 5s cleanup bounds, selected dev12, no-dotenv
owned runner, unchanged pytest isolation flags. Neither repeats the full baseline.
Exact commands are retained in each leaf's `command.json`; executable invocations:

```powershell
& D:\AIGC\d12-1202\venv-r2\Scripts\python.exe -I -B scripts\validation\run_owned_report_tests.py --python D:\AIGC\d12-1202\venv-r2\Scripts\python.exe --artifacts D:\AIGC\supplemental-input-proposal-20261208\authority-delta --timeout 60 -- project_management/tests/test_supplemental_provider_authority_proposal.py project_management/tests/test_supplemental_input_proposal.py::test_denied_dependency_does_zero_provider_io project_management/tests/test_supplemental_input_proposal.py::test_granted_dependency_retains_exact_bytes_without_population_expansion project_management/tests/test_supplemental_input_proposal.py::test_inflight_revocation_denies_old_evidence_and_never_completes project_management/tests/test_supplemental_input_proposal.py::test_dependency_consumes_original_session_budget project_management/tests/test_supplemental_input_proposal.py::test_source_drift_never_spends_grant_on_another_source -q -rx --xfail-tb --tb=short -p no:cacheprovider -o asyncio_default_fixture_loop_scope=function -o faulthandler_timeout=0 --basetemp D:\AIGC\supplemental-input-proposal-20261208\authority-delta\pytest --junitxml D:\AIGC\supplemental-input-proposal-20261208\authority-delta\junit.xml
& D:\AIGC\d12-1202\venv-r2\Scripts\python.exe -I -B scripts\validation\run_owned_report_tests.py --python D:\AIGC\d12-1202\venv-r2\Scripts\python.exe --artifacts D:\AIGC\supplemental-input-proposal-20261208\summary-fixture-move --timeout 60 -- project_management/tests/test_supplemental_input_proposal.py::test_current_summary_profile_still_excludes_and_rejects_supplemental_bodies -q -rx --xfail-tb --tb=short -p no:cacheprovider -o asyncio_default_fixture_loop_scope=function -o faulthandler_timeout=0 --basetemp D:\AIGC\supplemental-input-proposal-20261208\summary-fixture-move\pytest --junitxml D:\AIGC\supplemental-input-proposal-20261208\summary-fixture-move\junit.xml
```

Reuse is explicit, not a new aggregate pass: INPUT-E-1's one node and INPUT-E-6's
four nodes retain their `oracle-final` missing-API baseline. Their function and
source/prepare helper hashes are unchanged, they do not call the changed capture
composition helper, and the moved fixture import has the targeted consumer proof above.
Mapping checked against both JUnits: 17 fresh + 5 reused = 22 proposed expected failures;
there was **no single 22-node run** and no feature implementation acceptance.
Parent independently authenticated this mapping, each missing-import traceback,
normal Job exits, all current oracle hashes and the unchanged684-file aggregate.

Current oracle/append raw-byte hashes (proposal/ledger hashes are reported outside
this document to avoid a self-hash):

| File | SHA256 |
| --- | --- |
| `project_management/tests/test_supplemental_input_proposal.py` | `a19356219c73cb92ad68f66dc161e4dcb821f791a8888f0b62dce22be5ab92ee` |
| `project_management/tests/test_supplemental_provider_authority_proposal.py` | `29a4cf88b5cdb4e5997fe71749bea26e7018872a5167a172b447a938f70f99ec` |
| `project_management/tests/supplemental_input_proposal_support.py` | `464dd3a5aeaf1d07fed95e11c9b138d62a0555c3794306171e92756d36f90765` |
| `supplemental-input-feature-append.patch.json` | `7fc5643729280c814be7ceef9877be5f650af010296726d1bf708885a7af7552` |

Residual implementation obligations remain: the real injected port, retained-lease
ownership, repeated authority/current-relation checks and partial archival are proposed,
not executed product behavior. The stricter governance/implementation gates are not
claimed by these expected failures. Existing parent W3/W5 and provider qualification
gaps remain unchanged; this is the bounded authority-contract correction only.
