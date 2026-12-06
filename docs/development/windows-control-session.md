# Private Windows Control Sessions

The public capability belongs to `service_lifecycle_engine`; it composes the
existing WorkloadScope and OwnedRoot instead of creating another process manager.
Deterministic raw-Win32-IO checks and fresh N1-N6, host67 and nonhost64 have passed
on the exact private `b1b60f7` candidate. All eight original Jobs completed normally
with complete-empty membership and no emergency cleanup. Incremental independent
technical signoff has passed. Historical incident disposition and human Checkpoint2
remain open. No production
profile, deployment qualification or historical-risk waiver is implied.

## Managed Launcher Boundary

The current local/E2E/full-stack launchers still use the legacy lifecycle engine.
The private owned-control qualification above does not certify that engine's
PID-based control paths or provide a background owner service.

The [explicit hosted-owner contract](../../openspec/changes/add-provider-neutral-project-reporting/service-owner-lifetime.md)
has an implemented in-process policy slice: `OwnerNamespace`,
`RegisteredWorkloadPlan` and `HostedServiceOwner`. It uses registered StopFile
plans and retained creation capabilities, not PID-based control. The pure
`ForegroundHostedServiceHost` and `HostedServiceClient` now compose this policy
with an injected transport; no concrete Windows pipe adapter or owner process is
provided by this implementation.

The deployment contract still requires an owner hosted independently of
short-lived clients; a missing owner must refuse without auto-starting a daemon.
Native lifetime, transport and consumer migration remain separate gates.
Grafana is not a StopFile consumer: private-console readiness and normal graceful
stop need their own qualification. There is no new owner command to run yet.
The original `b1b60f7` receipts remain valid for that exact candidate, not for the
updated package root or an unqualified hosted-owner deployment.

### Pure Owner Wire Primitives

`OwnerFrameCodec` frames raw bytes with a four-byte big-endian length and a
65536-byte body limit. Partial reads retain the original absolute transport
deadline; oversized input is rejected before body reads and premature EOF raises
`OwnerProtocolError`. The supplied stream enforces deadlines and writes all bytes
or raises. This primitive does not open a pipe, authenticate peers or start a host.
`encode_owner_json` and `decode_owner_json` use sorted compact UTF-8 objects with
unescaped Unicode. Decode rejects duplicate keys at every depth, nonfinite values,
malformed UTF-8, non-object roots and noncanonical re-encoding. JSON validity alone
does not authorize a request or establish peer identity.
`HostedServiceOwner.peek_next_sequence()` returns a non-reserving `OwnerHostOffer`.
It never waits for an executing policy operation: lock contention yields
`owner_busy`; a closed policy yields `owner_closed`. Successful observation reads
only the existing high-water plus one, without accessing plans or the clock.

### Pure Host And Client Core

The foreground core holds its transport's first-instance lease through owner
cleanup and binding retirement. Owner cleanup failure remains permanent for that
host object; later calls cannot erase it. If only retirement failed, close retries
retirement without repeating successful owner cleanup.

The client authenticates domain-separated HMAC hello/reply envelopes, persists
canonical request bytes through its caller before attempting send, and returns
transport-unknown after an uncertain send or reply. Replay sends the original bytes,
sequence and operation deadline; it never retries or renumbers automatically.
Persistence exceptions propagate unchanged even if disconnect also fails.
Once authenticated receipt or reply-delivery facts are established, disconnect
failure cannot replace them. It emits a separate `owner_connection_cleanup_failed`
warning with the exception type, not secret/request contents, and does not claim
that the connection was cleaned up successfully.

These APIs require an injected, deadline-aware transport. Its native local-peer,
SID, ACL, protected-discovery, handle and cleanup guarantees are not supplied by
the pure core. Synthetic-stream acceptance does not establish native lifetime,
concurrent host admission, bootstrap/release edge qualification or consumer cutover.
Current launchers remain unmigrated; there is still no new owner command to run.

## Qualification Environment Boundaries

A Python-only qualification environment is not automatically suitable for a
PowerShell child. A shell-enabled profile must pin the selector actually used
(`powershell.exe` is not `pwsh.exe`) and declare its environment before creation,
without inheriting unrelated ambient variables or changing a shared interpreter.

On pinned WindowsPowerShell `5.1.26100.9818`, omitting `PATHEXT` produced a runtime
value of `.CPL` only. The original synthetic all-worktrees invocation then observed
child completion too late, and its packet also accumulated unbound Windows cache
files under the frozen source. With all Python/PowerShell source bytes unchanged,
changing only `PATHEXT` to `.COM;.EXE;.BAT;.CMD` restored the three original cases
with a normal empty Job and clean source closure.

This [bounded evidence](../../openspec/changes/add-provider-neutral-project-reporting/evidence/powershell-pathext-sufficiency.json)
supports an explicit executable-extension binding for that shell-enabled class.
It does not qualify every Windows environment, archive tooling or real service.
Keep the original Python-only six-probe validator unchanged; a new shell-enabled
packet needs its own reviewed manifest and consumer evidence. Do not substitute
sleep/retry, widen source exclusions, spoof system paths or treat old failed
partial results as accepted.

