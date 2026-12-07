Deferred; implementation archived at tag archive/owner-core-cd2d14f; not part of main
# Process Ownership Decision Card

Status: Owner authorized the Windows-first `f07024e` design/budget at 18:23 and
selected the controlled Windows `-I` entry and corresponding acceptance freeze
at 19:37 on 2026-12-03. Entry-policy/wiring oracles are frozen below; the remaining
ownership matrix and native witnesses are not collectively frozen or passed.
Windows is the selected implementation/qualification target, not yet qualified.
Linux is DEFERRED and is not an execution prerequisite. This is not a runtime receipt.
Execution state remains exclusively in `tasks.md`.

## Evidence and disposition

Reviewed Dashboard `dc3cd377723e92ebfd0df2f139c69f8545d27fc9` and AIB
`095658a4a201ba3c0df3f669b96d2b45b4b10c88`.
Cross-platform follow-up inspected Dashboard `6014f0a` and AIB `9238bdc`.
The external review is
`C:\Users\lsheng2\.copilot\session-state\a6fe1830-25e2-40a6-a413-f8ed7bd6cfbc\files\windows-ownership-review-and-bounded-prompt.md`.

Accept the following findings:

1. `exit_processes.living_children` combines a past PPID snapshot with later
   process identities. Neither birth ordering nor a retained control handle
   proves the initial creation relationship.
2. The v3 supervisor admits that inferred relationship as control authority.
   It must not be repaired with another PID check or an AccessDenied exception.
3. Before the R0 repair, `collect_exit_inventory` left `children=[]` after an observation error;
   `resources_clear` can then enable required callbacks. The retained error
   prevents final success, but does not prevent unsafe intermediate cleanup.
4. Before the R0 repair, `explicit_exit` had no post-callback/finalizer resource check.
5. This is a Dashboard host/qualification boundary, not a reason to redesign AIB.
6. Public Windows class names, `creationflags`, `startupinfo` and a requested
   native abort exit code leak adapter semantics. They do not form a neutral
   ownership contract.

The owner explicitly selected Windows priority after the cross-platform review.
Keep the neutral public contract; implement and qualify the Windows adapter first.
No Linux runner, systemd backend, portability work or Linux budget is required
for this packet. No remote connection, WSL/container launch or Linux service
operation has been attempted. The earlier Linux-runner question is superseded,
not an outstanding owner action.

Qualify two parts of the recommendation:

- A self-admitted Job observes only the interval after admission. Do not call it
  birth-to-exit coverage or allow arbitrary late embedding to claim full coverage.
  The approved entry restriction below still requires actual eligibility evidence.
- A Job cannot stop arbitrary Python code from creating another process.
  `seal` means existing application producers have stopped and the launch owner
  rejects further launches; it is not a new operating-system guarantee.
  The final query must occur after cleanup, not merely after calling `seal`.

### Independent R0 cleanup repair

Restore the existing cleanup contract before the new ownership API work:
failed child observation blocks resource-dependent callbacks, but independently
owned finalizers still run. A shared resource reader runs again after callbacks,
database/logging cleanup and finalizers; late resources or failed final observation
force exit 3. An empty later observation cannot erase the original failure.
The observer remains read-only and still uses the existing unqualified discovery
backend. This repair is not kernel ownership, producer seal or Windows qualification.
New supplemental tests are in `ai_host/tests/test_exit_cleanup_resource_gates.py`;
no frozen SUMMARY/embedding/AIB assertion changes. The first red run had eight
expected failures and three passes; focused final checks have 26 passes, including
14 cleanup guards and 12 existing discovery guards. Evidence is local under
`C:\Users\lsheng2\.copilot\session-state\b61db720-d372-472f-aafe-8560db8fe177\files\windows-p0-1823`.
No native child workload or qualification budget was consumed by these pure checks.

## Selected design

### Nonredirecting Windows host profile amendment

The N6 follow-up found a source-level composition conflict: the venv redirector
adds a kill-on-close/silent-breakaway Job, while the host's nested no-breakaway
Job prevents descendant breakaway. Actual historical child termination remains
unproven; this finding does not reclassify the failed receipt.

The delegated correction selects a new private standard CPython 3.13.10
`venv --symlinks --without-pip` environment, used only through an explicit
command-line `python -I <direct-entry>`. No Explorer launch, activation/PATH
selection, redirector fallback, privilege change or installed-launcher patch is
supported. Standard-library copy fallback is rejected before executing the
candidate. Executable/DLL links must resolve to the already pinned base files;
all 144 package versions and 178 runtime files must remain identical.

Host admission additionally requires the canonical executable to be the native
process image, the observed environment root to match the bound `pyvenv.cfg`
parent, and the observed base root to match the bound interpreter image parent.
These checks do not prove ancestor neutrality. Qualification still assumes the
declared trusted creator and reviewed Job chain; an arbitrary ambient supervisor
cannot inherit qualification merely by invoking the same binary.

