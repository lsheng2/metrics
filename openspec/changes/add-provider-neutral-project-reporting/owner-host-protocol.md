# Foreground Owner Host Protocol

Status: proposed; no exact host CP1, implementation, native qualification or cutover.
Owner: service_lifecycle_engine; project adapters compose the foreground host.
Execution authority: [tasks.md](tasks.md), not this design document.
Docs impact: none yet; these are pending contracts, not available operations.

## Confirmed Lifetime Hazard

The existing policy's `HostedServiceOwner.close(deadline=...)` returns a tuple of
`OwnerReceipt` values, or raises for validation, active dispatch or cleanup errors.
It marks the policy closed and updates generations while attempting cleanup.
Calling it again after a failure is not an independent proof that the first
cleanup succeeded. A host must not interpret a later non-throwing close as
permission to release its exclusive pipe endpoint.

The host therefore retains a failed-close state, not a second lifecycle manager.
This preserves the approved policy; it does not change its frozen acceptance tests.
The first pending oracles target this coordinator boundary. They do not qualify
Windows handles, ACLs, client authentication, service survival or transport framing.

## Lifetime Interface For Pending Oracles

The proposed package-root host interface is:

```python
ForegroundHostedServiceHost(
    *,
    namespace: OwnerNamespace,
    owner: HostedServiceOwner,
    protected_discovery_dir: str,
    transport: OwnerServerTransport,
    current_user_sid: str,
    server_instance_id: str,
    epoch_secret: str,
    clock: Callable[[], float],
    max_frame_bytes: int = 65536,
)
host.open(*, deadline: float) -> OwnerHostBinding
host.serve_one(*, deadline: float) -> OwnerHostServeResult
host.close(*, deadline: float) -> tuple[OwnerReceipt, ...]
```

The caller supplies a fresh owner exclusively to this host. This is a composition
precondition, not an assertion that probing private owner fields proves freshness.
All deadlines are finite absolute monotonic values. The host must not replace
the policy's original request deadline or independently allocate request sequences.

The transport SPI used by the lifetime tests is:

```python
acquire_first_instance(pipe_name: str, *, deadline: float) -> None
publish_binding(binding: OwnerHostBinding, *, deadline: float) -> None
accept(*, deadline: float) -> OwnerServerConnection
stop_accepting() -> None
retire_binding(binding: OwnerHostBinding, *, deadline: float) -> None
release_first_instance() -> None
```

`stop_accepting` is idempotent and performs no fallible external IO. It prevents
new acceptance without releasing the original first-instance handle. A connection
close only disconnects that connection, never releases namespace exclusivity.
Publication and retirement belong to the adapter, including bounded atomic writes,
ACL application and exact epoch/server-instance matching. A conflicting discovery
record cannot be deleted as though it belonged to this host.

## Lifetime Transitions

Open acquires the first-instance endpoint, publishes binding, then admits serving.
Serving in any other state raises `ScopeStateError` before transport accept,
handshake, policy sequence observation or dispatch.

If acquire fails, nothing is retired or released. If publication fails after
acquisition, retirement of that exact binding is attempted. Successful retirement
allows endpoint release and re-raises the original publication exception.
Retirement failure retains the endpoint and raises `BaseExceptionGroup` containing
the original publication exception followed by the retirement exception.
Such a host cannot later become an open serving host.

Normal close stops acceptance once, calls owner close, retires its exact binding,
then releases the endpoint. It returns the original successful owner result.
It does not reinterpret policy abort as graceful StopFile shutdown.

If owner close raises, the host permanently fails closed for its process lifetime:
no more owner close calls, acceptance, retirement or endpoint release. Later close
calls re-raise the original exception. Explicit process exit or separately owned
outer recovery remains distinguishable from normal host completion.

If owner close succeeds but retirement fails, the host retains its result and
endpoint. Later close calls retry only retirement. They do not repeat owner close
or stop-accepting. Only successful retirement permits endpoint release.
Native release-error handling and startup-retirement retry still require dedicated
oracles before the complete host contract can be approved.

## Authentication And Client Proposal, Not Yet Frozen

The planned transport is Windows-local named pipes only, for the current user SID.
The endpoint is stable for a canonical workspace/instance/SID namespace, derived
from canonical JSON and SHA256, never raw caller keys as path segments.
Epoch and server-instance identity rotate in protected discovery, not the endpoint.
The first-instance handle remains held throughout cleanup.

The native adapter must enforce local-only connections and the actual Windows peer
SID before policy dispatch. Protected discovery plus an HMAC server challenge binds
the endpoint, current epoch and server instance; a file or PID alone is insufficient.
Hostile administrators and same-principal code injection are outside this model.

Frames use uint32 big-endian length plus UTF-8 canonical JSON, bounded at 65536 bytes.
Canonical JSON sorts keys, uses compact separators and rejects nonfinite values.
The HMAC is domain-separated with
`service_lifecycle_engine.owner_host.server_hello.v1`. Its canonical payload includes
the complete client hello/nonce, complete server hello, endpoint, namespace, epoch,
SID, server instance and frame limit. Signing ambiguous concatenated strings or
omitting sequence or clock is not acceptable. Operation limits are not handshake
fields: only existing policy dispatch decides request-specific limits and plans.

The planned owner read-only offer exposes only the existing high-water plus one.
It uses nonblocking acquisition of the existing lock and reserves no sequence;
contention returns owner-busy rather than waiting for a blocking dispatch.
The host must not maintain another high-water, receipt cache or task journal.
Concurrent offers can race; a conflict must not cause automatic renumbering.

A client authenticates the server, serializes the exact existing policy request,
persists those bytes through its caller's durable callback, then attempts send.
Persistence failure must prevent request send. After any request-write attempt,
missing or invalid reply means transport-unknown with the saved bytes, not proof
of no dispatch. Recovery replays identical bytes/sequence/original deadline only.
A fresh transport timeout never renews the operation deadline.

The [pure wire proposal](owner-wire-protocol.md) now defines raw stream ownership,
canonical JSON/errors, minimal hello and authenticated reply context, persistence,
exact-byte replay and the client API. Nine pure feature groups have pending
oracles; none is implementation approval. Concurrency admission, startup/release
errors and the concrete Windows adapter still require further oracles.

## Acceptance Scope And Gates

`owner-host-lifetime-feature-list.json` maps `OWNER-HOST-LIFE-1..4` to five
expected-failure tests in `test_owner_host_lifetime_proposal.py`.
They exercise the future real host coordinator with explicit owner/transport seams,
including an owner that would return success if incorrectly closed a second time.
Raw process/native library operations are rejected by an autouse guard.

These pending cases neither alter nor supersede `OWNER-POLICY-1..8`.
They are preparation for the complete host CP1, not a separate approval or another
execution list. Before implementation, finish the unresolved host/client/native
interfaces, their executable acceptance examples and independent review, then obtain
human approval of the exact proposal commit.

After that approval, the smallest implementation order is failure-safe lifetime,
authenticated bounded protocol, then the native Windows adapter. Real peer/ACL,
first-instance exclusivity, client-exit survival, owner-death cleanup and foreign
sentinel noninterference require separately admitted native evidence. No pure pass
authorizes consumer migration, Grafana control, main integration or topic closure.
