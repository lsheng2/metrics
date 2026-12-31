Deferred; implementation archived at tag archive/owner-core-cd2d14f; not part of main
# Proposed Pure Owner Wire Contract

Status: bounded pure core approved at CP1 fe30302 and implemented; native readiness
and full hosted-owner qualification remain open.
Execution authority: [tasks.md](tasks.md). This is an interface proposal, not a ledger.
Docs impact: API/development; current pure APIs and limits are documented in
`docs/development/windows-control-session.md`. No native owner command is available.
The existing [host lifetime contract](owner-host-protocol.md) remains applicable.

## Package-Root Types And API

All proposed values are frozen, slotted dataclasses. Existing `OwnerNamespace`,
`OwnerReceipt` and owner request validation retain their approved meaning.
`OwnerReceipt` is re-exported at package root for client callers, without changing
the existing value or policy.

```python
OwnerHostBinding(
    schema_version: int, namespace: OwnerNamespace, transport: str,
    discovery_path: str, pipe_name: str, expected_peer_sid: str,
    server_instance_id: str, epoch_secret: str, max_frame_bytes: int = 65536,
)
OwnerHostOffer(accepted: bool, reason: str, offered_sequence: int | None)
OwnerTransportRefusal(
    accepted: bool, state: str, generation_id: None, reason: str,
    normal: None = None, forced: bool = False,
    cleanup_complete: None = None, errors: tuple[str, ...] = (),
)
OwnerTransportUnknown(
    saved_request: bytes, reason: str,
    dispatch_may_have_occurred: bool = True, errors: tuple[str, ...] = (),
)
OwnerHostServeResult(
    dispatch_called: bool, reply_delivered: bool,
    result: OwnerReceipt | OwnerTransportRefusal | OwnerTransportUnknown,
)
```

`OwnerProtocolError` extends `ValueError` and exposes `.code`: `frame_too_large`,
`frame_truncated` or `invalid_frame`. There is no compatibility wire format.

```python
OwnerFrameCodec().encode(body: bytes) -> bytes
OwnerFrameCodec().read_frame(connection, *, deadline: float) -> bytes
OwnerFrameCodec().write_frame(connection, body: bytes, *, deadline: float) -> None
encode_owner_json(value: Mapping[str, object]) -> bytes
decode_owner_json(body: bytes) -> dict
HostedServiceOwner.peek_next_sequence() -> OwnerHostOffer
```

Framing is a four-byte unsigned big-endian length plus at most 65536 body bytes.
The codec reads partial prefix/body bytes until complete, rejects oversized prefix
before reading body, and rejects premature EOF. Zero-length framing is not a valid
JSON object. JSON uses UTF-8, `sort_keys=True`, `separators=(",", ":")`,
`ensure_ascii=False`, `allow_nan=False`. Decode rejects duplicate keys at all
depths and any body unequal to its canonical re-encoding.

Offer uses the existing owner lock with `acquire(blocking=False)`: lock contention
returns `(False, "owner_busy", None)`. After acquisition, closed or busy policy
returns `owner_closed` or `owner_busy`; otherwise return `(True, "ok", high_water+1)`.
Always release a successfully acquired lock. Do not inspect plans, reserve a sequence,
read the clock, or maintain a second counter. Existing dispatch holds the lock across
operation execution; blocking acquisition would stall the handshake.

```python
HostedServiceClient(
    *, namespace: OwnerNamespace, protected_discovery_dir: str,
    transport: OwnerClientTransport, current_user_sid: str,
    clock: Callable[[], float], max_frame_bytes: int = 65536,
)
client.invoke(
    operation: str, service_name: str, plan_digest: str, generation_id: str | None,
    *, absolute_deadline: float, transport_deadline: float,
    persist_request: Callable[[bytes], None],
) -> OwnerReceipt | OwnerTransportRefusal | OwnerTransportUnknown
client.replay(
    saved_request: bytes, *, transport_deadline: float,
) -> OwnerReceipt | OwnerTransportRefusal | OwnerTransportUnknown
```

No automatic connection retry, request reconstruction, background host startup or
PID-based fallback is allowed. `persist_request` exceptions propagate unchanged
before request send; connection cleanup must not replace that original exception.

## Raw Stream SPI And Identity

Server connections expose `is_local() -> bool`, `peer_sid() -> str | None` and the
same raw stream methods as client connections:

```python
read_bytes(count: int, *, deadline: float) -> bytes
write_bytes(payload: bytes, *, deadline: float) -> None
close() -> None
```

`read_bytes` returns at most `count` raw stream bytes, with empty bytes meaning EOF.
`write_bytes` writes all supplied bytes or raises; a failure can have sent a prefix.
The SPI enforces each original absolute transport deadline; the codec never renews it.
Framing belongs to the codec, not the pipe adapter.

The client transport provides `read_binding(discovery_path, *, deadline)` and
`connect(binding, *, deadline)`. Server transport methods remain in the lifetime
contract. Protected discovery and actual Windows SID/ACL/local-only checks require
native evidence; synthetic transport metadata is not that proof.

