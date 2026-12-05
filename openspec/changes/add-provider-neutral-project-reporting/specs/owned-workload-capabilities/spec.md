## ADDED Requirements

### Requirement: Creation capabilities are the only control authority
The package root SHALL expose separate factory-only WorkloadScope, OwnedRoot and
HostObservationScope types with the exact §7 neutral interface. Discovery IDs,
snapshot audit PIDs, serialized markers and another scope SHALL NOT grant control.
Stop requests SHALL use an explicitly retained protocol, not PID rediscovery.
Close SHALL release capabilities, not certify normal cleanup.

#### Scenario: Creator-bound control and foreign sentinel (A1)
- **GIVEN** foreign or stale discovery identities and a separately owned sentinel
- **WHEN** a root is launched, observed, stopped, sealed and its owned scope cleaned
- **THEN** only original creation capabilities reach native IO, closed capabilities
  reject reuse, no role conversion/adoption exists, and the sentinel remains alive

#### Scenario: Launcher identity differs from interpreter actor
- **GIVEN** a creator-returned process identity and a separate interpreter handshake
- **WHEN** `OwnedRoot.creation_pid` is read
- **THEN** it returns the original creation output without lookup or control IO,
  is read-only, never authorizes control by number, and refuses after scope close
- **AND** native witnesses account for every launcher and actor; N3/N4 and N5/N6's
  external WorkloadScope additionally
  admit only packet-bound, exact-image console helpers, at most one per creator/actor
  pair, never by adopting a discovered PID for control
- **AND** their test-only classification retains query-only handles, checks live
  membership in the original Job before and after a stable complete snapshot, and
  rejects unknown identity, changed images/membership, excess helpers or late results;
  final complete-empty and normal/last-close assertions remain unchanged
- **AND** N5/N6 inner HostObservationScope retains its raw actual membership and
  admits only every required role plus at most one exact pinned helper through
  same-handle live classification; N6 proof binds to the real final_resources
  snapshot and deadline, never a filtered or reconstructed empty observation

#### Scenario: Creator and actor are the same direct interpreter
- **GIVEN** identical creator and actor identity sets with identical bound image descriptors
- **WHEN** the external native oracle classifies complete membership
- **THEN** it treats each identity as one role pair with at most one exact-image helper
- **AND** partial overlap, conflicting role descriptors and excess helpers are rejected
- **AND** the original live/query/deadline checks and inner host assertions remain unchanged

### Requirement: Observation is complete bounded evidence or unknown
Owned Job observation SHALL cross-check bounded member lists and active accounting.
It SHALL retry at most three LIST attempts within the original absolute deadline;
accounting calls are separate and denial/expiry SHALL remain unknown. Equal counts
SHALL NOT be described as transactional identity or future-absence proof.
Host self SHALL remain in audit and must be present, but is excluded from child verdict.

#### Scenario: Denied partial or changing observation (A2)
- **GIVEN** denied queries, count mismatch, missing self, duplicates or changing buffers
- **WHEN** the owned scope is observed
- **THEN** incomplete evidence never means complete-empty, mismatch retries the full
  query and expiry before or after either native IO refuses completeness

#### Scenario: Status and initialized native member bounds
- **GIVEN** native status, initialized bytes, capacity and pointer width
- **WHEN** a Job member page is decoded
- **THEN** ERROR_MORE_DATA requests resize before decoding, other errors remain
  errors, and only a valid bounded successful header/list may report empty

### Requirement: Root exit and emergency cleanup are independent facts
Normal completion SHALL require sealed launch admission, actual original-root exit0,
complete zero membership, and no prior unknown observation, terminal leak failure
or emergency cleanup. Later cleanup SHALL NOT erase failure evidence.

#### Scenario: Root exits with surviving grandchild (A3)
- **GIVEN** a root exiting0 while its grandchild answers a fresh challenge
- **WHEN** normal completion is evaluated and owned emergency cleanup later succeeds
- **THEN** the initial and subsequent normal verdicts fail, preserving the leak error

### Requirement: Admission is atomic and nested Jobs do not permit escape
Windows creation SHALL use the native Job-list attribute before target execution,
without ordinary Popen/assign, suspended fallback, breakaway or per-PID control.
Failure SHALL preserve its native cause and leave the target canary absent.