### Multiprocessing-Safe Test Actor

New closed-node packets that use Windows multiprocessing bind
`scripts/validation/owned_node_actor.py` from their immutable source copy.
Its authentication, closed collection, isolated settings and network policy run
only as `__main__`. A spawned interpreter can replay the file as `__mp_main__`
without rereading the execution packet, starting pytest or reopening the parent's
exclusive event journal.

Keep historical packet-bound actors unchanged. Selecting the tracked actor is a
new packet input, not permission to retarget an old receipt or bypass the owned
controller. Pure replay tests prove import inertness only; a separately admitted
real multiprocessing witness is still required before claiming native behavior.

## Startup Profile Binding

### Offline Host Diagnostic Inputs

`scripts.validation.host_observation_candidate.prepare_candidate` constructs
a new diagnostic-only source copy from hash-bound inputs under the selected
3.13.10 `-I -B` controller. It never imports that copy. The target command remains
direct `-I entry`; the original entry bytes and primary profile bytes are retained,
without adding the test entry to the admitted profile. Only the copied collector
is instrumented to report its pre-closure observation and refuse admission.

The constructor precompiles checked-hash caches with the new source filenames,
then binds and freezes every source/cache file through the existing closed-tree
guard. Unbound, missing, writable or changed caches refuse; this is not the
worker profile's zero-cache condition or OS-level prevention of attempted writes.
The output is an input manifest and inactive construction approval, not an
executable qualification packet, startup-closure profile or native READY claim.
A later separately reviewed driver must bind the actual budget, owned Job and
expected diagnostic refusal; no executed host-observation receipt exists yet.

### Startup Closure Schema

The private `windows-startup-closure-v1.json` manifest is strict: unknown/duplicate
fields refuse. It is not another public profile.

- Top-level fields are `schema_version: 1`, `profile_sha256` of primary bytes, `purpose: production|qualification`, nonempty `issuer`/`approval_reference`, `artifacts`, `resolutions`, and `entry_phases`.
- `artifacts` maps canonical absolute paths to exactly `{sha256, kind}`. Kinds are `executable`, `process-image`, `python-dll`, `venv`, `pth`, `source`, `pyc`, `native`, `entry`; every bound file is hashed, including the redirector, actual image, native image closure and entry.
- `resolutions` maps each canonical entry path to its exact startup resolution; its entry set must equal `entry_phases`. Each resolution contains ordered `sys_path`, `meta_path`, `path_hooks`, `pth_files`, `customization_files`, `dll_directories`, plus `native_images` membership; `bootstrap_files` maps primary logical names to artifact paths; `application_modules` lists exact late-phase sentinel names; `modules` maps every eager module name to exactly `{loader, origin, locations, cached, code_sha256}`. Finder/hook names are module-qualified. All eager modules, including the library prelude, must be reviewed before issuance. Artifacts may be shared, but another entry's resolution or a permissive module union cannot substitute for this entry's exact prelude. The unissued single-resolution draft is not supported.
- Loaders are `builtin`, `frozen`, `namespace`, `source`, `pyc`, `extension`; unknown/custom/zip loaders refuse. Source plus any present validated cache are separately bound; cached code must equal compiled source. Frozen/source/pyc and entry-site code hashes use SHA256 of CPython `marshal.dumps(code, 2)` under the pinned interpreter. The non-reference encoding excludes incidental reference ownership; default marshal bytes are not stable identities. Source/cache file hashes remain separate and exact. Namespace origins/caches/code hashes are null and ordered locations are explicit; no invented `__file__`. The audited `pywin32_system32` first-existing namespace directory supplies the bound native-loader input.
- `entry_phases` maps canonical entry paths to `{code_sha256, offsets: [inclusive_start, inclusive_end], phase: entry-prelude|application}` records. Exactly one range must match the nearest actual entry frame. A reviewed application site or sentinel import refutes freshness; extra application modules/DLLs do not become fabricated bootstrap drift or confer admission.
- `native_images` binds a complete, duplicate-free membership set, not Windows module-enumeration order. Every baseline image still requires its artifact path/hash/kind; prelude membership is exact, and application-phase observations must retain every baseline image. DLL search directories and other ordered resolution inputs remain ordered. Reordered enumeration of the same images neither weakens provenance nor proves a changed loader search path.

Administrative issuance must freeze/audit the full startup and eager-library
closure, including bytecode/loader semantics, **before interpreter creation**,
and protect it through admission. Current hashes/modules cannot prove historical
absence of processes/threads or unloaded code. Native directory inputs rely on
that audited bootstrap; this is not an executed-byte/AddDllDirectory history or
hostile-administrator attestation. No auto-learning, profile writer, native
qualification, deployment promotion or startup-resource absence claim is supplied.
Selected closure completeness and actual N5/N6 remain separate gates.

