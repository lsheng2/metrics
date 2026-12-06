## ADDED Requirements

### Requirement: Hosted owner policy accepts registered plans only
The proposed owner-side policy SHALL control existing creator-held workload
capabilities and SHALL NOT accept executable commands, environment values,
PIDs, arbitrary paths or unknown fields over its request boundary.
This capability covers policy only, not native pipe or launcher qualification.

#### Scenario: Reject caller-supplied authority before workload IO
- **GIVEN** an owner namespace and pre-registered StopFile-capable service plan
- **WHEN** a request supplies launch material, unknown plan identity or malformed fields
- **THEN** it is refused before workload creation or control
- **AND** no PID, path or serialized marker becomes a capability

### Requirement: Verified peer and namespace bind every request
The owner policy SHALL consume the peer principal only from a trusted transport
port, compare workspace, instance and epoch, and reject cross-namespace requests.
Policy checks SHALL NOT be described as Windows ACL or authentication proof.

#### Scenario: Reject peer and namespace mismatch
- **GIVEN** a correctly bound owner
- **WHEN** principal, workspace, instance or epoch differs
- **THEN** dispatch refuses without opening or controlling a workload

### Requirement: Requests remain immutable and at most once within an epoch
Before dispatch, the owner SHALL retain canonical request identity and its original
deadline. Equal sequence and bytes SHALL return the retained response; changed
bytes SHALL conflict. A retry SHALL NOT renew an operation deadline.
For a new request, an absolute deadline beyond the registered operation maximum
SHALL be refused with `deadline_limit` before workload IO or sequence reservation,
not silently clamped.

#### Scenario: Repeated request cannot relaunch or extend its deadline
- **GIVEN** an accepted start request
- **WHEN** the same request is retried or its caller mutates its fields
- **THEN** the identical request returns its original receipt without another launch
- **AND** changed payload or deadline is refused, without changing the held generation
- **AND** an over-limit new request refuses before workload IO and does not consume
  the next sequence

### Requirement: Bounded receipt retention cannot allow replay
The owner SHALL retain an epoch sequence high-water mark independently of its
bounded receipt cache. Missing old receipts SHALL yield unknown rather than a
new execution. Gaps and capacity pressure SHALL refuse before side effects.

#### Scenario: Evicted sequence remains non-executable
- **GIVEN** a completed receipt has been evicted from a bounded cache
- **WHEN** its old sequence is submitted again
- **THEN** the result is unknown and no workload is created or controlled

### Requirement: Service generations belong to the owner rather than the request
The owner SHALL retain the original scope/root after request handling finishes.
Start SHALL open a fresh scope, launch atomically through existing capabilities
and seal it. A live or uncertain generation SHALL prevent another start for the
same service. References and diagnostic PIDs SHALL remain non-authoritative.

#### Scenario: Owner retains a generation beyond request lifetime
- **GIVEN** a successful start dispatch
- **WHEN** the caller releases its request and later requests status
- **THEN** the owner still observes its originally held generation
- **AND** another start while it is live does not launch another root
- **AND** this policy witness does not prove native client-exit survival

### Requirement: Startup failure preserves ABORTED and original cleanup authority
Any post-acquisition readiness or diagnostic failure SHALL record ABORTED and
attempt bounded cleanup through the original scope. It SHALL not publish READY
or normal STOPPED, discover another PID or erase the failure.

#### Scenario: Readiness error cleans the originally created scope
- **GIVEN** a launched root whose readiness callback fails
- **WHEN** dispatch handles that failure
- **THEN** the result is ABORTED, not normal success
- **AND** the originally held Job is aborted/closed with cleanup facts retained

### Requirement: Normal stop requires original root exit and complete empty scope
Normal stop SHALL use the registered StopFile through OwnedRoot, wait on the
original root and obtain a successful WorkloadScope normal verdict. Exit0 alone,
PID absence and handle close SHALL not suffice.

#### Scenario: Normal stop uses StopFile and original capabilities
- **GIVEN** a ready generation and its owner-issued reference
- **WHEN** its registered stop protocol yields original-root exit0 and complete-empty scope
- **THEN** the receipt is STOPPED with normal true and forced false
- **AND** original handles are released without PID-based termination

### Requirement: Uncertainty cannot become stopped or reusable
Unknown observation, nonzero exit, remaining members, failed delivery or incomplete
cleanup SHALL preserve a non-normal outcome and prohibit failed-capability reuse.
An uncertain or incompletely cleaned generation SHALL block a replacement. An
explicit new request after verified cleanup MAY create a fresh generation without
changing the old failure receipt; it SHALL NOT be an automatic retry.
Emergency cleanup SHALL remain distinguishable from normal completion.

#### Scenario: Unknown stop refuses normal completion and reuse
- **GIVEN** stop observation is denied, nonzero, or retains an owned member
- **WHEN** the owner evaluates completion or receives another start
- **THEN** it does not report normal STOPPED
- **AND** unresolved observation or cleanup blocks replacement
- **AND** no later close or empty observation rewrites the original failure
