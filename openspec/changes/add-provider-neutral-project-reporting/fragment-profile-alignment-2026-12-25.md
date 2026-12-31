# Versioned Fragment Citation Eligibility Alignment

## Authority and Outcome

On 2026-12-25 the owner approved the profile-alignment proposal and explicitly
extended autonomous execution to the remaining steps of this topic. This packet
continues the existing reporting change and its sole `tasks.md`; it does not create
a second execution ledger. It restores the already-approved evidence-only behavior
of W5.FRAG-04 at the model-facing profile boundary.

The new default fragment profile will distinguish records that may support a
business claim from records supplied only as context. A model/native success is
still not business acceptance. No success is promised merely by aligning the
instructions and static schema.

## Evidence and Root Cause

The latest real run retained one capture and one native succeeded task, but no
accepted analysis. Its four citations each matched a delivered span and quote,
while all four named non-evidence records. The existing claims validator correctly
refused them. Its frozen negative example explicitly rejects an exact delivered
`/binding` span; the planner's lossless reconstruction is separately frozen.

The immutable fragment `@1` profile only tells the model to cite exact supplied
spans. It does not state the distinction between citable `/evidence/<index>` records
and context-only records, and its citation `record_id` schema accepts any bounded
string. Align a new profile version rather than weakening either existing rule.

## Selected Candidate

- Add `metrics.project_summary_fragment@2` as a new immutable artifact and select
  it for new plans. Keep the original `@1` file and definition/schema identities.
- State that only actually delivered `/evidence/<index>` records may be cited;
  all other delivered records are context-only. Preserve legal empty claims.
- Constrain the new citation `record_id` schema to the canonical evidence-pointer
  shape. Retain application checks for real membership, delivered ranges, source
  authority, exact quote bytes and provenance.
- Keep the fragment input schema, framing, caps, merge `@1`, projection schema,
  runtime package, per-request deadlines and all frozen assertions unchanged.
- Resolve retained plan/child/claim contracts from their persisted exact profile
  identities. Never reconstruct an old plan against the newly selected default.
  Unknown or mismatched identities fail closed; this is historical data validation,
  not a legacy execution fallback. Retained ordinary-run bindings use the same
  exact-identity resolver; the operation-to-attempt association compares their
  complete fragment/merge pair, not only their common recipe name.
- Admit new fragment/merge consent only for the selected current pair. Preserve
  exact old grant-command replay before new-grant admission, without rewriting its
  receipt. Old `@1` consent must not authorize `@2`, directly or through an adopted
  baseline; current owner/source/model/revision and revocation checks still apply.

## Acceptance Examples

1. Given a newly built plan, its fragment request selects `@2` and binds the new
   definition/schema identities; valid canonical evidence-pointer citations and an
   empty claims array pass the new profile's static schema.
2. Given an exact delivered context span, a candidate citing `/binding`, `/baseline`
   or another non-evidence pointer is refused by the new output contract. A static
   evidence-pointer shape does not bypass dynamic membership/span checks.
3. Given an original `@1` plan and request, reading, reconstruction and child request
   comparison preserve every byte, key, profile digest and deadline after the
   current default moves to `@2`.
4. Given old or new retained data whose profile/version/schema digest is unknown,
   mismatched or partially substituted, the reader rejects it instead of selecting
   whichever current profile happens to load. Ordinary-run bindings round-trip
   their original pair, and an otherwise matching operation/attempt association
   with different valid pairs is rejected in either direction.
5. Given the existing fragment/merge path, installed-runtime registration and real
   consumers use the selected candidate without changing old assets, budgets,
   unknown-key observation, cancellation or acceptance fences.
6. Given selection changes from `@1` to `@2`, replaying the exact original grant
   command returns the byte-stable original receipt, a fresh old-profile command
   is refused without mutation, and current `@2`/merge`@1` grants can drive the real
   archive/authority acceptance path. Revoked or wrong-profile/model grants remain
   refused for both current work and guarded historical reads.

## Qualification Unblock: Existing Public Report Read Scope

The frozen continuity consumer reached the unchanged300s Job bound on the profile
candidate. A matched diagnostic also reached it on exact f4 baseline bytes; this
is not evidence of a profile-v2 regression. Source inspection instead identified
repeat transport of the same immutable Git objects within one public reader call.

The initial whole-reader view experiment reduced duplicate body fetches and
passed c066, but full qualification exposed a phase-lifetime defect: historical
export's second material-purpose replay reached an expired outer view after the
initial snapshot had returned. Its structural and earlier test results remain
historical evidence; they do not qualify that wiring for promotion.

