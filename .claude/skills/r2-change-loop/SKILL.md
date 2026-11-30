---
name: r2-change-loop
description: Use when starting or executing an R2 OpenSpec change (public contract, data migration, security, cross-repo, or multi-session work) - drafting the change and its acceptance tests up to human approval, then opening sessions, running verified milestones, handing off, and closing with archive. Use instead of openspec-propose and openspec-apply-change for R2. Not for R0 bug fixes or R1 small changes; those follow the repository contract alone.
---

# R2 Change Loop

Take one R2 OpenSpec change from request to done: draft it and stop for human approval, then
run it in small, verified, committed milestones.
Done means `scripts/compute_done.py` exits 0 on fresh JUnit plus human acceptance, never prose.
"The repository contract" below is AGENTS.md and the documents it links; it names the test
commands and pre-commit gates. Use the `openspec` CLI directly instead of other OpenSpec skills.

## Start a change

One session drafts the change and its acceptance tests, then stops; it writes no product code.
The acceptance tests are the oracle: written before the code, approved by a person, then frozen.

1. Name the R2 trigger from the repository contract. If none applies, the work is R0 or R1;
   leave this skill.
2. Collect the goal, 3-10 acceptance examples (Given / When / Then), non-goals, constraints
   and a budget (milestones or sessions before a re-plan). If any is missing or vague,
   pressure-test the request first (grilling skill). Never invent acceptance criteria.
3. Read the code the change touches. Run `openspec new change "<id>"`, then write the
   artifacts in the order `openspec status --change "<id>" --json` gives, each following
   `openspec instructions <artifact> --change "<id>" --json`:
   - proposal: at most one page, with `## Non-goals` and `## Budget`;
   - delta specs: one scenario per acceptance example;
   - design, only when its instructions call for one: decisions, interfaces, invariants and
     rejected alternatives;
   - tasks: milestones, each with its verify command, then `## Now / Next / Blockers`
     (Next: the first milestone) and an empty `## Decisions`.
4. Write `feature_list.json` (format below) and its acceptance tests, in test files of their
   own. Mark each test as an expected failure, so trunk stays green and JUnit reports it skipped:
   - pytest: `@pytest.mark.xfail(reason="<id> EXP-n")`, not strict. Import code that does not
     exist yet inside the test body; a module-level import breaks collection.
   - other runners: skip the test. Never use a marker that reports an expected failure as a
     pass (for example vitest `test.fails`).
   A test that cannot be written yet means an interface is undecided: decide it in the design,
   or split the change.
5. Run `openspec validate "<id>" --strict`, the pre-commit gates and the acceptance tests (each
   xfailed or skipped, none erroring). Commit with the trailer `OpenSpec-Change: <id>`.
6. Stop. Show the person the acceptance examples with their test ids, the non-goals, milestones,
   budget and the commit. On feedback, revise, repeat step 5 and stop again. Only a person
   approves; an approval that dictates exact edits covers the commit that applies just those
   edits. Then add `Checkpoint 1: approved <date> (<approved sha>)` to `tasks.md` > Decisions
   and commit it with the trailer. Execution starts at "Open a session", in this session or a
   new one.

`feature_list.json` belongs to the acceptance owner and has no status field; status is computed:

    {"change": "<id>", "features": [{"id": "EXP-1", "behavior": "<one observable behavior>",
      "spec": "openspec/specs/<capability>/spec.md", "scenario": "<scenario name>",
      "acceptance_tests": ["<pytest node id, or classname::name for other runners>"]}]}

## Preconditions

- `openspec/changes/<id>/` has `proposal.md`, `specs/`, `tasks.md` and `feature_list.json`,
  its acceptance tests exist, and `tasks.md` > Decisions has a `Checkpoint 1: approved` line.
  If anything is missing, finish "Start a change" first.
- An in-flight change adopts this loop through Start steps 4-6 for its open work, before its
  next milestone.

## Open a session

1. Run `git status --short` and `git log --oneline -20`. Leave changes you did not make alone.
   This change's commits (keep every flag, so neither git config nor a replace ref changes
   the match):
   `git --no-replace-objects log --oneline --no-notes --basic-regexp --encoding=UTF-8 --grep "^OpenSpec-Change: <id>$"`.
2. Read `tasks.md` > Now / Next / Blockers. It is the only session state. Do not create
   another plan or ledger file (for example `plan.md` or `docs/superpowers/**`).
3. Run `openspec instructions apply --change "<id>" --json` for the task list and context files.
4. Run the focused smoke check the repository contract names. If it is red before you start,
   report that first instead of building on it.

## Milestone loop

One milestone = one verified increment = one green commit.

1. Take the next unchecked milestone in `tasks.md`. If it spans more than one module
   boundary or more than one acceptance id, split it before coding.