The namespace identifier is SHA256 of canonical JSON containing `workspace_key`,
`instance_key` and `expected_peer_sid`, with no epoch. Pipe name is
`\\.\pipe\metrics-owner-<hex identifier>` and discovery is
`<protected_discovery_dir>\<hex identifier>.json`. Caller keys never become raw
path segments. Discovery rotates epoch and server instance, not endpoint identity.
The secret is base64url-encoded 32 bytes; padded base64url is used by this proposal.

The HMAC public binding contains exactly `transport`, `pipe_name`,
`expected_peer_sid`, `server_instance_id`, `namespace` and `max_frame_bytes`.
Its namespace contains workspace, instance and epoch. No secret or filesystem
discovery path is transmitted or included as a substitute for protected discovery.

## Handshake And Authenticated Reply

Client hello has exactly `type="owner_host_client_hello"`, `schema_version=1`,
`namespace`, and fresh `client_nonce` (base64url 32 random bytes).
It contains no operation, service, plan, generation or operation limit.

Server hello envelope contains `type="owner_host_server_hello"`, `schema_version=1`,
`hello` and `auth`. `hello` contains `schema_version=1`, `namespace`,
`server_instance_id`, `offered_sequence`, `server_monotonic_now`, `max_frame_bytes`.
Authentication uses HMAC-SHA256 over canonical JSON:

```text
{
  domain: "service_lifecycle_engine.owner_host.server_hello.v1",
  binding: <public binding>,
  client_hello: <complete client hello>,
  hello: <complete hello object>
}
```

`auth` contains exactly `algorithm="HMAC-SHA256"`, `payload_domain` equal to that
domain, and `digest` (base64url HMAC bytes). Verification must use constant-time
digest comparison and strict envelope/schema validation, not field coercion.

After authenticating hello, invoke builds the existing policy request with the
offered sequence and caller's unchanged absolute operation deadline. It persists
the canonical bytes, then attempts their framed write. Replay instead sends the
saved canonical request unchanged, including its old sequence and deadline; the
current sequence offer is identity context, not replay admission authority.

Reply envelope contains `type="owner_host_reply"`, `schema_version=1`,
`request_sha256` (hex SHA256 of exact request bytes), `reply` and `auth`.
`reply` contains `kind="owner_receipt"` and every `OwnerReceipt` field; errors are
a JSON array. Negative policy receipts use the same kind and signed envelope.
Reply HMAC canonical payload is:

```text
{
  domain: "service_lifecycle_engine.owner_host.reply.v1",
  binding: <public binding>,
  client_hello: <complete client hello>,
  server_hello: <complete server hello envelope, removing only auth.digest>,
  request_sha256: <exact request digest>,
  reply: <complete reply>
}
```

The reply's `auth` uses that domain and the same algorithm/encoding as hello.
Testing an independent HMAC peer is pure protocol evidence, not native authentication.

## Refusal, Uncertainty And Concurrency Boundaries

Wrong SID, remote peer or malformed pre-handshake input closes the connection.
Host returns structured local refusal (`peer_principal_mismatch`,
`remote_client_refused`, `invalid_frame`) with both flags false and no signed frame.
Peer/local checks precede reading untrusted bytes; parsing precedes owner offer.
An unavailable/closed/busy owner cannot provide a usable sequence offer: close
before hello, record local refusal, and retain the exclusive endpoint.

The client maps pre-request connection loss to `owner_unavailable`; failed server
authentication is `server_identity_mismatch`. Both are refusal with false accepted,
unknown state and no generation. Unavailability during a replay does not settle
the prior request: its caller retains the original unknown bytes for later replay.
Busy is transient transport admission, not plan-based rejection or receipt eviction.
Once an authenticated request is received, only policy dispatch decides replay,
conflict, eviction, sequence gaps, plans and operation deadlines.

After any request-write attempt, absent/invalid reply is `OwnerTransportUnknown`.
Reasons are `request_send_attempt_failed`, `reply_timeout`, `reply_frame_invalid`
or `connection_lost_after_send`. Host-side reply write failure is `reply_send_failed`
with dispatch true/delivery false, and does not undo or reinterpret the policy receipt.

The owner is exclusively supplied to one host. Serialized host admission, bounded
acceptance and startup/release error semantics still need their own oracles before
complete CP1; the read-only offer alone does not qualify concurrent host dispatch.

## Scope Of The Pure Evidence

`owner-wire-feature-list.json` maps nine pure behaviors to explicit test nodes.
They use real proposed codec/client/host APIs and the existing owner policy; only
transport bytes and kernel boundaries are synthetic. The five lifetime test bodies
and approved `OWNER-POLICY-1..8` are unchanged. Only the unapproved lifetime fixture's
synthetic secret literal is corrected from 33 to the specified 32 bytes; prior
evidence remains preserved, and an AST comparison verifies that exact edit.

Still required before complete host/native readiness: complete negative schema/discovery validation,
pre-request EOF/busy replay preservation, host concurrency admission,
startup-retirement/release failures, concrete Windows adapter/ACL/bootstrap oracles
and independent validation-plan signoff. No pure manifest permits native
execution, consumer cutover, main merge, deletion or human acceptance.