The external membership oracle supports two exact role shapes: disjoint
creator/actor sets, or identical sets with identical bound image descriptors.
Partial overlap is rejected. In the identical case each PID is its own role
pair; helper allowance remains one per root, not two per label. Original
fresh nonces, inner membership, late refusal and operation deadlines remain.

First implement/pure-check the restriction and construct the candidate offline.
Only a separate reviewed first-process preflight can establish actual image,
prefix/base-prefix, argv and creation/actor identity. Old N1-N5 receipts are not
new-profile qualification. The existing native/cleanup/cumulative ceilings,
independent review, historical dispositions and human checkpoint remain gates.
The creator-established boundary alternative is deferred because it needs a
new production authority-transport bootstrap outside the selected direct entry.

### Shared primitive and public edge

Implement the neutral ownership contract inside framework-free
`service_lifecycle_engine`, exported only from its package root.
Add exactly `ai_host -> service_lifecycle_engine` to the boundary map.
Do not permit imports from private implementation modules or add exceptions.
Scripts already have composition access. AIB remains a consumer of its existing
host lifecycle, with no new process manager or SDK contract.

Proposed public API (names to freeze with the remaining executable acceptance contract):

| API | Authority and lifetime |
| --- | --- |
| `WorkloadScope` | External owner bound to one declared platform profile and a private kernel/manager boundary. No plugin registry or PID-adoption constructor. |
| `scope.launch(LaunchSpec)` | Launch one root inside that boundary before target execution; return `OwnedRoot`. Spec contains argv, cwd, bounded environment and stdio policy, not native flags. |
| `OwnedRoot.poll()` / `wait(deadline)` | Observe the original creation capability or manager invocation; return a tagged native exit result, not an assumed Windows status integer. |
| `OwnedRoot.request_stop(reason, *, deadline)` | Use the owned application stop protocol or a valid native/manager capability; never check a PID and then call `os.kill`. |
| `scope.seal()` | Irreversibly rejects additional launches by this scope. |
| `scope.snapshot()` | Returns a typed `ProcessScopeSnapshot`; incomplete queries are `unknown`, never empty. |
| `scope.abort(reason, *, deadline)` | Request emergency cleanup of this owned boundary and return its actual outcome; do not promise a requested process exit code. |
| `scope.close()` | Release local capabilities, not certify cleanup. Adapter-specific last-close or manager-death recovery must be separately recorded. |
| `HostObservationScope.enter(entry_proof)` | Obtain read-only observation of a proven host entry scope; no arbitrary PID/cgroup-path input, launch or termination authority. |
| `host_scope.snapshot()` / `close()` | Observe members excluding the known live self; close never kills self or members. No abort/terminate method. |

`ProcessScopeSnapshot` is a frozen slotted dataclass with `state`
(`complete-empty`, `complete-nonempty`, `unknown`), audit member PIDs,
query errors and completeness. Scope identity, role, coverage interval and
query phase accompany receipts. `complete-empty` means no members for external
workload observation, but no descendants beyond the verified live self for a
host observation. These are not interchangeable claims.
Native exits retain code/signal/manager-result distinctions; abort records
reason, request, observed effect and cleanup completion independently.
Do not expose raw native handles as general-purpose application control authority.
Keep external and host role types separate; do not implement a `kill=False`
switch that can accidentally become `kill=True` in the production consumer.

Only adapter composition receives Windows console/group flags or systemd unit
properties. Removing those parameters from the public API does not authorize
changing existing Windows signal/stdio behavior. No bare-process-group fallback.

### Windows adapter: selected creation and observation

Select native `CreateProcessW` with `STARTUPINFOEXW` and
`PROC_THREAD_ATTRIBUTE_JOB_LIST`. Explicitly manage attribute storage and handle
lifetimes; do not assume Python's `STARTUPINFO.lpAttributeList` accepts Job lists.
Use an explicit inherited-handle allowlist for requested stdio. Job control
handles are non-inheritable. Preserve each caller's cwd, environment, console,
group and stdio behavior. No Git launcher changes.

No ordinary-Popen-then-assign, suspended fallback, breakaway, quota changes,
global discovery, per-member OpenProcess, or PID-based emergency termination.
Unsupported creation/nesting fails before target execution.
For external scopes set kill-on-last-close; production observation scopes do
not set it and never invoke TerminateJobObject.

Use complete bounded Job accounting/member-list queries, including nested
members. Retry a changing/insufficient buffer at most three times within the
existing caller deadline; otherwise return unknown. Cross-check reported list
completeness and active membership. Do not wait on the Job handle to infer zero,
and do not add IOCP as a second source of truth.

