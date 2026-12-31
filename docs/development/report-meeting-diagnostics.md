# Meeting Calendar Failure Diagnosis

Current behavior belongs to the [reporting guide](../../openspec/docs/current-baseline/project-reporting.md).
The [original meeting design](../../openspec/changes/archive/2026-12-31-add-provider-neutral-project-reporting/meeting-skips.md)
records the audit, occupancy and command-replay requirements. This document is a
diagnostic reference, not another execution ledger.

## Error Boundaries

| Failure | Result |
| --- | --- |
| Invalid dates, action, reason or form fields | `REPORT_INVALID`, HTTP 422 |
| Calendar/policy/command conflict, writer contention or changed audit generation during a read | `REPORT_MEETING_REVISION_CONFLICT`, HTTP 409 |
| Occupied dates in a skip request | `REPORT_MEETING_OCCUPIED`, HTTP 409 |
| Archive I/O unavailable, bounded read expired, or unsupported Git reads | `REPORT_STORAGE_UNAVAILABLE`, HTTP 503 |
| Invalid meeting audit chain or validated report artifact | `REPORT_ARTIFACT_INVALID`, HTTP 400 |

Do not turn unavailable storage into an empty calendar or a corrupt-artifact
diagnosis. JSON availability errors carry `retryable: true`; responses remain
private and `no-store`. The same classification applies to the continuity
preview and retained-seed reads/writes using `ReportContinuityService._report_error`.
Malformed or tampered artifacts must still fail closed.

The archive read view keeps its existing ten-second aggregate deadline.
An error classification repair is not permission to extend this deadline,
skip integrity checks, add automatic POST retries or change command/CAS rules.

## Publication And Read Ownership

Immutable files are completely written and flushed under a staging name before
`storage.atomic_publish.publish_immutable` publishes them without replacing an
existing target. Windows uses native no-replace rename; Linux uses
`renameat2(RENAME_NOREPLACE)`. Missing platform/filesystem capability fails as
storage unavailability. There is no hardlink or overwrite fallback.
Mutable control files continue to use `os.replace`.

This preserves the existing immutable-byte/conflict contract while satisfying
the reader's existing single-link safety check. The old link-then-unlink
implementation briefly created `st_nlink == 2` and could leave that condition
behind after a swallowed staging-cleanup failure. A concurrent safe read then
rejected valid bytes as `UNSAFE_PATH`, which reached the calendar as HTTP 400.
The new producer does not require relaxing hardlink, symlink or reparse guards.
Existing suspicious artifacts are not automatically repaired or deleted.

`storage.paths.archive_io_errors` defines the filesystem exception boundary:
unhandled `OSError` becomes `ARCHIVE_STORAGE_UNAVAILABLE`; explicit missing,
invalid, quota and unsafe-path conditions retain their own error codes.
Preparation storage preserves availability errors for the existing service
mapper instead of recategorizing them as artifact corruption.

Calendar occupancy is a projection of retained work, not report acceptance:

- Preparations and retained context seeds reserve their original dates.
- `current.json` is the initial draft publication marker. A published draft is
  still read through full draft validation. An unpublished draft contributes
  only its validated immutable creation intent; an allocated directory without
  a published intent is not treated as a ready draft.
- Creation-intent reservations do not certify snapshot/render/publication
  readiness. Invalid intent metadata, unsafe control paths and invalid
  published draft metadata still fail closed.
- After reading occupancy, the service checks the existing immutable meeting
  journal's latest revision/hash again. A changed generation is a conflict,
  not proof that a skipped date and newly prepared work are corrupt.

No new persistent index, cache, table, report format or lifecycle marker is
introduced. The journal, creation intent and current pointer remain their
existing authorities. Windows native behavior is tested in this workspace;
Linux ABI fixtures are not Linux native qualification.

## Distinguish Mutation From Rendering

A browser restore crosses separate boundaries:

1. The POST checks project/stage access and builds only its bound form and
   selection context. It does not build the full calendar projection.
2. The service takes the archive-root lock and commits the audited change in
   its database transaction, checking command replay and calendar/policy CAS.
   Archive identity validation remains mandatory. Only `skip` requires the
   occupancy admission check; `restore` is a calendar-metadata command.