The current host collector rejects a bound redirector when its canonical
executable differs from the native process image. It also checks the observed
venv root against the bound `pyvenv.cfg` directory and the base root against the
bound interpreter image directory. The private CLI-only standard symlink venv
passed offline link/hash checks and its one reviewed metadata preflight: the
creator PID was the actual interpreter PID, with normal exit and an empty Job.
Copy fallback is never an admitted host mode. This does not attest an arbitrary
ambient ancestor Job chain or qualify host/bootstrap/native behavior.
Private qualification packet schema 2 binds all six standard interpreter/DLL
symlinks, their canonical target bytes and the lexical venv configuration.
Only those explicit links may bypass the otherwise unchanged no-reparse path
check, before and after each job. The launch keeps the lexical venv executable;
resolving argv to the base executable would select the wrong environment.
Copy substitution or retargeting is a failure, even when image bytes match.

## Acquisition And Launch

Ordinary `windows-job-v1` launches use CREATE_NO_WINDOW for the directly created
console executable (flags `0x08080400`). This is the default, not a fallback or a
new public mode. It does not prove that a redirector's descendants remain without
a console. Supervisor-to-runner stdio must explicitly use NUL/log files; console
attachment and standard-handle inheritance are different concerns.

`ControlSession.open(profile="windows-private-console-v1")` permits one
new-console allocation attempt per runner process. It preserves borrowed stdio
redirections, ignores CTRL_C in the runner, and refuses ambient-console adoption.
It never first detaches or attaches to another process's console.

`launch(scope, spec)` borrows a fresh WorkloadScope, creates with its atomic Job
and NEW_PROCESS_GROUP, and seals the scope. Public competing launches refuse
while the console session is active. The trusted runner must also prohibit raw
Popen and out-of-band attachment/detachment. This is not hostile-same-user isolation.
The existing runner is the sender; no application launcher or per-event sender
process is added.

The actual selected Python actor must acquire this session itself; creation flags
on its venv redirector do not prove actor eligibility. Record its successful first
allocation and working redirected output in the existing signal qualification,
then reuse the session. Do not spend its one allocation attempt on a trial open.
Failure stops qualification without detach, alternate flags or interpreter fallback.
Run ordinary launch consumers before acquiring the persistent console session.

## Short Capture Fixtures

Short native prelude checks use `ai_host.tests.owned_capture.run_owned_capture`.
It creates directly through WorkloadScope, seals creation, waits on the retained
root and checks the complete workload verdict. Its original operation deadline
includes creation and wait; cleanup has a separate three-second ceiling.
Timeout, uncertainty or remaining members trigger only the original Job's abort.
Cleanup and handle-release failures are preserved alongside the original failure.
Per-call stdout/stderr files and a metadata-only receipt remain in the owned test
artifact directory; neither arguments nor environment values are added to the receipt.
A returned nonzero native exit is for explicit negative-case assertions, not
normal-exit proof. These short probes run before console-session acquisition.

Root exit is not a promise that the Job is already empty. Normal-path callers
use `scripts.validation.owned_workload_wait.wait_owned_empty` before a single
final verdict. Only complete, error-free nonempty observations may be repeated,
within the original absolute operation deadline. Unknown fails immediately;
expiry retains the last snapshot, even if that late snapshot is empty. The helper
never judges, aborts or closes a scope. Capture's final verdict uses that same
operation deadline; its independent three-second cleanup window is not renewed
as a normal-settlement allowance. Emergency cleanup cannot erase a failed verdict.
Native oracles use an independently checked reference wait in their own payload
module, not a reverse dependency on tooling or a new production-library API.

Inventory probes use the direct qualification-only `exit_inventory_entry.py`,
with their original test body stored in a single-use payload file. Admission
precedes reading/executing that payload. The entry binds the empty application
producer set without confirming any unexpected producer. Inventory-only probes
own their stop budget; command-exit probes must use the real command's deadline
and refuse a missing deadline. Actual resource observation and cleanup remain
unchanged. This entry belongs only to the qualification profile, never production.

The fresh-process `manage.py` callback-order witness deliberately doubles entry
admission and stops before Django import. Like the existing prelude witnesses,
it checks capture ordering, not bootstrap admission. Its creator still retains
the real WorkloadScope and original root; neither that witness nor its pure
composition checks can qualify the production entry.

## Readiness And Events

`enable_console_interrupts()` restores only the current process's inherited
CTRL_C ignore state, without a PID/handle input. Native failure and interruption
propagate; it never allocates, attaches, detaches or sends a signal. An active
controller cannot use this host-side function to cancel its required ignore state.
The direct `manage.py serve` entry calls it after admission and before Django
import/dispatch. Failure refuses startup with exit3 and the original cause;
non-serve commands and refused admission do not change console handling.

Production and qualification entries share `ai_host.entry_admission.prepare_console_entry`
after installing exit capture. The nine existing qualification scripts admit their
own direct-file path before loading the isolated test environment. The shared
fixture requires that path explicitly; it does not infer identity from arguments
or substitute its own file. The conformance CLI dispatches Django directly after
admission rather than nesting `manage.py`. Qualification profiles must bind the
exact scripts and audited startup closure; production profiles exclude test entries.
Passing the pure ordering/dispatch guards does not issue either profile or qualify
the existing native launchers.