External normal success requires the original root handle to report exit 0,
sealed launch admission, complete zero membership, successful frozen tests,
no observation errors and no emergency cleanup.

### Deferred Linux constraints, not an implementation package

The review's systemd/cgroup v2 direction is retained only as a future design
constraint. A pidfd alone cannot prove descendants; process groups cannot replace
containment. Closing a cgroup fd is not cleanup, live self prevents whole-subtree
emptiness, and manager cleanup cannot erase a leak. A future profile needs its
own runner, entry/visibility proof, independent recovery owner, exact native
tests and budget. No systemd adapter, units, clone3 code or Docker/provider
portability changes are part of the present Windows packet.

### Production entry and producer seal (Windows packet)

Entry-profile choice is approved by the owner's 2026-12-03 19:37 instruction.
The selected `pyvenv.cfg` excludes system site packages; the inspected
`pywin32.pth` imports `win32/lib/pywin32_bootstrap.py`, whose visible body locates
the `pywin32_system32` namespace and adds a DLL directory. This source inspection
does not prove absence of arbitrary pre-entry execution or qualify native DLLs.
Ordinary Python startup permits environment/user-site customization before
`manage.py`; current callback capture cannot retroactively establish that interval.
No actual pre-entry leak is claimed from that fact.

Selected first supported profile: the selected interpreter with
`python -I manage.py serve`, a bound/audited site bootstrap and entry prelude,
and explicit project-path insertion in `manage.py`. `-I` alone is insufficient:
it does not disable site `.pth` execution. Unknown bootstrap or late invocation
must fail before listener/runtime activation. Existing qualified fixture commands
already use `-I`, but that does not authorize changing the production launcher.
The owner selected this restricted entry, not a new launcher. Remove ordinary
serve-start fallback when implementing it; do not retain a compatibility switch.
This supersedes the unanswered entry question recorded at `4190060`.
It does not qualify bootstrap/native behavior or authorize publication,
existing-service restart, migration or changes to business deadlines.
No product entry implementation or actual admitted bootstrap manifest is included
in this contract/oracle packet.

#### Entry policy and wiring freeze

The supplemental `ownership-entry-feature-list.json` binds 32 pending
entry-policy/wiring cases. The 14 unchanged R0 cleanup cases remain supplemental
regression evidence, not frozen ownership oracles: they currently patch
`living_children`. During M2, rebind their observation seam to the host scope,
preserving unknown-callback refusal, independent finalizer cleanup, late-resource
failure and retained-error assertions. Do not retain a scanner shim to satisfy them.
This entry manifest does not alter
the frozen SUMMARY/embedding/AIB feature lists and is not another execution ledger.
`tasks.md` remains the sole execution frontier. Fingerprints are retained in
`evidence/windows-entry-oracle-freeze.json`; subsequent implementation may remove
expected-failure markers, not relax these assertions.

The admission owner is the internal `ai_host.entry_admission` module.
`admit_current_entry(entry_file)` returns the original read-only host observer,
or raises `EntryAdmissionError` carrying a stable `code`.
It accepts no caller-supplied profile, facts, PID, receipt or `no_children` flag.
The `manage.py` sequence is project-path insertion, callback capture, entry
admission, then Django dispatch. Refusal exits 3 before dispatch; other management
commands do not allocate a host observation scope. Original command arguments,
including deadlines, pass unchanged. No extra command/launcher is introduced.

Its three internal IO seams are `_read_entry_profile(entry_file)`,
`_read_current_entry_facts(entry_file)` and `_enter_host_observer(verified_entry)`.
The first reads a separately admitted immutable profile, never learns one from
the current machine. The second observes startup inputs and provenance; the third
is the native observation boundary. `_admitted_entry` retains the one admission.
These are narrow test seams, not SDK/public library APIs or a provider framework.

The version-1 policy envelope is fixed by `entry_admission_support.py`: profile
identity, Windows platform, interpreter version/image digest, exact bootstrap
input map and entry source map. Observations include the isolation properties,
complete bootstrap evidence, customization modules, actual/original entry and
invocation/phase facts. The support file's repeated-digit hashes are explicitly
synthetic; its three bootstrap rows are NOT the installed profile's full inventory.
The real collector must bind all executed bootstrap inputs, including relevant
loader/bytecode/native artifacts, or report unknown. Caller assertions or mere
module presence cannot establish freshness. A matching policy decision alone is
not a creation capability or native qualification.

| Refusal code | Condition |
| --- | --- |
| `entry_not_isolated` | Any required isolation property is absent. |
| `entry_profile_unavailable` / `entry_profile_invalid` | Profile missing/unreadable or unsupported/malformed; no generated default. |
| `entry_profile_mismatch` | Interpreter, bootstrap inventory or entry binding differs. |
| `entry_bootstrap_unknown` | Incomplete/unreadable observation or unapproved customization. |
| `entry_not_fresh` / `entry_not_direct` | Late phase, embedding or different original invocation. |
| `entry_identity_changed` | A different entry attempts to reuse the existing admission. |
| `entry_observation_failed` | Native admission fails; preserve local cause, no fallback. |

