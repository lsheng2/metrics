# Generic Project Reporting Design

Status: accepted direction; implementation is staged by tasks.md.

## Proposed F13/F7 Acceptance Packet

### External Review Disposition

The 2026-12-02 external review of e6da4bf plus dirty SUMMARY-4 is accepted:
R1 ownership, R2 exact historical selection, and R3 blocking observation budgets
are defects, not reasons to weaken frozen assertions or change performance KPIs.
The owner's subsequent instruction authorizes these fixes. SUMMARY-4 remains
the current increment; a corrective REVIEW-R3 increment precedes SUMMARY-5.

`project_management.profiles` owns the existing JSON definitions, loader and
task validators. Its sole public entry is `app/api/ai_profiles.py`; summary,
reporting and runs may use it, never the private validators. Current selection
and exact historical selection share one finite packaged catalog. Existing
summary v3 and authoring v1 definitions are pinned by canonical digest; an upgrade
adds a new file/catalog entry while retaining admitted definitions unchanged.
`load_task_contract(id, version=..., definition_sha256=...,
output_schema_sha256=...)` requires the entire exact tuple or no exact fields
(current selection). Missing versions/digest mismatch fail explicitly. New
summary intent admission uses the same catalog; historical material resolves
each original request independently of the caller's current contract.

Governance qualification: AI_CONTRACT section4 requires dated configuration
authorizations for owner reassignment. The twelve exact `config_relaxed` entries
authorize only this reviewed map change through2026-12-09; there are no code-edge
exceptions, added baseline violations, broad root allow, or checker changes.
Three stale baseline entries are removed. Delete these transitional configuration
authorizations after the owner map is integrated; they are not permanent waivers.

R3 keeps execution request/key/deadline unchanged: only local observation gets
an absolute monotonic budget, recalculated before each blocking I/O and bounded
by the existing call ceiling. Supplemental slow-I/O, adopted-replay and adoption
interleaving checks do not replace or amend the frozen21 acceptance cases.

R3 uses a remaining-budget callable closing over the worker's absolute monotonic
deadline and original wall-clock deadline, so injected clocks share the same
budget origin. It is not persisted in TaskRunRequest. Every runtime I/O receives
the freshly remaining timeout; the host clamps it to30 seconds. Standalone
recovery gets one30-second observation window, independently of the already
expired execution deadline, preserving late terminal settlement. Existing cancel
control remains at most10 seconds. Result return also rechecks both budgets.
This is bounded external waiting, not a hard-real-time guarantee for local Git
bookkeeping. `review-r3-red.xml` reproduces the31-second return for a5-second
task; `review-r3-result-fence-red.xml` covers expiry exactly at result return.

Status: owner-frozen at715e80d on2026-12-02; implementation proceeds one ID at a time.
The `feature_list.json`
covers only the reopened SUMMARY.RECOVERY/TRUST business slice, not all historical
reporting delivery or host/deployment acceptance. Checkpoint1 is recorded in tasks.
Docs impact: architecture/user/operations. Current behavior is synchronized in
`openspec/docs/current-baseline/project-reporting.md` as each increment completes;
unimplemented trust/recovery behavior below remains a target, not a delivery claim.
`SUMMARY-1..7` map to 21 executable cases in the three `test_summary_*_proposal.py`
files. They use the actual worker/service and native Git journal; only runtime
execution and the worker's business clock are controlled external boundaries.

Keep the existing `SummaryAnalysisService.advance` interface. Add an injectable
`wait(seconds)` boundary to `ProjectRunWorker` beside its existing monotonic clock;
the default uses bounded sleeping, and tests advance time only through that boundary.
Ordinary polling
must not consume all durable terminal capacity. A full historical16/17-entry
journal remains readable and gets a separately bounded settlement path, without
rewriting its original records or admitting another execution. The low-level
16/17 append-only writer retains its contract; coalescing belongs to the service.
Historical test seeding bypasses observation-admission policy through the native
event writer, then verifies exact counts and original Git blob identities.
`read_analysis_observations` includes the durable final settlement, so reopen and
write-free repeat checks exercise the actual consumer-visible evidence. Missing lookup
remains unknown. Result adoption stays inside the original deadline and capture
fence; later terminal evidence may settle execution but cannot accept stale content.

Proposed public archive methods:

- `adopt_analysis(actor, project_id, stage_id, summary_id, *, expected_revision,
  expected_content_sha256)` records explicit adoption after existing owner,
  current-capture and candidate-CAS checks. The SHA256 is `content_hash(candidate)`;
  mismatch uses existing `ANALYSIS_ACCEPTANCE_CONFLICT`. Exact replay is write-free.
  Authenticated exact replay is checked before current-capture/revision validation;
  it never appends another adoption or makes an old candidate the latest baseline.
- `read_analysis_trust(actor, project_id, stage_id, summary_id)` returns
  `system_validated` or `human_adopted` from verified candidate/adoption records,
  never from model-supplied metadata. Read operations do not write history.

Adoption is an append-only application record, not a rewrite or migration of old
accepted records. Existing automatically accepted records are system-validated,
never retrospectively human-adopted. Latest candidate revision and latest adopted
baseline identity are distinct concurrency inputs. A later unadopted candidate
must not erase the last adopted baseline or make a valid CAS impossible.

The append-only record lives at `analysis_adoptions/<source-key-hash>/<revision>.json`
under existing Git admission/quota/locking. It binds the authenticated owner,
project/stage, original attempt, candidate id/revision/content digest, capture/source
hash and profile digest, with an aware server timestamp. Exact replay validates
owner and the supplied revision/digest before considering the old record. New
adoption requires the latest candidate and current complete capture; active
capture or concurrent prepare/accept retains the existing `ARCHIVE_BUSY` outcome.
Historical verification uses the record's original baseline, not today's adoption.
Supplemental native-storage barrier tests hold the real write fence during both
prepare and accept, reject competing adoption without writes, then retry after
release and replay the original acceptance without changing its bytes.

Owner-approved decision SUMMARY-D1: replace only old assertions
that equate automatic candidate acceptance with a trusted baseline, and their
directly dependent fixtures. For example, the unadopted first candidate in
`test_shouldAdvanceAcceptedRevisionAndReadItInReport` may no longer be the next
trusted `base_summary_id`; fixtures testing a trusted delta must explicitly adopt.
Keep candidate revision, source-authority, idempotency, cancellation and old-byte
assertions. Inventory each affected assertion before implementation. In particular,
retain the immutable pre-change two-revision fixture from protected source419d377:
its original native-Git head and file hashes are checked, and both old requests
remain replayable. Only its path-bound host root is initialized in the new temporary
location, preserving the original root UUID; no committed archive byte is rewritten.
The fixture does not use future candidate-generation code to fabricate old history.

Budget: seven single-ID verified milestones in three business waves, then
independent review and existing-consumer regression. Each milestone ends in its
own green commit; three waves do not mean three implementation commits. Re-plan
after seven milestones, or earlier if this requires a new AIB result or another
persistence engine. Host drain,
UI adoption/labels and final joined acceptance remain separate mandatory nodes,
not waived by these21 cases. No semantic omniscience, additional LLM judge, real
provider call, published-wheel change, protected-main edit or real-data migration.