The signal, stream and disconnect fixtures now share one session-scoped
`owned_control_session` in the actual pytest actor. Its acquisition receipt records
that actor PID and emits `owned_control_session_ready` on a separately framed
JSON line in redirected stdout, even after partial pytest progress output.
Qualification must preserve that output (use `-s`) and run all ordinary process
consumers first. Collection does not acquire a console. Acquisition refusal stops
the packet without retry; the external original-Job supervisor remains the recovery
owner if acquisition fails without returning a usable capability.

`owned_console_host` launches through that session and retains the original
WorkloadScope/OwnedRoot. It requires an explicit expected exit and complete-empty
Job; normal exit0 additionally requires `normal_result`. Expected forced exit130
is separate evidence, not normal success. Root exit time and lineage-empty time
are recorded separately: signal cases retain root10s/1s assertions and their
original trigger+10s descendant deadline; streams retain root10s and check the
whole Job within two seconds after root observation. Only complete-known nonempty
snapshots are polled; unknown fails immediately and never renews the bound.
Each lineage is released before closing
its scope. Failure aborts only that Job, ends the session and retains all primary,
cleanup and receipt errors. Failure cleanup has one three-second ceiling; it does
not retry graceful stop or extend any business deadline.

SIGINT fixtures now send real CTRL_C through this capability, not an actor-side
`raise_signal` thread. BREAK targets the creation group; the final forced-exit
witness sends CTRL_C. SIGTERM retains its explicitly local test-marker semantics,
not a claim of a native Windows SIGTERM event. Host handler-readiness JSON plus HTTP
readiness precede `mark_ready`; HTTP success alone cannot authorize delivery.
`owned-process.json` records original-root exit, complete Job observation and
control receipts instead of PID-discovered descendant lists. These are audit
records, never inputs for reacquiring control.

Only after verifying the actual host handler/readiness protocol may the caller
use `mark_ready(root)`. It records the caller's completion, not native proof
manufactured by the library. Redirector creation identity and Python actor
readiness are distinct.

`send(root, event="break"|"interrupt", sequence=N, deadline=absolute)` targets BREAK
to the original creation group or explicitly broadcasts CTRL_C inside the owned
console. Ordered positive sequences cache identical requests; a different event
requires the next sequence and another native call. `ControlReceipt` records
requested/already-exited/unknown, event, sequence, pre-send timestamp and errors.
Requested is not stopped. Unknown/interruption blocks further sends and reuse;
the same receipt cannot be renewed with a later deadline.

## Release And Failure

`release(root, deadline=absolute)` requires original-root exit and complete-empty
Job with no recorded uncertainty. It does not call exit130 normal exit0. Close
each borrowed scope separately after its lease is released.

`close(deadline=absolute)` may free the independently owned console after proven
cleanup despite a failed delivery, preserving that failure rather than certifying
normal qualification. In-flight creation/sends prevent detach.
`invalidate_attachment()` permanently forbids signals, detach and reacquisition.
A failed cleanup is not permission to close the Job first and pretend that its
now-unobservable members are absent. Recovery uses the retained Job capability,
never a scanned or reopened PID; console cleanup does not close the borrowed scope.

## External Qualification Controller

`scripts.validation.owned_qualification_job.run_owned_job` is the execution
boundary for replacing the historical v3 PID-graph supervisor. It consumes an
explicit LaunchSpec and an already-bound absolute deadline. The original private
Job and creation handle remain its only control authority. Exit0, complete-empty
membership, a clean normal verdict and handle release are all required.
Its five-second emergency cleanup cannot erase a primary failure. `job.json`
retains operation/cleanup timing and native observations without copying command
arguments, environment values or log contents into the receipt.

`owned_qualification_packet.py --manifest <frozen.json> --output <owned-directory>`
advances exactly one job: N1 through N6, host, then nonhost. Its manifest binds the
source root, interpreter, selected files, profiles, reviewed system environment,
exact collected node IDs and a single output directory. The issuer must include
the full execution-input closure; the controller checks mandatory inputs and
verifies every declared hash before and after execution, not completeness of an
arbitrary issuer's dependency analysis. It rejects changing the manifest or
rebinding the same packet to another output directory.

The persistent state carries all previous native usage into the source-bound
9000-second budget; older copied packets keep their historical ceilings.
Individual ceilings remain20/600/2700 seconds with a separate five-second cleanup
reserve. Exclusive dispatch and a durable inflight marker prevent concurrent runs
or automatic retries after a crash. Any execution, input, JUnit or receipt failure
blocks successors; receipt persistence precedes advancing the success watermark.
Uncertain or failed packets require explicit evidence-preserving disposition,
not deleting state or choosing a fresh directory.

Each job uses NUL stdin, dedicated logs, isolated temporary/home directories and
the reviewed Windows environment only. Console-host fixtures also preserve that
reviewed `PATH`, so Git remains discoverable; other ambient variables are not
forwarded. The packet issuer binds the required tool binaries and search path.
Pytest keeps stdout, stops on first failure
and disables timer-based traceback capture. Exact JUnit keys/counts must all pass;
host qualification additionally requires one actual console-actor marker.
Historical `run_safe_v3.py` and its receipts remain immutable and are not authorized
for another run. Neither a Job receipt nor pure controller tests qualify a packet.

