# Ordinary Serve Recovery: Proposed Contract Amendment

Status: revised under owner D1-D6 received on 2026-12-07 at 09:18:53.475 +08:00.
G1 commit `1056548` was approved at 2026-12-07 10:27:55.550 +08:00.
The ordinary entry and D2 forward removals are implemented; runtime evidence is
reported separately and is still required before G2.
Execution authority remains `tasks.md`. This is not a second task ledger.
Docs impact after approval: product startup, shutdown, validation and merge guidance.

## Goal And Evidence

Restore the ordinary Windows `python manage.py serve` product entry without
requiring a qualification-only profile, isolated Python invocation or source-path
signature. Preserve actual resource-failure handling and StopFile semantics.

At `cd2d14f`, `manage.py` calls `prepare_console_entry` before Django dispatch.
`HostObservationScope.enter` requires `ops/entry/windows-isolated-serve-v1.json`;
that file is absent from the ordinary worktree. Failure becomes exit 3. The standard
launcher still supplies ordinary `manage.py serve`, not an issued candidate entry.
Exit inventory also depends on the cached observer, so bypassing just the entry
call would leave shutdown broken. This is source/control-flow evidence, not a real
server smoke result.

The standard detached launcher uses `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW`.
Consequently ordinary StopFile startup must not acquire a private console or depend
on restoring console interrupt handlers. Interactive ordinary startup retains the
interpreter's normal signal behavior; qualification signal-control witnesses remain
a separate validation concern.

## Proposed Minimal Runtime Change

Keep the existing current-process observer, retained query handle, producer seal,
exit inventory and StopFile flow. Do not add an owner daemon, transport, supervisor,
configuration mode, compatibility fallback or another process registry.

1. `HostObservationScope.enter(entry_file)` establishes read-only observation of
   the current process without reading qualification profiles or bootstrap facts.
   The path remains an application-entry identity label for the existing cache,
   not authority over a PID and not a source hash requirement. Actual self-Job
   acquisition errors still fail startup and preserve cleanup failure.
2. Ordinary `manage.py serve` installs capture, obtains that cached observer, then
   dispatches unchanged business arguments. It no longer calls a console-control
   preparation routine. This must be one ordinary startup path, not a fallback
   selected after strict-profile admission fails.
3. Keep native observation failure, unknown resource state, live owned members,
   unsealed producers and retained earlier failure distinct from clean shutdown.
   No global process discovery, PID-based cleanup or invented empty observation.
4. Qualification entry scripts that intentionally exercise console control must
   perform their explicitly owned console preparation in validation code. Their
   previous results remain tied to old immutable inputs; changed scripts need
   applicable new evidence, not automatic carry.

The observer has no kill-on-close and no terminate/launch authority. Coverage starts
when the current process is assigned to the Job. We explicitly abandon the claim
that this proves interpreter-birth/bootstrap completeness or absence of unrelated
or pre-entry processes. Such completeness is not replaced by a weaker hash check.
Testing capable of controlling arbitrary PIDs must be isolated separately.

## Supersession And Scope

If approved, this amends the product-entry requirement described in
`process-ownership-decision.md`, `ownership-entry-feature-list.json`,
`ownership-entry-bridge-proposal-feature-list.json`,
`ownership-direct-profile-feature-list.json`,
`ownership-qualification-entry-feature-list.json` and their source-linked entry
oracles. During preparation those frozen artifacts remain untouched and still
describe the current implementation. The new pending delta is not simultaneously
active. Implementation must inventory exact affected selectors before retiring
superseded assertions and update current reader docs in the same wave.

### Exact Existing-Oracle Disposition Proposed For CP1

All selector references below mean the exact lists in the named manifests at
`cd2d14f`; no current manifest or test has been edited. Retiring a product-entry
requirement is not converting its old failure into a pass.