3. A successful POST returns 302.
4. The redirected GET reads the calendar and archive again.

Unavailability of an unrelated projection file does not block a valid restore.
Unavailability of the archive identity still prevents mutation, and a skip
cannot bypass an unavailable occupancy check. An unavailable redirected GET
does not undo an already committed restore.
Record both response methods/statuses before interpreting missing table rows.
After availability returns, refresh the same date interval to determine the
current state. API callers can replay the exact original command and payload;
do not invent a new command or rewrite the stored audit chain to recover.
The error page retains the selected interval and submitted reason when present.

## Preserving Browser Evidence

`TestReportMeetingBrowser.change_calendar` requires POST 302 and redirected
GET 200 before checking the resulting rows. Each isolated scenario writes
`<action>-<uuid>-responses.json` beneath its unique
`.tmp/dashboard-skips-20261106/browser-<uuid>/` directory.
Failures include the returned `data-meeting-error` code when available, parsed
response text and a screenshot; a screenshot failure must not replace the
original assertion. A later successful action cannot overwrite a failed receipt.
No authentication headers, cookies or CSRF tokens belong in these receipts.

The original row assertions, navigation deadlines and two-week
Save/Finalize/export workflow remain intact. This helper is local to the
meeting browser tests; it does not change the shared browser fixture.

## December 1, 2026 Investigation

The original F17 UI run retained one failed case and 217 passes:
`test_skip_two_weeks_then_resume_real_editor_and_publication` found zero
unrecorded rows instead of fourteen, with a meeting-route HTTP 400 in the log.
Its response body, error code and request method were not captured. That
evidence cannot establish whether the POST or redirected GET failed, nor
whether the restore had already committed.

The historical XML remains untouched at:

```text
C:/Users/lsheng2/AppData/Local/Temp/f17-m3-finish-20261201-184903-912/m32-ui-full.xml
```

A fresh, instrumented run on the original production bytes passed in 150.21s.
Its restore sequence was POST 302 followed by GET 200. Adjacent calendar reads
took approximately 2.34-2.44s, not ten seconds. This is diagnostic timing for
one synthetic run, not a performance qualification or proof of the old cause.
The separate `/recovery/` 503 originated from an unconfigured recovery fixture,
not the meeting calendar request.

A controlled-clock HTTP reproduction did establish a real defect:

```text
GitArchiveReadView._active / _run
  -> ARCHIVE_STORAGE_UNAVAILABLE
ReportContinuityService._report_error (before repair)
  -> REPORT_ARTIFACT_INVALID
ReportMeetingsView.failure
  -> HTTP 400, retryable=false, no calendar rows
```

Both pre-restore and post-restore read exhaustion reproduced this signature.
The initial regression run was `2 failed, 1 passed in 25.05s`; the passing
counterexample required a tampered audit chain to remain HTTP 400.
The first repair separated availability failures from artifact validation at
one mapping owner. It did not cover lower wrappers or establish a reliability
fix, and is not evidence that the original event was a timeout.

The first added browser failure-receipt test had its own harness error:
`meeting-browser-final.xml` records `1 failed, 2 passed in 191.65s`.
It successfully captured the intended 503, then called synchronous Django ORM
inside Playwright's event-loop thread and raised `SynchronousOnlyOperation`.
The test now checks the real page's `data-revision` after refreshing. Django's
async-safety guard remains enabled. The corrected focused case passed in
33.22s (`browser-outage-verified.xml`); this harness failure is not the
historical HTTP 400 and must not be presented as its cause.

This first, limited investigation's evidence is under:

```text
C:/Users/lsheng2/AppData/Local/Temp/meeting-400-investigation-20261201-2154/
```

## December 2, 2026 Root-Cause Follow-Up

The user approved continued investigation and independent architecture review.
Deterministic reproductions identified implementation failures rather than
inferring a cause from later passes:

| Reproduction | Observed Before Repair |
| --- | --- |
| Read complete immutable bytes before staging cleanup, with no injected I/O failure | `UNSAFE_PATH` from the producer's extra hardlink |
| Prevent staging cleanup after immutable publication | Successful write left unreadable output |
| Interleave real calendar GET/POST with native immutable publication under the writer lock | Both returned false artifact HTTP 400 |
| Read old skipped history, perform a real restore and preparation, then read new occupancy | Mixed generations returned false artifact HTTP 400 |
| Query during initial draft creation before snapshot/current publication | Allocated but unpublished draft returned false artifact HTTP 400 |
| Deny projection file open/listing or metadata inspection | Availability became HTTP 400 or unhandled HTTP 500 |
| Deny only projection reads while submitting a valid restore | The view blocked the otherwise valid command with HTTP 503 |

The repaired ownership boundaries are described above. Regression
counterexamples retain no-overwrite conflicts, actual hardlink rejection,
corrupt audit/intent/current metadata rejection, occupied-date admission,
foreign access, CSRF, CAS and exact-command replay.

The first lifecycle probe used the wrong fixture attribute (`draft_id` instead
of `context_ref.draft_id`). `draft-lifecycle-red.xml` is that harness failure;
`draft-lifecycle-red-v2.xml` contains the actual HTTP 400 reproduction. Neither
is silently replaced or counted as a passing run.

Follow-up evidence stays under:

```text
C:/Users/lsheng2/AppData/Local/Temp/meeting-root-cause-20261201-2254/
```

These tests prove concrete causes of the same failure signature under valid
operations. They do not reconstruct the missing method/error/trace from the
original uninstrumented request. Do not assign that historical event a unique
trigger or treat the earlier timing sample as performance qualification.

## Focused Verification

Use the selected interpreter and isolated no-dotenv runner from
[reporting delivery](reporting-delivery.md#environment).
Relevant tests are:

- `ui_web/tests/test_report_meeting_views.py`: HTML/JSON, read exhaustion around
  restore, command/projection separation, publication/lifecycle interleavings,
  mixed audit generations, corruption, authentication, CSRF and stale commands.
- `project_management/tests/test_report_meetings.py`: real-Git restore and
  continuity-preview outages, occupancy, replay, retained creation intents and
  lock ordering.
- `project_management/tests/test_report_storage_failures.py` and
  `test_atomic_publish.py`: native publication/no-overwrite/single-link safety,
  preparation read/write and late filesystem outages, plus Linux ABI fixtures.
- `project_management/tests/test_report_meeting_contracts.py` and
  `test_report_meeting_resumption.py`: literal dates and immutable report snapshots.
- `project_management/tests/test_archive_read_limits.py` and
  `test_git_read_batch.py`: unchanged bounded reads and integrity checks.
- `ui_web/tests/test_report_meeting_browser.py`: the original mounted workflow
  plus Chinese/phone controls and an actual dark/phone unavailable-read page.
  POST success is retained separately from redirected GET failure; replaying the
  original command does not advance the committed revision again.

Historical full-suite passes are not current-source evidence, and neither
targeted checks nor this repair close the unrelated F17 acceptance gates.

The [earlier classification-only receipt](../../openspec/changes/enforce-dashboard-module-boundaries/evidence/meeting-calendar-400-diagnosis.json)
retains the prior source/XML hashes and its 85/3/10 results. It is historical
evidence, not qualification of this broader follow-up.

The [root-cause repair receipt](../../openspec/changes/enforce-dashboard-module-boundaries/evidence/meeting-calendar-root-cause-repair.json)
binds the frozen follow-up source to full Windows results: PM 1013 passed and
UI 239 passed, with no failed/error/skipped cases and normal exit. Independent
source review passed with zero P0-P3 findings; four light/dark desktop/phone QA
checks passed with no warnings. F17 acceptance remains 10/10.

Count unique XML testcase identities, not the installed pytest reporter's
top-level `tests` attribute: successful `unittest.subTest` call reports also
increase that attribute. A one-method/four-subTest discriminator produced one
testcase and a header count of five. Original XML is retained unchanged; no
overlapping focused/browser/reviewer checks are added to the full-suite totals.
Current execution state belongs to the [F17 task record](../../openspec/changes/enforce-dashboard-module-boundaries/tasks.md).