The implementation sequence below starts only after owner checkpoint1. Run each
listed selector through the selected interpreter's isolated no-dotenv entry:
`python -I -B scripts\validation\run_report_authoring_tests.py <selectors> -q
-o xfail_strict=true --junitxml=<unique-external-junit.xml>`. Paths below have the
prefix `project_management\tests\`. Remove only the passing milestone's expected
failure markers, run its affected-consumer checks and the repository gates, then
commit that milestone with the tasks state. Run the whole acceptance packet and
`scripts\compute_done.py` before claiming the seven-ID business slice complete.

| Wave | Milestone / acceptance ID | Focused verification selectors |
| --- | --- | --- |
| Waiting | SUMMARY-1 | `test_summary_recovery_proposal.py -k "waits_for_twenty_five_second or never_terminal"` |
| Historical settlement | SUMMARY-2 | `test_summary_recovery_proposal.py -k "record_authoritative_settlement or cannot_accept_stale_content"` |
| Historical settlement | SUMMARY-3 | `test_summary_recovery_proposal.py -k keeps_absent_lookup_unknown` |
| Trust/adoption/history | SUMMARY-4 | `test_summary_trust_proposal.py -k unadopted_narrative` |
| Trust/adoption/history | SUMMARY-5 | `test_summary_trust_proposal.py -k adoption_selects_trusted_baseline` |
| Trust/adoption/history | SUMMARY-6 | `test_summary_trust_proposal.py -k adoption_rejects_stale_revision_or_content` |
| Trust/adoption/history | SUMMARY-7 | `test_summary_legacy_proposal.py` |

### Frozen RED Attribution

The21-case frozen run had1 historical-replay PASS and20 expected failures.
Its tracebacks, rather than the xfail labels, determine the attribution:

| Cases | Root cause | Classification |
| --- | --- | --- |
| 2 waiting cases | Worker lacks the proposed wait boundary; existing count-bounded busy loop was also reproduced before the proposal. | Design defect plus missing implementation, not a reason to weaken the deadline oracle. |
| 7 journal/fence cases | Service writes every observation into the16/17-slot append-only journal and has no separate terminal settlement. | Design coupling; ordinary and historical recovery must be addressed separately. |
| 4 unadopted narrative cases | Automatic candidate acceptance becomes the next baseline. | Trust-boundary design defect, not general semantic hallucination detection. |
| 6 adoption and1 trust-read case | Proposed adoption/read APIs do not exist. | Missing approved implementation; downstream assertions remain unexecuted until these APIs exist. |

Two non-discriminating test designs (32 waits could pass; capture rejection hid a
missing caller-CAS check) and immutable-fixture setup defects were corrected before
owner freeze. No frozen assertion is changed to obtain GREEN.

SUMMARY-2 implementation diagnosis: five initial failures exposed an omitted
storage allowlist entry for the new exact `settlement.json` path. The sixth exposed
per-record Git reads exhausting the existing ten-second cancellation control
window. These were implementation/integration defects, not invalid acceptance
assertions. The exact path is admitted, and historical observations use the
existing bounded, single-head batch-read API. The ten-second control budget and
ordinary16/17 writer limits are unchanged. Each attempt has at most one immutable
terminal settlement; conflicting or uncertain proof cannot overwrite it.

SUMMARY-4 regression attribution: the initial probe changed the error code for a
boolean historical baseline revision. This was class A, not an obsolete test:
baseline identity errors still use `ANALYSIS_SOURCE_CHANGED`; only the independent
candidate CAS uses `ANALYSIS_ACCEPTANCE_CONFLICT`. The original assertion stayed
unchanged. `summary-4-green-probe.xml` retains the failure; the corrected domain,
material-integrity and immutable-history checks pass in `summary-4-consumers-probe.xml`.

The two retained AIB class-C failures have a separate fixture defect: a non-formal
parent does not imply a source-importing child. Both real helper guards accept
the legitimate installed package and reject actual checkout contamination.
`formal-lane-negative-diagnosis.json` preserves the four isolation experiments;
this does not relabel the original failing full-suite evidence as PASS.

2026-11-11 AI接入由[MDB-2](../../embed-ai-base-runtime-in-process/design.md)取代：AI Base作为`ai-base-runtime`
在Metrics进程内运行，W4.REPLAN/W5经project_management同步task-run端口与`ai_profiles`精确`id@version`调用；
下文SDK、contract pack、注册、connector与handoff段落仅为历史背景。

2026-11-06用户要求根据实际延迟建立架构优化规格。
[读取架构](report-read-performance.md)与[执行/验收](performance-execution.md)
定义模块内读写分离、一次请求固定head的批量Git读取、packet复用及窄操作入口。
此项尚未实现，不改AI Base或归档writer，也不以全局TTL缓存替代权限与完整性。

2026-11-06用户确认“精简站会正文＋独立完整审计附件”。
[呈现契约](standup-presentation.md)在既有schema2模板上固定`standup/1`与新版renderer，
保留旧模板/发布六文件和原hash；完整证据不再强制附在新正文。
这是报告层行为修订，不改SDK、来源采集、AI接受或editorial baseline。

2026-11-05用户已释放SDK集成点，SDK020真实本地HTTP合成资格已通过。
随后批准Dashboard交付复评及开始执行，当前顺序由
[delivery sequence](delivery-sequence.md)补充本设计：
治理/环境、两天人工闭环、真实变化的增量闭环、ASSIST、导出样本、整周/跨周。
[SDK契约](sdk-020-integration.md)和[交付回执](sdk-020-join-delivery.json)保留原证据；
本次不修改已发布SDK/pack，不自动启动真实provider/model或正式部署。
下文早期实施状态是历史背景；当前状态仅由tasks当前入口维护。

技术附录（同一方案，不维护独立执行状态）：
[应用接入包](application-integration.md)、[统一Provider访问/凭据](provider-access.md)、
[源码移植目录](migration-catalog.md)。这些新增接口尚未实现，W1原评审不自动覆盖它们。
跨仓公共能力要求见[AI Base增强请求](ai-base-enhancement-request.md)，其协议由基座维护，
Dashboard只拥有consumer适配和领域接受；不得把本应用的Jira/英文/无工具规则升为平台全局规则。
2026-11-01用户批准[API-EVO-01](ai-api-evolution.md)：早期开发允许协调式破坏性API变更，
不默认维护旧SDK/同步接口；变更必须交付版本化差异和各应用迁移包。
对外委托见[AI Base review与增强handoff](ai-base-review-handoff.md)，不是仅兼容适配请求。
当前双方执行分工、依赖与联合验证统一见[执行handoff](execution-handoff.md)；
各仓分别维护实施规格。2026-11-02用户要求提前集成，下一切片为
[W5.JOIN](early-ai-integration.md)，复用已完成的catalog/capture/archive，
不冒充W3-W7均已实施就绪；C0仍只是SDK进件证据。
2026-11-02用户确认[HTML模板与人工定稿](html-report-authoring.md)，
对应[分层验收](html-report-validation.md)。这是报告层补充，不修改基座冻结协议；
HTML为首选输出，原Markdown/Excel要求保留。当前后台与过渡界面已有实现，
直接富文本编辑/复制及Outlook仍未验收。
2026-11-03后续要求统一见[Report Authoring V2](report-authoring-v2.md)：
只WYSIWYG、`#ID`唯一触发、Stage路由及详细错误策略、用户自建版本模板与显式AI填写。
其[契约](report-authoring-contracts.md)、[补全](report-completion.md)、
[验收](report-authoring-validation.md)属于本change；
执行只在tasks的W6.AUTHOR维护，不另建Chiplet或编辑器项目。
组件/字段细节是本轮建议，产品尚未实现；不再要求用户另请编辑器Agent，
也不把早先“模板设计器backlog”作为取消新需求的依据。
随后几轮已确认的逐票/AR/来源状态前缀、人工颜色保留、稳定行序与累计note，
以及新补齐的跨周和触发默认值，统一见[报告连续性架构](report-continuity.md)。
source/analysis/editorial 三种基线分开，定稿Git确认是正式日报基线提交点；
周视图和定时准备不冒充正式定稿。本次只更新设计，产品节点仍未实施。
用户随后要求连续执行到full-stack；[手动全栈切片](manual-full-stack.md)定义运行入口、
共享业务服务、单worker归属、取消/恢复和FS01-FS10。准备好的报告编辑器本身不等于
采集至报告全链路已完成，真实provider/model资格也不由合成链路代替。

## 1. Boundaries

Project -> immutable Stage -> source selection -> Capture -> Delta -> AI candidate
-> accepted summary -> verified report snapshot -> editable draft -> explicit finalization/Publication.
Draft preview/copy/export is not publication. Raw capture and AI acceptance keep their existing
automatic history; only final report publication requires the new explicit user confirmation.
`project_management` is the domain/application owner, not `chiplet_*`.
`ProjectProviderProfile` remains connection/mapping/source configuration, not the user's project object.
One project has many stages; each stage has exactly one rule. No implicit active stage is selected.
Jira/HSD-ES mixing in one stage is not initial scope; users create separate stages.

Provider-specific parsing stays in `out/dashboard_scope_catalog.py`.
No direct imports of bug_metrics ORM/private repositories outside that adapter's public API usage.
UI uses a module public API, never reads Git paths or model credentials.
The in-process ai-base-runtime task-run port is a dependency for authoritative AI execution, not for project creation or reading stored results.

## 2. Wave 1 Exact Contract

### Domain values

- `ProjectActor(subject: str)`: trusted transport identity; validated nonempty bounded string.
  CLI creates `ProjectActor("local_operator")`; no `--actor` switch.
  It is not a bearer token or public HTTP identity proof. Wave 1 exposes no HTTP routes.
- Project: UUID, owner subject, key, display name, archived, UTC created_at.
  key is exact ASCII `[a-z0-9][a-z0-9_-]{0,63}`; name trimmed, 1..160 chars, no control characters.
  `(owner_subject,key)` unique. Repeated same key/name returns existing project; different name conflicts.
- `ScopeSelection(profile_id: str, scope_id: int | None)`: exact registered profile ID;
  Jira requires positive int scope_id, HSD-ES forbids scope_id.
- `ScopeDescriptor`: provider_id, profile_id, endpoint, source_ref, query_kind,
  query, source_version. All are strings, bounded; only this whitelist is persisted.
  Endpoint is a configured nonempty HTTP(S) origin/base path without userinfo/query/fragment.
  Source descriptor is a source definition, NOT current membership, complete capture or runtime permission.
- Stage: UUID, project FK with PROTECT, key/name, selection JSON, descriptor JSON, definition_hash, created_at.
  No FK to provider/scope ORM: external deletion cannot cascade.
  Hash = SHA256 of descriptor JSON, sorted keys, compact separators, ensure_ascii=True.
  Names/timestamps and credentials are excluded; stored input is deep copied.
- Audit: project FK PROTECT, optional stage ID, kind (`project_created/stage_created/project_archived`), actor, UTC.
  No raw connection dict, query text or credentials in audit payload.

### Public module API

`ApiForProjectManagement(catalog: ScopeCatalog)`

```text
create_project(actor, *, key, name) -> ProjectSummary
list_projects(actor, *, limit=50, offset=0) -> tuple[ProjectSummary,...]
get_project(actor, project_id) -> ProjectDetail(project, stages)
add_stage(actor, project_id, *, key, name, selection) -> StageSummary
archive_project(actor, project_id) -> ProjectSummary
```

List is stable by created_at/id, limit1..100, offset>=0. Max100 stages per project for bounded detail.
Detail returns frozen descriptor and `source_status` = current/source_changed/unavailable.
Source lookup uses local configuration only; never calls network/model.
Unexpected storage errors propagate as internal failures, not empty success.
On source lookup unavailable, frozen detail stays available; catalog business failure is mapped only at that boundary.

ScopeCatalog protocol: `resolve(selection) -> ScopeDescriptor`, raises `ProjectError("SOURCE_UNAVAILABLE")`
or `INVALID_SELECTION`. Production uses existing public bug_metrics scope API and profile registry.
Trusted caller may inject a fake catalog in tests, not through HTTP/CLI.

### Production source translation

Jira: use `get_scope_config(scope_id)` and explicit provider binding; profile ID/provider must match exactly.
Freeze raw JQL as query, kind `jql`, ref `scope:<id>`, source_version=hash(raw JQL).
Do not use whole metric config hash as membership authority: severity/labels/bucket edits must not change the rule.
Profile endpoint changes affect descriptor hash. Scope enabled/profile enabled checked each resolve.

HSD-ES: use selected profile's `source_population.source_query_ref` and `source_query_hash`,
query is bounded canonical JSON of query reference, criteria/exclusion snapshot, tenant_or_site, subject_or_issue_type.
kind `saved_query`, source_ref=query ref. Empty ref/hash is SOURCE_UNAVAILABLE.
This freezes configured selection/version evidence, not a live saved-query definition. Wave3 must revalidate remotely
under explicit authorization before capture. Never claim remote query immutability from local metadata alone.
Only allowlisted scalar fields used; raw connection_settings are never persisted or emitted.

### Transactions

Ownership checked before source lookup. Writes serialized using transaction.atomic and locking the project.
Database unique constraints enforce exact identity; on concurrent unique conflict reread and compare immutable content.
On SQLite lock contention return PROJECT_BUSY, no blind retries. Unique constraints also prevent duplicate stage keys.
Reject stage insertion after archive; no unarchive/delete/edit-stage API in Wave1.
Source resolved twice before commit; differing descriptors fail SOURCE_CHANGED without a row.
This is optimistic configuration consistency, not a lock across all provider editors.
Later execution MUST resolve/check again; no Wave1 descriptor grants runtime authority.