| Manifest / feature | Proposed disposition |
| --- | --- |
| ownership-entry / OWN-13.PROFILE | Retire all 21 product-profile/isolation/bootstrap refusal selectors; replace their product gate with ORDINARY-SERVE-1/2. Keep old candidate receipts unchanged. |
| ownership-entry / OWN-13.ORIGIN | Retire the three parameters of `test_late_or_embedded_calls_cannot_mint_entry_coverage`; preserve caller-argument rejection, original-cache reuse and different-entry cache refusal. No retrospective coverage claim replaces them. |
| ownership-entry / OWN-13.WIRING | Preserve all five safety/argument/cwd/non-serve behaviors. Rebind setup away from signed-profile prerequisites; native failure remains terminal. |
| ownership-entry-bridge / OWN-ENTRY-ATOMIC | Retire `test_policy_location_is_bound_to_library_deployment_not_request_or_cwd`, `test_enter_verifies_actual_entry_before_single_native_admission`, `test_direct_late_entry_is_refused_even_for_a_listed_path`, and `test_factory_does_not_trust_an_earlier_application_eligibility_check`. Preserve its remaining five selectors: malformed caller evidence, direct reentry and native failure. |
| ownership-direct-profile / OWN-DIRECT.IMAGE | Retire both parameters as product admission requirements; interpreter redirector identity is no longer a product bootstrap gate. |
| ownership-direct-profile / OWN-DIRECT.ROOTS | Keep both raw fact-collector guards as qualification/diagnostic behavior only if their collector remains used there; they cannot block ordinary product admission. |
| ownership-direct-profile / OWN-DIRECT.IDENTITY | Preserve all five creator/actor membership classifiers. This amendment does not change workload creation identity or membership authority. |
| ownership-qualification-entry / OWN-QUAL-ENTRY | Retain the eleven validation-entry ordering/refusal behaviors, with console restoration owned explicitly by validation setup rather than product startup. Rebind impacted setup and diagnostics; do not rerun or relabel old native packets. |
| ownership-host-control / OWN-CONSOLE-RESTORE | Preserve all three explicit current-process console primitive guards; no implicit invocation by ordinary StopFile startup. |
| ownership-host-control / OWN-HOST-CONSOLE | Retire `test_admitted_serve_restores_before_django_without_rewriting_arguments` and `test_restore_failure_keeps_native_cause_and_refuses_django` as product requirements. Preserve both `test_nonserve_or_refused_entry_never_changes_console` parameters; ORDINARY-SERVE-1 supplies the ordinary-start no-console requirement. |
| ownership-native-proposal / OWN-N1..5 | Preserve their scoped workload/observer claims and raw historical results; new-candidate applicability still needs dependency review. No new native run is authorized here. |
| ownership-native-proposal / OWN-N6 | Supersede the late-entry-refusal part of `test_n6_late_child_refusal_cannot_backdate_parent_final_observation`. Preserve the parent-final-resource/sticky-failure invariant; an old N6 pass cannot prove the amended entry. Any replacement native witness requires isolated-environment approval. |

The six manifests above enumerate 74 existing selectors. Additional directly
affected nonmanifest guards are classified by exact function (all its parameters):

- `test_host_entry_policy.py`: retire `test_strict_evidence_before_native`,
  `test_primary_read_failure_mapping`, `test_malformed_envelope_refused` and
  `test_late_refusal_is_repeatable` as product requirements. Preserve
  `test_failed_native_attempt_is_consumed_even_on_interrupt`. Its profile-reader
  tests `test_no_issued_profile_is_fail_closed` and
  `test_duplicate_primary_fields_are_malformed_not_last_value_wins` belong only to
  a retained validation profile reader, not ordinary startup; remove them together
  with that reader if it has no remaining validation consumer.
- `test_entry_original_frame.py`: retire both parameters of
  `test_foreign_original_entry_cannot_be_rebound_by_chdir_and_exec` as product
  admission proof. Preserve `test_raw_observation_retains_foreign_outer_main_frame`
  as raw diagnostic behavior and `test_direct_entry_preserves_legal_same_script_frames`
  as legal-entry behavior, without treating either as bootstrap certification.

