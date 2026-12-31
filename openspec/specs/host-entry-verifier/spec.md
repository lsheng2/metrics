# host-entry-verifier Specification

## Purpose

定义由库持有的一次性当前进程观察能力及其覆盖起点，区分只读观察、进程控制和启动来源认证。保留真实失败的原因、原始观察区间与缓存复用边界，拒绝由调用方对象、字典或自述证明制造新的观察权限。

## Requirements

### Requirement: Library-owned one-shot current-process observation
`HostObservationScope.enter(entry_file: Path)` SHALL acquire a read-only self-Job
observer, not certify bootstrap or interpreter origin. The entry path is an identity
label and SHALL NOT confer control authority. A native attempt SHALL consume the
one-shot acquisition even if it fails; application reuse SHALL retain its original
cached observer and coverage interval.

#### Scenario: Observe the current process once
- **GIVEN** a valid absolute entry path on Windows
- **WHEN** the factory acquires current-process observation
- **THEN** it retains only query authority with coverage starting at actual assignment
- **AND** no profile, source hash, isolated flag or nonredirecting image is required

#### Scenario: Caller assertions do not create authority
- **GIVEN** an object, dictionary or claimed proof instead of an entry path
- **WHEN** it is supplied to the factory
- **THEN** it is refused before native acquisition

#### Scenario: Failed or repeated acquisition cannot manufacture fresh coverage
- **GIVEN** an earlier native acquisition attempt, successful or failed
- **WHEN** the factory is called again
- **THEN** it refuses a second attempt without a fallback or backdated interval
- **AND** original native failures retain their cause and API/error diagnostics
