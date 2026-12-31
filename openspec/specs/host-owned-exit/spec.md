# host-owned-exit Specification

## Purpose

定义主机退出时生产者封存、只读资源观察、回调和最终清理之间的证据顺序，保留早期失败而不把未知状态转成空资源成功。独立部署资格的入口区间证明与普通产品启动保持分离。

适用范围：`Entry interval is deployment-proved rather than backdated` 保留为独立 qualification 契约，不是普通 `serve` 的启动前置；普通入口及当前进程观察分别见 [ordinary-serve-entry](../ordinary-serve-entry/spec.md) 与 [host-entry-verifier](../host-entry-verifier/spec.md)。该资格段落内 N5/N6、P2、draft bodies、CTRL_BREAK 的阶段描述保留为历史或未完成资格说明，不代表本次新增通过；相关完整 host 资格继续由 [RF02 后续清单](https://github.com/lsheng2/metrics/blob/main/openspec/docs/reporting-retained-followups-2026-12-31.md) 跟踪。既有要求及冻结断言未改写。

资格段落中的 design §7 明确对应 [Windows Ownership Closure Packet](https://github.com/lsheng2/metrics/blob/main/openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/design.md#7-windows-ownership-closure-packet)；该引用不改变普通启动与资格入口的上述适用范围。

## Requirements

### Requirement: Producer seal derives from actual completion
The internal host producer fence SHALL track runtime/project/HTTP attempts before
starting them. It SHALL NOT seal from a caller boolean or provisional runtime result.
Runtime final stop_result SHALL be incorporated after context exit, separately from
stop_owned_resources inside the context. Existing deadlines SHALL NOT be extended.

#### Scenario: Normal or drain completion after context exit (A6)
- **GIVEN** started producers and successful project/HTTP/drain stop inside runtime context
- **WHEN** the context exits and its final stop result is incorporated
- **THEN** only complete error-free evidence for all attempted producers seals,
  and the inside-context result alone cannot seal

#### Scenario: Startup rollback and exit failure (A6)
- **GIVEN** no producer attempted, partial start, unknown rollback or context-exit failure
- **WHEN** startup/stop evidence is recorded
- **THEN** no-producer failure may seal resources without claiming startup success,
  partial start requires all attempted producers' proven rollback, and missing,
  incomplete or exceptional completion remains unsealed/unknown with retained errors

#### Scenario: Real serve ordering preserves producer and finalizer evidence
- **GIVEN** actual Command.handle, stop_owned_resources and explicit_exit with only
  runtime/project/HTTP/platform IO doubled
- **WHEN** normal/drain, configuration failure, failed context entry/rollback,
  context-exit exception or late finalizer resource paths execute
- **THEN** producer attempts precede starts, no seal precedes runtime context exit,
  unknown completion blocks dependent callbacks, and final observation follows
  database/logging cleanup and the owned finalizer under the original stop budget

### Requirement: Read-only host observation gates cleanup and final exit
The original admitted HostObservationScope SHALL be the child observation source.
Discovery scanners SHALL NOT remain as a compatibility shim. Unknown or unsealed
resources SHALL block dependent callbacks while independent owned finalizers run.
The final scope/thread/producer read SHALL follow callbacks, database/logging
cleanup and finalizers. Earlier failures SHALL survive a later empty observation.
Observer close SHALL NOT terminate self or members.

#### Scenario: Unknown or unsealed observation refuses dependent cleanup (A2)
- **GIVEN** unknown child evidence or an empty Job with unsealed producers
- **WHEN** required callbacks and independent finalizers are evaluated
- **THEN** dependent callbacks are blocked, independent owned cleanup still runs,
  and failed observation never becomes empty success

#### Scenario: Late resource after finalizers (A6)
- **GIVEN** initially clear sealed resources
- **WHEN** a callback or finalizer creates a late child/thread or final observation fails
- **THEN** the post-cleanup resource check forces exit3 and records that error

#### Scenario: Observer close is not workload control (A5)
- **GIVEN** a qualified fresh host entry and its live child
- **WHEN** the original observer closes
- **THEN** host and child still answer fresh challenges before independent external
  owned cleanup; no kill flag or conversion can change that role

### Requirement: Entry interval is deployment-proved rather than backdated
The selected -I manage.py serve entry SHALL require a separately issued immutable
deployment closure and original direct invocation. Collection SHALL NOT generate
an admitted policy from present installation facts. Source, pyc, native and loader
closure, including the eager library prelude, SHALL be bound or admission refused.
The frozen windows-host-entry policy/wiring assertions remain unchanged.

#### Scenario: Original interval and late entry refusal (A7)
- **GIVEN** a parent admitted early at a deployment-listed test-only direct entry
- **WHEN** its finalizer creates the sole child, which imports application code
  before its first admission attempt at the same listed and matching entry bytes
- **THEN** the child is refused specifically as entry_not_fresh without native
  observer creation, remains alive, and the parent's final check retains its
  original scope/coverage and fails for that child

Valid repeated admission by the already admitted parent SHALL still reuse its
original scope; the frozen32 assertions are unchanged. N6 tests a different,
not-yet-admitted process, not an invalid amendment of that reuse rule.
N5/N6 bodies are pending/run=False. The fixed deployment-owned profile and closure
sidecar SHALL be administratively issued after frozen implementation/input review
and before P2. Runtime SHALL only consume them, never learn or select them from
environment/caller facts. A missing real artifact blocks P2, not oracle authoring.
The qualification copy SHALL list the test entry using the existing supported
version1 envelope/profile_id; the production copy SHALL exclude it.
Policy fixtures, STDIN diagnostics and these draft bodies are not entry proof.
CTRL_BREAK composition is separately blocked by the exact console-authority issue
in design §7; stop-file substitution cannot qualify frozen signal witnesses.
