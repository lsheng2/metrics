# Validation Lane Policy

Status: active BKM.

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

This rule was promoted from the existing delivery guide after the 2026-12-02
mixed reporting/host run consumed nearly two hours and produced misleading
database and cleanup failures. Durable prevention is the executable boundary,
not an expectation that every agent remembers that incident.