Do not delete a whole mixed-purpose file merely because one feature is retired.

Spec amendments are likewise bounded:

- `specs/windows-host-entry/spec.md`: replace controlled-isolated startup,
  bootstrap evidence, nonredirecting interpreter and retrospective-entry refusal
  requirements with ordinary current-process observation. Preserve project-root
  resolution, non-serve behavior, cached identity, terminal native failure and
  uncertainty-preserving cleanup.
- `specs/host-entry-verifier/spec.md`: replace the fixed-policy/facts-before-Job
  portion of its one-shot factory requirement; preserve typed requests, no caller
  process authority, single native acquisition and original error cause.
- `specs/owned-workload-capabilities/spec.md`: withdraw automatic product console
  restoration, not the explicit console primitive or validation role.
- The host-owned-exit late-entry scenario must no longer claim interpreter-origin
  certification; actual coverage interval and parent final-resource failure remain.

The bridge manifest currently names `openspec/specs/host-entry-verifier/spec.md`,
which is absent; the existing source is this change's
`specs/host-entry-verifier/spec.md`. Correct that reference as part of the approved
amendment, rather than treating a nonexistent main spec as evidence.

Expected runtime owners are `manage.py`, `ai_host/entry_admission.py`,
`service_lifecycle_engine/_host_observer.py` and `_host_entry.py`; reuse `_host_job.py`
without redesigning its native ownership. The real exit coordinator is
`ai_host/exit_inventory.py` plus `serve_exit.py`, not a mocked exit success.

Known direct console-preparation consumers are `manage.py`,
`ai_host/tests/serve_test_entry.py`, `ai_host/tests/conformance_cli_entry.py`, and
generated test code in `test_serve_exit_inventory.py`. These must be assessed
together; deleting the product helper without updating them is not recovery.
Entry-factory tests and qualification payloads also reference the old public
entry contract and must be explicitly classified rather than silently skipped.

Owner/host/wire at `cd2d14f` is preserved by the local annotated tag
`archive/owner-core-cd2d14f`. D2 authorizes its forward removal after G1, not a
consumer migration. Keep ControlSession and its private-console/Job scaffolding:
they protect actual serve regression tests. Do not turn unused owner features
into prerequisites for fixing ordinary startup.

### D2 Dependency Disposition

| Module or group | Decision after G1 | Consumer evidence |
| --- | --- | --- |
| `_hosted_owner` | Remove | Package exports, owner host/client and owner-only tests; no product launcher consumer. |
| `_owner_client` | Remove | Package export and owner client protocol tests. |
| `_owner_host` | Remove | Package export and synthetic owner lifetime/server tests. |
| `_owner_host_identity` | Remove | Used only by `_owner_host` and `_owner_client`. |
| `_owner_host_values` | Remove | Used only by owner identity/client/server/auth values. |
| `_owner_policy_values` | Remove | Used only by the removed owner policy/wire family and its tests. |
| `_owner_wire_auth` | Remove | Used by removed owner client/server. |
| `_owner_wire_codec` | Remove | Used by removed owner client/server/auth/identity and package exports. |
| `_owner_wire_server` | Remove | Used by removed host/client and wire-only tests. |
| `_entry_facts` | Remove | `_host_entry` profile path and obsolete observation-candidate collector. |
| `_entry_native`, `_entry_runtime` | Remove | Bootstrap fact collection and its dedicated tests. |
| `_host_entry` | Keep, simplify | `HostObservationScope.enter` still needs Windows-only, one-shot acquisition and failure mapping; remove profile/bootstrap portions. |
| `_host_job`, `_host_observer` | Keep | Ordinary host observation and exit inventory; query-only, no kill-on-close. |
| `_control_session`, `_control_state`, `_owned_console` | Keep | `ai_host/tests/conftest.py` -> `owned_console_session.py` -> `ControlSession.open`, used by native serve signal/stream/disconnect/process tests. |
| `_ownership`, `_windows_job*` | Keep | WorkloadScope/OwnedRoot retained handles and Job containment used by those fixtures and validation controllers. |
| `_owned_cleanup`, `_owned_creation`, `_owned_values`, `_owned_win32` | Keep | Shared implementation of the retained observer, workload and console primitives. |
| `scripts/validation/host_observation_candidate.py` | Remove with exclusive tests | Its collector constant names removed `_entry_facts.py`; it serves the retired profile-construction path. |
| `scripts/validation/owned_qualification_job.py`, `owned_workload_wait.py` | Keep | Generic retained-Job execution/settlement, usable without old packet READY/activation bureaucracy. |