Idempotency for stage: key/name/exact descriptor must match. Otherwise STAGE_RULE_IMMUTABLE.
Project archive and creation audit written atomically; repeat calls create no extra mutation event.
Errors: PROJECT_NOT_FOUND, PROJECT_ARCHIVED, PROJECT_KEY_CONFLICT, STAGE_RULE_IMMUTABLE,
INVALID_PROJECT, INVALID_SELECTION, SOURCE_UNAVAILABLE, SOURCE_CHANGED, PROJECT_LIMIT, PROJECT_BUSY.
Messages English, never include raw provider exceptions/connection values.

### CLI

`manage.py project_catalog` subcommands:
create --key --name; list --limit --offset; show <project-uuid>;
add-stage <project-uuid> --key --name --profile-id [--scope-id]; archive <project-uuid>.
Success stdout JSON `{schema_version:1,result:...,error:null}`.
Domain failure contains a safe JSON envelope after Django's standard CommandError prefix on stderr,
and nonzero exit via CommandError(returncode=1);
unexpected internal failure is not falsely reported as a domain success.
Real DB migration/deployment is separate. Wave1 validation uses dedicated test DB, not user's existing db.sqlite3.

## 3. Remaining API Boundaries

Each wave refreezes detailed code/test nodes against its actual dependencies before implementation.
These are concrete ownership contracts, not permission to implement placeholders.

| Wave | Producer / consumer | Contract / errors / side effects |
| --- | --- | --- |
| W2 Workbench | project_management API -> ui_web/facades/project_management.py -> views/templates | Authenticated owner mapping; GET list/detail read-only; POST create/stage/archive with CSRF; source_changed blocks execution, not historical reads; UI en/zh, safe errors |
| W3 Provider capture | provider port -> project capture service -> immutable archive | WorkItemIdentity(provider,endpoint,stable_id,key); CaptureEnvelope(scope_hash,principal_fingerprint,parts,coverage,source_hash,captured_at); unauthorized zero reads; partial comments/history cannot be complete |
| W4 Delta/history | capture/accepted baseline -> deterministic delta -> AnalysisInput | Added/edited/deleted comments by ID, previously captured versions retained, delta from last accepted summary; Git raw authority separate from ORM projection; source lost => pending, no watermark advance |
| W5 AI | summary service -> project_management task-run port (ai_host RuntimeTaskRunPort) -> candidate validator | Fixed policy/input/output schema, exact profile id@version, idempotent client_run_key, unknown usage retained, evidence/owner/language validation; no implicit chat history; invalid result not accepted |
| W6 Reports | accepted summaries + pending work -> snapshot/templates/draft -> confirmed publication | HTML-first/email copy plus Markdown/Excel; separate human edits; all open actions, coverage/as-of and explicit prior-meeting baseline; one immutable data-Git writer, no auto-push |
| W7 Runtime/deploy | operator command -> operation log -> owned worker -> services | Manual trigger/status/cancel; original deadline/budget; no free-disk check, no automatic schedule; own process only; the embedded AI runtime starts and stops with the Metrics serve process (MDB-2) |

The W2 exact API, trusted browser identity, session preview/hash confirmation, gettext boundary,
file ownership and U01-U12 tests are in [workbench-plan](workbench-plan.md).
That packet is reviewed at W1.REPLAN; its existence does not close W1.R or authorize skipping W2.R.
The first W3 connection/credential packet is [provider-foundation](provider-foundation.md),
with pinned donor references in provider-foundation-source.json. It is gated by W2.R/W2.REPLAN;
other W3/W4 capture/storage boundaries still require their declared pre-implementation detail.
The W3.ARCHIVE packet now has exact DTO/read/write/locking/quota/Git recovery contracts in
[capture-archive](capture-archive.md), with pinned source/resource/test inventory.
Its independent plan gaps were corrected and the packet is ready conditional on full W3.CREDENTIALS.
Provider documentation checked for later adapters is recorded in [provider-api-evidence](provider-api-evidence.md);
documentation discovery is not a claim that a live Jira/HSD source or complete response decoder is qualified.

HSD-ES initial capture may supply current canonical facts without full comment history:
same flow returns part coverage and blocks complete summary claims. Add adapter capability only after official
endpoint/schema confirmation and qualified samples, never infer Jira comment APIs apply to HSD.
No provider writes or unsupported live calls are part of this plan's initial authorization.

## 4. Reuse And Migration

- Scope/profile editor and provider registry retained; do not build a second connection-settings UI.
- Prior chiplet domain/delta/evidence/summary/archival logic are reviewed porting candidates in W4-W6.
  No editable dependency, raw PYTHONPATH, bulk copied runtime data or per-project hardcoded module.
  Explicit credential-only adoption is now authorized under provider-access.md; source code, credentials,
  history import and process ownership are four different migrations.
- Existing charts pin calculation_run_id/fact_snapshot_id; links to summaries include capture/publication IDs/as-of.
- Duplicate frontends may be retired only after feature parity and ownership qualification, not in Wave1.
- New project module does not imply old T12, all Dashboard apps or AI Base are complete.

## 5. Current Authorization And Isolation

Work directly in user-selected Dashboard checkout; preserve existing dirty Scope UI changes.
Single implementation writer, independent plan/validation/behavior reviews.
Default data root/db existing state is not migrated during tests.
UI beauty/mobile/multibrowser are backlog; desktop Chrome/Ego functional acceptance first.
Business output English, UI en/zh, raw text unchanged; TranslationPort remains separate/deferred.
No implicit live calls, schedules, provider writes or clearing history. No disk-free checks.

## 6. Integration And Porting Amendment

Before this amendment, W3-W7 named broad capability groups only; app-owned integration assets,
credential adoption and exact donor-to-consumer mapping were not fully enumerated.
The appendices now enumerate these obligations without claiming that implementation or runtime verification passed.

ProviderAccessService is the common owner behind new provider_access CLI and Web/worker consumers;
internal service calls do not spawn CLI. Current legacy command output remains stable during delegation migration.
Same Jira endpoint is not proof of same principal or scope. Dashboard configured credentials are preferred,
with explicit endpoint binding and no post-auth-failure fallback. Never directly access the Jira database.

Capture depends on a working immutable archive/admission boundary before real source collection.
Therefore W3.ARCHIVE precedes W3.CAPTURE; W4 extends it with version index, cumulative delta and import,
not an unrelated second archive. Old mandatory F2/F3 capabilities are listed as unimplemented work,
not quietly treated as reusable donor modules.

The AI package reuses the existing English summary instructions, schema and evidence validators,
but runtime Task and optional Chat use separate profiles. CLI tools/skills are not required by the
first strict summarizer. Optional tooling is disabled until its authority and runtime tool authorization are validated.
Task admission, execution and audit belong to the embedded runtime; project report acceptance/publication remains here.

Since 2026-11-11 the runtime contract is MDB-2's in-process task-run port with Metrics-owned `ai_profiles`
(exact `id@version`). W4.REPLAN must freeze the admitted runtime version and affected Dashboard consumer paths
before W5. Existing workbench migrations belong to MDB-2 and W5.MIGRATE, not optional W5.CHAT. Runtime upgrades
require version admission and migration tests; old protocol assertions may be replaced only with an explicit
change-to-test mapping that preserves business guarantees.

## 7. Windows Ownership Closure Packet

The owner requested this bounded convergence direction on 2026-12-03 after the
20:10 review, then explicitly selected the R2 loop and continued execution.
This section is the design and verification route, not another execution ledger.
`tasks.md` alone records progress. The approved decision card and the entry
oracle at `8fc2b3c` remain unchanged; no later document silently amends them.

### Outcome, scope and budget

Close the M13/F13/F7/drain Windows integration packet on the selected private
CPython 3.13.10/runtime candidate, with trustworthy process ownership and exit
evidence. Technical qualification, historical-risk disposition, human acceptance
and publication remain separate results.

Do not add Linux, Docker, remote/multi-tenant AIB, other-App upgrades, F17 later
product milestones, general performance certification or a lifecycle-engine
rewrite. Do not add a launcher, ordinary-start fallback, provider/model calls,
real-data migration, service restart or publication.

Engineering planning range: 14-26 active hours, not a measured completion time
or permission to spend additional native budget. Reassess each package and after
60 minutes on the same unresolved question. Two equivalent failures require a
changed hypothesis; two overrun milestones require a re-plan.
Native limits remain six P2 probes, 600 seconds for the host P3 job, 2700 seconds
for the deduplicated non-host P3 job, and 60 cumulative native/cleanup minutes.
No full 1100/1282 sweep, repeated run-to-green or changed business deadlines.

### Dependency route and deliverables

| Package | Entry condition | Deliverable and exit condition |
| --- | --- | --- |
| A: eligibility and oracles | Existing entry choice and budget | Resolve the bootstrap evidence method and scope/stop interfaces; enumerate consumers; commit executable common/Windows oracles and their OLD requirement -> NEW witness mapping for acceptance-owner approval. No product implementation. |
| B: ownership primitive | Exact remaining oracle approval | Framework-free capabilities, three-state observation, creator-bound roots, Windows atomic Job-list admission, explicit close/abort semantics and deterministic negative tests; no public PID adoption. |
| C: production lifecycle | B and the approved entry oracle | Real profile/facts binding, early admission, original-scope reuse, producer seal, startup rollback and final observation after cleanup; existing 32 entry cases become green without assertion edits. |
| D: consumer closure | B/C interfaces | Migrate actual launch/stop/exit consumers and remove their discovery-authority path; preserve signal/stdio behavior and ambient performance observations; no scanner compatibility shim. |
| E: immutable qualification | All deterministic gates, exact collection and safe cleanup proof | One P2/P3 packet with frozen source/runner/environment, normal-exit and emergency-cleanup outcomes kept separate, original failures preserved. |
| F: signoff and disposition | E evidence, or an explicit blocked result | Incremental independent review, per-incident owner disposition and human acceptance; publication and deployment remain separately authorized. |

B/C/D are planning packages, not giant implementation commits. Split each into
one module and one acceptance-ID increment after its exact oracle is approved.
The 32 entry cases cover three subfeatures; they do not close all OWN-13.
The unchanged 14 R0 guards are regression evidence and must move to the new
observation seam while retaining their behavior assertions.

### Bootstrap feasibility: evidence versus assumptions

Read-only inspection of the selected environment found one venv site `.pth`,
`pywin32.pth`. Its executable line imports `win32/lib/pywin32_bootstrap.py`;
the visible bootstrap imports the `pywin32_system32` namespace and adds a DLL
directory. `pyvenv.cfg` excludes system site packages. These facts do not prove
the full executed startup closure or absence of earlier resources.

The production collector must distinguish all of the following:

