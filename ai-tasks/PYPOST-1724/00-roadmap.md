# Roadmap: PYPOST-1724

## Task Metadata

- **Implementation language**: Python (behaviour-preserving refactor of
  `pypost/core/mcp_process_supervisor.py`; pytest characterization tests)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Artifact: `ai-tasks/PYPOST-1724/10-requirements.md`.
  - Business reason: epic PYPOST-1648 (audit PYPOST-1616 `F-P1-003`, P1) requires every
    function at `CC < 15`, `ND <= 3`; `McpProcessSupervisor._monitor_loop` is hotspot row 2
    (`DCF-2b`). It is the only watchdog of MCP worker processes (crash restart, memory
    ceiling, heartbeat), and its 328-line, five-check tick is the hardest supervisor code to
    change safely.
  - Sources read: task brief (Jira PYPOST-1724 summary, 6 AC, comment "re-anchor on
    qualnames"), PYPOST-1672 `20-architecture.md` § DCF-2b, `PYPOST-1648/decomposition-notes.md`
    (PYPOST-1724), PYPOST-1723 roadmap (CH-01..CH-44, 60 items), PYPOST-1647 `60-tech-debt.md`
    (§ Notes for Follow-on Issues, TD-1, TD-2, TD-13, TD-19), `doc/dev/lock_discipline.md`,
    `function-complexity-caps.toml`, `scripts/audit_baseline_metrics.py` (`FILE_CAPS`),
    `mypy-baseline.json`, the module at `c11d6d1a`, both supervisor test suites.
  - Re-anchor (Jira cites `:743`, 340 / 65 / 10): at `c11d6d1a` `_monitor_loop` starts at
    `:851` (span 851–1178) and measures 328 / 59 / 8 (PYPOST-1647 lowered the cap).
  - Baseline `make complexity-report MODULE=pypost/core/mcp_process_supervisor.py` at
    `c11d6d1a` (LOC / CC / ND), monitor-related rows:
    - `McpProcessSupervisor._monitor_loop` 328 / 59 / 8 (registry 59 / 8, target PYPOST-1724)
    - `_escalate_kill` 11 / 4 / 3; `_CondemnedProcesses.__init__` / `__enter__` 2 / 1 / 0;
      `.add` 9 / 1 / 0; `.__exit__` 8 / 3 / 2; `_reap_condemned` 17 / 3 / 2 (all registered,
      `# Target: PYPOST-1724`, measured = cap)
    - Unregistered, unchanged by this task: `_set_event` 5 / 1 / 0, `_read_reaped` 20 / 4 / 3,
      `_spawn_restart_process` 49 / 5 / 3, `_handle_restart_failure` 63 / 11 / 3.
    - Other over-limit functions of the module, out of scope (no registry key):
      `_check_admission` 48 / 14 / 4, `stop_worker` 90 / 18 / 3, `_apply_ipc_message`
      119 / 22 / 3, `_attempt_restart` 119 / 23 / 3, `get_process_rss_mb` 12 / 5 / 5.
  - File-size gate: module 1412 lines; no `FILE_CAPS` / `AUDIT_ERA_LOC` entry in
    `scripts/audit_baseline_metrics.py` and no `mypy-baseline.json` entry, so added helper
    lines hit no cap (headroom unbounded); keep the growth modest for PYPOST-1626.
  - Baseline tests at `c11d6d1a`: `make test PYTEST_ARGS="<suite files>"` with
    `tests/test_mcp_monitor_loop_characterization.py` and
    `tests/test_mcp_supervisor_lock_discipline.py` → 2 / 2 files passed (60 + 6 items).
  - Ordering (Jira AC-6): PYPOST-1647 Done (`c11d6d1a`, hard), PYPOST-1723 Done (`87f3c970`,
    hard), PYPOST-1717 Done (soft; `make check-complexity` available, FR-12 fallback does not
    apply); lands before PYPOST-1626 (To Do) or follows its layout.
  - Interplay: PYPOST-1655 (broad catch not narrowed; it now lives in module-level
    `_escalate_kill` `:113–124`, outside `_monitor_loop`, since PYPOST-1647); PYPOST-1637
    (complementary coverage); PYPOST-1735 (monitor-thread survival, lands after; flips CH-42 /
    CH-43); PYPOST-1739 (spawn outside the lock, lands after; needs the check helpers).
  - Plan deltas vs § DCF-2b: `_terminate_process` is obsolete (kills go through
    `condemned.add`); the two `mcp_worker_restart_scheduled` paths differ in timing (check 3
    logs at once, check 5 logs after the kill through `_ExitSlot.log`); `_stop_reader` exists,
    so a `_stop_readers` helper name is a near-collision to handle in Step 2.
  - Review: FAIL (5 fixable: `_escalate_kill` span, FR-13 step owner, FR-4 reader wording,
    FR-9 `is_alive` count, roadmap template lines) → fixed by orchestrator → PASS
- [x] **STEP 2: High-Level Architecture Design**
  - Artifact: `ai-tasks/PYPOST-1724/20-architecture.md`.
  - Design: `_monitor_loop` → `while wait(0.05): _monitor_tick(time.monotonic())`; module-level
    `_MonitorTick` dataclass (now, `condemned`, four per-tick lists); 19 private methods after
    the target: lock phase `_monitor_tick` → `_inspect_worker` → checks 1–5
    (`_reset_healthy_retry_counter`, `_queue_due_restart`, `_check_unexpected_exit`,
    `_check_memory`, `_check_heartbeat`) and sub-helpers; post-lock `_fan_out_tick` →
    `_notify_restarting`, `_notify_unexpected`. Predicted target 2 / 1, helpers `CC <= 8`,
    `ND <= 3`.
  - No early continue exists at `c11d6d1a`: each check re-reads its guard, so helpers return
    `None` (a "handled" bool would skip guard evaluation); shared `_schedule_restart` holds the
    seven writes only, both `restart_scheduled` log paths stay in their callers.
  - Failure-marking near-clones (checks 3 / 4 / 5) kept separate (write order differs).
  - Coverage audit (FR-13): gaps → CH-45 (`reaped` cleared during the lock phase for checks
    4 / 5, untouched for check 3) and CH-46 (log timing vs kill, reader close, callback, for
    check-3 immediate and check-5 deferred lines). Reap error path covered by S6.
  - Baseline re-run at `c11d6d1a`: `make test PYTEST_ARGS="<CH suite> <lock suite>"` → 2 / 2
    files passed.
  - Review: FAIL (2 fixable: CH-46 lock-held probe for the check-3 line; heartbeat_timeout
    ERROR line placed in the check-5 sequences) → fixed by orchestrator → PASS
- [x] **STEP 3: Failing Repro Test**
  - Artifact: `ai-tasks/PYPOST-1724/25-failing-repro.md`. Behavioural red: `N/A — no
    behavioral change` (pure refactor); red element is the AC-1 complexity gate.
  - Red: `tests/test_mcp_monitor_loop_complexity.py` → 3 failed, 2 passed (`_monitor_loop`
    59 / 8 measured and capped, no helper extracted; baseline 35 names, primitive caps green).
  - Characterization: CH-45 (`reaped` during the lock phase, 3 items) and CH-46 (log timing
    vs kill / fan-out with lock-held probe, 3 items) appended to
    `tests/test_mcp_monitor_loop_characterization.py` → 66 passed (60 + 6), 3 runs stable.
  - Before-state: `tests/test_mcp_supervisor_lock_discipline.py` 7 passed; 9 covering files
    56 items, 55 passed, 1 known baseline `FT-6` (autorestart `:939`, `Errno 98`, also alone).
  - Mutation sanity reasoned (no `pypost/` edits); ERROR log +5 (allowlisted prefixes),
    allowlist baseline unchanged (within margin 5). `make lint`, `make verify-ai-tasks` OK.
  - Review: PASS. Orchestrator applied the advisory: `baseline_error_count` 250 → 255 in
    `tests/expected_log_allowlist.yaml` (PYPOST-1724 comment) and the pin in
    `tests/test_verify_test_log_guardrails.py` (PYPOST-1723 precedent).
- [x] **STEP 4: Development**
  - Artifact: `ai-tasks/PYPOST-1724/30-development.md`.
  - [x] Added `_MonitorTick` (after `_reap_condemned`); `_monitor_loop` now calls
    `_monitor_tick(time.monotonic())` per wait; `with` line kept verbatim in `_monitor_tick`.
  - [x] Extracted 19 helpers after `_monitor_loop`, measured (CC / ND), all = estimate:
    `_monitor_tick` 2 / 2, `_inspect_worker` 1 / 0, `_reset_healthy_retry_counter` 6 / 1,
    `_queue_due_restart` 5 / 1, `_check_unexpected_exit` 7 / 1, `_handle_running_exit` 3 / 1,
    `_fail_running_exit` 3 / 1, `_schedule_restart` 1 / 0, `_running_and_alive` 4 / 0,
    `_check_memory` 5 / 1, `_update_soft_memory_warning` 6 / 2,
    `_enforce_hard_memory_limit` 3 / 1, `_check_heartbeat` 8 / 1,
    `_handle_heartbeat_timeout` 3 / 1, `_fail_heartbeat_timeout` 3 / 1,
    `_send_heartbeat_probe` 2 / 1, `_fan_out_tick` 3 / 1, `_notify_restarting` 4 / 3,
    `_notify_unexpected` 4 / 3.
  - [x] `_monitor_loop` 328 / 59 / 8 → 4 / 2 / 1 (LOC / CC / ND); module 1412 → 1518 lines.
  - [x] Registry: `_monitor_loop` cap 59 / 8 → 2 / 1; 19 helper keys at measured values;
    no cap raised. Catches: `_send_heartbeat_probe` (pipe errors), `_notify_*`
    (`except Exception`), `_escalate_kill` unchanged (PYPOST-1655). No deviation from design.
  - [x] Tests: complexity 5 / 5, CH 66 / 66, lock discipline 7 / 7, covering files as
    before (only `FT-6`; two concurrent-load start timeouts pass alone), reconfigure 12,
    registry lock 27. `make check-complexity` 0 violations; lint, typecheck,
    check-baseline-metrics OK.
  - Review: PASS (line-by-line equivalence audit; log strings byte-identical; caps = measured).
    Orchestrator refreshed the stale allowlist paragraph in `25-failing-repro.md`.
- [x] **STEP 5: Code Cleanup**
  - Artifact: `ai-tasks/PYPOST-1724/40-code-cleanup.md`.
  - Changed: 3 one-line docstrings (`_monitor_tick`, `_running_and_alive`, `_fan_out_tick`)
    made precise; no statement, log string or catch changed; module stays 1518 lines.
  - Checked clean: placement (19 helpers directly after `_monitor_loop`, call order), dead
    code, unused imports / variables, debug prints, type hints, "check N" numbering (matches
    the old `# 1.` .. `# 5.` comments), moved comments still accurate.
  - Re-measured: every CC / ND = Step 4 = registry (`_monitor_loop` 2 / 1); no cap changed.
    `make check-complexity` 111 entries, 0 violations; `make lint`, `make typecheck` (175
    known, none new) exit 0.
  - Tests after Steps 5 and 6: complexity, CH and lock-discipline files → 3 / 3 passed.
  - Review: PASS (docstrings match code; no dead code; caps = measured).
- [x] **STEP 6: Observability**
  - Artifact: `ai-tasks/PYPOST-1724/50-observability.md`. `td-log observability` run first.
  - No code change (AC-3 freeze). AST comparison of the monitor path: 12 emitters before and
    after (10 `logger.*`, 2 deferred `exit_slot.log`), multiset equal; `_reap_condemned`
    emitters untouched. Inventory with helper locations and pinning CH tests recorded.
  - No new ERROR record in production paths; all monitor ERROR prefixes already allowlisted;
    `baseline_error_count` 255 consistent with the guardrail pin; no rule added.
  - `funcName` / `lineno` change only; no formatter prints them.
  - Recommendation only: no per-tick DEBUG; a rate-limited decision summary from
    `_fan_out_tick` or a liveness metric if PYPOST-1735 / PYPOST-1661 need it.
  - Review: FAIL (ERROR-record count sentence in `50-observability.md`) → fixed by
    orchestrator → PASS (12 = 12 emitters identical).
- [x] **STEP 7: Technical Debt Analysis**
  - Artifact: `ai-tasks/PYPOST-1724/60-tech-debt.md` (TD-1..TD-14).
  - Blocker verdict: 0 BLOCKER items (AC-1..AC-6 hold; timeout markers present).
  - Existing owners: PYPOST-1626 (module 1518 lines, no `FILE_CAPS`), PYPOST-1655
    (`_escalate_kill` broad catch), PYPOST-1735 (monitor-thread survival, CH-42 / CH-43),
    PYPOST-1739 (spawn under `_lock`), PYPOST-1731 (cap == measured), PYPOST-1645
    (`baseline_error_count` 255), PYPOST-1637 (restart-failure coverage).
  - Pre-existing, NON-BLOCKER: `FT-6` (PYPOST-1553); `*_under_concurrent_load` start timeouts
    (PYPOST-1639, PYPOST-1636).
  - Accepted, no issue: near-clone failure marking of checks 3 / 4 / 5, sampler / heartbeat
    send under `_lock`, docstring-only self-deadlock rule, `_MonitorTick` accumulator,
    task-scoped complexity test coupling.
  - FU proposals (to be created by the orchestrator):
    - FU-1 (Debt, Medium, 8 SP): Lower `McpProcessSupervisor._attempt_restart`,
      `_apply_ipc_message`, `stop_worker`, `_check_admission` and `get_process_rss_mb` to
      CC < 15 / ND <= 3 and register them.
  - Review: FAIL (2 fixable in `60-tech-debt.md`: helper/block line spans `:868-:1284` /
    `:863-:1284` and `restarting_events` positional-tuple wording) → fixed by fix subagent
    → PASS.
- [x] **STEP 8: Dev Docs**
  - Updated `doc/dev/function_complexity_gate.md`: summary count examples `92` → `111`;
    owner table updated for PYPOST-1724 Done (`_monitor_loop` `2 / 1`, 19 helpers
    `_monitor_tick` .. `_notify_unexpected` at `CC <= 8`, `ND <= 3`, plus the six PYPOST-1647
    deferred-kill primitives kept verbatim); all PYPOST-1648 children `PYPOST-1718..PYPOST-1724`
    marked Done.
  - Updated `doc/dev/maintainability_audit.md`: marked `TD-3` (PYPOST-1648) Done (all eight
    children `PYPOST-1717`–`PYPOST-1724` completed, all six hotspots below `CC < 15`,
    `ND <= 3`); updated item 3 with PYPOST-1724 results (`CC 2` / `ND 1`, `_MonitorTick`
    per-tick dataclass accumulator and 19 registered helpers at `CC <= 8`, `ND <= 3`); added
    `PYPOST-1741` tracking the remaining five over-cap functions in
    `mcp_process_supervisor.py` (`_attempt_restart`, `_apply_ipc_message`, `stop_worker`,
    `_check_admission`, `get_process_rss_mb`).
  - Updated `doc/dev/mcp_process_isolation.md`: documented the PYPOST-1724 `_monitor_loop` →
    `_monitor_tick` / `_MonitorTick` / `_inspect_worker` / `_fan_out_tick` architecture in
    `McpProcessSupervisor` and the characterization section; added
    `tests/test_mcp_monitor_loop_complexity.py` to test commands; updated characterization
    counts (`CH-01..CH-46`, 66 items; 42 sync + 4 real-thread), CH-45 / CH-46 coverage,
    PYPOST-1735 seam note, PYPOST-1724 artifact links, and `PYPOST-1741` reference.
  - Updated `doc/dev/lock_discipline.md`: updated L1 deferred-kills description to reference
    `_monitor_tick`, `_MonitorTick`, `_inspect_worker`, `_enforce_hard_memory_limit`,
    `_handle_heartbeat_timeout`, `_fan_out_tick`, `_notify_restarting` / `_notify_unexpected`,
    the lock-phase helper self-deadlock rule, and the updated characterization section anchor.
  - Verification: `make lint` OK, `make verify-ai-tasks` OK, `make check-complexity` 111
    entries / 0 violations; no edits to `pypost/` or `tests/`.
  - Review: FAIL (1 fixable in `maintainability_audit.md` / `00-roadmap.md`: `_MonitorTick`
    is a field-only dataclass accumulator, not registered in `function-complexity-caps.toml`)
    → fixed by fix subagent → PASS.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1724/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1724/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1724/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1724/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1724/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/function_complexity_gate.md`
- `doc/dev/maintainability_audit.md`
- `doc/dev/mcp_process_isolation.md`
- `doc/dev/lock_discipline.md`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