The fixtures replace only IO/native boundaries and guard against process launch
or native exit. Their results prove policy/wiring behavior only. The actual
bootstrap collector, Job coverage, role separation, producer seal and P2 N5/N6
native witnesses still require their own implementation and qualification.
No `OWN-13` parent or whole `OWN-10/11` is closed by this entry-policy freeze.

Retain `manage.py serve` and the existing single-process composition.
Windows early self-admission remains conditional on a qualified
fresh-interpreter entry:

- Capture callback registration first, then establish the host Job before
  Django, app/provider/runtime imports or application child creation.
- Audit and bind the selected interpreter bootstrap, site extensions, entry
  script and its prelude. The selected private environment currently has
  `pywin32.pth`; its mere presence or dependency version list is not proof of
  safe bootstrap. Unknown startup customization is an ineligible entry.
- Entry proof is minted at the approved bootstrap, not by a public
  `no_children=True` assertion or a later `collect_exit_inventory` call.
  Repeated capture reuses the same scope; arbitrary late/embedded invocation
  cannot mint coverage for earlier resources.
- Missing/ineligible entry proof or failed self-admission refuses host startup
  before listener/runtime activation. No late scope creation or global scan
  fallback. The direct public `call_command("serve")` embedding path is not
  implicitly qualified.
- If a complete supported-entry precondition cannot be established, STOP this
  design before native qualification and propose a precise creation-bound
  launcher contract. Do not silently add a second process, require a different
  launcher, or narrow coverage under this approval.

The producer fence belongs to `ai_host`, not to the kernel adapter. Normal seal
follows `stop_owned_resources`, return from the runtime context and verified
runtime/project/HTTP stop results. A startup-failure path may seal only when its
started producers have proven rollback, or when no producers were started.
Unknown rollback is not sealed. No deadline is extended to acquire that proof.

Before cleanup, require complete resource observation for callbacks that depend
on resources being clear. Explicitly owned independent cleanups (for example
connections) still run and retain their errors.
After callbacks, finalizers and producer shutdown, query the platform scope and remaining
thread state again before writing the final cleanup verdict and `os._exit`.
A late child, incomplete query or unsealed producer means failure.
The observer itself never kills a production member.

## Minimal owned changes and consumer closure

| Owner | Files / action |
| --- | --- |
| Shared primitive | Neutral model/verdict/capability code and a narrow Windows-Job adapter in `service_lifecycle_engine`, package-root exports, pure tests. No Linux backend, generic plugin or platform engine rewrite. |
| Host | `exit_inventory.py`, `serve_exit.py`, `lifecycle.py`, `management/commands/serve.py`, `manage.py`; retire `exit_processes.py` discovery after all relevant callers migrate. |
| Native fixtures | `native_stream_support.py`, `test_serve_native_signal.py`, `test_failed_shutdown_recovery.py`; retain creation capabilities instead of re-discovering descendants. |
| Entry fixtures | `serve_test_entry.py`, `conformance_cli_entry.py`, failure/recovery/stream entry preludes, `windows_perf_entry.py`, `scripts/validation/project_full_stack_app_entry.py`; audit early-entry coverage before changing them. |
| Qualification | New controller using the public primitive; migrate `windows_host_process_identity.py` and `windows_host_process_cleanup.py` plus their actual launch-owner call sites. Serialized state/markers are audit evidence, not capabilities. Missing retained authority is unknown, not PID recovery. |
| Direct guards | `test_exit_process_scope.py`, `test_serve_exit_inventory.py`, `test_windows_performance_processes.py`, `test_windows_process_window_contract.py`, new ownership contract tests. |
| Documentation | Existing host architecture/operations references, `docs/development/reporting-delivery.md`, validation BKM, precise boundary-map edge and current spec delta. |

Discovery found additional entry and process-window consumers beyond the initial
review list; they are included above. Their exact launch-owner modifications must
be enumerated before M1 implementation, not discovered during qualification.
Read-only ambient performance classification must remain separate from control
authority; unrelated measurement functionality is not removed to make gates pass.
The existing JQL Node Job is a composition witness, not an implementation template
or permission to rewrite provider synchronization.

## Deferred Linux readiness findings

Read-only source assessment, not Linux execution or Windows blockers:

| Finding | Evidence and minimum disposition |
| --- | --- |
| No selected runner | This session is Windows; no authorized Linux target, manager scope or interpreter was supplied. No `.service` unit or active workflow runner was found in this checkout. Do not infer that no Linux host exists elsewhere. |
| Windows-only inventory | `ai_host/exit_processes.py` explicitly raises on non-Windows. New Linux ownership observation is required, not an empty-list shim. |
| Real startup import blocker | `serve._run_bound_server` calls `project_management.runtime.build_project_runtime`, which imports `run_factories -> access_factory -> jira_capture -> jql -> jql_process`. That module eagerly imports Win32 packages before the run factory can test RUN_UNAVAILABLE. `requirements.txt` excludes pywin32 on Linux. |
| Provider functionality | Merely moving Win32 imports behind a platform branch can unblock imports but cannot qualify real JQL execution. Preserve parser behavior, bounded IO/time/resource control and descendant ownership; no fake parser, disabled capture or successful unsupported result. |
| Stale container entry | `ops/docker/Dockerfile` uses multi-worker Gunicorn and `metrics.wsgi`, contrary to the single-process serve contract. It is not the first Linux profile. Do not rewrite or qualify Docker in this packet. |
| Platform-bound tests | `conformance_environment_cases.py` asserts Windows and Proactor; native fixtures use CTRL_BREAK and Windows console semantics. These frozen assertions stay unchanged. |

These findings are deferred together. Do not fix them during the Windows
ownership packet or require a Linux host to proceed. Any future Linux work
must independently qualify real startup/provider paths and dependencies;
merely making imports succeed or copying Windows receipts is insufficient.

## Acceptance contract to freeze before implementation

Keep existing SUMMARY/embedding/AIB feature lists and business assertions
unchanged. The owner-directed entry subset above is frozen separately; it does
not freeze the remaining shared/Windows ownership cases. Draft those executable
cases and obtain acceptance-owner approval of their committed bytes before M1.
This design approval does not silently authorize rewriting an existing oracle.
Old implementation-specific scan tests may be replaced only with an explicit
old requirement -> new test mapping, preserving resource safety requirements.

| ID | Common invariant | Windows binding (selected) | Linux mapping (deferred, not frozen) |
| --- | --- | --- | --- |
| OWN-01 | Discovery grants no lookup/control authority. | Foreign/protected/stale PID graph never reaches OpenProcess/terminate. | No procfs tree or cgroup-path discovery authorizes signal/migration. |
| OWN-02 | Failed owned observation is unknown, not empty. | Retained handle/Job query denial. | Owned cgroup/manager permission or visibility loss. |
| OWN-03 | Identifier reuse cannot transfer authority. | PID reuse and handle-to-control substitution. | PID reuse or replacement manager invocation/cgroup. |
| OWN-04 | Root exit does not lose descendant coverage. | Immediate root exit with live grandchild. | fork/setsid descendant survives root inside the same subtree. |
| OWN-05 | Cleanup does not erase a prior leak failure. | Job cleanup after root exit 0 with member. | Manager kill/automatic cleanup after root exit 0 with populated subtree. |
| OWN-06 | Admission failure prevents target execution. | Job-list failure leaves canary absent. | Manager pre-exec boundary failure leaves canary absent. |
| OWN-07 | Valid hierarchy is contained; escape cannot pass. | Nested Jobs and rejected breakaway. | Populated child cgroup and refused unauthorized migration/broker launch. |
| OWN-08 | Controller death has an independent recovery owner. | No inherited control handle; last-close cleanup. | Bound controller/workload units; manager performs bounded recovery, not fd close. |
| OWN-09 | Observer close cannot control production members. | No self termination or role interchange. | Closing observation fd neither kills self nor claims cleanup. |
| OWN-10 | Unknown or unsealed cannot enable dependent cleanup. | Common host logic plus native query witness. | Same logic; live self is not mistaken for an empty subtree. |
| OWN-11 | Final check follows cleanup/finalizers. | Late child appears in final Job check. | Late child or populated nested cgroup appears in final hierarchy check. |
| OWN-12 | Partial/changing evidence never means complete-empty. | Changing Job buffers; missing IOCP notifications. | Partial hierarchy/permission loss/event loss; bounded retry exhaustion. |
| OWN-13 | Entry coverage is proved, not asserted retrospectively. | Controlled -I plus bound bootstrap/direct prelude; late entry is ineligible. Entry-policy/wiring subset frozen; native coverage pending. | Post-exec cgroup migration or missing manager-entry proof is ineligible. |
| OWN-14 | Creator-held foreign sentinel survives cleanup. | Sentinel outside target Job. | Sentinel in a separate task-owned manager/cgroup scope. |

Freeze shared deterministic tests and the selected Windows native witnesses.
The Linux column is a future semantic mapping, not an executable-oracle freeze
or a dependency of Windows acceptance. Track platform status separately.
Keep existing Proactor/CTRL_BREAK/Windows assertions unchanged.

Two distinct invalid implementations must fail: graph-based authorization with
same-handle checking (OWN-01/03), and root-exit-only success (OWN-04/05).
Unknown-to-empty cleanup must independently fail OWN-02/10/11.

