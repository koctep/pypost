# PYPOST-1441: Stabilize library manager UI tests that crash after all tests pass

## Goals

Maintainers and contributors rely on the Make quality gate (`make check` / `make test`) to
tell them whether a change is safe. The library manager UI test file sometimes reports all
14 tests as **PASSED** and is then marked failed because the test worker process dies
abnormally (exit code -11, occasionally -7) after the last result. No assertion fails.

A gate that overturns its own green results costs triage time, teaches people to rerun or
ignore failures, and can hide real regressions in library management behavior.

**Business goal**: make the quality gate's verdict for the library manager UI tests
trustworthy: a run in which every test passes ends as a passed run, and a run is reported
as failed only when something is really wrong.

This is part of the sprint goal of hardening cancel, join and teardown paths that came out
of the Library Import Reliability work.

**Implementation language**: Python.

## User Stories

- **US1 (maintainer, quality gate)**: As a maintainer running the quality gate, I want the
  library manager UI test file to finish cleanly after all its tests pass, so that a green
  suite is not overturned by a crash at the end.
- **US2 (contributor, focused reruns)**: As a contributor running only this test file
  through Make, I want the same stable verdict as in the full suite, so that I am not
  chasing environment-dependent false failures.
- **US3 (maintainer, evidence)**: As a maintainer, I want recorded evidence of when the
  crash happens and what causes it, so that the fix is justified and a recurrence can be
  recognized.
- **US4 (maintainer, coverage integrity)**: As a maintainer, I want all existing library
  manager checks and time limits kept, so that stability is not bought with lost coverage.
- **US5 (application user)**: As a user of the library manager, I want its behavior to stay
  unchanged, and if the investigation shows that closing the application or its library
  windows can crash for the same reason, I want that fixed too.

## Definition of Done

1. **Reproduction or evidence**: the abnormal worker exit is reproduced in a bounded,
   repeatable way, or a crash diagnostic is captured. If neither is achieved after at least
   the minimum investigation effort below, the attempts, run counts, outcomes and
   environment (including dependency versions) are recorded.
2. **Cause identified**: the task records whether the cause lies in the product, in the
   tests, in the test run tooling, or in the environment. A cause counts as proven only if
   observable evidence links it to the abnormal exit; otherwise it is stated as unproven.
3. **Outcome reached**: exactly one of the outcomes below applies, is recorded, and its
   required result is delivered.

| Outcome | Condition | Required to close the task |
| --- | --- | --- |
| A. Proven cause | Evidence links a cause to the crash | Fix, or mitigation if external |
| B. Shown weakness | Cause unproven, a defect is shown | Fix it; do not claim a proven fix |
| C. Evidence only | No crash or diagnostic, nothing proven or shown | Record; no code change |
| D. Unexplained crash | Crash or diagnostic, nothing proven or shown | Not done; tell the user |

   "External" means outside the repository's control; the finding and mitigation are
   documented. Outcome C records the crash as not reproduced.

   A shown weakness is repeatably observable incorrect cancel, join or teardown behavior
   in a run of this file. Suspicion, or exit noise not shown to be incorrect, is not enough.

   **Minimum investigation effort** (required before outcome B or C), on the starting
   commit, each run time-limited, all through Make:

   - 100 focused single-worker runs (command in item 4) on an otherwise idle machine;
   - 50 more focused runs while a full suite run is executing concurrently;
   - 5 full suite runs with parallel workers.

   The 30 Step 1 runs do not count towards these numbers. Reaching them is sufficient; more
   attempts are optional. A crash seen at any point rules out outcome C.

4. **Stable focused run**: repeated runs of
   `make test WORKERS=1 PYTEST_ARGS='tests/test_ui_library_manager.py'` finish with all
   14 tests passed and a normal worker exit, with no failure across the repetitions. The
   number of repetitions is recorded and is at least 20 on the final state of the task. In
   outcome C, where nothing changes, the 100 idle-machine runs satisfy this bar.
5. **Stable full run**: in a run of the whole suite with parallel workers, this test file
   finishes with a normal exit. Unrelated failures are reported separately.
6. **No weakened checks**: all 14 tests remain, none is skipped, marked as expected to
   fail, or retried to hide the crash; assertions and time limits are not relaxed.
7. **Honest verdict preserved**: a worker that crashes is still reported as a failure. The
   quality gate must not be changed to ignore abnormal exits.