The collected Windows selection is frozen in
`openspec/changes/add-provider-neutral-project-reporting/evidence/owned-windows-selection.json`:
six P2 probes, then host67 and nonhost64. Host ordering keeps57 ordinary cases
before10 console cases; its first signal case is real SIGINT. Original59 host
cases remain, with eight targeted signal/stream cases added. Nonhost is the
deduplicated reporting/embedding set. Collection does not execute fixtures or
qualify these cases. N6's late child shares the normal capture/import prelude
before application imports, but still makes its first admission attempt only
after entering the application phase.

An earlier reviewed private qualification copy has an issued profile and a verified
full-input manifest. Its first N1 run failed after root exit0 because the final
Job observation remained nonempty; the exact remaining members and their
timeline were not recorded, so attribution remains open. Original-Job emergency
cleanup proved empty for that run, not normal success. The packet is permanently
failed pending explicit disposition; N2 through P3 have not run. Pending markers
were removed solely to freeze that packet, not to authorize broad test discovery.
Native signals, P2/P3 and historical-risk gates remain open. Static readiness and pure witnesses are not bootstrap or
native qualification, deployment approval or permission to restart services.

One separately authorized canary diagnosis subsequently observed complete
nonempty membership become complete empty without intervention after root exit.
The remaining process identity was not established. This supports correcting
the normal caller's final-verdict timing, not changing Job membership semantics
or reclassifying the failed N1. N1/N3/nested oracles retain their deadlines and
final assertions; N2 still immediately records its proven live descendant as a
sticky leak. Corrected qualification needs a new explicitly bound candidate and
the cumulative prior debit, never a reset or continuation of the failed packet.

The corrected packet subsequently passed N1 and N2, then stopped when the outer
N3 pytest runner exceeded its original deadline. Original-Job cleanup proved
empty, not normal success; N4 through P3 remain unexecuted. NUL child output and
a handshake-only wait cannot distinguish an early child exception from a hang.
A separately authorized diagnostic may retain child logs without changing the
oracle or deadline; it does not resume the failed packet or count as qualification.
That diagnostic captured a pywin32 argument-conversion TypeError before native
self-Job assignment: its wrapper rejected a `None` name. The fixture uses the
existing typed `CreateJobObjectW(NULL, NULL)` binding for an unnamed object and
registers checked release before further setup. This is a fixture correction,
not evidence that Windows nested Jobs failed or that corrected N3 has qualified.
An endpoint-component update also invalidated an old exact image binding.
Qualification requires a separately reviewed current-input profile; signature
validity alone neither audits component behavior nor permits automatic replacement.

Native-oracle handshake files use atomic challenge publication and deadline-bound
reads. File visibility alone is not readability: only missing-file/access-denied
reads of these owned transport files may wait within the original absolute
deadline. Expiry preserves the last IO cause; late reads, malformed JSON and other
IO errors fail. This does not change production unknown-inventory handling.
The current-input packet passed N1/N2 but stopped at an N3 `worker-ack` read with
`PermissionError(13)`. Its lock owner is unknown. Original-Job cleanup proved empty;
the failed packet stays immutable and cannot qualify the corrected transport.
The next corrected packet passed that handshake and breakaway refusal, but N3
observed six complete-known Job members instead of its four expected actor roles.
The two extra members' images were not captured. Do not equate complete owned
containment with an explained process population, relax equality to subset without
an approved oracle amendment, or reopen historical PIDs to guess their identity.
Any diagnostic must observe still-live query handles against the original Job;
its original-Job cleanup result remains separate from qualification.
The single authorized diagnostic identified two live, same-Job Windows Console
Host processes by retained query handles, creation time, exact path/hash and a
stable second snapshot. This does not identify the earlier dead PIDs. N3/N4 and
N5/N6's external WorkloadScope snapshots now
use a test-only classified-membership oracle: all creator/actor roles must match
their frozen images, and extras must match the pinned console-helper image, at
most one per pair. The descriptor and every named image must be bound by the
qualification issuer. Unknown, changed, exited or excess members fail; production
creation flags, control authority and final exit/emptiness assertions are unchanged.
N6's inner HostObservationScope final_resources still requires the exact self
and child set; external helper classification does not relax that separate contract.
Pure classification and caller-wiring checks do not qualify these amended native oracles.
The classified-membership packet subsequently passed N1-N4, including actual nested
membership and last-close behavior. N5 stopped before host admission: the current
native-image set differed from its exact issued baseline. The differing members
were not recorded; do not infer a sensor update or relax the policy. Its outer
timeout and successful emergency cleanup remain failures, with N6 and P3 unexecuted.
A single refusal-only diagnostic in the actual N5 launch context found only
`apphelp.dll` absent; all 41 observed image hashes matched. The next private
profile corrects only that exact entry's required loaded-image set, retaining
strict equality and every other entry's baseline. It does not make the DLL
optional globally or explain its loading cause. That corrected profile subsequently
passed N1-N5. N6 reached the expected late refusal, finalizer result and host exit3,
but its new post-exit nonce was unanswered before the outer deadline. Child stderr
was discarded. One diagnostic-only copy subsequently retained child logs and
parent timestamps: the child acknowledged the finalizer nonce but did not log a
new nonce, transport exception or expiry after host exit. About 2.425 seconds
remained before the outer cutoff. This does not distinguish exit, blocking or
scheduling; the inconclusive-stops condition prohibits another equivalent retry.
Keep the nonce, exact inner membership and deadline assertions unchanged.