Remove matching package exports and tests/helpers exclusive to the removed owner
or bootstrap code. Preserve mixed-purpose safety tests by rehoming retained
assertions where needed. Do not delete by a broad `owner` filename match.
The earlier conditional retention of raw bootstrap collectors above is superseded
by this D2 decision; their exclusive profile-reader tests retire with them.

Mark all six old entry manifests deferred/superseded and bind their historical
selectors to the archive tag. Exclude them from current merge `compute_done`
invocations, not from history. The owner-only manifests are
`owner-wire-feature-list.json`, `owner-policy-feature-list.json` and
`owner-host-lifetime-feature-list.json`: preserve them as deferred archive-tag
references and exclude all three from current merge `compute_done` calculations.
Their deleted test modules resolve only at `archive/owner-core-cd2d14f`.
Retained behaviors still run through the current
L0/L1 selector inventory, rather than pretending those mixed old manifests remain
applicable. Do not change old evidence files.

## Executable Examples And Their Limits

`ordinary-serve-feature-list.json` defines six behavior groups:

| ID | Example | Current evidence role |
| --- | --- | --- |
| ORDINARY-SERVE-1 | Actual manage control flow reaches dispatch without profile/console control, preserving args and capture-before-observer ordering | Pending pure regression |
| ORDINARY-SERVE-2 | Working-tree and relocated entry identities need no profile; repeated acquisition reuses the original query scope | Pending pure regression |
| ORDINARY-SERVE-3 | Real factory logic sees modeled Job assignment denial and refuses before dispatch while releasing acquired handles | Pending pure regression |
| ORDINARY-SERVE-4 | Existing unknown/clean/sticky-failure exit behavior is preserved | Unchanged exit oracles, not new native evidence |
| ORDINARY-SERVE-5 | Native refusal names the API and original Win32 error | Strict pending regression |
| ORDINARY-SERVE-6 | Non-Windows startup clearly refuses before acquisition | Strict pending regression |

The new tests retain the real manage function, entry facade and observer factory.
Only raw kernel IO and Django dispatch are modeled; no profile/facts success is
injected. The test interpreter itself is still launched with the approved `-I -B`
runner. Therefore these tests do not prove an actual non-isolated interpreter,
server startup, StopFile shutdown or relocation-sensitive native operation.

## Required Real Product Witness Before Merge

D3 authorizes this L1 witness on the local host after G1 implementation; a VM is
not required. It remains a real runtime gate, not replaced by pure test completion.

1. Export the candidate with `git archive`. Check only for `.env` existence in
   the export and every ancestor; refuse before imports if any exists. Never read
   its contents. Preserve the source SHA and full command in the receipt.
2. Use `D:\AIGC\d12-1202\venv-r2\Scripts\python.exe` (CPython 3.13.7, runtime
   `0.1.1.dev12`), matching main and candidate artifact pins. Private dev13 is not
   a substitute. Do not alter the shared interpreter or its packages.