| Input | Required binding | What is insufficient |
| --- | --- | --- |
| Interpreter | Selected executable, relevant Python DLL/bootstrap artifacts and isolation flags | Version text or the 144 installed distribution versions |
| Import resolution | Actual path order, loader origins and relevant `.pth`/customization inputs | A three-file synthetic fixture map or module names alone |
| Python bootstrap | Source and applicable bytecode/loader bindings for the audited startup closure | Hashing a `.py` while an unbound `.pyc` can execute |
| Native bootstrap | Relevant non-OS native artifacts under the selected installation's trust boundary | Assuming a source inspection qualifies loaded native code |
| Entry | Canonical original direct-file invocation and an audited prelude before app activation | `sys.argv` rewritten by a caller or a later `no_children` assertion |
| Interval | Actual first admission, reused thereafter, with rejected late/embedded entry | Backdating a newly created observation scope |

The prelude includes its imports: importing the public
`service_lifecycle_engine` root currently loads config, conformance, platform and
engine modules. Its import closure must be accounted for or narrowly refactored;
binding only `manage.py` is insufficient. No application import may precede the
approved boundary merely to reuse an existing helper.

An approved profile is administrative deployment policy, not a machine-generated
assertion of its own trustworthiness. Before admitting a real profile, specify
who issues it, the selected artifact inputs, the immutable-input assumption and
how an incomplete/different installation is refused. Post-start hashes alone do
not establish earlier execution history or defend against a concurrent privileged
writer. Do not silently claim that stronger threat model.

If a complete supported-entry precondition cannot be established within the
approved profile, stop A with the precise missing evidence and proposed contract
decision. Do not implement a success-shaped collector, silently add a launcher,
or allow a caller-provided `bootstrap_complete=True` to serve as the proof.
The existing entry-policy tests remain necessary but cannot qualify this collector.

### Consumer and stop-authority closure

| Producer | Consumers that must retain the capability | Obligation |
| --- | --- | --- |
| External scope launch | New qualifier, native fixtures, `windows_host_processes` including seed/failure paths | Keep creator-returned roots and Job authority through observation and cleanup; never reconstruct control from saved state |
| Entry admission | `manage.py`, native entry preludes, `serve.handle` | Refuse before listener/runtime activation and guard direct embedded command dispatch as well as the normal entry |
| Host scope | `exit_inventory`, `serve_exit`, resource-dependent callbacks | Unknown/unsealed blocks dependent cleanup; independent owned finalizers remain runnable; final observation follows them |
| Runtime/project/HTTP stop | `serve._run_bound_server`, `lifecycle.stop_owned_resources` | Seal only after actual context exit and verified stop/rollback outcomes; a stop request is not proof |
| Owned stop request | `controlled_stop`, fixture stop-file paths and signal witnesses where reached by this packet | No PID-check-then-signal authority; retain original console/group semantics where required |
| Observation receipts | Process-window classification and cleanup verdicts | Discovery/markers stay audit data, never control capabilities; emergency cleanup never erases an earlier leak |

Prefer the existing instance-scoped stop-file application protocol where already
supported. CTRL_BREAK witnesses need their own creation-bound console/group
evidence, not substitution with a different stop event. Enumerate real callers
before editing `controlled_stop`; this packet does not authorize changing unrelated
lifecycle users. Serialization of a PID/marker is not serialization of a handle.

### Acceptance examples and platform witnesses

These examples refine the existing OWN matrix, not new product requirements.
Executable remaining test bytes still need acceptance-owner approval.

| Example | Given / When / Then | OWN coverage |
| --- | --- | --- |
| A1 | Given foreign/stale discovery identities, when control is requested, then no lookup/termination authority is acquired and the separately owned sentinel survives | 01, 03, 14 |
| A2 | Given denied, partial or changing owned observation, when completion is evaluated, then it is unknown and dependent cleanup cannot run; retries remain bounded | 02, 10, 12 |
| A3 | Given a root exits with a surviving grandchild, when normal completion is evaluated and later emergency cleanup succeeds, then the original leak verdict remains failure | 04, 05 |
| A4 | Given failed atomic admission or an escape attempt, when launch is attempted, then the target canary never runs or escape is refused; valid nested containment remains observable | 06, 07 |
| A5 | Given controller death or observer close, when capability lifetime ends, then external last-close cleanup occurs without inherited control handles, while observer close cannot kill members | 08, 09 |
| A6 | Given unknown producer rollback or a late resource after finalizers, when the final exit verdict is written, then it fails rather than treating an earlier empty snapshot as final | 10, 11 |
| A7 | Given non-isolated, changed-bootstrap, late or embedded entry, when admission is requested, then it refuses before activation; valid repeated entry reuses its original interval | 13 |

Bind these to the existing six N1-N6 shapes; do not launch additional probes to
compensate for incomplete test design. Pure SPI doubles prove policy only;
native witnesses must exercise actual creation, nested membership, handle lifetime
and stop behavior. A frozen oracle must not accept a canned receipt in place of
those witnesses.

### Verification and stopping

Use the selected private interpreter and the no-dotenv reporting runner from
the current guide. Host and non-host tests run in separate processes.
New pure ownership tests must not invoke native creation/termination.
Use strict xfail JUnit and `compute_done.py` against each applicable manifest;
the original SUMMARY manifest cannot substitute for ownership acceptance.
Check exact IDs and fail on missing/duplicate selections, not just a total count.

Before E, run focused owner/consumer checks, nonzero size/whitespace/boundary
gates and isolated Django check, freeze all source/runner/fixture inputs and
collect the two exact P3 lists. Reuse diagnostics46 and AIB121/44 only after a
written unchanged-dependency assessment. Resource/ownership guarantees are
invalidated by the new observer even where business assertions are unchanged.

P2/P3 use one cumulative monotonic accounting record. Unexpected native failure,
unknown authority, unsupported admission or cleanup failure stops the packet.
Preserve failure and cleanup separately. No asynchronous Python frame timers.
An exhausted budget requires a new proposal, not another supervisor clock.

Request a focused ownership/bootstrap review before native execution and an
incremental final evidence review afterward; do not reopen the whole architecture.
The original eight-object incident, 29684 observation and failure-time parent
chain need their own factual owner disposition; the prior Git-risk decision does
not cover them. Do not call pending human acceptance a product defect or claim
tests signed it. Archive only an actually completed change scope, not all three
parent changes merely because this bounded packet finishes.

Docs impact: architecture/operations/API after implementation. This planning
addition does not change current runtime behavior; the existing delivery guide's
NOT IMPLEMENTED / NOT QUALIFIED entry status remains accurate.

### OWN.A exact interface draft (2026-12-03; NOT an oracle freeze)

This is an executable proposal, not permission to implement. The supplemental
manifests cover only their listed nodes, now including N5/N6 and real serve wiring.
Unissued deployment artifacts block P2, not test-first authoring. CTRL_BREAK has
a genuinely unapproved semantic choice below; no manifest closes that subfeature.
The main writer alone authors this packet. No delegated Implementation Engineer,
Validation Engineer or Dashboard Debugger: no implementation, independent review,
or incident execution is authorized in this draft-only pass.

#### Neutral capability boundary

All following public names are exported ONLY at `service_lifecycle_engine` root.
Values are frozen slotted dataclasses; capabilities have factory-only construction.
No platform flags, native handle, process graph, PID-adoption or role-conversion
argument is public. The initial single profile is `windows-job-v1`; unknown profiles
raise `UnsupportedProfileError` before any creation. This is a closed profile,
not a backend registration framework.

| Exact signature / value | Semantics |
| --- | --- |
| `WorkloadScope.open(*, profile: str) -> WorkloadScope` | Allocate a non-inheritable, unnamed kill-on-last-close Job. No child is created here. Failure raises `ScopeOpenError`; no Popen fallback. |
| `StdioSpec(stdin="null", stdout="inherit", stderr="inherit")` | stdin: `null` or `inherit`; stdout/stderr: `null`, `inherit` or an absolute `Path`; stderr also permits `stdout`. Private adapter opens and allowlists only required inheritable stdio handles, closes transient copies on every path. |
| `StopFile(path: Path)` | Existing application protocol endpoint, absolute in the exclusively owned instance directory, absent at launch. Caller supplies the same path in argv. Adapter retains this binding; no PID/state lookup or helper interpreter to write it. No protocol inference from command text. |
| `LaunchSpec(argv: tuple[str,...], cwd: Path, environment: tuple[tuple[str,str],...], stdio: StdioSpec, stop: StopFile \| None = None)` | Explicit nonempty argv, absolute cwd, caller-bounded complete environment; no ambient merging, shell, flags, startupinfo or adoption. Reject duplicate case-insensitive environment keys and invalid paths before creation. |
| `scope.launch(spec) -> OwnedRoot` | Atomic Job-list admission before target execution; retain original process handle, not a PID identity lookup. Failure raises `AdmissionError(code, phase, native_error)`; transient handles close. The scope may try another root after a fully failed pre-execution admission. |
| `root.creation_pid: int` (read-only) | Original creation output, not discovered actor identity or authority. No query/reopen; closed scope rejects access. Needed to distinguish the selected venv redirector from the interpreter actor in exact native membership witnesses. |
| `root.poll() -> RootObservation` | Read original root handle. |
| `root.wait(deadline: float) -> RootObservation` | Absolute monotonic deadline; no refreshed timeout. |
| `RootObservation(state, exit, errors)` | state is `running`, `exited`, `timeout` or `unknown`; exit is `NativeExit(kind, code, signal, manager_result)` only when exited. Windows uses `kind="windows-status"` and the actual unsigned code; no signal reinterpretation. |
| `root.request_stop(reason: str, *, deadline: float) -> StopRequest` | `state`: `requested`, `already-exited`, `unsupported`, `unknown`; `errors: tuple[str,...]`. Requested is NOT stopped. StopFile writes the existing monotonic timestamp payload once within deadline. No endpoint means unsupported, not implicit kill. CTRL_BREAK binding remains unapproved below. |
| `scope.seal() -> None` | Irreversible, idempotent launch-admission fence; does not stop members or assert absence of arbitrary producers. |
| `scope.snapshot(*, deadline: float, phase: str) -> ProcessScopeSnapshot` | phase: `observe`, `pre-cleanup`, `final`; only retained Job query authority. |
| `scope.normal_result(root, *, deadline: float) -> WorkloadResult` | `normal: bool`, `errors: tuple[str,...]`. Require own root exit0, sealed scope, complete zero members, no unknown observation or prior terminal leak verdict, and no abort request. Reject another scope's root. Nonempty exploratory observations while running are not themselves terminal leaks. |
| `scope.abort(reason, *, deadline) -> AbortResult` | Record `reason`, `requested: bool`, `observed_effect: str`, `cleanup_complete: bool`, `errors`. Terminate only this Job; observe bounded zero membership separately. Never promise a requested exit code. Emergency cleanup permanently prevents normal success; prior leak errors persist. |
| `scope.close() -> None` | Idempotently invalidate roots, close retained root handles then Job. Not an abort receipt, zero-membership observation or success certificate. After close, methods other than close raise `ScopeStateError("closed")`; launch after seal raises `"sealed"`. |
| `HostObservationScope.enter(entry_file: Path) -> HostObservationScope` | Path requests library-owned one-shot verification against fixed deployment artifacts; it is not proof or authority. No caller facts/PID/adoption or launch/abort/seal/conversion methods. Supersedes the proof-taking draft below. |
| `host.snapshot(*, deadline, phase)` / `host.close()` | Same typed observation; close releases local read authority only, never kills self/members. Retain the original admitted interval; closed scopes cannot be re-entered/backdated. |