## Milestones, gates and approved execution budget

P0: the owner approved the neutral design, Windows entry/public-edge decisions and
bounded Windows packet below; still freeze executable shared/Windows OWN-01..14
with the acceptance owner before implementation. No Linux prerequisite.

M1: common capability/verdict, Windows Job adapter, pure negatives and new
controller. M2: production entry/seal/final-check, dependent Windows consumers
and current docs. Then Windows P2 short probes and P3 one qualification pass.
Each milestone has focused tests and a scoped green commit; none grants
publication, historical incident waiver or an unbudgeted retry.

The selected interpreter remains the isolated CPython3.13.10/private-runtime
environment recorded in the validation policy. No interpreter/package change.
Linux budget is NOT ALLOCATED and no native work is scheduled on Linux.

### Selected Windows budget (owner approved 2026-12-03 18:23)

Windows P2: at most six top-level synthetic probes, each 20 seconds plus 5 seconds
owned cleanup, total at most 3 minutes. Freeze these launch shapes before run:

| Probe | At most, excluding the existing supervisor | Main witness |
| --- | --- | --- |
| N1 | Two sequential roots and one foreign sentinel | Atomic admission/canary, normal exit, sentinel independence. |
| N2 | One root, one grandchild | Immediate root exit, surviving member and failed normal verdict. |
| N3 | One root, one nested worker | Outer/self/Node-style nesting and rejected breakaway. |
| N4 | One controller, one root, one grandchild | Controller death and non-inherited control handle; outer verifier retains its own safe cleanup capability. |
| N5 | One host root, one child | Observation close does not terminate either object. |
| N6 | One host root, one late child | Late entry refusal and post-cleanup final observation. |

Expected negative outcomes are explicit assertions; the first unexpected failure
stops the entire packet. API-error injection does not touch real protected
processes. If these launch shapes cannot cover the frozen contract, revise and
obtain approval before execution, not by adding probes.

Windows P3: one host-only job (existing 59-case scope, maximum 600 seconds) and one
non-host job (deduplicated union of previous reporting49 and embedding15,
maximum 2700 seconds). Freeze exact collected node IDs; selector counts are not
case counts. Do not claim the union is 64 until collection proves it.
Reuse diagnostics46 and AIB121/44 only with an explicit unchanged-dependency
argument. Shared ownership changes invalidate previous resource guarantees.

Approved Windows P2+P3 window: at most 60 minutes of accumulated native execution and
owned cleanup, with one monotonic receipt accounting for both phases. No reset
between jobs, no extra reruns, no full1100/1282 sweep.
The new 2700-second combined job ceiling is covered by this execution approval;
the original failed packet is not reopened. Business deadlines, 10-second reads,
host watchdogs and all frozen performance assertions remain unchanged.

Before native: pure/focused contract checks; nonzero size/whitespace/boundary
gates after fetch; isolated Django check for integration changes; exact collection,
source/interpreter/artifact fingerprints and safe cleanup proof.
Freeze inputs during every job. Do not enable asynchronous Python frame timers.
Unsupported admission, unexpected escape, unknown authority, cleanup failure or
any unexpected native failure stops immediately with the original receipt intact.

## Historical incident and closure authority

Technical repair cannot recover the original eight objects' ownership, actual
per-object termination outcomes or shared-host effects. The 29684 incident and
failure-time parent chain also remain unresolved. No present PID lookup is
authorized by this card.

Their disposition is separate from technical qualification. The owner's
2026-12-05T17:24:21+08:00 response accepted the seven-item recommendations below.
This accepts the scoped disposition, not new facts about the old events.
The first recommendation included an impact check. The owner authorized a
bounded retained-record investigation at17:55; its new evidence is recorded below.
That investigation is not a shared-host-owner attestation of no impact, and the
new application-identity lead must not inherit an uninformed risk waiver.
Human Checkpoint2, push/publication, real-data migration and archive remain
separate. New technical PASS does not itself close those gates.

### Owner-accepted historical disposition, 2026-12-05

This is a dated decision record, not another execution ledger.
Current completion remains in `tasks.md`; all original receipts stay unchanged.
The owner said: "接受你的建议，请继续" after the seven-item account at17:09.

