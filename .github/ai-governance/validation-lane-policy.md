# Validation Lane Policy

Select the owner/consumer and the claim first, then the environment and relevant checks.
A larger unrelated suite does not compensate for testing the wrong entrypoint.

## Process-Control Safety Classes

These classes govern process effects, independently of reporting's L0–L4 test layers.
Classify setup, fixtures, callbacks and teardown as well as the test body.

| Class | Provenance and effects | Execution |
| --- | --- | --- |
| L0 | No child-process creation or process/console control; synthetic I/O stays synthetic | Allowed within the task |
| L1 | Control is limited to own-created processes whose original handles or Job remain held | Allowed within the task; includes owned browser cleanup |
| L2 | Targets come from machine-wide discovery, saved PIDs or unrelated PPID graphs; non-owned taskkill/AttachConsole or shared-console broadcast | Prohibited |

L2 takes precedence. Same user/PID lookup is not ownership, and a Job around pytest does not
prevent it targeting other processes. Console L1 requires an owned group/private console.
Unknown ownership or query failure is not absence or termination authority. Prefer retained
creator handles or the qualified kernel scope; do not ignore AccessDenied to obtain green.
Normal stop and emergency cleanup are different outcomes. Preserve both original evidence.

## Interpreter And Fixture Lanes

- Reporting, `ui_web` and `project_management` use the selected no-dotenv interpreter/entry in
  [reporting validation](../../docs/development/reporting-delivery.md), not ambient Python.
- `ai_host` stays in its own pytest process with its session file-backed SQLite fixture.
  `scripts/validation/run_report_authoring_tests.py` rejects mixed host/nonhost roots before tests.
- Use explicit paths: default discovery misses modules. Collection/skip is not acceptance.
  For uncertain setup, use one environment-sensitive case before an expensive sweep.
- Passing separately does not prove suites can share a process: fixtures, databases, resource
  observers and callbacks are part of the contract. Do not optimize away their isolation.
- Resolve UI/browser, provider, artifact and release checks through their own current guides.
  Jira/Grafana command examples are only for those consumers, not generic governance work.

## Failure, Fix And Resume

Use [impact-first resumption](impact-first-test-resumption.md) to bind the actual fix to the
checks it may invalidate. Keep a compact note for ordinary work; use full grouped selector
classification for an agreed expensive, cross-boundary or release-qualification scope.
Unknown impact is not unaffected. Bounded diagnostics may resolve it while broader runs wait.

Run relevant regressions on stable inputs before resuming. The agreed fresh final acceptance
is unchanged; one complete run may satisfy both regression and acceptance. These are
coordinator decisions, not an automatically installed semantic impact hook.

## Long Runs And Existing Reporting Qualification

Before a long run identify the selected interpreter/candidate, owned scope, fixture lane,
evidence path, operation limit and cleanup. Keep all running inputs stable, including helpers
loaded later; a changed input requires a new applicable result, not relabeling an old run.

For the existing owner-approved Windows reporting/embedded-runtime qualification, the
[task-specific reference](references/reporting-windows-qualification.md) preserves its release
pins, merge-profile history, source/resource requirements and CPython diagnostic restrictions.
It is loaded when that lane applies; moving it does not lift any original limit or grant.
Never use historical counts or a different private interpreter as current acceptance.

No global configuration change, stronger process control, new provider/model call or runtime
activation follows from a gate result. Applicable user authority remains separate.
