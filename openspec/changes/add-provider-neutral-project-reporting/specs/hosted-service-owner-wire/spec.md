## ADDED Requirements

### Requirement: Owner protocol framing preserves a bounded byte stream
The pure frame codec SHALL use a four-byte unsigned big-endian body length with a
maximum body size of 65536 bytes. It SHALL handle partial prefix/body reads using
the original absolute deadline on every attempt, reject an oversized prefix before
reading its body, and reject EOF before the complete frame. Writes SHALL include
the prefix and SHALL reject oversized output before sending it.

#### Scenario: Bound framed bytes without renewing transport deadlines
- **GIVEN** a raw stream that supplies fragmented prefix and body bytes
- **WHEN** the codec reads or writes a frame
- **THEN** it preserves the exact body and original deadline, accepts exactly 65536
  body bytes, rejects larger bodies, and never treats truncation as a complete frame

### Requirement: Owner protocol JSON has one unambiguous representation
Owner protocol JSON SHALL be a UTF-8 object encoded with sorted keys, compact
separators, unescaped Unicode and finite JSON values. The decoder SHALL reject
malformed UTF-8, non-object roots, duplicate keys at any depth, nonfinite values
and bytes that do not match canonical re-encoding.

#### Scenario: Reject ambiguous protocol JSON before dispatch
- **GIVEN** JSON containing duplicate fields, invalid encoding, nonfinite values
  or a different serialization of the same object
- **WHEN** the protocol decodes the body
- **THEN** it raises an invalid-frame error rather than selecting an interpretation
  and forwarding ambiguous values to owner policy

### Requirement: Sequence offers observe existing owner policy without reservation
The owner SHALL expose a nonblocking read-only sequence offer using its existing
lock and high-water value. Contention or an active operation SHALL return
`owner_busy` without a sequence. A closed owner SHALL return `owner_closed`.
Otherwise the offer SHALL be the existing high-water plus one, without reserving
it, inspecting a plan, renewing deadlines or introducing a second sequence counter.

#### Scenario: Observe the next sequence without reserving or waiting
- **GIVEN** an owner with accepted request history or a dispatch holding its lock
- **WHEN** a caller requests the next sequence offer
- **THEN** repeated observations do not consume sequences or change replay results,
  and contention is refused before the active dispatch releases its lock

### Requirement: Client persistence precedes request delivery
The authenticated client SHALL persist the exact canonical request through the
caller callback before attempting its request write. Callback failure SHALL
propagate unchanged, close the connection and prevent request delivery.

#### Scenario: Persist before attempting request delivery
- **GIVEN** an authenticated server and a caller persistence callback
- **WHEN** the callback succeeds or raises
- **THEN** the exact saved bytes are sent only after success, and a raised exception
  is not converted into post-send uncertainty

### Requirement: Server authentication binds the complete handshake context
The client SHALL authenticate the domain-separated HMAC over the full binding,
client hello and server hello described in `owner-wire-protocol.md`. A valid
signature for another context SHALL NOT authorize persistence or request delivery.

#### Scenario: Authenticate the complete server hello context
- **GIVEN** a modified sequence, clock, limit, instance or a signature generated
  for another nonce, pipe, SID or namespace
- **WHEN** a client authenticates its server hello
- **THEN** it refuses the identity without persisting or sending a request

### Requirement: Post-send uncertainty preserves recovery identity
After any request write attempt, missing or invalid authenticated reply SHALL
produce transport-unknown with the exact saved bytes and possible-dispatch flag.
The client SHALL NOT retry, renumber or infer that no dispatch occurred.

#### Scenario: Preserve uncertainty after request send begins
- **GIVEN** a partial send, timeout, modified reply/digest or reply signed for
  another nonce or server hello
- **WHEN** no valid reply can be authenticated
- **THEN** the exact saved request remains unknown and no second connection is made

### Requirement: Replay does not reconstruct requests
Replay SHALL authenticate a fresh connection and send the exact saved request.
It SHALL NOT substitute the current offer or renew the saved operation deadline.
Current plan lookup and operation-limit decisions SHALL remain with owner dispatch.

#### Scenario: Replay the original request without reconstruction
- **GIVEN** saved bytes with an old sequence and expired deadline
- **WHEN** an available authenticated host offers a different sequence
- **THEN** the client sends the original bytes without renumbering or deadline renewal

### Requirement: Pre-handshake refusal cannot claim authenticated delivery
The host SHALL reject nonlocal, wrong-SID and malformed pre-handshake connections
before dispatch. It SHALL close only that connection and SHALL NOT fabricate a
signed reply without a valid handshake and received request.

#### Scenario: Reject unauthenticated peers before policy access
- **GIVEN** a remote peer, wrong principal or malformed client hello
- **WHEN** the host serves the connection
- **THEN** its local result records refusal without dispatch or reply delivery,
  while retaining host namespace exclusivity

### Requirement: Policy receipts and delivery outcomes remain distinct
The host SHALL forward valid exact requests to existing owner dispatch without a
second receipt cache or sequence authority. Replies SHALL bind the request digest,
nonce, complete handshake context and receipt. Failed reply delivery SHALL preserve
possible dispatch, not undo the policy receipt.

#### Scenario: Keep owner policy authoritative when replies are lost
- **GIVEN** a retained policy receipt or failure delivering a newly produced reply
- **WHEN** the same request is replayed or delivery fails
- **THEN** retained results remain authoritative, sequence high-water does not
  advance for replay, and local dispatch and delivery flags reflect separate facts
