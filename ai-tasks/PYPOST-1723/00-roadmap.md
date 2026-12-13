# Roadmap: PYPOST-1723

## Task Metadata

- **Implementation language**: Python (pytest characterization tests only for
  `McpProcessSupervisor._monitor_loop` in `pypost/core/mcp_process_supervisor.py`; no production
  change)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Artifact: `ai-tasks/PYPOST-1723/10-requirements.md`.
  - Business reason: epic PYPOST-1648 (audit PYPOST-1616 `F-P1-003`, P1) must decompose
    `_monitor_loop` (hotspot row 2, `DCF-2`); PYPOST-1647 (lock discipline) and PYPOST-1724
    (`DCF-2b`, decomposition) both rewrite it. No test drives the loop body directly, so both
    would refactor the worker-health watchdog (crash restart, OOM kill, hung-worker kill) blind.
    This child (`DCF-2a`) adds the safety net first; it changes no product behaviour.
  - Sources read: Jira PYPOST-1723 (description, 6 AC, 0 comments), PYPOST-1724 (description,
    6 AC, 1 comment: re-anchor on qualnames), PYPOST-1647 (description, 5 AC), JQL of open
    issues naming the supervisor; PYPOST-1672 `20-architecture.md` § DCF-2a / DCF-2b,
    `50-observability.md` § PYPOST-1723 / PYPOST-1724, `60-tech-debt.md` TD-11 / TD-12;
    `PYPOST-1648/decomposition-notes.md`; `function-complexity-caps.toml:138`; the target
    (`:743`-`:1082`), `__init__` (`:105`), `shutdown` (`:507`), `_stop_reader` (`:589`),
    `_apply_ipc_message` pong path (`:714`), the three policy models
    (`pypost/models/settings.py:13`, `:33`, `:56`), `make_message`; the 9 covering files.
  - Baseline `make complexity-report MODULE=pypost/core/mcp_process_supervisor.py` at
    `c7327154`: `McpProcessSupervisor._monitor_loop` 340 / 65 / 10, equal to the registry seed
    (`:138`, `65 / 10`) and the audit. This task does not touch the registry (Jira AC-1 N/A).
  - Ordering (Jira AC-6): none required. PYPOST-1647 is To Do (not started), so this child lands
    before it as planned; PYPOST-1724 is To Do and blocked by PYPOST-1647 and this issue.
    Last module change `ab9f7ee4` (PYPOST-1565).
  - Probe (scratch file run via `make test PYTEST_ARGS=…`, not committed; 5 / 5 passed):
    confirmed exit while starting (`failed`, `started_event`, ERROR `:800`, no callback, no pipe
    close), running exit with restart (callback `(id, 1, 0.1, 1)`, INFO `:853`, then thread
    `mcp-restart-<id>` with the deadline already `None`), hard RSS (WARNING `:895` then ERROR
    `:914`, `terminate`, `join(0.2)`, `kill`, `join(0.2)`, `close`, callback exitcode `-9`),
    heartbeat timeout with restart (send swallowed `BrokenPipeError`, ERROR `:953`, INFO `:989`,
    no `kill` when `terminate` suffices) and callback exception (ERROR `:1069` with traceback,
    monitor thread still alive).
  - Covering files: `make test` of the 9 Jira files at `c7327154`: 8 / 9 files pass;
    `test_mcp_process_autorestart_repro.py` fails only in
    `test_initial_start_failure_does_not_trigger_auto_restart` (`:896`, `OSError: [Errno 98]`,
    also alone) = pre-existing baseline `FT-6` (PYPOST-1620, owner PYPOST-1553).
  - Coverage finding: 55 tests in the 9 files run the real monitor thread with spawned
    workers; 15 tests in 5 files reach a transition (14 pass at HEAD; `:896` is FT-6). 6 of
    the 12 log sites, every `last_error` text, the kill-escalation order, the fan-out order,
    callback errors, and the `started_event` contract are unpinned (§ Existing Test Coverage).
  - Step 3 shape: no red element is possible (no production change, no defect in scope); the
    deliverable is a green suite whose strength is proven by a recorded mutation matrix.
  - Review: FAIL (2 gaps: pin uncaught tick exception as FR-14 known defect; test count 15)
    → fixed by orchestrator → PASS

