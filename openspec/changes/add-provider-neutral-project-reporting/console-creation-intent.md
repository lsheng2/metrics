# Console Creation Intent

Status: narrow contract draft after conclusive same-creation evidence; exact
supplementary oracles must be approved before implementation. `tasks.md` is the
only execution ledger. This is not an overall ownership redesign.

## Evidence And Owner

The [self-console receipt](evidence/console-self-probe-inputs.json) proves that
the selected ordinary actor is already console-associated before applications
or pytest, despite window0 and redirected stdio. Its one `AllocConsole` fails5.
The original outer Job exits0/complete-empty without emergency cleanup.
This does not recover the old failed actor's unrecorded state.

The composition error is at the creator: `owned_qualification_packet.run_next`
uses the ordinary worker launch for a future console allocator. Keep
`ControlSession.open` allocation-only; its refusal is correct.

## Exact Public Contract

Add only keyword-only `LaunchSpec.console_role: Literal["worker", "allocator"]`,
default `"worker"`. This is requested creation intent, not an ownership receipt.
Reject other types/values. An allocator requires explicit stdio: no `inherit`
on stdin/stdout/stderr. Existing NUL, absolute log paths and stderr=`stdout` work.

| Intent and caller | Private Windows creation | Unchanged obligations |
| --- | --- | --- |
| Worker via ordinary scope | `0x08080400` | Headless, atomic Job-list, exact stdio allowlist, original creation handles |
| Worker via owned ControlSession | `0x00080600` | Existing leased console/group and readiness/sequence rules |
| Allocator via ordinary scope | `0x00080408` | Unattached process, same atomic Job and explicit stdio, no suspended/breakaway fallback |

`ControlSession.launch` rejects allocator intent before retaining a lease or
native creation. A rejected request cannot consume the fresh scope/lease.
`ControlSession.open` still obtains authority only from a successful new native
allocation; no pre-detach, AttachConsole, PID adoption or alternate allocator.

Only the qualification controller's existing `host` job requests allocator
intent. All six native jobs and nonhost remain workers. The real Job runner,
schema2, eight-job order, selectors, nonces and business deadlines stay unchanged.
No new profile, launcher, manager, environment switch or public native flags.

## Acceptance And Qualification

Two supplementary features cover core intent/ownership and controller routing.
Freeze their exact tests and manifest before implementation. Existing worker,
session, allocation-only, N5/N6 and business oracles remain unchanged. Correct
the old spec's unsupported claim that headless means no console association;
it does not change the frozen ordinary-worker flags.

Implement core and consumer as separate green increments. Qualify one new
allocator-role direct probe using the same payload bytes as the baseline,
then fresh N1-N6 and separate host67/nonhost64. No N1-N4 carry for the changed
shared creator. The probe stays outside the eight-job controller.

Under the owner's advance technical authorization, the bounded cumulative
ceiling becomes9000 (+1800), retaining3531.8064398001334. The nine declared
job/cleanup ceilings total3485 seconds; the previous3668.19 balance leaves
only183.19 for roughly100 seconds of measured CLI overhead per call. New
headroom is1983.19 after those ceilings. This is a cost reserve, not a promised
duration or permission to relax20/600/2700+5. Hash-bind the new qualifier source,
never reset old debit, and stop each packet on its first unexpected failure.

## Docs Impact

Update the existing operations guide with caller intent versus actual allocation
ownership and qualification status. Preserve old failures/proposals as history.
Final manifests/signoff, original incidents and human acceptance remain separate.