#### Scenario: Atomic refusal then valid admission (A4)
- **GIVEN** an actual invalid Job-list native admission and a creator-owned foreign sentinel
- **WHEN** the failed attempt is followed by the one valid root attempt
- **THEN** the failed canary is absent with actual native failure evidence, the valid
  root exits normally and target cleanup leaves the sentinel alive

#### Scenario: Outer self and worker nesting (A4)
- **GIVEN** an outer Job, root self Job and nested worker Job
- **WHEN** the worker runs and an actual breakaway attempt is made
- **THEN** outer membership contains root and worker, breakaway fails before its
  canary, and there is no extra successful process

### Requirement: Controller death has an independent recovery owner
External Job control handles SHALL be non-inheritable and last-close cleanup SHALL
be witnessed without an observer retaining another handle to the same inner Job.

#### Scenario: Controller death versus independent recovery (A5)
- **GIVEN** a controller owning an inner Job with root and grandchild, all inside
  the verifier's independent outer recovery Job
- **WHEN** the controller dies without explicit inner cleanup
- **THEN** both members disappear before verifier recovery, not because the verifier
  closed, aborted or retained the inner Job

N1-N4 and host N5/N6 execute only through separately approved source-bound native
packets, in their distinct pytest processes. Proposal-only checks exclude them;
collection grants no native authority or budget. The native manifest consumes
exact JUnit with explicit fresh/carried provenance. The sole tasks ledger records
bounded cumulative grants and corrected candidates. Per-job20/600/2700s and5s
cleanup remain unchanged; no retries-to-green. Entry/SUMMARY oracles stay frozen.

### Requirement: Console allocation does not adopt an ambient attachment
The private Windows console adapter SHALL publish a console capability only after
successful new allocation, preservation of borrowed stdio and checked CTRL_C-ignore
setup. It SHALL preserve an opening record before native acquisition and release
only newly acquired resources on setup failure. It SHALL NOT detach an existing
console after allocation refusal, close borrowed stdio, swallow interruption or
retry uncertain attachment into normal success.

#### Scenario: Private console allocation and failure
- **GIVEN** redirected stdio and either an existing console, a new allocation,
  setup failure, interruption, or uncertain attachment
- **WHEN** the adapter opens or closes its console resource
- **THEN** allocation refusal does not detach, success preserves redirection and
  closes only new handles, setup failure rolls back its own allocation, and
  unknown attachment forbids further detach
- **AND** these pure adapter witnesses do not qualify native signals or publish
  a ControlSession; its lease/sequence contract remains a separate increment

### Requirement: Console control is a single creator-bound lease
The public factory-only ControlSession SHALL lease one creator-owned lineage
in one newly allocated console, serialize bounded sequenced control events, and
preserve uncertainty without PID adoption. The trusted runner composition SHALL
prohibit out-of-band process creation/attachment. Cleanup SHALL NOT certify normal
qualification or erase prior failed delivery.

#### Scenario: Creator-bound console control session
- **GIVEN** a newly allocated private console and a fresh creator-owned scope
- **WHEN** the caller launches, confirms real handler readiness, sends sequenced
  events and observes the original root and complete Job membership
- **THEN** `ControlSession.open(profile="windows-private-console-v1")` permits one
  allocation attempt per runner process; `launch(scope, spec)` retains the fresh
  scope before creation, uses its atomic Job and NEW_PROCESS_GROUP, and seals it
- **AND** other public WorkloadScope creation refuses while the session is active;
  `mark_ready(root)` records the caller's completed handler-readiness protocol,
  never manufactures native proof
- **AND** `send(root, event, sequence, deadline)` accepts only that ready root,
  targets BREAK to the original creation group, and delivers interrupt by explicit
  broadcast to the exclusively owned console; ordered positive sequences cache
  only identical requests, a second sequence makes a second native send, timestamps
  precede IO, and deadlines never reset
- **AND** unknown/interrupted delivery blocks new events and reuse; `release(root,
  deadline)` requires root exit and complete-empty Job, without turning exit130
  into normal exit0; `close(deadline)` may release the independently owned console
  after proven cleanup despite failed delivery, preserving that failure
- **AND** `invalidate_attachment()` permanently forbids sends, detach and
  reacquisition; sends, release and close serialize, including reentrant cleanup
- **AND** no competing/foreign creation or numeric identity grants control,
  repeated requests never duplicate IO, distinct events do reach native IO,
  uncertainty never becomes normal reuse, and cleanup preserves original failures
- **AND** these raw-IO-doubled witnesses do not qualify native delivery, restore
  host CTRL_C handling, issue a bootstrap policy or expand the native budget

