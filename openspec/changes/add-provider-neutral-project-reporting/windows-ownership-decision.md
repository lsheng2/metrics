# Windows Ownership Decision Card

Status: proposed; architecture, entry contract, acceptance and native budget
approval required. This card is not an implementation or a qualification receipt.
Execution state remains exclusively in `tasks.md`.

## Evidence and disposition

Reviewed Dashboard `dc3cd377723e92ebfd0df2f139c69f8545d27fc9` and AIB
`095658a4a201ba3c0df3f669b96d2b45b4b10c88`.
The external review is
`C:\Users\lsheng2\.copilot\session-state\a6fe1830-25e2-40a6-a413-f8ed7bd6cfbc\files\windows-ownership-review-and-bounded-prompt.md`.

Accept the following findings:

1. `exit_processes.living_children` combines a past PPID snapshot with later
   process identities. Neither birth ordering nor a retained control handle
   proves the initial creation relationship.
2. The v3 supervisor admits that inferred relationship as control authority.
   It must not be repaired with another PID check or an AccessDenied exception.
3. `collect_exit_inventory` leaves `children=[]` after an observation error;
   `resources_clear` can then enable required callbacks. The retained error
   prevents final success, but does not prevent unsafe intermediate cleanup.
4. `explicit_exit` has no post-callback/finalizer resource check.
5. This is a Dashboard host/qualification boundary, not a reason to redesign AIB.

Qualify two parts of the recommendation:

- A self-admitted Job observes only the interval after admission. Do not call it
  birth-to-exit coverage or allow arbitrary late embedding to claim full coverage.
  Production entry eligibility below is an explicit approval item.
- A Job cannot stop arbitrary Python code from creating another process.
  `seal` means existing application producers have stopped and the launch owner
  rejects further launches; it is not a new operating-system guarantee.
  The final query must occur after cleanup, not merely after calling `seal`.

## Selected design

### Shared primitive and public edge

Implement the Windows capability inside framework-free
`service_lifecycle_engine`, exported only from its package root.
Add exactly `ai_host -> service_lifecycle_engine` to the boundary map.
Do not permit imports from private implementation modules or add exceptions.
Scripts already have composition access. AIB remains a consumer of its existing
host lifecycle, with no new process manager or SDK contract.

Proposed public API (names to freeze with the executable acceptance contract):

| API | Authority and lifetime |
| --- | --- |
| `WindowsWorkloadScope()` | Creates one unnamed external Job; controller stays outside. |
| `scope.launch(command, *, cwd, env, stdin, stdout, stderr, creationflags, startupinfo)` | Creates one root atomically in the Job, returns `CreatedProcess`; never adopts a PID. |
| `CreatedProcess.poll()` / `wait(timeout)` | Observe the process using the creation-returned handle; expose PID only for audit and existing console protocol. |
| `scope.seal()` | Irreversibly rejects additional launches by this scope. |
| `scope.snapshot()` | Returns a typed `ProcessScopeSnapshot`; incomplete queries are `unknown`, never empty. |
| `scope.abort(exit_code, *, deadline)` | Emergency cleanup through this Job only; cannot convert an earlier failure into success. |
| `scope.close()` | Releases owned handles; external kill-on-close is explicitly part of this role. |
| `WindowsHostObservationScope.enter(entry_proof)` | Self-admits current process at an approved early entry; no foreign PID input. |
| `host_scope.snapshot()` / `close()` | Observe members excluding the known live self; close never kills self or members. No abort/terminate method. |

`ProcessScopeSnapshot` is a frozen slotted dataclass with `state`
(`complete-empty`, `complete-nonempty`, `unknown`), audit member PIDs,
query errors and completeness. Scope identity and role accompany receipts.
Do not expose raw Job handles as general-purpose application control authority.
Keep external and host role types separate; do not implement a `kill=False`
switch that can accidentally become `kill=True` in the production consumer.

### Creation and observation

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

### Production entry and producer seal

Retain `manage.py serve` and the existing single-process composition. Prefer
early self-admission, but ONLY for a qualified fresh-interpreter entry:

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
After callbacks, finalizers and producer shutdown, query the Job and remaining
thread state again before writing the final cleanup verdict and `os._exit`.
A late child, incomplete query or unsealed producer means failure.
The observer itself never kills a production member.

## Minimal owned changes and consumer closure

