# Ordinary Serve Recovery: Proposed Contract Amendment

Status: preparation authorized on 2026-12-07 at 08:27:55 +08:00; implementation
checkpoint not yet approved. This document changes no active runtime behavior.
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

Owner/host/wire implementation at `cd2d14f` is retained but frozen for this stage.
It is not evidence that consumers need migration or a prerequisite for ordinary
startup recovery. Physical removal or relocation of that code is a separate
merge-scope decision after dependency review; no deletion is authorized here.

## Executable Examples And Their Limits

`ordinary-serve-feature-list.json` defines four behavior groups:

| ID | Example | Current evidence role |
| --- | --- | --- |
| ORDINARY-SERVE-1 | Actual manage control flow reaches dispatch without profile/console control, preserving args and capture-before-observer ordering | Pending pure regression |
| ORDINARY-SERVE-2 | Working-tree and relocated entry identities need no profile; repeated acquisition reuses the original query scope | Pending pure regression |
| ORDINARY-SERVE-3 | Real factory logic sees modeled Job assignment denial and refuses before dispatch while releasing acquired handles | Pending pure regression |
| ORDINARY-SERVE-4 | Existing unknown/clean/sticky-failure exit behavior is preserved | Unchanged exit oracles, not new native evidence |

The new tests retain the real manage function, entry facade and observer factory.
Only raw kernel IO and Django dispatch are modeled; no profile/facts success is
injected. The test interpreter itself is still launched with the approved `-I -B`
runner. Therefore these tests do not prove an actual non-isolated interpreter,
server startup, StopFile shutdown or relocation-sensitive native operation.

## Required Real Product Witness Before Merge

This witness is a blocking acceptance condition, not authorized execution now:

1. Use a disposable, exclusively owned Windows environment with no host-writeable
   project mount, credentials or real provider/model access. Supply isolated test
   configuration, temporary data, one leased loopback port and a unique StopFile.
   Its runtime must match the selected product artifact manifest; do not silently
   substitute the private qualification runtime for a release-pinned product run.
2. Run the actual ordinary `python manage.py serve` command, without `-I`, profile
   issuance or a test-only substitute entry. Preserve existing business deadlines.
3. Observe real readiness, then request stop through the actual StopFile path.
   Require exit 0 and the original exit/resource reports with no cleanup failure;
   do not have the verifier force cleanup and call that a normal stop.
4. A watchdog bounds the entire disposable environment. Preserve failures and
   explicitly distinguish forced teardown from graceful product behavior.

Exact environment inputs and native execution instructions must be supplied before
dispatch. There is deliberately no placeholder skipped test claiming this witness
is implemented or passed. Pure manifest completion cannot replace it.

## Isolation Feasibility Findings

Read-only discovery after preparation approval found Windows 11 Enterprise,
64-bit, version 10.0.26300. `HypervisorPresent=True` does not prove a usable VM host.
`Microsoft-Hyper-V-All` and `Containers-DisposableClientVM` both report
`InstallState=2` (disabled). WindowsSandbox.exe, the Hyper-V PowerShell module and
the vmms service were not found by the targeted checks.

Thus this machine has no confirmed ready Sandbox/Hyper-V execution environment.
Enabling features, rebooting, creating a VM or using a remote CI runner requires a
separate environment decision. None was attempted. Existing authorized infrastructure
could be supplied instead; availability and access have not been established.

A Job around pytest controls its members; it does not prevent a test from opening
and terminating an unrelated PID outside that Job. Do not label that alone as the
equivalent of an isolated Windows guest. Guest isolation also depends on mounts,
credentials, network access and teardown ownership.

## Merge And Governance Amendment To Review

Proposed merge criteria are product regression evidence on the current candidate,
safe execution of process-controlling tests, applicable UI/runtime/artifact checks,
and current main/worktree safety. The historical 932/1700 test counts are not a
current selector list. Host and nonhost fixture lanes remain separate.

Do not require unused owner native qualification or consumer/Grafana migration just
because an earlier plan included them. Conversely, do not waive actual changed
product consumers or safety failures to achieve an earlier merge.

Retain a recoverable commit/evidence copy before destructive actions. Complete
retention and successful main-side session transfer remain prerequisites for
worktree removal. No push, merge, branch/worktree removal, budget abolition or gate
rollback is authorized by this preparation approval.

## Non-goals And Preparation Budget

No product implementation, real service start, native qualification, environment
installation, owner deletion, AIB/shared-runtime change, push or human acceptance.
No new architecture for long-lived services or migration of existing consumers.

Bound this preparation to one draft with pure regression evidence, targeted
environment metadata, and one read-only review with limited finding corrections.
Then present one exact amended CP1 package. The native budget remains
27388.03468660014 / 29116.454728200137; preparation does not reset or enlarge it.