`ProcessScopeSnapshot(state, member_pids, errors, complete, role, scope_id,
self_pid, coverage_start, observed_from, observed_through, phase)`:
role is `workload` or `host`; scope_id is opaque audit correlation, not transferable
authority. `self_pid=None` for workload. Host self must be positively present in
the full member list and remains in audit; only its exclusion decides child
emptiness. Missing live self is unknown. Coverage begins at external atomic
creation or verified host admission, not at module import or retrospective scan.
Unknown preserves partial audit/error evidence; it never supplies empty success.
This result is bounded observation, not a transactional identity snapshot, proof
of stable equal-count membership, or proof that no future process can appear.

#### Proposed one-shot entry correction: OWN-ENTRY-ATOMIC

Status: approved at2026-12-03 23:17 (bd000fd), implemented byad438c5 with original-frame
correction4cc6f8a and application wiringb0e8a3e. The earlier proof-taking factory had
no defined legitimate issuer; the one-shot path factory supersedes it. No actual
profile is issued and native qualification remains UNQUALIFIED.

Replace only that public factory with
`HostObservationScope.enter(entry_file: Path) -> HostObservationScope`.
The path is a request, not proof. SLE owns policy reading, current-fact collection,
eligibility validation and immediate native admission. It reads the two existing
`ops/entry` artifacts from its own fixed co-deployed library root, not the caller,
cwd, environment or entry parent. On approval this replaces the older
`ai_host.entry_admission` trust-anchor paragraph below. Artifact schemas and
issuance obligations remain unchanged. No proof class, mint/consume protocol,
registry, public IO callback or second inspection API is introduced.

`ai_host.admit_current_entry` remains the application facade: original-scope
cache, different-entry refusal and stable error mapping. It delegates to the
library factory rather than duplicating verification. `EntryProofError.code`
retains the existing diagnostic codes; native failure retains its original cause.
A successful admission cannot be repeated, even after observer close. Refusal
before native IO leaves the same diagnostic available through the other facade;
a failed native attempt is not retry authority. This is one public operation,
not a claim that filesystem verification and OS admission form an OS transaction.

The proposed private verifier module is `_host_entry`, with raw evidence seams
`_read_entry_profile(entry_file)`, `_read_current_entry_facts(entry_file)` and
`_enter_host_observer(entry_file)`. `_admission_state` begins `"new"`; only the
library controls its transition. These are test seams, never caller-supplied
authority. Verification must precede native admission even for direct SLE calls.

The supplemental [manifest](ownership-entry-bridge-proposal-feature-list.json)
defines nine deterministic nodes: fixed policy location, real verify-to-admit
composition, three forged inputs, late entry, changed bootstrap, reentry and
native-failure cause. It is not part of the previously approved core manifest.
The [exact proposed amendment](evidence/one-shot-entry-oracle-amendment.md)
moves the original32 test IO seams without weakening their assertions, and adds
direct-library late refusal to N6's existing single late child. The N6 spy moves
to the actual native boundary. No additional process, seventh probe, deadline,
launcher, fallback, Linux support or execution permission is proposed.

The owner approved the exact amendment and this public correction. Implement
one deterministic entry-gate milestone,
wire the approved host consumers, and retain the separate issuance/native gates.
Docs impact: API/operations/architecture; current runtime docs remain unchanged
because no positive entry implementation or profile has been delivered.

#### B3 review execution-boundary incident: separate from historical ownership events

The correction787716d addresses the review's three retention/interruption/retry
findings. During recheck the reviewer widened two intended deterministic
exit-status selectors to the whole file, running the native `[0-False]` and
`[3-True]` cases without authorization. The mixed XML149 PASS/4 NOTRUN is NOT
compliant independent signoff or qualification. Its SHA256 is
`e25f833d3b955a9ac18a520498cc818c0d5b931a5a8b0fffa646c40cd26d3d2a`.
The two recorded case durations total97.158s; suite duration is99.437s.
These are JUnit timings, not complete command/setup/cleanup accounting. Carry
this unplanned consumption forward; do not report zero native expenditure,
count it as an approved probe, or silently reset the cumulative budget.

Existing receipts record worker PIDs66216/84380, exits0/3, `stopped=true`,
`forced=false`, `force_requested=false`; these are recorded observations, not
current control authority. The test's finally has a PID-based kill fallback.
No trace proves whether that fallback ran. Numeric creation handles, helper
identities and complete-family cleanup were not captured; no global scan or
PID-based remedial termination is authorized to fill the gap. Twelve artifact
files were preserved separately with matching hashes. Full command/provenance
is in session evidence `own-b3-execution-boundary-incident-provenance.md`.

Further native work is stopped. The coordinator collected exactly24 safe nodes
and reran only15 fake-kernel correction guards plus9 pending entry drafts:
15 PASS/9 XFAIL. This separates fresh deterministic proof from the incident;
it does not retroactively authorize the extra tests or certify no other impact.
At23:17 the owner delegated further technical decisions. The coordinator accepts
the recorded uncertainty for continued isolated work, without asserting absence
of impact, reclassifying old events or authorizing discovery-based cleanup.
Exact selector collection and unchanged ownership/input gates are prerequisites
to further execution; the historical eight objects remain separately recorded.

#### Private deterministic IO contracts

`_ownership._io` is one module-local composition seam, not a public injectable
factory. It supplies `open_workload(profile)`, `launch(scope, spec)`, `poll(root)`,
`wait(root, deadline)`, `request_stop(root, protocol, reason, deadline)`,
`close_root(root)` and `close_scope(scope)`; values are original native capabilities.
The remaining scope IO is `snapshot(scope, *, role, self_pid, deadline)` returning
the query core, and `abort(scope, reason, deadline)` returning AbortResult.
The facade supplies immutable metadata and owns sticky verdict errors.
`_ownership._monotonic` controls deadline decisions in deterministic tests.
No public API accepts this IO object. The common proposal tests intentionally
verify routing/lifetime only; native scenarios must use real adapter composition.

`_windows_job._create_process(spec, *, job_handle)` is the private atomic
STARTUPINFOEX/Job-list call seam. Native N1 wraps it with an invalid Job handle
and requires the actual OSError/winerror before mapping to AdmissionError;
throwing a synthetic AdmissionError does not satisfy N1.

`_windows_job_snapshot.read_job_snapshot(handle, *, role, self_pid, deadline)`
returns the observation core (`state`, `complete`, `member_pids`, `errors`).
The retained scope decorates scope/role/coverage/phase metadata, never the caller.
`_query_page(handle, capacity)` returns `(assigned_count, listed_count, pids)`
ONLY after native success and validated initialized bytes; ERROR_MORE_DATA raises
BufferError before decoding. `_query_active_count(handle)` raises on denial.
`decode_member_page(data, *, capacity, pointer_size, succeeded, winerror)`
accepts only the initialized byte region, validates status first, then 8-byte
header, pointer width (4/8), nonzero/unique PIDs, lengths and capacity bounds.
No interpretation of zero-filled allocation slack as returned data.
Both IO seams and `_monotonic` are controlled in deterministic tests.
At most THREE LIST attempts, with separate accounting calls after usable lists.
Count mismatch retries the full list+accounting sequence; accounting denial or
expiry before/after either call is unknown. Native calls are synchronous; this is
deadline checking, not a promise to interrupt an in-progress kernel call.
Equal counts do not prove unchanged identities; no IOCP/event stream or
per-member OpenProcess is a completeness shortcut.

#### Producer fence and final cleanup composition

The internal `ai_host._producer_fence.ProducerFence` is a per-command evidence
accumulator for exactly runtime/project/http, not another process manager.
`begin(name)` runs BEFORE each potentially partially successful start (including
before runtime `__enter__`). `resources_stopped(outcome: StopOutcome)` records
actual project/HTTP/request/server completion and drain errors INSIDE the context.
Its runtime_result is provisional and cannot seal runtime.
`runtime_exited(handle.stop_result, *, error)` runs AFTER context exit; any exit
exception is sticky unknown even if a later `.completed` value is true.
`startup_failed(code, *, rollback_result)` may cover attempted runtime with its
real completed rollback result, but cannot cover started project/HTTP implicitly.
Zero attempted producers may seal on a configuration failure; startup_error remains
failure even when resources are sealed. Attempted/partial start with missing or
failed rollback is unknown. Successful partial rollback seals only all accounted
started producers. No new deadline is acquired for proof.

`snapshot() -> ProducerSeal(state, pending, errors, startup_error)` derives
`sealed`, `unsealed`, `unknown` from recorded completion, never from public
`sealed=True`. A sealed fence rejects further begin calls; unknown errors cannot
be cleared by replaying a later success. Runtime completion after failed HTTP,
project or drain results does not erase those failures.

Integration obligations (judged by `test_serve_producer_wiring_proposal.py`):
construct/register the fence
before activation in `serve`; mark attempts before starts; record stop outcome in
the inner finally; record runtime exit only after `with context` returns or raises;
retain it through outer detach/clear_project_runtime finalizers. Do not seal at
`stop_owned_resources` return or while incorporating a provisional handle result.
`exit_inventory._host_observer()` returns the original admitted read-only scope;
`_producer_status()` reads the registered fence. `_exit_deadline()` reads the
registered command StopBudget.watchdog_deadline without extending it (missing
budget is unknown, not a new clock). These are private observation IO
seams, not public assertions. `collect_exit_resources` uses scope.snapshot with
the existing stop deadline and phase, thread inventory and producer status.
Keep `child_inventory_failed`, `unresolved_child`, `unresolved_thread`; add
`producer_unsealed`. Unknown or unsealed blocks resource-dependent callbacks.
Explicit owned independent finalizers still run. The final read is AFTER callbacks,
database/log close and finalizers; unknown/late resources force exit3 and cannot
erase any earlier error. No scanner shim is allowed.

