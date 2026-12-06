## ADDED Requirements

### Requirement: Foreground endpoint publication follows exclusive ownership
The foreground host SHALL acquire its stable namespace endpoint exclusivity before
publishing discovery, and SHALL refuse accept/dispatch until publication succeeds.
The supplied owner SHALL be a caller-exclusive fresh composition; this requirement
does not claim that private owner-state inspection proves freshness.

#### Scenario: Publish only after acquiring the exclusive endpoint
- **GIVEN** a fresh foreground host with no published binding
- **WHEN** a caller requests serving before open, then explicitly opens the host
- **THEN** serving refuses without touching the transport, and open acquires the
  exclusive endpoint before publishing its binding

### Requirement: Failed publication preserves cleanup authority and original failure
The host SHALL retire only its own epoch/instance binding after publication fails.
It SHALL release exclusivity only after that retirement succeeds, and SHALL never
admit a connection on the failed host. Retirement failure SHALL preserve both the
original publication failure and the held exclusive endpoint.

#### Scenario: Retire a failed publication without masking its original failure
- **GIVEN** exclusivity is acquired and publication raises an error
- **WHEN** exact own-binding retirement succeeds or fails
- **THEN** success releases exclusivity and re-raises the original error; failure
  retains exclusivity and reports the original and retirement errors in order

### Requirement: Owner close failure remains failed closed for that host lifetime
The host SHALL stop accepting before closing its owner. An owner close exception
SHALL permanently forbid discovery retirement, endpoint release and new dispatch
within that host lifetime. Later close calls SHALL preserve the first exception
without calling owner close again. A later successful policy close is not evidence
that the original cleanup succeeded.

#### Scenario: Preserve the first owner cleanup failure across close retries
- **GIVEN** owner close raises once but would return successfully on a second call
- **WHEN** the client closes the host twice
- **THEN** both calls report the original exception, owner close is called only
  once, the exclusive endpoint remains held and no retirement or dispatch occurs

### Requirement: Binding retirement retries cannot repeat completed owner cleanup
When owner close succeeds but retirement fails, the host SHALL retain the
successful owner result and its exclusive endpoint. A subsequent close SHALL retry
only retirement, and SHALL release exclusivity only after successful retirement.

#### Scenario: Retry retirement without reinterpreting owner cleanup
- **GIVEN** owner cleanup succeeds and exact own-binding retirement fails once
- **WHEN** host close is retried after retirement becomes possible
- **THEN** owner close is not repeated, retirement is retried, exclusivity is
  released only on success and the original successful owner result is returned
