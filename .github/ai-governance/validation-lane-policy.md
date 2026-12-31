# Validation Lane Policy

Status: active BKM.

## Process-Control Safety Classes

Owner decision D1-D6 received on 2026-12-07 defines these safety classes for the
Windows convergence work. They are independent of reporting's L0-L4 test layers.
Classify the whole test including setup, fixtures, callbacks and teardown; use
file-level selectors unless effects differ, then list exact nodes.

| Class | Target provenance and effects | Local execution |
| --- | --- | --- |
| L0 | No child process creation or process/console control; synthetic IO stays synthetic. | Allowed |
| L1 | Creation/control/termination is limited to own-created processes whose original handles or Job remain held. Standard cleanup of an owned Playwright browser is included. | Allowed |
| L2 | Control targets come from machine-wide discovery, saved PIDs or a PPID graph not rooted in retained own creation; non-owned `taskkill /T`; non-owned `AttachConsole(pid)`; shared-console group-0 broadcast. | Prohibited |

L2 takes precedence: creating no process does not make control of someone else's
process L0. Console L1 requires an own-created group in an own-created private
console, as provided by the retained `owned_control_session` fixture. A same-user
PID or a successful lookup is not ownership. A Job around pytest cannot by itself
prevent code from targeting processes outside that Job.

Record the selector, reason, affected code, host/nonhost fixture lane and interpreter
lane for every group. Deferred L2 is not a pass. If L2 covers unchanged code, record
the baseline gap for post-merge. If it covers changed code, first consider minimal
retained-handle hardening: open, verify creation time, then act on that same handle.
If that cannot safely make the operation L1, report the blocker rather than waiting
silently for an environment or waiving the affected behavior.

## Current Windows Merge Profile

For this owner-approved convergence, select tests from the current candidate diff
against `419d377`, after approved removals. Historical node counts are not selectors.
Required evidence is changed-code L0/L1 coverage, ordinary serve/StopFile witness,
module boundaries, file size, whitespace and isolated Django check.

Use repository `scripts/validation/run_report_authoring_tests.py` for merge test
evidence. Keep no-dotenv operation, denied external network, explicit selectors,
host/nonhost separation and host file-backed SQLite. A session-only wrapper is not
the sole merge runner. Any required additional harness capability belongs in reviewed
repository validation code. Fatal handlers remain enabled; asynchronous frame timers
and pytest `faulthandler_timeout` remain disabled.

Release-pinned product checks and the ordinary-entry witness use
`D:\AIGC\d12-1202\venv-r2\Scripts\python.exe`: CPython 3.13.7 and runtime dev12.
The private CPython 3.13.10/runtime-dev13 lane below remains limited to its admitted
qualification scope. Failure on dev12 is not permission to substitute dev13.

The F1 witness is L1 and may run locally without a VM: an independent harness
contains its own process tree in a kill-on-close Job before launching ordinary
`python manage.py serve` with a whitelist environment. Use released-dev12, no `-I`,
no inherited shell environment, a temporary database and unique StopFile. Verify
absence of `.env` in the archive and all ancestors without reading file contents.
Require real readiness, normal exit 0, clean reports and no unexpected Job members.
Timeout cleanup may use only the owned Job and remains a failure, not graceful exit.
The witness must not use launcher stop, PID lookup, taskkill or console events.

For this work, new native budget debits, administrative freeze/READY/activation packets
and immutable-candidate preparation are retired. Preserve their historical records.
Keep reproducible source/command/environment/result provenance and do not modify
inputs during a run; input stability is not a new administrative approval gate.

G1 sets one finite elapsed-time ceiling for implementation and verification from
the classified scope and observed durations. Stop at that ceiling without extending
it. After three unsuccessful repairs of one failure, stop and reconsider the approach;
this does not authorize blind identical retries. New prerequisites default to
post-merge unless their omission demonstrably regresses main.

## Failure / Fix / Resume Gate