### Requirement: Host interrupt restoration stays self-only and follows admission
The public `enable_console_interrupts()` function SHALL enable the current
process's console interrupts only, without PID/handle inputs or external control.
The admitted serve entry SHALL call it before Django import and producer startup.
Failure SHALL refuse startup, preserving native cause; no fallback is permitted.

#### Scenario: Current-process interrupt restoration
- **GIVEN** a caller restoring its own inherited CTRL_C ignore state
- **WHEN** `enable_console_interrupts()` invokes the platform operation
- **THEN** only the self ignore state changes, native failure and interruption
  propagate, and no allocation, attachment, detach or signal send occurs

#### Scenario: Admitted host restores interrupts before application startup
- **GIVEN** direct isolated serve entry and its original business arguments
- **WHEN** entry admission succeeds
- **THEN** self interrupt restoration precedes Django import/dispatch without
  rewriting arguments; failure exits3 with `console_interrupt_restore_failed`
  and the original cause, before application startup
- **AND** non-serve commands and refused entry never restore console handling;
  actual handler-readiness confirmation remains required before external delivery

### Requirement: Qualification entries preserve the production admission boundary
Existing qualification scripts SHALL use their actual direct-file identity and
the same admission/interrupt-restoration sequence before loading test environments.
They SHALL NOT enter production through nested runpy, skip admission, create a
new launcher layer or become production-profile entries.

#### Scenario: Existing qualification entry preserves bootstrap order
- **GIVEN** an existing direct isolated qualification script and its frozen bytes
- **WHEN** its prelude reaches test-environment setup
- **THEN** exit capture, exact-entry admission and checked self interrupt restoration
  have already happened, with the same refusal code/cause and no fallback
- **AND** the shared fixture receives the explicit direct entry path, not a
  guessed sys.argv/helper identity; qualified profiles may list these scripts,
  production profiles must exclude them, and pure ordering is not native admission

### Requirement: Ordinary Windows workload creation is noninteractive
The Windows adapter SHALL keep ordinary workers headless and separate from the
creator's console; headless SHALL NOT imply unattached. Only the owned
ControlSession permit SHALL make a worker share its console. Atomic Job admission,
retained handles and explicit stdio SHALL remain mandatory, without caller native
flags, implicit fallback, new launcher or descendant-console guarantees.

#### Scenario: Default workload creation cannot inherit an ambient console
- **GIVEN** ordinary public scope creation with explicit NUL/log-file stdio
- **WHEN** the Windows adapter creates the direct console executable
- **THEN** flags are 0x08080400, while ControlSession creation stays 0x00080600
- **AND** both paths retain the same atomic Job and exact stdio handle-list boundaries
- **AND** actual redirector-to-actor console behavior remains a native qualification
  condition, not a conclusion from creation flags

### Requirement: Console allocator intent belongs to the original creator
LaunchSpec SHALL expose keyword-only console_role with exactly worker or allocator,
default worker. Allocator intent SHALL require explicit non-inherited stdio and
create an unattached Windows process through the same atomic Job-list boundary.
It SHALL NOT grant console ownership, expose native flags, or detach/adopt an
ambient attachment. The qualification host job SHALL request allocator intent;
the six native jobs and nonhost SHALL remain workers with their original limits.

#### Scenario: An allocator is created without an initial console association
- **GIVEN** explicit allocator intent and NUL/log-file stdio
- **WHEN** the original WorkloadScope launches it
- **THEN** the Windows adapter requests0x00080408 with unchanged Job and handle-list
  boundaries, while ordinary worker0x08080400 and session worker0x00080600 stay intact
- **AND** invalid intent values and inherited allocator stdio refuse before creation
- **AND** intent does not replace a later successful allocation as ownership proof

#### Scenario: A console session rejects a second allocator intent
- **GIVEN** an existing owned ControlSession and a fresh scope
- **WHEN** allocator intent is supplied to its worker launch
- **THEN** it refuses before lease retention or native creation
- **AND** the fresh lease/scope can still launch a valid worker afterward

#### Scenario: Qualification selects allocator intent only for the host actor
- **GIVEN** the exact eight-job qualification packet
- **WHEN** the controller creates each job's original LaunchSpec
- **THEN** only host requests allocator, N1-N6/nonhost remain worker, and all exact
  selectors, original deadlines, source bindings and failure stickiness are retained
