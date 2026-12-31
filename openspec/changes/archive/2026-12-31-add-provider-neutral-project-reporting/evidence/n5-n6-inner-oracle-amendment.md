# N5/N6 Inner Member Oracle Amendment

Status: exact draft for independent acceptance review; not applied, not native PASS.
The sole execution/approval ledger is `../tasks.md`.
Evidence: [live identity diagnostic](n5-inner-live-identity.json).

## Authority And Outcome

The original actor-only equality rejected an actual complete host Job containing
the two required Python actors and one live, exactly pinned Windows Console Host.
Production correctly retained all three as nonempty. No production query or
membership filtering change is proposed.

Keep existing native feature ids and selectors. Replace only the two inner
actor-only equalities with exact classified membership. Every required host,
child-creation and child-actor identity remains mandatory. Every remaining
member must match the frozen helper image; at most one helper is admitted for
this one-child fixture. Unknown/extra/wrong-image cases still fail.

## Exact Source Delta

The draft files are under `.tmp/n5-inner-oracle-20261205/` in the worktree:

- `owned_host_entry_proposal.py`: N5 delegates its inner equality to the new
  test-only `assert_host_members`; N6 wraps its existing `explicit_exit` call
  in the test-only `final_membership_witness` context.
- `test_owned_host_native_proposal.py`: N6 replaces only its final inner
  PID-set equality with `require_final_membership`.

Their original SHA256 values are respectively
`010194e15173548a430e384d60f9cfecfe3ce677fdcb07e7341da519419f45fc` and
`e4d7cb9d6d1914c699a6d36faf6bc6211df7399746c3f17a81c3e58fe45c7a29`.
Freeze draft hashes in the acceptance approval before applying either file.
Do not mutate the old immutable diagnostic copy or its original failing oracle.

## New Test-Only Owner

`ai_host/tests/host_member_classification.py` owns these three functions:

1. `assert_host_members(observer, snapshot, *, child_creation_pid,
   child_actor_pid, deadline, output)` calls the existing real retained-handle
   collector, then validates the entire returned record.
2. `final_membership_witness(observer, directory)` is a context manager around
   the actual observer type's `snapshot` method. It first calls the original
   method and returns that exact snapshot object. Only the exact admitted
   observer with `phase="final"` invokes the live classifier using the deadline
   passed by the real resource reader and child identities from the completed
   finalizer-return record. The collector's extra `phase="observe"` query passes
   directly through, without recursion. Restore the method on normal/exceptional
   context exit. Real `os._exit` ends the process without an artificial restore.
3. `require_final_membership(directory, final_scope, *, child_creation_pid,
   child_actor_pid, deadline)` performs no process lookup. It reads the captured
   final identity record, revalidates exact classified membership and requires
   its original snapshot to equal the actual logged `final_resources.scope`.
   Capture/observation/release must finish inside the original test deadline.

The snapshot witness is selected instead of reconstructing a new receipt from
a resource-reader dict: it observes the real ProcessScopeSnapshot object with
the original deadline. It does not replace the observer instance, native query,
resource reader, finalizer runner, producer status, errors or final verdict.
Witness failure fails the native test; no failed run establishes product exit
behavior. It must never convert a failure into an accepted membership record.

The existing frozen `windows_runtime_helpers.json` remains the sole image-pin
authority. The new candidate must bind the same private descriptor and every
named image. For this amendment its helper is exactly
`C:\Windows\System32\conhost.exe`, SHA256
`dd5c3514132d92052004d302c66c756ffb6beef572de6538b4fc55f62579eb11`.
Do not duplicate a writable allowlist or accept a filename/signature alone.
Required actor/creator image pins and same-handle birth/live/membership checks
remain mandatory. Equal creator/actor ids require identical image descriptors;
invalid collisions with self or partial role overlap refuse.

## Frozen Safety Obligations

- All actual members equal required classified roles plus the verified helper
  set. Presence of expected actors is not sufficient acceptance.
- No helper becomes production-empty. No changes to Job flags, observer close,
  public API, ordinary startup, entry policy, real producer seal or deadlines.
- N5 retains original raw observation, role/self checks, success handshake and
  fresh host/child nonces after close before original-Job cleanup.
- N6 retains initial self-only emptiness, actual late first-admission refusal,
  zero late native admission, completed real finalizer, original scope/coverage,
  final nonempty/unresolved-child result, expected host exit3 and a fresh child
  nonce after host exit. External WorkloadScope checks and cleanup stay unchanged.
- A snapshot/classification/release/persistence error, missing/duplicate/stale
  proof, wrong path/hash, unclassified member or more than one helper refuses.
- The historical extra47832 remains unidentified; this does not establish helper
  parentage, universal process-creation behavior or historical risk acceptance.

## Required Pure Checks And Qualification

Before implementation, independently review and freeze the exact delta and
record a scoped delegated Checkpoint1. Then use behavioral RED/GREEN tests for
the classifier's role/pin/count/deadline/proof negatives and real collector
wiring. Exercise the transparent witness's same-object return, original call
order/deadline, phase/instance filtering, no recursion and exception restoration.
Rebase only native IO doubles in existing evidence/wiring tests; retain their
original behavior assertions. No producer or business logic is replaced to pass.

New immutable N5/N6 qualification must use the actual amended source after
independent exact-input readiness. The consumed diagnostic is not their PASS.
Keep full CLI cumulative3069.1137189001333/7200, original20/600/2700/5 limits,
and fail on the first unexpected native result. N1-N4 can carry only after a
written unchanged-dependency proof. P3, all applicable manifests, final review,
historical-risk disposition and human acceptance remain separate gates.