Follow [impact-first test resumption](impact-first-test-resumption.md) after a
failure-related product, test/helper, fixture, profile, runner or environment change.
G1 binds the actual fix and full scoped selector classification before selected post-fix
regression. G2 requires passing affected-consumer evidence and stable inputs before
broad resume. Include invalidated earlier PASS and not-yet-run cases; unknown impact
cannot be silently reused. Bounded reproducers/diagnostics remain possible while broad
resume is blocked. New execution-relevant changes invalidate the previous decision.
Record the decision in the existing ledger; do not create another approval workflow.
The current automated runner boundary below enforces lane isolation, not this semantic
impact gate. Automatic admission/hook integration is a separately described proposal;
never claim policy text or memory installs enforcement.

## Environment Is Part Of The Test Contract

Tests that pass separately are not necessarily safe to combine. Session-scoped
fixtures, database backends, worker-thread connections and process-wide resource
observers belong to a validation lane, not just to individual test files.
Optimize execution only after proving those environment contracts compatible.

Before a long run, identify the interpreter/candidate, selected test roots,
owning fixtures, database mode, network policy, evidence path and expected cost.
Use the existing command in [reporting validation](../../docs/development/reporting-delivery.md);
do not reconstruct a broader command from file names alone.

## Enforced Boundary

`ai_host` runs in its own pytest process. Its session fixture selects file-backed
SQLite for actual worker-thread callbacks. Combining reporting or another module
in that process can initialize Django's session database with the wrong fixture.

The supported `run_report_authoring_tests.py` entry rejects a selected mixture
of `ai_host` and other roots with exit code 4, after collection/deselection and
before test fixtures or test bodies execute. Argument order cannot bypass it.
Valid host-only and non-host selections keep their existing behavior.

Use `--collect-only` to check lane selection before an expensive run; collection
is not acceptance. Where environment readiness is uncertain, first run one
existing environment-sensitive case, such as the host publication-contention
case, rather than launching a whole suite to discover a database mismatch.

## Resource And Evidence Discipline

Installed-candidate qualification first proves its documented environment contract:
non-editable wheel origin/hash, required archived design/plan/matrix authorities,
declared offline assets and extras, and the required read-only package boundary.
Use existing metadata/authority checks before a full sweep. A copied package alone
is not a complete qualification workspace. Apply write protection only to the owned
private environment, never the shared admitted interpreter. Test helpers may inject
source paths unless their explicit installed/formal mode is selected.

Release-pinned witnesses belong to that release's interpreter and manifest.
A private candidate does not satisfy an assertion pinned to published dev12.
Keep that assertion unchanged, preserve the mismatch, and run it in its required
release lane; separately record any candidate-bound supplemental lifecycle proof.

- Keep conformance/resource observers in their documented separate process.
  Separate data directories alone do not isolate process-wide fixtures.
- Diagnose timing-sensitive native Git failures with one owned workload at a
  time. Do not equate parallel execution with measured time savings or claim
  that a shared machine has no external load.
- Preserve the first failure. A passing rerun does not establish its cause.
  Class C requires the same failing command on a clean pre-change copy; class D
  requires evidence of the missing or incorrectly selected environment contract.
  Never weaken assertions, extend deadlines or reclassify failures to get green.
- Bind results to source, runner, fixture configuration and exact command.
  An invalid mixed run is diagnostic evidence, not a passing module gate.
- Freeze all running inputs, including runners and helpers loaded later by child
  processes. New work must wait or use a separate committed source copy. A mid-run
  edit invalidates the run's source binding even if most cases passed; restarting
  only the visibly failed case cannot restore whole-run qualification.