The selected correction is a smaller captures/manifest transport phase at the
original head: enumerate once, enforce original capture limits, batch raw bytes,
then close the existing view before semantic decoding, rows, independent
supplemental reads, current authority and replay. Reuse the archive owner's
manifest validation and exact canonical selected path, passing the verified
manifest tuple to the existing source-chain builder instead of relisting it per
row. Do not invent a buffer repository, permission cache or weaker parser.
Referenced-material purpose verification remains complete on the raw-backed
original-head facade, followed by the fresh raw HEAD/project/stage recheck.
The publication direct material-reader caller also consumes this shared manifest
phase and requires real-reader consumer evidence; its write/CAS scope and the
independent writer/history phases remain unexpanded.

The original10s/64MiB/4096 transport bounds and all integrity checks remain; an
expired transport still fails, without fallback, error remapping or a new budget.
The owned transport must close before independent work, not merely move purpose
out to hide its cost. New non-frozen RED tests must prove that phase separation
and retain actual transport-expiry, canonical-path, corruption, concurrent change,
current authority and frozen retained-A/clean-B protections.10s is not an API SLA.
An unrelated ordinary legacy notice assertion was aligned with the established
explicit-consent disclosure after verifying that it is outside the frozen oracle;
production notice and all frozen tests/fixtures remain unchanged.

The changed candidate must pass the original continuity selector and a new full
qualification universe; earlier profile-only prefixes are historical, not fresh
credit after this execution delta. No generic cache, timing-threshold relaxation
or timeout-root-cause claim is part of this follow-up.

## Native-Window Follow-up: Call-Local Attempt Listing

The unchanged native-window consumer later failed at its60s result-observation
fence. A synchronous diagnostic identified cumulative Git cost and a specific
same-call duplicate: fragment intent validation already enumerated its attempt
prefix, then cancellation parsing enumerated that prefix again.

The follow-up returns those call-local paths alongside the verified fragment
attempt and reuses them only for cancellation parsing in that same schema3 load.
Enumeration still follows intent/plan/principal validation. The service's outward
three-tuple and reuse_paths=False-to-None behavior remain, as does schema2.
Read→cancel-write→read performs fresh loads around the write. Separate advance
and progress observations, durable observations/receipts, current authority,
writer expected_head/CAS and independent read-batch budgets are not merged or
cached. The new transport-count regression is not a native60 timing guarantee;
that original consumer and full qualification must still pass on the final bytes.

## Native-Window Follow-up: Observation Material Construction

The listing correction alone did not pass the original native60 consumer. The
next source-grounded change is confined to observation recording: its old scalar
intent read and attempt-prefix listing preceded a child-journal byte batch that
already contained that same material. The records owner now loads one current
attempt batch, closes the existing bounded view, then reconstructs and validates
intent, cancellation and child facts from those bytes. Shared decoders retain the
existing validation rules; other read_runs consumers retain their two-tuple API
and independent read phases. Progress, dispatch and receipt writers are not
migrated to this combined construction.

Owner/stage access, lock-time revalidation and repository identity remain before
material IO. Full TaskPrincipal execution identity still precedes child semantic
replay, returning material and append, but owned raw bytes now load before that
comparison. A transport failure may therefore precede principal mismatch when
both are present; this is not a claim of identical mixed-error priority. No
permission result or byte batch survives the call. The original expected_head,
fresh observation-count read, all observations, duplicate no-op and16/17-slot
rules remain unchanged. A competing append after view closure must still fail CAS.

New independent tests prove the removed scalar/list operations, real event bytes
and fresh replay, malformed and foreign identities, ordinal checks, phase closure,
CAS, quota/expiry/storage refusal and no mutation after read failure. Synthetic
fault injection is not native timing evidence. Neither process-count reductions
nor these bounded checks establish the original60s requirement; that consumer and
the complete final candidate qualification remain separate gates.

## Non-Goals

No validator relaxation, invalid-claim filtering, context-record deletion, helper
prompt injection, runtime modification, capture retry under either spent grant,
old-request resubmission, refunded usage, or fabricated human acceptance. The
single-summary and report-assist metering follow-ups remain deferred.

## Verification and Budget

Use TDD with a new non-frozen regression file; the existing 56-feature/242-test
oracle and its fixtures remain untouched. Bind the actual diff to passed/failed/
unrun and unknown consumers, run the bounded affected regression first, then the
agreed full fresh consumer/acceptance qualification and `compute_done.py`.
Tests stay serial through the original lock and unchanged owned Job300/cleanup5;
host tests use their separate process. Review the profile/history/registration
boundary independently before publication or any new real qualification.

Keep all prior STOPs, requests, native outputs and expenses. A future real gate
must be separately recorded as a fresh, bounded execution under the latest owner
authority, with carried counters and explicit one-shot limits; it is not renewal
of either old window. A5 still depends on an actual qualifying PASS. Human adoption,
Save, Finalize and Checkpoint2 remain truthful separate outcomes.