| Owner | Files / action |
| --- | --- |
| Shared primitive | New focused Windows API/capability/model files in `service_lifecycle_engine`, package-root exports, pure tests. No generic platform engine rewrite. |
| Host | `exit_inventory.py`, `serve_exit.py`, `lifecycle.py`, `management/commands/serve.py`, `manage.py`; retire `exit_processes.py` discovery after all relevant callers migrate. |
| Native fixtures | `native_stream_support.py`, `test_serve_native_signal.py`, `test_failed_shutdown_recovery.py`; retain creation capabilities instead of re-discovering descendants. |
| Entry fixtures | `serve_test_entry.py`, `conformance_cli_entry.py`, failure/recovery/stream entry preludes, `windows_perf_entry.py`, `scripts/validation/project_full_stack_app_entry.py`; audit early-entry coverage before changing them. |
| Qualification | New controller using the public primitive; migrate `windows_host_process_identity.py` and `windows_host_process_cleanup.py` plus their actual launch-owner call sites. Serialized state/markers are audit evidence, not capabilities. Missing retained authority is unknown, not PID recovery. |
| Direct guards | `test_exit_process_scope.py`, `test_serve_exit_inventory.py`, `test_windows_performance_processes.py`, `test_windows_process_window_contract.py`, new ownership contract tests. |
| Documentation | Existing host architecture/operations references, `docs/development/reporting-delivery.md`, validation BKM, precise boundary-map edge, current spec delta. |

Discovery found additional entry and process-window consumers beyond the initial
review list; they are included above. Their exact launch-owner modifications must
be enumerated before M1 implementation, not discovered during qualification.
Read-only ambient performance classification must remain separate from control
authority; unrelated measurement functionality is not removed to make gates pass.
The existing JQL Node Job is a composition witness, not an implementation template
or permission to rewrite provider synchronization.

## Acceptance contract to freeze before implementation

Keep existing SUMMARY/embedding/AIB feature lists and business assertions
unchanged. Draft new executable ownership cases under the public boundary;
request acceptance-owner approval of their exact committed bytes before M1.
This design approval does not silently authorize rewriting an existing oracle.
Old implementation-specific scan tests may be replaced only with an explicit
old requirement -> new test mapping, preserving resource safety requirements.

| ID | Required observable negative / witness |
| --- | --- |
| OWN-01 | Foreign, protected and stale candidates cause no lookup or termination; global discovery is not called. |
| OWN-02 | Owned handle/Job query failure yields unknown and prevents normal success. |
| OWN-03 | Parent/child PID reuse and substitution before control cannot grant a different object authority. |
| OWN-04 | Root creates a grandchild and exits immediately; the Job still reports the descendant. |
| OWN-05 | Root exit 0 with a surviving member is failure, including after successful emergency cleanup. |
| OWN-06 | Admission failure leaves target canary unexecuted, with no uncontrolled fallback. |
| OWN-07 | Valid nested Jobs work; invalid nesting and breakaway cannot produce successful escape. |
| OWN-08 | Job control handle is not inherited; controller death causes the documented external cleanup. |
| OWN-09 | Closing production observation cannot kill self or children; roles cannot be interchanged. |
| OWN-10 | Unknown/incomplete observation or unsealed producers cannot enable resources-clear cleanup. |
| OWN-11 | A cleanup/finalizer-created child is detected by the final boundary check. |
| OWN-12 | Partial/changing member lists and absent notifications cannot mean empty; bounded exhaustion is unknown. |
| OWN-13 | Late entry/pre-entry resources cannot receive a full-coverage claim; unqualified entry is refused. |
| OWN-14 | A synthetic foreign sentinel, held by its creator and outside the target Job, survives target cleanup. |

Two distinct invalid implementations must fail: graph-based authorization with
same-handle checking (OWN-01/03), and root-exit-only success (OWN-04/05).
Unknown-to-empty cleanup must independently fail OWN-02/10/11.

## Milestones, gates and proposed new budget

P0: approve this decision/entry/public-edge/budget card; then freeze executable
OWN-01..14 with the acceptance owner. No application/native workload in P0.

M1: capability, atomic creation, role separation, pure negatives and new external
controller. M2: production entry/seal/final-check plus all dependent consumers
and current docs. Each milestone has focused tests and a scoped green commit;
neither is permission for publication or a native qualification retry.

P2: at most six top-level synthetic probes, each 20 seconds plus 5 seconds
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

P3: one host-only job (existing 59-case scope, maximum 600 seconds) and one
non-host job (deduplicated union of previous reporting49 and embedding15,
maximum 2700 seconds). Freeze exact collected node IDs; selector counts are not
case counts. Do not claim the union is 64 until collection proves it.
Reuse diagnostics46 and AIB121/44 only with an explicit unchanged-dependency
argument. Shared ownership changes invalidate previous resource guarantees.

New native P2+P3 window: at most 60 minutes of accumulated native execution and
owned cleanup, with one monotonic receipt accounting for both phases. No reset
between jobs, no extra reruns, no full1100/1282 sweep.
The proposed new 2700-second combined job ceiling requires explicit approval;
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

Their disposition remains a separate shared-host/release-owner decision:
authorized historical investigation, or explicit acceptance of the specifically
unknown facts and residual risk. The earlier four-Git-event decision does not
cover these incidents. This proposal does not request or assume that waiver.
Human acceptance, push/publication, real-data migration and archive remain
separate. New technical PASS would not itself close those gates.

Docs impact: architecture, operations and public API/reference after
implementation. P0 changes proposed design and status only; do not rewrite
current behavior docs as if the candidate were implemented.