Exact private registration seams, still not implemented:
`_producer_fence.begin_command() -> ProducerFence` installs one fresh fence in
`_active_fence` at the start of `Command.handle`, before option validation;
`current_fence()` reads it, never creates a late replacement.
`bind_exit_deadline(reader: Callable[[], float]) -> None` registers the existing
StopBudget.watchdog_deadline reader in `_deadline_reader` when `_begin_stop_budget`
first allocates that budget; `current_exit_deadline() -> float` reads it or fails
unknown. Repeated calls do not allocate/reset a budget. Missing fence/deadline
refuses cleanup, rather than treating absent producers as proven absent.
The standalone native fixture binds its existing P2 witness deadline through
this private seam; no production watchdog or business deadline is changed.

`collect_exit_resources(*, phase="final")` keeps `threads`, `children`, `errors`
and adds JSON-safe `scope` (all snapshot fields) and `producers` (ProducerSeal
fields). `collect_exit_inventory` requests `phase="pre-cleanup"` and includes
the same scope/producer audit fields in its initial report; explicit_exit's
last read uses `final`. Children exclude the known live self but scope.member_pids
does not. Audit serialization cannot grant control or change the scope interval.

The wiring oracle invokes the actual `Command.handle`, `_run_bound_server`,
`stop_owned_resources`, maintenance-drain policy and `explicit_exit`; it does NOT
replace those functions, the ProducerFence, resource inventory, callback runner,
finalizer runner or final verdict. Module IO doubles supply runtime context,
project/HTTP operations, network/thread scheduling and OS exit. Real context IO
asserts unsealed inside `__exit__`, after the real inner finally ran despite a
provisional completed stop_result, then sets a distinct final handle.stop_result.
The actual recorded runtime result must be that final object. Separate witnesses exercise normal/drain, zero-start
configuration failure, complete/incomplete/missing startup rollback, context-exit
failure despite completed handle result, and an actual registered weakref
finalizer changing resource observation after database/logging cleanup. Queries
assert the original command budget identity/deadline, not a refreshed timeout.

Old-to-new R0 mapping (old file remains untouched in this draft):
`ai_host/tests/test_exit_cleanup_resource_gates.py` ->
`ai_host/tests/test_host_observation_cleanup_proposal.py`.

| Old test stem / cases | New test stem / retained assertions |
| --- | --- |
| `unknown_child_inventory_blocks_dependent_callback_but_not_owned_finalizer` (2) | `unknown_blocks_callback_not_independent_finalizer` (denied/unsupported): callback blocked, owned finalizer runs, both errors retained |
| `complete_observation_gates_callback_on_actual_resources` (2) | `complete_snapshot_controls_dependent_callback` (empty/child): exact callback permission |
| `exit_observes_resources_after_cleanup` (8) | `final_observation_follows_cleanup` (callback/finalizer x child/thread/unknown/broken): exit3, retained error, finalizer actually exhausted |
| `clean_final_observation_preserves_normal_exit` (1) | `clean_final_check_preserves_normal_exit`: exit0 and required callback |
| `later_empty_observation_cannot_erase_initial_failure` (1) | `later_empty_cannot_erase_initial_unknown`: exit3, no callback, final empty does not erase initial error |

The two additional empty-but-unsealed/unknown cases are new OWN-10 policy proof,
not relabelled R0. The old14 remain separate passing regression; their eventual
seam migration needs coordinator review, not changes to frozen entry/scanner tests.
Direct producer policy tests alone do not prove wiring; the separate
OWN-SERVE-WIRING feature now supplies the actual orchestration witnesses.

#### Native authoring boundary and remaining hard blockers

N1-N4 have real pending test bodies in `test_owned_native_proposal.py` and the
guarded payload `owned_native_payload_proposal.py`. All four are module-marked
`xfail(run=False)`; product imports are inside bodies. N1 uses real failing native
Job admission then a valid root and a separately owned sentinel. N2 challenges
the child after root exit0, records leak failure before abort and verifies it
persists. N3 uses outer/self/worker nested Jobs, actual rejected breakaway and
no successful extra process. N4 owns an independent outer recovery Job, challenges
root/child before controller death, then observes zero BEFORE any recovery action.
The verifier never retains an inner Job handle. Payloads are test-only, no provider,
service or model. They remain unqualified, unapproved and not safe-to-run authority.
Cleanup uses the same original 20s+5s budget; no restart/retry or extra root helper.
Payload timeout is at the cleanup boundary (25s), while all native witness
assertions stop at20s: natural timeout cannot masquerade as last-close recovery.

**Native identity amendment (2026-12-04; no execution).**
The selected CPython venv executable creates a redirector plus interpreter actor.
Keep exact equality, not subset/discovery filtering: N3 includes outer creator,
outer actor, worker creator and worker actor; N4 includes all three creator/actor
pairs. N5's self observation includes host actor and child creator/actor; the
external observation also includes host creator. N6's original final scope includes
host actor and child creator/actor, and its post-host external scope includes both
remaining child identities. Identity collisions collapse naturally in sets; no
PID grants control. `OwnedRoot.creation_pid` is original creation output; direct
Popen payloads retain their original object and publish `.pid` separately from
the child's own handshake. N4 retains the created root capability. Root readiness
is published once, including both child identities, not overwritten by `hold`.
Two pure regressions caught both conflation and overwrite before that fixture fix.
N1/N2 and every existing nonce, breakaway, admission-refusal, finalizer, exit,
normal/emergency distinction and 20s+5s budget remain unchanged. N6 additionally
checks the finalizer nonce's actor identity. All six native bodies remain NOTRUN;
the exact amendment is frozen separately before any qualified execution.

**STOP-CONSOLE: library control/session and admitted host restoration implemented;
actual P3 consumer amendments and native qualification remain pending (2026-12-04).**

| Current source/caller | Exact behavior and affected witnesses |
| --- | --- |
| `ai_host/tests/test_serve_native_signal.py:native_stop_case` (line78) | Popen requests `CREATE_NEW_CONSOLE \| CREATE_NEW_PROCESS_GROUP`, hidden window, log stdout and stderr=STDOUT. All16 cases in this file use that creation. |
| Same file `send_native_break` (lines42-57) | Starts a separate `CREATE_NO_WINDOW` sender per call; sender imports `send_windows_control_event(pid,1)` and passes only the target PID. Normal CTRL_BREAK case calls it at96; all drain/flush cases and final case call it again at104. |
| `ai_host/tests/native_stream_support.py:native_stream_host` (line108) | Same conflicting creation flags and hidden/log stdio. `NativeHost.trigger_stop` at71 calls the same sender for CTRL_BREAK. |
| `service_lifecycle_engine/controlled_stop.py:controlled_stop/send_windows_control_event` | PID/marker/command lookup followed by FreeConsole/AttachConsole(pid)/GenerateConsoleCtrlEvent(1,pid). The sender bypasses even the lookup guard and calls the latter directly. Neither retains creator-bound console authority. |
| `scripts/e2e_bug_trend.services.json` -> `scripts/stop_owned_process.py` -> controlled_stop | Separate existing lifecycle user. `platform_ops.creation_flags()` is NEW_PROCESS_GROUP\|CREATE_NO_WINDOW, NOT the NEW_CONSOLE conflict. No claim of console eligibility, and no implicit migration of this unrelated launcher. |

Static source enumeration (NOT fresh P3 collection):
`test_native_normal_stop_triggers_complete_cleanup_and_exit_zero[CTRL_BREAK_EVENT]`
is1 signal case; `test_native_second_signal_during_cleanup_exits_130_in_one_second`
has10 cases (drain/flush x5 triggers), all use a native second event; and
`test_native_second_control_event_after_stop_file_exits_130_in_one_second` adds1.
These12 nodes currently launch14 sender processes in total (two second-event
cases also use CTRL_BREAK as first event). All16 roots have the flag conflict.
Stream `test_real_chat_streams_preserve_identity_and_terminate_before_normal_exit`,
`test_controlled_active_idle_and_slow_stream_flush_before_normal_exit`, and
`test_non_reader_cannot_block_bounded_normal_exit` each have one CTRL_BREAK node
(3 senders); their12 cases plus the single disconnect case use13 conflicting
root launches. These counts are not an amended host59 selector or a new budget.

The immutable `closure-31310-1223/selection-v3.json` host list was freshly
collected againstd80227e:59 nodes, no execution. It contains the two StopFile
stream witnesses but no native-signal-file node or CTRL_C/BREAK stream node.
Therefore that list alone cannot qualify the new control delivery. The next
exact P3 amendment must reconcile this missing witness coverage with the existing
600s host/cumulative budget; do not silently add workloads, drop original
acceptance nodes, or call the unchanged59 a signal qualification.

Why current semantics cannot be certified unchanged: Windows ignores
NEW_PROCESS_GROUP when NEW_CONSOLE is specified. Retaining the root process
handle does not turn AttachConsole's PID parameter into that handle or retain
the console after its owner changes. There is no demonstrated creator-bound
console lease in these callers. Do not silently remove NEW_CONSOLE, reinterpret
the ignored group flag, or declare the current PID-based sender safe.

The historical external supervisor only launches pytest with CREATE_NO_WINDOW;
it does not prove that supervisor or redirected interpreter owns a private
console. The coordinator and independent architect therefore reject both that
assumption and the subsequently proposed inherited bootstrap IPC/token channel.

The narrowed 2026-12-04 proposal (independent console review turn4) makes ordinary
`windows-job-v1` creation noninteractive: flags0x08080400, including CREATE_NO_WINDOW.
Only the existing session permit selects flags0x00080600. No new public mode,
raw flags, ambient-console adoption, launcher, fallback or Linux scope is needed.
This applies to the direct supported console executable at creation, not arbitrary
GUI programs or later descendant/self-allocation behavior. Supervisor-to-runner
stdio must explicitly use NUL/log files rather than inherited console handles.
The selected venv redirector and Python actor remain distinct: the actual P3
runner actor must successfully allocate its own ControlSession once, log its
identity and preserved redirection, and reuse that session through the final
signal witnesses and cleanup. Failure stops qualification, not a retry with
different flags or interpreter. No extra preflight allocation/process/probe;
ordinary launches precede first session acquisition. Freeze the two public-path
guards and sole old adapter flag assertion before changing implementation.