- Process discovery is not ownership proof. On Windows, recursive psutil discovery
  may compare descendants only with root birth; a reused intermediate PID can
  attach unrelated orphans. Per-edge birth validation (as in
  `ai_host.exit_processes.living_children`) is necessary but not complete
  ownership proof: querying a protected candidate can fail before its birth
  can reject a stale edge. Treat the global graph as candidate discovery,
  not authority to terminate. Prefer creator-held identities or a qualified
  kernel ownership boundary; never skip AccessDenied or exclude names to pass.
  Bind the root to the launched process, and key
  registration by PID plus birth (not PID-only `setdefault`). Retain ancestry,
  image and discovery time; verify birth and terminate using the same retained
  native handle, not a check followed by a fresh PID lookup. Query errors
  are not an empty inventory. Unknown ownership never authorizes termination.
  Preserve the originally observed explicit creation time; do not treat a newly
  constructed `Process` as the old identity. An unreadable fast identity or
  `AccessDenied` is not proof of exit; require a readable birth mismatch,
  definite absence or a retained-handle exit observation.
  Prove stale-parent rejection and legitimate nested descendants before a long
  run. The nested stale-parent guard is
  `ai_host/tests/test_exit_process_scope.py::test_reused_intermediate_parent_cannot_adopt_older_grandchildren`.
  Preserve pre-cleanup failures; emergency cleanup is not normal-exit proof.
  If this shared helper fails, inspect production `collect_exit_inventory`
  as well as test supervisors; do not dismiss its impact as harness-only.

## Native Diagnostic Interventions

Ordinary qualification must not inject `faulthandler.dump_traceback_later`
or a pytest `faulthandler_timeout`, including one-shot timers. On CPython 3.13.7
the asynchronous frame reader can itself fault while frames change; the
2026-12-03 original dump binds an added 20-second repeating timer to `dump_frame`
reading address `0x75`. Do not infer a business-contract failure or its absence
from this diagnostic AV alone.
Keep normal fatal handlers, external watchdogs and unchanged assertions.
The stream-stop fixture no longer arms its unrelated 0.9-second diagnostic
timer; `test_stream_stop_observer_does_not_arm_a_python_frame_scan` guards that
actual hook, its unchanged stop result and enabled fatal handler.

When a timer is the variable under investigation, use a separately labelled,
bounded synthetic experiment with explicit opt-in, frozen scripts/fixtures,
exact interpreter identity, matching symbols and local-only dumps. Record
timer activation and actual output, not just requested settings. Keep observer
and debugger policy identical across each pair. A debugger exit code of zero
after forced termination is not test success; record watchdog, AV and process
cleanup separately. Do not retry equivalent suites until a rare crash disappears.
Upstream guards or a newer interpreter are candidates until independently
qualified; neither a non-reproduction nor prevention of the diagnostic trigger
proves the original frame-lifetime mechanism or closes unrelated Git failures.

### CPython Repair Lane

The owner-approved 2026-12-03 D2 packet has now qualified an isolated official
CPython 3.13.10 environment for the bounded private-runtime lane. A deterministic,
explicitly opted-in `code=0x5` model crashes 3.13.7 but is rejected safely by 3.13.10;
unchanged ASGI and blocking-WSGI witnesses also finish within their original limits.
See the [repair receipt](../../openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/evidence/cpython-31310-repair.json)
and [release-lane distinction](../../docs/development/reporting-delivery.md#environment).
This does not permit asynchronous frame timers in ordinary qualification or
substitute the private runtime for release-pinned dev12 checks.

The selected executable is
`D:\AIGC\m13-1202\cpython-31310-qualification\venv\Scripts\python.exe`.
Its 144 distribution versions match the prior private environment, including
`ai-base-runtime==0.1.1.dev13+qualification.cc42b7a`; all 178 runtime files retain
their wheel hashes. Shared interpreters and the released-dev12 lane are unchanged.
Use this environment for the selected private scope, not for tests pinned to the
released dev12 manifest. Consumer promotion and deployment qualification remain
separate from this guard and host-witness qualification.

This rule was promoted from the existing delivery guide after the 2026-12-02
mixed reporting/host run consumed nearly two hours and produced misleading
database and cleanup failures. Durable prevention is the executable boundary,
not an expectation that every agent remembers that incident.