- [x] **STEP 2: High-Level Architecture Design**
  - Artifact: `ai-tasks/PYPOST-1723/20-architecture.md` (test-suite design; no production
    design).
  - Harness: fakes (`FakeProcess`, `FakeConn`, `FakeReaderThread`, shared `Journal`), scripted
    `rss_sampler`, `_attempt_restart` recorder, callback recorders, `threading.excepthook`
    capture; `NowProbe` worker reads the tick's `now` from `last_rss_sample_at` for exact
    `>=` / `>` boundaries without clock patching (NFR-3).
  - Drive: sync mode (constructor thread stopped, `_monitor_stop = TickBudget(n)`,
    `_monitor_loop()` called in the test thread) for 39 CH; real thread with
    `Event.wait(5.0)` for 4 CH (FR-1 identity / stop, round trip, callback-error continuation,
    FR-14 thread death).
  - Case matrix CH-01..CH-43 covers FR-1..FR-12, FR-14 and every Step 1 gap; FR-13 asserted by
    absence (no metric assertion).
  - Log contract: C1 (exact per-test log list on the module logger) + C2 (Step 3 adds six
    supervisor ERROR prefixes to `tests/expected_log_allowlist.yaml` and bumps
    `baseline_error_count` by the measured count; CI log file sees caplog'd ERROR lines).
  - Step 3: no red test (`N/A — no behavioral change`); 27-row mutation matrix with killing CH,
    20-run stability, 9 covering files once.
  - Step 8 doc rows: `function_complexity_gate.md:168`/`:179`, `maintainability_audit.md:206`,
    `mcp_process_isolation.md:555` (doc says 100 ms; code ticks 50 ms).
  - Review: FAIL (6 gaps: CH-17/33 `retry_count=3`; CH-43 heartbeat on; CH-42 same-tick insert;
    lost queued restart asserted; CH-35/37 clock independence; FR-12 mutation 27) → fixed by
    orchestrator → PASS
- [x] **STEP 3: Failing Repro Test**
  - [/] Green characterization suite + mutation matrix (no red test: test-only task)
  - Red test: `N/A — no behavioral change` (test-only task; FR-14 pinned as-is, not fixed);
    strength proven by the mutation matrix instead (`25-failing-repro.md`).
  - Suite: `tests/test_mcp_monitor_loop_characterization.py` — CH-01..CH-44, 60 test items,
    `pytestmark = pytest.mark.timeout(30)`; green on `c7327154`.
  - Allowlist: `tests/expected_log_allowlist.yaml` — six `pypost.core.mcp_process_supervisor`
    ERROR prefixes; `baseline_error_count` 195 → 231 (+36 measured; the pin in
    `tests/test_verify_test_log_guardrails.py` moved with it at the commit gate). The covering
    files already emit unlisted supervisor ERROR lines. The new rules cover those lines too; their
    count is not measured and is not in the baseline (`25-failing-repro.md` § Log contract).
  - Mutation matrix: 27 rows (M25 has two variants, 28 runs). 28 / 28 killed, each by the
    planned CH; no survivor and no CH strengthened. After every mutation the module was
    restored from backup. The final `cmp` with `mps-orig.py` reported identical, and
    `git status pypost/` is empty.
  - Stability: 20 / 20 consecutive suite runs green (59 tests, about 1.4 s each).
  - 9 covering files: in one parallel run, 7 / 9 files passed. Failures were `FT-6` (`:896`)
    plus two load flakes (autorestart `:766` assert `:838`, stress_10x `:159`). Run alone,
    only `FT-6` fails.
  - `make lint` OK; `make verify-ai-tasks` OK.
  - Artifact: `ai-tasks/PYPOST-1723/25-failing-repro.md`.
  - Review fix loop: one review mutation survived, swapping check 4 (memory) with check 5
    (heartbeat). Added CH-44 `test_memory_check_runs_before_heartbeat_in_same_tick`; M28 (the
    swap) is now killed by CH-44, and `cmp` reported identical. ERROR count went 35 → 36, so
    the baseline is now 231. The suite ran 5 / 5 green with 60 tests. The rows were added to
    `20-architecture.md` (CH-44, M28) and `25-failing-repro.md`.
  - Review: FAIL (independent spot-check 13/14 killed; check-4 / check-5 order swap survived)
    → executor added CH-44 (kills it; module restored byte-identical; baseline 231) → PASS
- [x] **STEP 4: Development**
  - [x] No production change (Jira AC-1 N/A, AC-3): `git diff -- pypost/
    function-complexity-caps.toml` is empty; registry untouched.
  - [x] Gates: suite via `td-log run test` green (1 / 1 files); `make check-complexity` 73 / 0
    violations; `make complexity-report` `_monitor_loop` 340 / 65 / 10 unchanged;
    `make typecheck` baseline OK (175, no new); `make lint` and `make check-baseline-metrics`
    exit 0.
  - Artifact: `ai-tasks/PYPOST-1723/30-development.md`.
  - Review: PASS after 1 roadmap wording fix (combined Steps 4-6 review)
- [x] **STEP 5: Code Cleanup**
  - [x] Test module only. The module docstring range is now CH-01..CH-44. In `add_worker`, the
    bare `# type: ignore` is replaced by an `Any` local. No unused import, helper, or fixture.
    No assertion was changed. The CH-42 / CH-43 known-defect notes were checked.
  - [x] Allowlist edit checked: six rules and the +36 comment are accurate. Suite re-run after
    the edits: green. `make lint` OK.
  - Artifact: `ai-tasks/PYPOST-1723/40-code-cleanup.md`.
  - Review: PASS (combined Steps 4-6 review)
- [x] **STEP 6: Observability**
  - [x] No log or metric change (test-only). All 12 `_monitor_loop` log sites (text, level,
    logger) are mapped to the CH that pins each. FR-13: no metrics, none pinned.
  - [x] Allowlist: six supervisor ERROR prefixes; `baseline_error_count` 231.
  - Artifact: `ai-tasks/PYPOST-1723/50-observability.md`.
  - Review: PASS (combined Steps 4-6 review; 12 log sites → CH map verified)
- [x] **STEP 7: Technical Debt Analysis**
  - Artifact: `ai-tasks/PYPOST-1723/60-tech-debt.md` (TD-1..TD-12; 0 BLOCKER).
  - Owners verified by Jira reads (AC text): PYPOST-1645 + PYPOST-1635 (unmeasured ERROR
    baseline, guardrail make target), PYPOST-1639 (stress_10x `:159` flake), PYPOST-1553
    (`FT-6`), PYPOST-1662 (metrics), PYPOST-1655 (pinned swallow sites).
  - NEW Debt issues created by the orchestrator: PYPOST-1735 (FU-1, Medium, 5 SP) keep the
    monitor thread alive on a raising per-worker check, flips CH-42 / CH-43, lands after
    PYPOST-1724; PYPOST-1736 (FU-2, Low, 3 SP) autorestart `:766` / `:838` load flake.
  - The "Debt issue filed in Step 7" placeholder in the suite (TD-2) now cites PYPOST-1735.
    Not debt: `mcp_process_isolation.md:555` 100 ms (Step 8), PYPOST-1724 blocked by
    PYPOST-1647 (ordering).
  - Review: FAIL (3 gaps: CC +1 per `except` wording; PYPOST-1647 exitcode-after-kill
    coupling; memory sampler name) → fixed by orchestrator → PASS; owners verified in Jira
- [x] **STEP 8: Dev Docs**
  - [x] `doc/dev/mcp_process_isolation.md`: monitor tick 100 ms → 50 ms (`:745`); new
    § "Monitor loop characterization suite (PYPOST-1723)" under Automated tests; suite command.
  - [x] `doc/dev/function_complexity_gate.md` `_monitor_loop` owner row and
    `doc/dev/maintainability_audit.md` § Complexity Hotspots: PYPOST-1723 Done (suite path),
    PYPOST-1724 next; follow-ups PYPOST-1735, PYPOST-1736. Caps unchanged.
  - [x] Allowlist `195` mentions (`test_audit.md`, `observability_audit.md`) are dated audit
    snapshots: unchanged. `test_log_guardrails.md` `165` is an example: unchanged.
  - `make lint` OK; `make verify-ai-tasks` OK (569 tasks).
  - Artifact: `ai-tasks/PYPOST-1723/70-dev-docs.md`.
  - Review: PASS (tick period, check order, 12 log sites, 44 CH / 60 items, caps verified)
- [x] **COMMIT: Commit Changes**
  - `make check`: run 1 hit a new failure caused by this task —
    `test_verify_test_log_guardrails.py` pins `baseline_error_count` (195) → pin moved to 231.
    Run 2: lint OK, complexity 73 / 0 violations, test 506 passed / 13 failed: the 11 baseline
    files plus 2 load flakes (`test_collection_import_profile.py` CPU 107.6 ms > 100 ms;
    `test_mcp_process_reconfigure_repro.py` `wait_for_state` 15 s timeout), both green alone,
    reported on PYPOST-1636.

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1723/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1723/20-architecture.md` (test design: fakes, drive mode, case matrix)

### STEP 3: Failing Repro

- `tests/test_mcp_monitor_loop_characterization.py` (green on `c7327154`)
- `tests/expected_log_allowlist.yaml` (six supervisor ERROR rules, baseline bump; Step 2 C2)
- `ai-tasks/PYPOST-1723/25-failing-repro.md` (why no red test; mutation matrix; runs)

### STEP 4: Development

- No source change (Jira AC-1 N/A, AC-3); `ai-tasks/PYPOST-1723/30-development.md` records the
  gates (Jira AC-2, AC-4) and an empty `git diff` for `pypost/` and the registry (repeated
  runs: Step 3, `25-failing-repro.md`)

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1723/40-code-cleanup.md` (test module only)

### STEP 6: Observability

- `ai-tasks/PYPOST-1723/50-observability.md` (no new logs or metrics; pinned log sites listed)

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1723/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/` (`maintainability_audit.md`, `function_complexity_gate.md`, and the MCP process
  docs where they describe the monitor)

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