Use the **existing pytest runner** as host creator and signal sender. A
factory-only ControlSession acquires its own private console through checked
AllocConsole. Success is the creation fact; an already attached console or any
allocation failure refuses. Never first FreeConsole, AttachConsole, adopt a PID,
or use a caller-supplied boolean as authority. Preserve the opening record before
native acquisition; a post-allocation setup failure retains rollback ownership.
No new application launcher or sender is added; Windows may create its own
console infrastructure, so this is not a promise of zero new system processes.

Preserve the original redirected Win32 stdio bindings without closing borrowed
Python/CRT handles. Check runner CTRL_C-ignore setup before publishing a session.
Each host inherits that console with NEW_PROCESS_GROUP only, explicit StdioSpec
and atomic private Job admission; no NEW_CONSOLE/NO_WINDOW/DETACHED_PROCESS.
An original creation group is audit selection inside an owned console, not PID
authority or a claim that process handles prevent PID reuse.

BREAK targets the original creation group, never group0. Native CTRL_C requires
explicit group0 broadcast to this exclusively owned console; the runner ignores
it and the external supervisor is not attached. Restore the host actor's CTRL_C
handling after entry admission and before producers; only actual handler/readiness
completion permits delivery. The pre-readiness startup interval is deliberately
not claimed equivalent to the old conflicting flags. Redirector group/handle and
actor readiness remain distinct. Synthetic SIGINT is not native CTRL_C evidence.

One active host lineage, serialized sends and no out-of-band console attachment
or detach are binding trusted-composition requirements, not hostile-same-user
isolation. Known attachment uncertainty permanently invalidates the session:
no send, reattachment, reuse or blind FreeConsole. Successful sends mean requested
only. Distinct second-event sequencing must perform a second native call, not
reuse StopFile's cached request. Start its timing before the native call; retain
exit130 within1second and every original absolute deadline.

Complete-empty owned Job evidence and no in-flight sends or unresolved unknown
are required before lease reuse/release. FreeConsole is not cleanup proof and
must release only this still-owned allocation; GC must not detach implicitly.
Emergency Job cleanup remains separate from normal success. Allocation failure
in the actual selected runner means unsupported: stop, not another launch mode.

Pure allocation guards were frozen0316674 and control-session guards0007355
(assigned-count fixture amendment58f23ae). The public contract is in the
owned-workload-capabilities delta and current developer guide; implementation
composes the original WorkloadScope/OwnedRoot, not a second process manager.
Final console close after proven cleanup may release independent resources despite
a failed send; this never clears its receipt or permits normal lease reuse.
Next freeze exact P3 signal-source amendments: existing synthetic SIGINT normal/drain/flush and stream
instances become real CTRL_C; the existing StopFile-then-second-event case uses
native CTRL_C. Preserve counts, cleanup, stream and timing assertions; remaining
BREAK cases stay targeted native BREAK. Record runner survival, actor readiness
and complete-empty release in those existing cases. N1-N6, host launch count,
600/2700-second bounds and cumulative60-minute budget do not expand. Actual
consumer wiring, host CTRL_C restoration and native witnesses remain next;
the library's pure implementation is not permission to bypass those gates.

