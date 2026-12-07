Deferred; implementation archived at tag archive/owner-core-cd2d14f; not part of main
# Explicit Hosted Service Ownership

Status: exact policy CP1 approved2026-12-06T14:59 at55dc7f5; policy implemented and independently reviewed.
Owner: service_lifecycle_engine, with project-specific composition in existing launchers.
Docs impact: architecture/operations/reference. Hosted transport/native/cutover remain unimplemented.
Execution authority: [tasks.md](tasks.md), the sole ledger.

## Outcome And Scope

A short-lived `start` client may exit while its service continues, because an
explicitly hosted long-lived owner retains the original `WorkloadScope` and
`OwnedRoot`. Later clients address that owner, not a PID. Owner death does not
grant another process adoption rights.

The first implementation slice is the owner-side **StopFile policy**, not an RPC
server or production launcher migration. Its supplemental acceptance manifest
computes policy coverage only. Native ownership, pipe authentication, consumer
cutover and human acceptance remain separate gates.

The minimal hosting contract has a deliberate prerequisite: an operator or an
explicitly authorized supervisor starts a foreground owner first. The service
client does not automatically create, detach or install an owner. Missing owner
means refusal before service creation. An owner is not an AIB task engine: it
retains resource capabilities and bounded operation receipts only.

## Evidence And Rejected Shortcuts

- `platform_ops.start_process` currently uses Popen; termination can use PID-tree
  control. Existing user-facing launchers still consume this path.
- `test_startProcessShouldLeaveChildRunningWhenLauncherExits` expresses a real
  user expectation. Replacing its creator with a short-lived kill-on-close scope
  would break it.
- `ControlSession` is process-local, permits one console acquisition attempt,
  and leases one live scope/root at a time. It is not a daemon or RPC endpoint.
- `scripts/e2e_bug_trend.services.json` gives Django a StopFile but gives Grafana
  PID-based console control. HTTP health is not proof of control-handler readiness.
  `normal_stop_result` rejects forced stops. Do not pretend Grafana is covered
  by the initial StopFile slice or quietly redefine force as normal.
- No implicit daemon, SCM installation, PID adoption, handle transfer, endpoint
  discovery by port, arbitrary wire command, second process manager, or compatibility
  fallback is part of this proposal.

## Ownership And Hosting

The generic owner holds one independent sealed workload scope per service
generation. It creates the scope before attempting launch and retains cleanup
authority across launch, readiness, receipt and publication failures. A client
connection closing does not release a scope. Owner shutdown stops/aborts only
held scopes; owner death leaves kernel last-close cleanup in force.

The initial owner does not allocate a private console. A future console-controlled
consumer requires its own separately reviewed actor/profile: an explicitly hosted
supervisor may create an allocator actor through an existing scope, and that actor
may use `ControlSession` for sequential generations of one service. This is not
an automatically selected alternate mode. Grafana cutover is blocked until its
exact profile, real handler readiness and normal-stop behavior are qualified.

No PID, persisted marker, command-line match or reconstructed process object is
accepted by a control API. Stored state contains diagnostic identities and owner
references only. A new epoch does not import previous native capabilities.

## Policy Interface Approved For The First Slice

The following package-root exports implement the in-process policy only.
They do not start an owner host or implement a client transport:

```text
OwnerNamespace(workspace_key, instance_key, epoch_id)
RegisteredWorkloadPlan(plan_digest, build_launch_spec, readiness, limits)
HostedServiceOwner(namespace, principal, plans, receipt_capacity, clock, cleanup_seconds)
owner.dispatch(request_mapping, *, peer_principal)
owner.close(*, deadline)
```

`plans` maps a generic service name to an owner-configured immutable plan.
`build_launch_spec(generation_id)` returns the existing `LaunchSpec` with a
generation-specific StopFile; `readiness(root, deadline)` verifies the real
application protocol. These callbacks are trusted owner composition, never wire
values. A missing StopFile or allocator-role service plan refuses before creation.
`limits` has exactly the positive finite per-operation maxima `start`, `status`,
and `stop`. `cleanup_seconds` is a separately bounded emergency-cleanup window,
not an extension of an operation deadline; qualification keeps it at5 seconds.

`peer_principal` is a trusted owner-side transport input. It is not a client
claim or proof of a Windows ACL. The future transport must establish it before
dispatch. In-process policy tests cannot certify that transport.

The request mapping has exactly these fields:

```text
schema_version: 1
workspace_key, instance_key, epoch_id
sequence: positive integer
operation: start | status | stop
service_name, plan_digest
generation_id: null for start; exact owner-issued value for status/stop
deadline: finite absolute monotonic deadline
```

No argv, environment, principal, PID, path or unknown field is accepted. Namespace,
principal, plan identity, sequence and deadline are checked before workload IO.
The owner must enforce registered deadline ceilings as well as the request's
original absolute deadline; no retry renews either.
For a new request, a deadline beyond `now + limits[operation]` is a
`deadline_limit` pre-admission refusal: no workload IO and no sequence reservation.
The owner does not silently clamp a supplied deadline. An existing sequence is
matched against its retained request before evaluating a changed deadline.