3. Construct a whitelist environment, not a shell copy: SystemRoot, private
   TEMP/TMP, minimal PATH, a synthetic SECRET_KEY, `METRICS_STATE_DIR`,
   `METRICS_SQLITE_DATABASE_PATH`, empty model settings and disabled live sync.
   Use `PYTHONDONTWRITEBYTECODE=1` to avoid writing shared interpreter caches.
   No credentials, real provider/model requests or real user data.
4. Within the contained harness below, run migrations against temporary SQLite.
   Probe the existing homepage `GET /`
   for HTTP 200, as existing serve-process tests do; do not invent a health route.
   Keep BasicAuth unconfigured in this loopback-only synthetic environment.
5. A short-lived repository harness joins its own kill-on-close Job before launching
   the ordinary child with `CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW`.
   Child argv is the Django services.json command with the dev12 interpreter,
   temporary workspace, leased loopback port and unique StopFile; no `-I` or
   test-only replacement entry. No Grafana process is involved.
6. Write StopFile, preserve existing startup/stop deadlines, require child exit 0,
   clean original exit/resource reports and no unexpected members in the harness
   Job. The harness itself may remain a member until its normal process exit.
7. Reuse repository `run_owned_job` as the external retained-Job watchdog where
   appropriate. WorkloadScope cannot adopt the harness's current process; the
   harness's self-Job setup therefore uses only minimal validation-local Win32 code.
   Do not add a product adoption API. Keep the self-Job handle until process teardown
   rather than killing the harness by explicitly closing its last handle early.
8. Timeout/failure cleanup uses only a held Job and remains FAIL. No launcher stop,
   taskkill, PID lookup or console event. Keep failures rather than retrying to green.

The repository runner must produce gate evidence. Any new harness/launcher belongs
to reviewed `scripts/validation` code, not an untracked session-only controller.
Manual Ctrl+C acceptance remains post-merge; it is not this automated witness.

## Isolation Feasibility Findings

Read-only discovery after preparation approval found Windows 11 Enterprise,
64-bit, version 10.0.26300. `HypervisorPresent=True` does not prove a usable VM host.
`Microsoft-Hyper-V-All` and `Containers-DisposableClientVM` both report
`InstallState=2` (disabled). WindowsSandbox.exe, the Hyper-V PowerShell module and
the vmms service were not found by the targeted checks.

Thus no ready Sandbox/Hyper-V environment is confirmed. D3/D4 replace the old
isolation-only requirement for L0/L1; that absence no longer blocks the local F1
witness. L2 remains prohibited here. Enabling features, rebooting, creating a VM
or using remote CI still requires separate authorization; none was attempted.

A Job around pytest controls its members; it does not prevent a test from opening
and terminating an unrelated PID outside that Job. Do not label that alone as the
equivalent of an isolated Windows guest. Guest isolation also depends on mounts,
credentials, network access and teardown ownership.

## Merge And Governance Amendment To Review

Approved D4 criteria are current changed-code L0/L1 regression evidence, the real
F1 witness, module boundaries, size, whitespace and isolated Django check. Select
from `git diff 419d377..<candidate>` after D2 removals, not historical aggregate
counts. Use the repository no-dotenv runner, separate host/nonhost processes and
the correct runtime lane; host tests retain file-backed SQLite.

Do not require unused owner native qualification or consumer/Grafana migration just
because an earlier plan included them. Conversely, do not waive actual changed
product consumers or safety failures to achieve an earlier merge.

The verified local bundle and archive tag preserve Git history. Session artifacts
are separate RETAIN inputs. G2 is required for push and main merge; removal requires
its own authorization plus completed retention and main-side handoff. No other
worktree or shared runtime may be modified.

## G1 Boundary And Stop Rules

Before G1, prepare the package and strict oracles only. After approval, implement
F1 and D2 forward removals, then run classified L0/L1 evidence within the G1 total
time ceiling. Do not create a new long-lived-service architecture.

