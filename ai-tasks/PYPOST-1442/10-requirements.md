# PYPOST-1442: Stabilize delete open tabs integration tests that crash after all tests pass

## Goals

Maintainers and contributors rely on the Make quality gate (`make check` / `make test`) to
tell them whether a change is safe. The delete open tabs integration test file sometimes
reports all 4 tests as **PASSED** and is then marked failed because the test worker process
dies abnormally (exit code -11 or -7) after the last result. No assertion fails.

A gate that overturns its own green results costs triage time, teaches people to rerun or
ignore failures, and can hide real regressions in tab closure and collection deletion
behavior.

**Business goal**: make the quality gate's verdict for the delete open tabs integration
tests trustworthy: a run in which every test passes ends as a passed run, and a run is
reported as failed only when something is really wrong.

**Implementation language**: Python.

## User Stories

- **US1 (maintainer, quality gate)**: As a maintainer running the quality gate, I want the
  delete open tabs integration test file to finish cleanly after all its tests pass, so
  that a green suite is not overturned by a crash at the end.
- **US2 (contributor, focused reruns)**: As a contributor running only this test file
  through Make, I want the same stable verdict as in the full suite, so that I am not
  chasing environment-dependent false failures.
- **US3 (maintainer, evidence)**: As a maintainer, I want recorded evidence of when the
  crash happens and what causes it, so that the fix is justified and a recurrence can be
  recognized.
- **US4 (maintainer, coverage integrity)**: As a maintainer, I want all existing delete open
  tabs integration checks and time limits kept, so that stability is not bought with lost
  coverage.
- **US5 (application user)**: As a user of the application, I want deleting requests or
  collections to continue closing affected open tabs, keeping unrelated tabs open, and
  updating saved open-tab state, and if the investigation shows that closing the
  application or its tabs can crash for the same reason, I want that fixed too.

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

   A shown weakness is repeatably observable incorrect lifecycle, teardown, or state
   cleanup behavior in a run of this file. Suspicion, or exit noise not shown to be
   incorrect, is not enough.

   **Minimum investigation effort** (required before outcome B or C), on the starting
   commit, each run time-limited, all through Make:

   - 100 focused single-worker runs (command in item 4) on an otherwise idle machine;
   - 50 more focused runs while a full suite run is executing concurrently;
   - 5 full suite runs with parallel workers.

   The 20 Step 1 runs do not count towards these numbers. Reaching them is sufficient; more
   attempts are optional. A crash seen at any point rules out outcome C.

4. **Stable focused run**: repeated runs of
   `make test WORKERS=1 PYTEST_ARGS='tests/test_delete_open_tabs_integration.py'` finish
   with all 4 tests passed and a normal worker exit, with no failure across the
   repetitions. The number of repetitions is recorded and is at least 20 on the final state
   of the task. In outcome C, where nothing changes, the 100 idle-machine runs satisfy this
   bar.
5. **Stable full run**: in a run of the whole suite with parallel workers, this test file
   finishes with a normal exit. Unrelated failures are reported separately.
6. **No weakened checks**: all 4 tests remain, none is skipped, marked as expected to
   fail, or retried to hide the crash; assertions and time limits are not relaxed.
7. **Honest verdict preserved**: a worker that crashes is still reported as a failure. The
   quality gate must not be changed to ignore abnormal exits.
8. **No product regression**: tab closure and collection deletion behavior seen by users is
   unchanged, except for removal of a proven crash or shown weakness.

## Task Description

### Problem

| Item | Observation |
| --- | --- |
| Command | `make test WORKERS=1 PYTEST_ARGS='tests/test_delete_open_tabs_integration.py'` |
| Symptom | All 4 tests PASSED, then the file fails with worker exit code -11 or -7 |
| Last node | `TestDeleteOpenTabsIntegration::test_request_delete_leaves_unrelated_tabs_open` (reported last node before termination) |
| Frequency | Intermittent |
| Main working tree (during PYPOST-1419) | Reproduced (`exit_code=-11` / `-7` after 4/4 PASSED) |
| Clean baseline at `3fa5cf6bd68cff8a31e75bb1276cf9b9e017fade` | Passed repeatedly |
| Step 1 check at `d65b2f05` | 20 of 20 focused runs passed; not reproduced |

The reported node is only where the output stops before worker termination. It is not
established that this specific test causes the crash.

The reported suspicion is that the crash happens while the user interface toolkit is being
torn down at process exit. This is a working hypothesis, not a finding. The crash is not
attributed to the shared test environment work of PYPOST-1419.

### Scope

In scope:

- The abnormal worker exit after passing results for the delete open tabs integration test
  file.
- Whatever lifecycle or teardown behavior is shown to cause it, wherever it lives.

Out of scope:

- The similar crash of the library manager UI tests, tracked by
  [PYPOST-1441](https://pypost.atlassian.net/browse/PYPOST-1441).
- Other follow-ups of PYPOST-1419, new tab or collection features, and unrelated cleanup.

### Business entities

| Entity | Relevant attributes | Interaction |
| --- | --- | --- |
| Quality gate run | Scope (focused or full), verdict | Runs test files and reports a verdict |
| Test worker | Exit status (normal or abnormal) | Runs a test file; its exit affects verdict |
| Delete open tabs integration tests | 4 checks with time limits | Verify open-tab closure and persisted tab state on request or collection deletion |
| Collections and open tabs | Requests, collections, open tabs, saved tab state | The product area under test |
| Crash evidence | Exit code, diagnostic, environment | Justifies the cause and the fix |

### Non-functional requirements

- **Reliability**: the verdict for this file is repeatable for the same code and environment.
- **Performance**: compared on the same machine with the starting commit, using reported
  test run durations, the median of 5 focused runs of this file grows by no more than 1
  second, and the median of 3 full suite runs grows by no more than 10%. With no code
  change (outcome C), no comparison is needed.
- **Bounded execution**: reproduction and verification runs cannot hang indefinitely.
- **Security**: collected diagnostics contain no credentials or other secrets.

### Constraints and assumptions

- Work is limited to this Jira issue; repository operations go through Make targets only.
- The crash is sensitive to the environment. The environment in which it was first seen
  (including dependency versions) is not recorded in the source report.
- A passing run alone does not prove the defect is gone, given its intermittent nature.
- The task starts from commit `d65b2f05`.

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
  A: [PYPOST-1315](https://pypost.atlassian.net/browse/PYPOST-1315),
  [PYPOST-1357](https://pypost.atlassian.net/browse/PYPOST-1357), and
  [PYPOST-1441](https://pypost.atlassian.net/browse/PYPOST-1441) addressed crashes after
  passing results. A common cause here is not established.

Sources: [PYPOST-1442](https://pypost.atlassian.net/browse/PYPOST-1442),
`ai-tasks/PYPOST-1419/60-tech-debt.md` (follow-up item 7).
