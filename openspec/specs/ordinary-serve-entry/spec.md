# ordinary-serve-entry Specification

## Purpose

定义无需资格 profile、来源哈希或隔离解释器参数的普通 Windows 产品启动，同时保留应用派发前的退出捕获与当前进程只读观察。观察失败必须如实拒绝并清理已持有资源，不能回退为从共享机器发现和终止进程。

## Requirements

### Requirement: Ordinary product startup is not qualification admission
The ordinary Windows `python manage.py serve` command SHALL dispatch without a
qualification profile, source/interpreter hash binding or isolated Python flags.
It SHALL install exit capture and establish current-process read-only observation
before application dispatch. Ordinary StopFile startup SHALL NOT allocate a private
console or require a console interrupt-control operation.

#### Scenario: Dispatch ordinary serve without qualification inputs
- **GIVEN** an ordinary serve argument vector and no issued entry profile
- **WHEN** exit capture and current-process observation succeed
- **THEN** the original business arguments reach Django dispatch unchanged without
  requiring console control or qualification bootstrap inspection

#### Scenario: Preserve ordinary command wiring
- **GIVEN** an invocation from a different working directory
- **WHEN** manage resolves its project and dispatches its command
- **THEN** it uses its own canonical project directory and preserves business arguments
- **AND** non-serve commands do not acquire host observation

### Requirement: Observation authority comes from current-process handles
The observer SHALL observe only its current-process Job and reuse original retained
query authority. An entry path SHALL NOT grant process authority or require
re-signing after relocation. Coverage SHALL begin at successful Job assignment,
not at interpreter birth; this is not proof about pre-entry or unrelated processes.
A different entry identity SHALL NOT rebind an existing application observer cache.

#### Scenario: Observe the current process without signing its source location
- **GIVEN** an entry in the working tree or a relocated source location
- **WHEN** current-process observation is acquired and requested again
- **THEN** the same cached observer is reused without a path-bound profile, with
  only query authority retained and no kill-on-close capability

### Requirement: Real observation failures remain failures
Removing qualification prerequisites SHALL NOT turn native observation failure
into successful startup. Known owned handles SHALL be cleaned up, application
dispatch SHALL be refused, and PID discovery/termination SHALL NOT be a fallback.

#### Scenario: Keep actual observation failure fail-closed
- **GIVEN** denied current-process Job assignment
- **WHEN** ordinary startup attempts to establish observation
- **THEN** it exits with refusal before Django dispatch and releases acquired handles

### Requirement: Exit safety is preserved independently of entry certification
Unknown or incomplete resource observation SHALL NOT become empty success.
Resource-dependent callbacks SHALL remain blocked when resource state is unknown;
independent owned finalizers may still run. A later empty observation SHALL NOT
erase an earlier failure, while a genuinely clean modeled exit retains exit zero.

#### Scenario: Preserve failure-aware exit resource handling
- **GIVEN** unknown resources, a retained earlier failure, or complete clean resources
- **WHEN** the existing exit coordinator performs cleanup and final observation
- **THEN** it preserves the corresponding failed or clean result without terminating
  processes inferred from a shared-machine PID graph

### Requirement: Entry failures expose actionable bounded diagnostics
On failed native self-observation, refusal SHALL identify the failed API and its
original Win32 error code. Unsupported non-Windows startup SHALL refuse explicitly
before acquisition, without a compatibility fallback or application dispatch.

#### Scenario: Report an actionable native observation failure
- **GIVEN** current-process Job assignment fails with Win32 error 5
- **WHEN** ordinary entry reports refusal
- **THEN** stderr identifies `AssignProcessToJobObject` and `winerror=5`
  and the application is not dispatched

#### Scenario: Refuse unsupported platforms explicitly
- **GIVEN** a non-Windows platform
- **WHEN** ordinary serve is requested
- **THEN** it reports `unsupported_platform` and exits 3 without native acquisition
  or application dispatch