A receipt exposes `accepted`, `state`, `generation_id`, `reason`, `normal`,
`forced`, `cleanup_complete`, and errors. Lifecycle states are `starting`, `ready`,
`aborted`, `stopped`, `unknown`; rejection is `accepted=false`, not a false stopped
state. A diagnostic PID may be recorded separately and never returned as authority.

## Bounded Replay And Failure Semantics

All policy requests are serialized in the first slice. The owner keeps an epoch
high-water sequence and a bounded cache of terminal receipts. A new authenticated,
valid request uses the next sequence; a gap refuses before IO. Registration and
the original request bytes/deadline precede dispatch. Same sequence and bytes
returns its existing receipt, including unknown/failure; different bytes conflict.

Eviction never makes an old request new: any sequence below the high-water mark
without a retained receipt returns `unknown/receipt_evicted`, with no side effect.
Pending dispatch cannot be evicted. Capacity refuses rather than dropping pending
authority. Clients do not automatically allocate a new request after an uncertain
reply. Status of a known generation is a fresh request; missing generation/epoch
cannot authorize discovery or control.
An authenticated, structurally valid next request that is already expired has its
rejection retained under that sequence, without workload IO. Reusing it with a
later deadline is a conflict, not a fresh attempt. Invalid peer/namespace/schema
does not advance another principal's sequence.

Readiness or diagnostic failure after launch records `aborted` and cleans the
original scope. Cleanup errors remain attached; closing a handle alone is not
normal completion. A normal stop uses the registered StopFile, observes the
original root's exit0, and requires `normal_result` with complete-empty membership
before recording `stopped/normal=true/forced=false`.

Unknown observation, nonzero exit, surviving members, failed delivery or incomplete
cleanup cannot become a normal stopped result. Emergency abort remains distinguishable.
After verified cleanup, an explicit new request may create a fresh generation;
the prior failure remains unchanged. Unknown/incomplete cleanup blocks that request.
An explicit future force-stop contract is not supplied by silently falling back
from this normal-stop request.

## Transport And Native Gates Still Required

The [foreground host protocol draft](owner-host-protocol.md) records the confirmed
close-retry hazard and initial pending lifetime oracles. It is not exact host CP1,
an implemented transport or evidence that existing launchers have migrated.

Before RPC implementation/cutover, freeze a Windows-local named-pipe contract:
canonical workspace/instance/epoch binding, protected discovery receipt, first
server instance, remote-client rejection, Windows peer/ACL checks, authenticated
epoch challenge, strict framing/size bounds, redacted secrets, bounded queues and
fixed deadlines. Discovery files and PIDs alone are not server identity.
The threat model must explicitly exclude hostile-administrator or same-principal
code-injection attestation; do not claim a bearer nonce solves those threats.

Native evidence must separately prove:

1. Client exit leaves the original service alive while the explicit owner lives.
2. Owner death closes the last control handles; an independent outer recovery Job
   and foreign sentinel show cleanup without adoption or verifier-caused inner cleanup.
3. Wrong peer/namespace/epoch, stale requests and unavailable owner cause no creation
   or control; uncertain transport never triggers a fresh launch.
4. Start/readiness/receipt failures preserve ABORTED and original-scope cleanup,
   with normal versus emergency facts separate.
5. Existing backend and full-stack clients use the owner; missing owner has no
   legacy fallback. PID-based controls are removed at completed consumer cutover.
6. Grafana has its own real qualified graceful-control profile. Existing ControlSession
   proof is a primitive witness, not automatic Grafana or hosted-owner qualification.

## Consumer Cutover And Budget

Migrate one complete vertical consumer at a time: backend StopFile workflow,
full-stack app/model StopFile workflow, then separately qualified Grafana/parity
and remaining launcher/status/migration inventory consumers. Keep canonical endpoint
selection in project adapters; observational state is not endpoint authority.
No public mixed-mode selector or permanent old-format reader is introduced.

The first policy acceptance IDs are `OWNER-POLICY-1..8`. A pure pass cannot close
the transport/native/cutover gates above. Existing frozen owner and SUMMARY
oracles are unchanged; obsolete launcher-survival fixtures are replaced only
with approved owner-backed witnesses, not deleted to green a gate.

The preparation wave and its independent reviews are complete. The approved
implementation wave is policy-only, with focused tests and independent review.
No new native execution, service hosting or budget grant is authorized.
Policy implementation ended with native debit22319.39270790013 of29116.454728200137;
later qualification debits and the current balance are recorded only in tasks.md
and its linked raw receipts, never reset by this policy-slice design.
Exact CP1, per-packet native readiness, H1/Checkpoint2, merge and removal remain
distinct decisions.