| Item | Established facts and retained uncertainty | Accepted disposition and remaining condition |
| --- | --- | --- |
| H1: original eight objects | Old reporting had49 passing assertions/root0, but the scanner entered termination handling for PIDs80192/61196/77352/69912/89152/88308/87164/87256. The retained-record review now strongly correlates80192/PID+birth with Microsoft Copilot desktop; other identities, original chains and per-object action outcomes remain incomplete. | The bounded record check is complete, not a no-impact finding. Seek owner evidence of Copilot interruption/lost work around13:02-13:04 on December3 or informed acceptance of the disclosed uncertainty. Keep H1 open until that disposition; do not label all8 Copilot or claim actual termination. |
| H2: PID29684 | safe-host42 passed; recorded conhost identity query raised PermissionError. cleanup_actions was empty; later PID absence does not explain the earlier error. | Accept the missing historical exit proof and unknown cause. Preserve failed qualification; no old-PID lookup, retry or claim of harmless race/no residue. |
| H3: SrTasks/parent chain | v3-reporting stopped near938s on candidate32780/parent86152 query WinError5. PID reuse has recorded evidence, but the failure-time parent incarnation is missing. New SrTasks identity was not registered or terminated; two registered identities were confirmed terminated. | Accept unrecoverable failure-time chain uncertainty. Empty remaining means registered-set only, never global absence. Preserve the interrupted run; do not repair/reuse the old global scanner. |
| H4: Git A1-A4 | A1 cancel settlement, A2 fourth adoption prepare and A4 unknown-attempt guard lack distinct timeout/stdin/join attribution. A3 is pre-dispatch budget exhaustion with unknown time consumer. | Retain the earlier conditional owner acceptance. Link current selected qualification, negative guards and independent signoff as its technical prerequisites; do not relabel old causes or extend business deadlines. |
| H5: CPython frame reader | The recorded timer/frame-reader failure path and bounded3.13.10 defense are established; the original natural frame-lifetime mechanism is not uniquely attributed. | Keep natural-race RCA as a separate nonblocking follow-up. No ordinary asynchronous frame scan, dangerous replay or universal native-crash safety claim. |
| H6: B3 review execution boundary | Review expanded exact selectors and ran two unauthorized native cases. JUnit97.158s is not full CLI cost; fallback execution and complete-family cleanup were not captured. | Accept the recorded uncertainty as a distinct execution-discipline disposition, not a compliant qualification result or proof of no impact. Keep quarantined evidence, existing cumulative debit, exact selectors and read-only reviewers. |
| H7: subsequent failed qualification packets | N1-N6/profile/handshake/member assumptions and old host AllocConsole failures retain their own diagnostics, corrections and missing historical facts. | Retain all failed packets and approved corrections; no reset, retry-to-green or retroactive PASS. Emergency cleanup never becomes normal exit. |

The new packet's137 fresh cases, eight normal-empty original Jobs and independent
technical signoff are prospective evidence for sourceb1b60f7 only.
They do not supply the missing H1-H7 historical facts. Acceptance of H2-H7 is
not a statement that the old shared machine was unaffected.
No general permission to access privileged logs, scan current processes,
contact third parties or perform remediation is granted by this disposition.

### H1 retained-record check, 2026-12-05

The [review receipt](evidence/h1-retained-record-review.json) preserves the
bounded Application/System query scope and the precise WER identity correlation.
The query phase took378.2645574 seconds under the30-minute cap; no native run,
Security/Sysmon retry, process lookup, dump/chat read or service mutation occurred.
Microsoft Copilot desktop is distinct from GitHub Copilot CLI. The matched
noncritical JS report predates cleanup by about23 minutes, so it is not evidence
that cleanup caused that error. The report's session GUID encodes the same PID
and birth as the old receipt; this interpretation was cross-checked against a
separate retained event exposing explicit PID/start-time fields.
No application crash/hang or service-failure event was returned in the selected
cleanup window, but forced termination need not emit one. Specific temporary
attachments are gone; Crashpad report/attachment directories are empty.
Diagnostic base-table metadata has no retained events and excludes the live WAL;
it supplies no complete historical coverage. User-impact observations remain
unreported. Stop this investigation rather than expanding to unrelated records.

### Mounted qualification executable authority

The v2 failure exposed an authority split, not a missing Chrome installation.
The issuer bound one executable, while the fixture independently resolved a
channel under an isolated environment. Static integrity did not prove consumption.
Separately, nested unittest subTest handling defeated the outer fail-fast promise.

The 2026-12-05T20:08 owner request selects a narrow qualification-layer repair:

| Boundary | Authority and required proof |
| --- | --- |
| Packet -> launch plan | A tooling-owned adapter under scripts/validation consumes the existing chrome_executable and its bindings hash, validates the local file and constructs the actual LaunchSpec. No second executable selection or ambient environment copy. |
| Launch plan -> fixture | Explicit AUTHORING_UI_EVIDENCE_ROOT, AUTHORING_UI_CHROME_EXECUTABLE and AUTHORING_UI_CHROME_SHA256 travel together. Partial qualification context refuses instead of falling back to channel discovery. |
| Fixture -> Playwright | Before starting the driver, validate the absolute path and expected hash; pass executable_path without a competing channel in qualification mode. Ordinary nonqualification tests retain their existing channel behavior. |
| Launch -> cleanup | Delegate to the existing run_owned_job and original WorkloadScope. No new process manager, SLE public API, PID discovery, profile or business deadline. |
| Failure -> verdict | The first context exception propagates; exact JUnit and original Job verdict decide success. Markers are supplementary only. |
| Static -> native qualification | Cross-boundary fake-IO tests must execute packet -> actual LaunchSpec -> actual fixture -> fake launcher, including omitted/tampered binding negatives. They do not replace a newly approved native run. |