8. **No product regression**: library manager behavior seen by users is unchanged, except
   for removal of a proven crash or shown weakness.

## Task Description

### Problem

| Item | Observation |
| --- | --- |
| Command | `make test WORKERS=1 PYTEST_ARGS='tests/test_ui_library_manager.py'` |
| Symptom | All 14 tests PASSED, then the file fails with worker exit code -11 or -7 |
| Last node | `TestLibraryDialogs::test_library_manager_dialog_integration` (last to run) |
| Frequency | Intermittent |
| Main working tree (during PYPOST-1419) | Reproduced |
| Clean baseline at `3fa5cf6bd68cff8a31e75bb1276cf9b9e017fade` | Passed, 3 of 3 runs |
| Direct run on the main tree (as reported) | Exit 0, with object cleanup noise at exit |
| Step 1 check at `ab9f7ee4` | 30 of 30 focused runs passed; not reproduced |

The last test to run is only where the output stops. It is not established that this test
causes the crash.

The reported suspicion is that the crash happens while the user interface toolkit is being
torn down at process exit. This is a working hypothesis, not a finding. The crash is not
attributed to the shared test environment work of PYPOST-1419.

### Scope

In scope:

- The abnormal worker exit after passing results for the library manager UI test file.
- Whatever cancel, join or teardown behavior is shown to cause it, wherever it lives.

Out of scope:

- The similar crash of the delete open tabs tests, tracked by
  [PYPOST-1442](https://pypost.atlassian.net/browse/PYPOST-1442). A shared cause, if found,
  is noted for that issue.
- The lock file drift tracked by
  [PYPOST-1397](https://pypost.atlassian.net/browse/PYPOST-1397).
- Other follow-ups of PYPOST-1419, new library manager features, and unrelated cleanup.

### Business entities

| Entity | Relevant attributes | Interaction |
| --- | --- | --- |
| Quality gate run | Scope (focused or full), verdict | Runs test files and reports a verdict |
| Test worker | Exit status (normal or abnormal) | Runs a test file; its exit affects verdict |
| Library manager tests | 14 checks with time limits | Exercise library actions and windows |
| Library manager | Panel, dialogs, library actions | The product area under test |
| Crash evidence | Exit code, diagnostic, environment | Justifies the cause and the fix |

### Non-functional requirements

- **Reliability**: the verdict for this file is repeatable for the same code and environment.
- **Performance**: compared on the same machine with the starting commit, using reported
  test run durations, the median of 5 focused runs of this file (about one second at
  Step 1) grows by no more than 1 second, and the median of 3 full suite runs grows by no
  more than 10%. With no code change (outcome C), no comparison is needed.
- **Bounded execution**: reproduction and verification runs cannot hang indefinitely.
- **Security**: collected diagnostics contain no credentials or other secrets.

### Constraints and assumptions

- Work is limited to this Jira issue; repository operations go through Make targets only.
- The crash is sensitive to the environment. The environment in which it was first seen
  (including dependency versions) is not recorded in the source report.
- A passing run alone does not prove the defect is gone, given its intermittent nature.
- The task starts from commit `ab9f7ee4`.

## Q&A

This run is autonomous; the answers come from the Jira description, the source tech debt
record and Step 1 observations.

- **Q: Why does this matter if every test passes?**
  A: The gate reports the file as failed, so a good change looks broken and people lose
  trust in the verdict.
- **Q: Is the failure pre-existing at the PYPOST-1419 baseline?**
  A: Not confirmed. The clean baseline passed; only the main working tree showed it.
- **Q: What if the crash cannot be reproduced?**
  A: Assumption: after the minimum investigation effort, a shown weakness must be fixed
  (outcome B); with none shown, the task may close on recorded evidence alone (outcome C).
  Passing runs alone never prove the crash fixed (see Definition of Done 1-3).
- **Q: Is it acceptable to skip the test or tolerate the exit code?**
  A: No. Assumption based on the business goal and on the earlier same-class tasks.
- **Q: Are there related earlier tasks?**
  A: [PYPOST-1315](https://pypost.atlassian.net/browse/PYPOST-1315) (environment export UI)
  and [PYPOST-1357](https://pypost.atlassian.net/browse/PYPOST-1357) (collection export UI)
  addressed crashes after passing results. A common cause here is not established.

Sources: [PYPOST-1441](https://pypost.atlassian.net/browse/PYPOST-1441),
`ai-tasks/PYPOST-1419/60-tech-debt.md` (follow-up item 6).