2. Acceptance tests come from their owner. Never edit the tests listed in
   `feature_list.json` or `feature_list.json` itself, except to delete the expected-failure
   marker of a test this milestone turns green (with any import only that marker used).
   For behavior you add, write the focused failing test first.
3. Implement the smallest change that turns those tests green.
4. Verify the behavior, in this order:
   - focused tests for the touched modules, with the commands the repository contract names;
   - the acceptance tests with strict xfail (pytest `-o xfail_strict=true`) and
     `--junitxml=<junit.xml>`, then
     `python scripts/compute_done.py openspec/changes/<id>/feature_list.json <junit.xml>`
     to see which acceptance ids are still open. A test that passes while still marked fails
     as XPASS(strict): delete its marker.
5. Green: record the state in the files you will commit. Tick the milestone, update any
   status that mirrors it (for example a plan file the change's own checks read) and
   overwrite Now / Next / Blockers. Then check that final tree:
   - `openspec validate "<id>" --strict`;
   - the change's own checks, if it has any;
   - the repository's pre-commit gates (for example size and whitespace checks).
6. All green: commit the code and the recorded state together. The message names the
   milestone and the test ids and ends with the trailer `OpenSpec-Change: <id>`. Changes
   share one trunk, so tooling attributes commits by this trailer; every milestone commit
   also edits `tasks.md`, so a gate can catch a lost trailer.
7. Red: fix forward, then verify again from step 4 (from step 5 if you changed only the
   recorded state). The same hypothesis may fail at most twice; then go to Recovery.

## Recovery

- Return to the last green commit by restoring only the files you changed since it
  (`git restore -- <your files>`). Never stash, reset or restore work you did not create.
- Change the hypothesis or split the milestone, then re-enter the loop.
- Still stuck: hand off with the blocker stated.

## Hand off

Hand off at about 60% context use, at the end of a session, or when blocked.
Overwrite this section of `tasks.md` (at most 15 lines):

    ## Now / Next / Blockers
    Now: <milestone> committed; <ids> green, <ids> red (<reason>)
    Next: <one concrete next step>
    Blockers: <blocker, or "none">
    Assumptions: <decisions taken alone; list each one in the PR>
    Files: <files touched this session>

Durable decisions go to `tasks.md` > Decisions (one line with the commit sha) or to an
ADR / `design.md`. History stays in git, not in `tasks.md`.

## Parallel work

One agent running the milestones in order is the default. Run agents in parallel only after a
person approved the split as a `## Parallel split` table in `tasks.md`: one row per package
with the paths it owns, the frozen interface it needs and the contract tests that judge it.
Never create a DAG plan, role nodes or per-agent ledgers for it.

1. First commit the contract tests that freeze the shared interfaces, green on trunk.
2. Each agent works in its own worktree and runs this loop for its row only. It edits only the
   paths its row owns plus its own milestone lines in `tasks.md` (list each package's
   milestones under its own heading so the ticks merge cleanly), and it ends with the
   "End every session with" block instead of overwriting Now / Next / Blockers.
3. Merge the packages back one at a time. The checks of milestone step 5 and the acceptance
   tests, run on the merged tree, decide each merge; the session that merges then overwrites
   Now / Next / Blockers.

## Stop and ask when

- acceptance criteria or acceptance tests must change (once the person approves, record a new
  `Checkpoint 1: approved` line);
- a public contract outside the plan must change;
- two consecutive milestones overrun, or the approved budget is spent;
- an irreversible or destructive action is needed (running a data migration, force push,
  deleting work you did not create, writing to external systems).

## Review

Before human acceptance, request one review from a model of a different vendor when one is
available. Give it only the spec delta, the diff and the test results. The reviewer reruns
the focused tests itself and reports blocking findings only. Fix blocking findings; record
the rest as follow-ups in the PR.

## Close

1. `scripts/compute_done.py` exits 0 on the change's `feature_list.json` with fresh JUnit from
   all its acceptance tests, run with strict xfail: in CI where the repository has one,
   otherwise locally with the command and its summary line recorded in the PR or commit.
   `git diff <sha in the last Checkpoint 1 line> -- <feature_list.json> <acceptance test files>`
   only deletes expected-failure markers and the imports only they used.
2. Human acceptance (checkpoint 2).
3. `openspec archive "<id>" --yes` merges the delta into `openspec/specs/` (truth sync).
   Archive within 7 days of acceptance; `openspec list --json` shows changes whose tasks are
   all complete but which are not archived yet.
4. Delete process-only scratch files (notes, temporary logs) unless the repository contract
   keeps them as evidence.

## End every session with

    done: <acceptance ids or test ids now green>
    not done: <remaining milestones or ids>
    blockers: <blockers, or "none">