Public references inspected, not experiments:
[AttachConsole](https://learn.microsoft.com/en-us/windows/console/attachconsole),
[GenerateConsoleCtrlEvent](https://learn.microsoft.com/en-us/windows/console/generateconsolectrlevent),
[creation flags](https://learn.microsoft.com/en-us/windows/win32/procthread/process-creation-flags),
[SetConsoleCtrlHandler](https://learn.microsoft.com/en-us/windows/console/setconsolectrlhandler),
[AllocConsole](https://learn.microsoft.com/en-us/windows/console/allocconsole),
[GetStdHandle](https://learn.microsoft.com/en-us/windows/console/getstdhandle),
[FreeConsole](https://learn.microsoft.com/en-us/windows/console/freeconsole).

**ENTRY-P2 precondition, not an authoring blocker:** exact consumption path is
`<selected application root>/ops/entry/windows-isolated-serve-v1.json`.
Application root derives from the loaded `ai_host.entry_admission` module's
deployment location, NEVER cwd, entry_file.parent, environment or a caller option.
The envelope and supported profile_id remain exactly the frozen version1
`windows-isolated-serve-v1`; admit_current_entry(entry_file) is unchanged.
No actual profile is supplied by this packet.

The same protected directory has a deployment-owned
`windows-startup-closure-v1.json` sidecar. Its exact administrative schema is:
`schema_version=1`, `profile_sha256` (primary artifact bytes), `purpose`
(`production`/`qualification`), nonempty `issuer` and `approval_reference`,
`artifacts` (canonical artifact path -> SHA256/kind/source-or-pyc/loader binding),
`resolutions` (canonical entry path -> exact ordered import paths, module,
.pth/customization and native-loader inputs; keys equal the phase-map keys),
and `entry_phases` (canonical entry path -> reviewed code-unit hashes and
instruction-offset ranges labelled `entry-prelude` or `application`).
These are sidecar inputs to the real fact collector, NOT new fields in the
frozen policy envelope or a new caller-supplied proof. A recognized code site
can be classified application without excluding its entry from policy.

Issuance responsibility: the deployment/qualification-input owner, with acceptance
owner review, prepares the two artifacts AFTER implementation, helper bytes,
interpreter/runtime selection and their bootstrap closure are frozen, BEFORE P2.
Protect the application copy and both artifacts from modification from before
interpreter creation through admission and all native runs. Retain issuer,
approval reference and both artifact fingerprints with qualification inputs.
The runtime never issues/rewrites them and has no auto-learn/override/ENV path.
Production issuance lists manage.py and only its production entry closure,
excluding `owned_host_entry_proposal.py`. A separate qualification application
copy may contain a different administratively reviewed artifact pair at the SAME
fixed paths, with the SAME supported profile_id, listing that exact helper.
This is not an environment-selected alternate profile or an unapproved profile_id.
The sidecar's purpose records the deployment's role, not a public admission bypass.

`_read_entry_profile` reads only the fixed primary file; missing/unreadable and
malformed/unsupported remain the frozen refusal codes. `_read_current_entry_facts`
reads/validates the linked protected sidecar and actual inputs and returns the
existing facts shape. Missing/partial/unbound closure is entry_bootstrap_unknown.
Bind executable/relevant Python DLLs, pyvenv.cfg, loader/path ordering, .pth inputs,
actual source/pyc loader choices and matching artifacts, relevant native modules,
entry script, executing entry code and the full eager library prelude.
Direct/original invocation is checked against the interpreter's startup arguments
and selected native command-line observation, not rewritten sys.argv alone.
Freshness requires the actual executing frame/code/offset to be in an audited
prelude and the startup closure to match. Actual application imports or an audited
application code site refute freshness; module absence alone never proves it.
Any unknown loader/code provenance refuses rather than guessing fresh.
Ordinary later application imports are phase evidence, not invented extra `.pth`
bootstrap entries: a known listed late callsite must reach entry_not_fresh when
all non-temporal facts match, rather than being masked by profile mismatch.

This relies on trusted OS/runtime loaders, immutable deployment from BEFORE
startup and reviewed bootstrap semantics. It is not remote attestation,
hostile-administrator proof or a retroactive executed-byte log. Current hashes,
distributions and sys.modules cannot themselves issue trust. The STDIN diagnostic's
39 modules/6 source origins is not direct manage entry or historical execution
proof. No concrete collector/profile/native proof is claimed; that missing
evidence is a gate before P2, not a reason to omit test-first bodies.
If implementing this fixed consumption path requires changing the frozen32
shape/signature or adding a launcher, stop for that concrete amendment; none is
required by the interfaces proposed here.

N5/N6 now have real bodies in `ai_host/tests/test_owned_host_native_proposal.py`
and direct entry `owned_host_entry_proposal.py`, with module `xfail(run=False)`.
N5 admits host early, starts the one inherited child, closes the original observer,
then external verifier generates NEW nonces for host and child after the close
acknowledgement. Both must answer before the retained external scope cleans up.

N6 uses the SAME listed helper bytes for both processes. The parent admits in
its audited prelude, observes self-only, and records an actual intentional startup
failure before any runtime/project/HTTP producer. The real zero-producer fence
therefore seals resources without claiming startup success. Its expected startup
exit1 passes through the actual explicit_exit/inventory/finalizer pipeline.
An actual registered weakref finalizer creates the sole child. The new child
imports Django/application modules BEFORE its first entry-admission call and is
at a sidecar-recognized `application` code site, not an unlisted entry.
It checks real collector facts against the installed policy (including all
non-temporal prerequisites), then requires exactly `entry_not_fresh`.
A transparent native-admission-call spy delegates if called; it must see ZERO
calls, and `_admitted_entry` stays None. No synthetic facts, replacement observer,
profile generation or environment bypass is used.

The child answers a fresh finalizer nonce and stays alive; finalizer returns.
Parent's actual final resource query must include parent+child in its ORIGINAL
scope/coverage, and change startup exit1 into cleanup failure3 specifically with
unresolved_child. Initial inventory errors must be empty; finalizer must report
completed, so unknown profile/registration failure cannot masquerade as this
witness. External verifier challenges the child again after parent exit, checks
remaining owned membership and only then cleans its retained outer scope.
One parent plus one child; no positive-control extra launch. Parent's successful
early admission at identical listed entry bytes is the control against mere
unlisted-entry rejection. Same-process repeated admission still reuses its
original scope as the frozen32 require; the old N6 re-admission sequence was
incorrect and is superseded ONLY in this unfrozen draft.

Docs impact remains architecture/operations/API at implementation. Current docs
are intentionally unchanged: no product behavior, admitted profile or native
qualification changed. The immutable decision card, entry and SUMMARY manifests
and frozen entry oracle files are not superseded or edited.

#### Draft verification receipt and coordinator handoff

Selected interpreter: `D:\AIGC\m13-1202\cpython-31310-qualification\venv\Scripts\python.exe`.
Working directory: `C:\Users\lsheng2\orca\workspaces\scrum_dashboard\f17-b2-integration`.
Evidence directory:
`C:\Users\lsheng2\.copilot\session-state\b61db720-d372-472f-aafe-8560db8fe177\files`.
No writes to protected main/AIB, commits, native workload, service or provider runs.
Current root AI_CONTRACT was read; its only difference from the worktree contract
is omission of the lane-separation paragraph, which this request explicitly requires.

Both final pytest invocations used:
`<python> -I scripts/validation/run_report_authoring_tests.py <explicit files>
-q --tb=short -p no:cacheprovider -o asyncio_default_fixture_loop_scope=function
-o xfail_strict=true --junitxml=<evidence>/<report>`.

| Selection (separate processes) | Final report | Observed result |
| --- | --- | --- |
| `service_lifecycle_engine/tests/test_owned_job_observation_proposal.py`, `test_job_member_decode_proposal.py`, `test_owned_capability_proposal.py`, `test_owned_native_proposal.py`, `test_owned_probe_cleanup_guards.py` (same directory) | `own-a-coordinator-nonhost.xml` | 2 PASS,44 XFAIL, including exactly4 `[NOTRUN]` native cases; exit0 |
| `ai_host/tests/test_producer_fence_proposal.py`, `test_host_observation_cleanup_proposal.py`, `test_serve_producer_wiring_proposal.py`, `test_owned_host_native_proposal.py`, `test_exit_cleanup_resource_gates.py`, `test_windows_entry_admission_contract.py` (same directory) | `own-a-coordinator-host.xml` | 14 PASS,67 XFAIL (35 proposal plus32 original entry), including exactly2 `[NOTRUN]` native cases; exit0 |

The parent query/decode32 assertions retain intent; only decoder parameter IDs
were named to avoid binary-escaped manifest IDs. This does not edit frozen oracles.
All79 proposal JUnit nodes match the three new manifests exactly once. Test-only
cleanup guards are not ownership acceptance: the exception case first failed
(`own-probe-cleanup-red.xml`,1 failed/1 passed) because abort was outside try/finally.
Moving it inside ensures close is attempted on both exception and incomplete
cleanup; the original abort exception survives a successful close. Both now pass.
N5's close request reuses existing atomic JSON publication to avoid partial reads;
this source correction is not a claim that the unexecuted N5 probe passes.
`compute_done.py <ownership-{common,host,native}-proposal-feature-list.json>
<nonhost report> <host report>` returns1: 0/3, 0/4, 0/6 features done. This is expected OPEN,
not acceptance green. Native marks were never removed or bypassed.
First strict OpenSpec check found pre-section metadata warnings in the two new
deltas; metadata remains here and the corrected strict check passes.
`openspec validate add-provider-neutral-project-reporting --strict`,
`<python> scripts/check_file_size_limits.py --include-untracked` (18 files),
and `scripts/check_diff_whitespace.py --include-untracked` pass on the draft.
All10 SHA256 inputs listed in the unchanged entry freeze still match raw bytes.
Post-fetch `scripts/check_module_boundaries.py --root . --gate --output
<evidence>/own-a-coordinator-boundaries.json` passes:1382 checked files,62 existing
baseline violations, not zero violations. No broad suite, Django integration
change/check, native P2/P3 or independent final approval occurred.
Current human-doc impact is none for this draft: production behavior is unchanged
and reporting-delivery.md's NOT IMPLEMENTED / NOT QUALIFIED status remains valid.
Implementation must update its architecture/API/operations guidance before closure.

Owned paths (all relative to this worktree; stage only this allowlist):
- This `design.md` and the existing sole `tasks.md`.
- `specs/{owned-workload-capabilities,host-owned-exit}/spec.md`.
- `ownership-{common,host,native}-proposal-feature-list.json`.
- `service_lifecycle_engine/tests/test_owned_job_observation_proposal.py`
  (parent draft integrated without body changes), `test_job_member_decode_proposal.py`
  (parent draft with named IDs), `test_owned_capability_proposal.py`,
  `test_owned_native_proposal.py`, `owned_native_payload_proposal.py`,
  `test_owned_probe_cleanup_guards.py`.
- `ai_host/tests/test_producer_fence_proposal.py`,
  `ai_host/tests/test_host_observation_cleanup_proposal.py`,
  `ai_host/tests/test_serve_producer_wiring_proposal.py`,
  `ai_host/tests/test_owned_host_native_proposal.py`,
  `ai_host/tests/owned_host_entry_proposal.py`.

Context budget for continuation: load current root contract/R2, this section,
immutable card, the three proposal manifests and only the owner tests for the
selected acceptance ID. Load frozen entry support only for collector/wiring work;
load native payloads only for native-oracle review, never routine pure execution.
Review checklist: exact scenario/ID ownership; no public native/PID authority;
root handle retention; separate host role; source-bound entry assumptions;
post-context runtime result; post-finalizer observation; no signal substitution;
shape/budget/cleanup proof and NOTRUN marks; unchanged card/frozen bytes.
The approved A-F route is unchanged. N1-N6 and serve-wiring authoring is no longer
blocked by unissued inputs. The exact API/oracle draft can be reviewed for its
listed13 features independently of STOP-CONSOLE's remaining design/oracle gate.
No product implementation starts before that core subset's exact-byte approval;
signal migration/P3 additionally require their own approved precise binding.
Issued profile/closure, actual collector and native evidence are
BEFORE-P2 requirements, not missing interfaces BEFORE authoring. No request to
consume qualification budget, sign historical risk, or amend original acceptance.

### Completed SUMMARY milestone record (historical)

Owner checkpoint1 approved. Execute in order, one acceptance ID and green commit per milestone. The design's sequence table defines each focused selector and the common isolated command; its seven-milestone budget covers three business waves.
- [x] SUMMARY-1 - Deadline-bound waiting; verify the design's SUMMARY-1 selectors.
- [x] SUMMARY-2 - Durable historical settlement and acceptance fences; verify SUMMARY-2 selectors.
- [x] SUMMARY-3 - Missing lookup remains unknown; verify SUMMARY-3 selector.
- [x] SUMMARY-4 - Exclude unadopted narrative; reviewed exact-contract selection and ownership gates pass.
- [x] REVIEW-R3 - Blocking I/O budgets and durable dispatch-state correction;42 strict checks and independent8-case re-review preserve pre-claim zero writes and post-claim uncertainty.
- [x] SUMMARY-5 - Append-only adoption and independent candidate progression;16 strict checks including supplemental guards pass.
- [x] SUMMARY-6 - Owner, capture, content and caller-CAS adoption fences;5 frozen negative cases pass.
- [x] SUMMARY-7 - Immutable historical replay without retrospective trust;2 strict cases pass, XPASS marker removed.
- [x] VALIDATION.LANES - Durable BKM and executable host/non-host isolation guard; RED2 failed/3 passed, final44 tooling/18 host checks passed (`validation-lane-guard-final.xml`, `validation-lane-host-consumers.xml`). No frozen oracle changes.

### SUMMARY-D1 Assertion Amendments

Historical matrix moved verbatim from `tasks.md`; this is evidence, not a current
execution frontier or a reclassification. Approved basis: "replace only old
assertions that equate automatic candidate acceptance with a trusted baseline"
(design,SUMMARY-D1; checkpoint in tasks). Frozen SUMMARY tests are not amended.

| Class / existing test | Old assertion | New assertion |
| --- | --- | --- |
| B / `TestSummaryDeltaJournal.test_shouldAdvanceAcceptedRevisionAndReadItInReport` | Automatic candidate1 becomes candidate2's baseline. | Candidate2 retains revision1 CAS but has no trusted baseline before adoption; all report/replay/revision assertions stay. |
| B / `TestSummaryDeltaJournal.test_shouldPreserveChangesAcrossFailedAnalysis` | Automatic candidate1 supplies baseline identity. | Unadopted baseline identity is None; all intermediate evidence/delta and acceptance assertions stay. |
| A / `TestSummaryDelta.test_shouldRejectBrokenBaselineIncompleteSegmentAndOversizedHistory` | Boolean baseline revision raises `ANALYSIS_SOURCE_CHANGED`. | Unchanged; fixed the new CAS validation's error precedence, not the test. |
| A / module-boundary gate | No new forbidden imports. | Unchanged; two new trust-reader imports are rejected (`summary-4-boundaries.json`); resolve the public profile-contract boundary before commit. |
| A / pre-claim observation timeout | Timeout returns unknown without dispatch. | Unchanged; production now tracks durable claim before writing observations. Native Git RED: `review-r3-dispatch-boundary-red.xml` (2 failed,1 passed). |
| A / `test_lost_dispatch_claim_observes_instead_of_admitting` | Lost claim performs lookup, never start. | Unchanged; the strengthened double exposed a fixture returning False without another writer's dispatch. Model that durable claim, as production requires; no assertion removed. Initial focused run: `review-r3-dispatch-boundary-green.xml` (1 failed,41 passed). |
| D / combined `project_management` + `ai_host` command | Host concurrency requires a file-backed SQLite test database. | Unchanged; mixed discovery selected the wrong session DB. Correct separate lanes pass16 host+2 reporting cases in `regression-db-attribution-{host,reporting}-e34cff3.xml`; all19 original failure/error events remain recorded. |
| A / validation guard's child entrypoints | Native exit/browser helpers keep their existing interface. | Unchanged; initial plugin keyword broke helper injection (2 RED exit cases plus browser failure). Register through pytest's `-p` argument instead;18 host checks pass. The mid-edit host run remains diagnostic, not source-frozen qualification. |
| C / five native-chat stop triggers | Chat admission must return HTTP200. | Unchanged; identical command fails HTTP422 on clean419d377 archive copy and d49398a. Evidence: `summary-chat-baseline-419d377.xml` / `summary-chat-current-d49398a.xml` (5 failed each); no baseline/main edits or stash. |
| D / private `test_shouldAdmitPinnedInstalledRuntimeWithoutImportingRuntimePackage` and `test_real_serve_observes_internal_loop_fault_without_public_stop_and_releases_resources` | Both explicitly require published `0.1.1.dev12`. | Unchanged; `private-dashboard-host-final.xml` records the private dev13/version mismatch. Required dev12 environment passes2/2 in `dashboard-dev12-pin-checks-ready.xml`; initial missing asyncio scope entry failed configuration and is not PASS. Private candidate admission has its separate hash-bound receipt; no pin assertion is weakened. |
| Pending attribution / four native Git failures | Existing storage assertions. | Unchanged; original failed reports remain. `summary-storage-serial-e34cff3.xml` has4 PASS; its JSON records a10.434s call (spawn0.020s/wait10.413s). This is not proof of the original failure cause or a C/D waiver. |

Both B assertions fail under external `summary_d1_mutation.py` (automatic unadopted promotion), exactly at the amended assertions: `summary-4-d1-mutation.xml`. Normal execution passes both plus the other journal cases in `summary-4-baseline-probe.xml` (8 PASS including frozen narrative cases). A's failure/correction is retained in `summary-4-green-probe.xml` / `summary-4-consumers-probe.xml`.