D5 retires new native budget accounting and per-packet freeze/READY/activation.
Historical numbers remain untouched. The finite steps 3-4 time ceiling is derived
from the classified selector inventory and observed durations, and cannot be
extended by the executor. Three unsuccessful repairs of the same failure trigger
reconsideration. Ordinary source stability and reproducible receipts still apply.

H1 is closed by owner acceptance of unknown attribution, not by technical proof.
Other product acceptance, including manual Ctrl+C, remains open.

### Current Selector Projection And Finite Execution Cap

`convergence-test-inventory.json` defines the current-diff selectors, class,
interpreter and fixture lane. It contains 125 selector entries across 100 files,
with eight explicit deselections; it is not a historical pass-count target.
Repository-runner collection on released-dev12 produced this pre-D2 projection:

| Group | Safety | Selected nodes |
| --- | --- | --- |
| host-pure | L0 | 217 |
| host-owned-capture | L1 | 25 |
| host-private-console | L1 | 30 |
| nonhost-pure-product | L0 | 104 |
| nonhost-owned-product | L1 | 142 |
| nonhost-owned-browser | L1 | 18 |
| retained-primitives | L0 | 187 |
| validation-pure | L0 | 201 |
| validation-owned | L1 | 87 |

Total: 1,011 collected nodes, not passes. Reconcile the selected nodes against the
implemented D2 candidate; any changed selection must retain a reason and safety
classification. Mixed-file deselections use canonical pytest node IDs; replacing
their slashes with filesystem separators silently fails to deselect.

For host tests requesting `owned_control_session`, use an owned allocator actor
(`LaunchSpec.console_role="allocator"`) to run the repository runner. A directly
attached pytest process is not assumed able to allocate a private console.
Reuse `owned_qualification_job.run_owned_job` and held Job cleanup, without its
old administrative packet layers. All retained product groups use released-dev12;
private runtime checks remain explicitly outside this merge inventory.

Proposed hard ceiling for steps 3-4: **10,800 seconds of elapsed wall time** from
the first implementation action, including diagnosis, fixes, validation and
necessary evidence work. Record that start and resulting deadline once in tasks.
Planning allocation is 3,600 seconds for implementation/focused checks and
7,200 seconds for selected regression/F1 work; the total is not automatically
renewed at a phase boundary. F1 has a 900-second outer sub-cap including preparation,
without increasing any product startup/drain/stop deadline.

This is a stop ceiling, not a completion promise. Observed reference inputs are
21 pure serve checks in 1.440 seconds, 35 binding/lifecycle checks in 3.156 seconds
and nine completion checks in 6.818 seconds. Earlier owned native/browser receipts
include much larger process/setup costs; their full-CLI host/nonhost examples are
approximately 344/1,860 seconds and the mounted browser example approximately
189 seconds. These old lanes are timing references only, not new-candidate evidence.
The selected 302 L1 nodes and possible dev12-specific failures justify additional
headroom. Stop and report rather than extend the cap if it is exhausted.

Raw collection and timing references are retained in the current session artifacts
and must be included by RETAIN. G1 and G2 approval waiting are outside steps 3-4;
executor time within those steps is not silently excluded from the ceiling.

### Publication Scan Before G2

Origin is public. Before requesting G2, scan all new commit content in
`419d377..<candidate>` with local redacted credential tooling, recording tool
version, executable/config hashes, command, range and sanitized result.
The planned tool is Gitleaks with its `git` scan, `--log-opts` for that range,
`--redact` and a private report path; exact supported flags must be recorded from
the installed version rather than assumed. Gitleaks is not currently on PATH.
Provision it in a task-owned tools directory if needed, not in a shared Python
runtime. No code or report is uploaded to an external scanner.

Do not suppress real findings to get a green gate. A potential credential blocks
publication until classified without exposing its value. Forward deletion does
not erase old commit content; branch and archive-tag ancestry must be covered.
No history rewrite, push, tag publication or main merge is implied by a clean scan.