The adapter belongs to tooling, not the generic lifecycle engine or report domain.
The UI fixture consumes environment values without importing tooling internals.
This separates policy/configuration from reusable native control and avoids a
test-only production API or another launcher implementation.
The current private UI packet schema is2 and refuses schema1; the older failed
packet remains historical, not a compatibility path. Static plan materialization
uses the same builder as execution and must not create an output directory.
The separate v3 dispatcher draft calls this adapter instead of constructing another
LaunchSpec. Its source snapshot imports one consistent tooling package; original
base input/link bindings are checked against the fixed already-qualified manifest.
The issuer's code-delta allowlist excludes app/SLE/control changes, and the dispatcher
also requires byte-equal original Job control. No old-source ROOT is overwritten
to make a new-source validation pass. The latest failed UI debit and complete
emergency cleanup remain explicit, hash-bound predecessors.

Original v2 source, scripts, receipts and consumed grant remain immutable.
The pre-v3 cumulative debit was6542.926313000134/9000. Fixing code or producing a
new inactive candidate does not reactivate that grant, waive H1 or sign Checkpoint2.

The owner's21:39 continuation consumed one separate v3 grant. Its log proves
the executable pin reaches Chrome and first-failure stop works, but Chrome's
remote-debugging default-directory guard refuses before page access.
The preserved full CLI319.840505 advances the ledger to6862.766818000134.
Fresh Windows SHGetFolderPathW checks expose a second boundary defect:
the flat APPDATA/LOCALAPPDATA directories disagree with the User Shell Folders
expansion under the owned USERPROFILE. Both checks return0x80070003 before
the fix; creating and emitting USERPROFILE/AppData/{Roaming,Local} makes both
real queries resolve to the intended owned paths. This changes tooling layout,
not browser security policy, the original Job or a real user profile.
Public Chromium source explains why unknown default-directory classification
can deny debugging. Exact installed-version attribution and actual browser
recovery still require a new source-bound packet; the failed v3 stays stopped.

v4 subsequently proves Chrome/page startup and the first method, then fails an
empty-code click. A reviewed test-only caret condition in source1d59112 allows
v5 to complete heading/code/inline-code contexts, but its link context loses the
anchor after keyboard edits. v5 remains1PASS/1FAIL/4NOTRUN with emergency-empty,
not a normal qualification. Current cumulative use is7217.575709200134/9000.
Independent final review requires stopping packet iteration and observing
DOM/selection around link edits in a separately bounded diagnostic before
attributing a cause. No assertion weakening, v6, human waiver or merge follows.

The owner's22:48 diagnosis request and23:23 unattended technical delegation
permit a bounded investigation without manufacturing personal acceptance.
Two isolated-method observations pass, but differ from v5's preceding-test order;
that confounder prevents an observer-effect-only conclusion. An exact-order,
failure-only observation reproduces the failure with both DOM and PM document
containing only unmarked `1`. The missing anchor is a full-content edit outcome,
not evidence of a renderer merely stripping its tag.

The test's contract gap is an unchecked edit range after Ctrl+A/link formatting.
Use keyboard collapse and condition-based verification of the focused owning
editor, unchanged link text and intended in-link caret before typing or Delete.
Keep the final anchor/no-lookup/positive-control assertions intact. Do not add
sleeps, forced selection, runtime mark repair or a new production editor API.
Exact historical event ordering remains unmeasured; a new normal source-bound
six-node packet, not diagnostic success, decides whether the repair is qualified.

## Design sources (not native qualification)

- [Kernel cgroup v2 contract](https://docs.kernel.org/admin-guide/cgroup-v2.html):
  fork inheritance, non-recursive/unstable PID lists, hierarchical populated and
  explicit cgroup.kill behavior.
- [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html):
  Type=exec and ExitType=cgroup; the latter was added in version 250.
- [systemd.kill](https://www.freedesktop.org/software/systemd/man/latest/systemd.kill.html):
  control-group stop, TimeoutStopSec and escalation are manager interventions.
- [systemd.unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html):
  BindsTo plus After couples workload lifetime to a live controller service.

Linux success cannot qualify Windows, resolve old process incidents or close
the whole topic. Unsupported profiles remain explicitly NOT QUALIFIED.

Docs impact: architecture, operations and public API/reference after
implementation. P0 changes proposed design and status only; do not rewrite
current behavior docs as if the candidate were implemented.