The selected venv redirector introduces an additional composition constraint:
[CPython 3.13.10's redirector](https://github.com/python/cpython/blob/v3.13.10/PC/venvlauncher.c)
creates a kill-on-close, silent-breakaway Job around its interpreter actor.
The host observer then assigns itself to a nested Job without breakaway.
[Windows nested-Job semantics](https://learn.microsoft.com/en-us/windows/win32/procthread/nested-jobs)
prevent descendant breakaway when the immediate Job forbids it, even if an
ancestor permits it. Thus absence of kill-on-close on the observer's own Job
alone does not establish lifecycle-neutral composition with that redirector.
N2 does not enter the host observer; N5 keeps the host alive after observer
close, so neither proves post-host-exit survival in N6. Actual launcher Job
assignment and child exit were not recorded in the failed run: this source-level
conflict is not a retrospective native root-cause certificate. Qualification
must remain blocked pending a reviewed entry/Job-composition decision, without
enabling observer breakaway or treating external termination as natural cleanup.
The reviewed correction chooses a nonredirecting CLI-only interpreter layout
rather than an additional launcher or authority-transport layer. See the
[profile amendment](../../openspec/changes/add-provider-neutral-project-reporting/process-ownership-decision.md#nonredirecting-windows-host-profile-amendment).
The new candidate keeps exact native-image equality; its declared 41-image set
removes only `apphelp.dll` from the four affected entry baselines and retains that
artifact's hash. It is not evidence that all five entries have run successfully.
The N5/N6 test payload explicitly creates its child with `CREATE_NO_WINDOW`;
creation flags are not an inherited child-creation policy. Inner membership,
fresh nonce checks and original deadlines remain unchanged.
The first direct-profile packet passed N1-N4, then N5 refused before native
host admission on a non-image fixed-input mismatch. Its parent test reached the
20-second watchdog; the external Job was emptied by emergency cleanup. Keep
that failed packet closed: N6 and joined host/nonhost checks did not run.
The traceback did not name the key. A separately reviewed, non-admitting
observation isolated the ordered `sys_path` ZIP entry: direct symlink startup
uses `venv\Scripts\python313.zip`, not the redirector profile's base-directory
ZIP path. All other ordered path entries and five other fixed keys matched.
That identifies a profile-construction defect, not permission to accept either
path or skip exact comparison. The ZIP-only continuation subsequently passed
real host admission, then N5 failed its combined complete/exact-members assertion.
Only child readiness was saved: the snapshot and host/creation identifiers were
not retained, so unknown, missing and extra members cannot be distinguished.
The parent waited for an unpublished handshake until its watchdog; original-Job
emergency cleanup proved empty, not qualification success. This continuation is
also permanently failed. N6 and joined host/nonhost checks remain unexecuted.
The fixture now writes `before-close-observation` before either assertion, with
the complete snapshot, host/child-creation/readiness identifiers and original
deadlines. This diagnostic record is not the `before-close` success handshake;
failed membership still refuses that handshake. Pure failure/success witnesses
verify evidence retention, not native membership or its root cause. A new frozen
candidate is required; do not infer a Windows query defect or relax membership
from the old missing evidence.
One separately frozen diagnostic subsequently recorded a complete, error-free
three-member snapshot: host, child (creation PID equals actor PID), and one extra
member. Observation completed about 17.35 seconds before its deadline, ruling out
query uncertainty and deadline expiry for that diagnostic's assertion failure.
The extra member's image was not recorded; it cannot be called a console helper
or attributed retrospectively to the earlier failure. No PID from an ended run
may be reopened as identity evidence. Review the inner oracle's actor-only
assumption and obtain live original-Job-bound identity evidence before changing
membership expectations. Production snapshots continue to count every descendant;
helper classification must never turn a populated host scope into child-empty.
The diagnostic's successful emergency cleanup is not normal shutdown or native
qualification. Its authorization is consumed.

## Inner Member Identity Gate

The independent review of `6f339b9` found no confirmed defect in the inspected
host observer/query implementation. Complete membership and self-excluding
emptiness are production contracts; N5's actor-only equality is a frozen test
assumption. The unidentified member does not yet justify changing that assumption.
The external WorkloadScope classifier cannot be applied to an inner host snapshot
by implication, and production must count any helper as nonempty.

One proposed identity-only capture needs explicit approval and a separate review
of its exact frozen implementation, profile, inputs and output path before launch.
Use the original host Job's retained query handle and retain read-only member
handles through the full observation interval. Bind PID, creation time, image
path/hash, original-Job membership and live rechecks to those same handles.
Read-only synchronization may prove liveness without interpreting an exit code
of 259 as sufficient proof. Reject changed membership, unknown/error/expired
observations and release failures; persist partial failures before the unchanged
assertions. No scan, old-PID lookup, control-by-discovery or repeated probe.

Keep the native20s/cleanup5s limits and charge full CLI once to the existing
cumulative account. No long lane starts without a specific additional budget
decision. Diagnostic evidence is never qualification. If an exactly pinned helper
is established, independently review and freeze the narrow oracle amendment;
do not substitute a subset check. N6's final resources, expected exit3 and fresh
post-host-exit child nonce remain distinct obligations, not consequences of N5.
The [source-bound direction receipt](../../openspec/changes/add-provider-neutral-project-reporting/evidence/n5-inner-membership-review-6f339b9.json)
records the proposed stages and unresolved approvals. It does not close ownership,
historical-risk, human acceptance or publication gates.
The owner subsequently approved that staged proposal after `90023b8` on
December 4, 2026: one identity diagnostic and an additional 3600 seconds, for
a cumulative ceiling of 7200 with the existing debit retained. Exact collector
implementation/input review and one-shot activation still precede execution.
This does not change the original job/cleanup limits, frozen oracle assertions
or the historical proposal receipt. The sole task ledger records activation.
The test-only collector is `ai_host/tests/host_member_identity.py`; it exports
no production capability. Its copy-instrumentation companion inserts two
statements only after the retained before-close observation, checks AST
equivalence after removing those statements, and leaves the original entry
untouched. Pure guards cover identity/release failures and execute both sides
of the copied fixture's original membership verdict. This is not native proof.
The approved one-shot capture then identified a live Windows Console Host member
inside the original host Job, with exact frozen path/hash, same-handle birth and
liveness rechecks, stable full snapshots and checked release. The unchanged
actor-only assertion rejected that population. This establishes the current
oracle mismatch, not a production query defect or the old unidentified PID's
identity. The [live identity receipt](../../openspec/changes/add-provider-neutral-project-reporting/evidence/n5-inner-live-identity.json)
retains the failed oracle and emergency cleanup as failures, not N5 acceptance.
The [exact inner-oracle freeze](../../openspec/changes/add-provider-neutral-project-reporting/evidence/n5-n6-inner-oracle-freeze.json)
approves the implemented test-only classified equality: every required actor and
creator must match its pinned image, every extra member must match the existing
frozen helper descriptor, and at most one helper is allowed. Missing roles,
unknown images, incomplete/stale evidence and release failures refuse. This is
not subset acceptance and never changes production emptiness.
N6 observes the actual final snapshot through a transparent test-only witness,
using the real reader's deadline and returning the same snapshot object. Its
post-exit check reads saved live proof bound to the actual final resource scope;
it never reopens a departed host PID. Real finalizer completion, late refusal,
exit3 and fresh child survival after host exit remain separate required witnesses.
The amendment document is the preserved pre-application proposal; the freeze
receipt records its approval. Neither approval nor pure tests qualify N5/N6.

The cumulative ceiling is9000 seconds, retaining all earlier full-CLI debit
without a midnight reset; old copied packets retain their historical7200 policy.
New packets hash-bind the policy through the existing qualifier source. Before
dispatch, the entire original20/600/2700
second job ceiling plus5 seconds of cleanup must fit; insufficient balance
refuses before creation rather than clipping the job. Exact new-copy readiness,
N5/N6, separate joined lanes and final acceptance gates remain mandatory.

The exact private inner-oracle candidate now has fresh passing N5/N6 witnesses
and explicitly carried N1-N4 evidence. Its joined host lane stopped after57
passing cases when the first console fixture's `AllocConsole` returned
`WinError 5`; the remaining console cases and nonhost lane were not executed.
The original Job's successful emergency cleanup is not normal qualification.
See the [source-bound failure receipt](../../openspec/changes/add-provider-neutral-project-reporting/evidence/host-console-acquisition-failure.json).
Window visibility, console association and authority to create/release a console
are different questions. Do not infer the failed actor's console state from
that error alone, reopen its historical PID, retry the failed packet, or detach
an ambient/uncertain console to make acquisition pass. Any additional live
diagnostic needs its own explicit gate; the previous N5 capture grant is spent.
The validation-only `scripts/validation/owned_console_probe.py` records current
actor console process-list/window results and stdio types/modes before one
`AllocConsole` attempt, then records the resulting state. Zero or oversized
process-list results remain incomplete, not an empty-console assertion. It never
attaches a console or detaches a pre-existing/uncertain one; it releases only an
allocation this attempt actually created. Run it only through separately frozen
creator-owned Job inputs, never directly in an operator's existing console.
Its receipt always says `qualification_passed=false`; source-bound facts can
inform the next narrowly approved contract correction, not silently authorize it.
The separately reviewed same-creation probe has now observed a complete current
console process list containing only the actor before application imports,
despite window0 and redirected stdio; `AllocConsole` then refused with error5.
Thus the selected ordinary headless launch does not meet the later allocator's
unattached-process precondition. The [narrow creator-intent contract](../../openspec/changes/add-provider-neutral-project-reporting/console-creation-intent.md)
adds a declared allocator role at creation, not an ambient-console workaround.
The exact acceptance freeze is recorded in the
[console intent approval](../../openspec/changes/add-provider-neutral-project-reporting/evidence/console-intent-oracle-freeze.json);
the linked design remains its preserved preapproval snapshot.
`LaunchSpec.console_role` is keyword-only, defaults to `worker`, and admits only
`worker` or `allocator`. Allocators require non-inherited stdin/stdout/stderr and
are created unattached through the same Job/stdio boundary, with a private hidden
display startup hint for the future background console. This requests a
creation precondition; it does not grant console ownership. `ControlSession`
refuses allocator intent before lease/native creation and still obtains ownership
only from successful allocation. Ordinary and session worker behavior is unchanged.
The qualifier selects allocator only for its existing `host` job; N1-N6 and
nonhost remain workers. Its one9000 constant is source-bound, with schema2,
eight-job order, real Job runner and original deadlines unchanged. The grant
retains every prior debit. The separately reviewed corrected-role proof succeeded:
creation and actor PID matched, the pre-allocation query returned count0/error6,
allocation succeeded, the resulting complete console list was self-only, and
checked release and original-Job normal-empty cleanup succeeded without emergency.
A residual last-error value after successful allocation is not a failed BOOL result.
The proof remains `qualification_passed=false`; it establishes the creation
precondition, not host/native qualification. Its full CLI80.9955037 seconds brings
cumulative use to3612.8019435001333/9000. Fresh six probes and separate joined lanes
require their own frozen packet and independent exact readiness; earlier native
passes cannot qualify this changed shared creator. The newly issued packet has
now passed fresh N1-N6, host67 and nonhost64. Each original Job exited normally with complete
empty membership and no emergency cleanup. The host's actual console-ready actor
matched its creation PID. Host67 and nonhost64 ran in separate processes after
independent exact-state/full-job budget approvals. The137 fresh cases and all16
applicable manifest computations pass; the AIB manifest uses unchanged leaf
evidence, not a new whole-AIB or ownership qualification. Actual accumulated
full-CLI use at that eight-job checkpoint is6437.963230600134/9000 seconds.
The separately approved mounted-UI packet later failed before Chrome startup and
adds104.9630824 seconds, for the v2 subtotal6542.926313000134/9000.
Its emergency cleanup proved empty, not normal UI qualification; see the
[failed UI receipt](../../openspec/changes/add-provider-neutral-project-reporting/evidence/authoring-mounted-qualification.json).
The original eight-job state is unchanged; unused budget authorizes no new run.
The executable-authority repair now routes the frozen UI browser path/hash through
one tooling LaunchSpec builder and validates it again before Playwright startup.
The subsequently authorized v3 source1139f2c/packet8059adb1 consumed the pinned
Chrome but failed its remote-debugging data-directory admission before a page.
First-failure stop worked; original Job emergency cleanup was complete-empty.
Its full CLI319.840505 advanced the debit to6862.766818000134/9000.
The corrected-profile v4 reaches Chrome/page and passes the first selected method,
but stops on an empty-code click in the next test. Original Job emergency cleanup
is complete-empty; full CLI174.0099271 made the subtotal7036.776745100134/9000.
The separate corrected-interaction v5 completes code/inline-code contexts but
fails after link editing;1PASS/1FAIL/4NOTRUN and emergency-empty again do not mean
normal qualification. Its180.7989641 full CLI makes the current total
7217.575709200134/9000 at that stop boundary. Three later diagnostic-only runs
preserve their original outcomes and never count as qualification.
The corrected v6/source3de6ea8 then passes all six original mounted nodes with a
normal complete-empty original Job, no emergency, and independent bounded signoff.
Its full CLI188.6511143 makes the current cumulative7906.730740100134/9000.
This is not a full Release Gate, personal acceptance or historical waiver. See the
[current UI qualification procedure](../validation/dashboard-ai-e2e-runbook.zh.md#独立-mounted-小包失败已停).
The [source-bound receipt](../../openspec/changes/add-provider-neutral-project-reporting/evidence/console-ownership-qualification.json)
includes independent technical signoff and separates it from pending historical
incident disposition and human Checkpoint2. Reporting/F17/AIB parent scope remains open.

The controller's inner success watermark alone cannot authorize a successor.
The reviewed peripheral dispatcher retains an exclusive durable marker until
the full-CLI receipt is flushed and the cumulative state is updated. Every next
step checks the complete prior debit chain and hashes of raw Job/JUnit/qualification
receipts. Missing receipts, input drift, failure or interruption stop the packet;
do not remove markers or resume a failed packet. This is an approved invocation
boundary, not protection against a hostile same-user bypass of the controller.

See [environment and validation](reporting-delivery.md#environment) and the
[ownership delta](../../openspec/changes/add-provider-neutral-project-reporting/specs/owned-workload-capabilities/spec.md)
for the acceptance contract and implementation rationale.
