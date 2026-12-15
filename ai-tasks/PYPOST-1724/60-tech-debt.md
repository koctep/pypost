# PYPOST-1724: Technical Debt Analysis

## Scope and Method

[PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724) splits
`McpProcessSupervisor._monitor_loop` (328 LOC / CC 59 / ND 8 at `c11d6d1a`) into a 4 / 2 / 1
loop, the module-level `_MonitorTick` dataclass (`:192`) and 19 private helpers (`:868`-`:1284`,
every `CC <= 8`, `ND <= 3`). Changed: `pypost/core/mcp_process_supervisor.py` (1412 -> 1518
lines), `function-complexity-caps.toml` (target lowered to 2 / 1, 19 keys added),
`tests/test_mcp_monitor_loop_characterization.py` (CH-45 / CH-46, +6 items),
`tests/expected_log_allowlist.yaml` and `tests/test_verify_test_log_guardrails.py`
(`baseline_error_count` 250 -> 255). New: `tests/test_mcp_monitor_loop_complexity.py`.

Evidence was collected read-only on 2026-12-14 at detached HEAD `c11d6d1a` plus the working
tree:

- Artifacts `10-requirements.md` .. `50-observability.md` (AC-1..AC-6, NFR-1..NFR-6, Risks,
  Step 4 gate table and load note, Step 6 broad-catch table).
- `make complexity-report MODULE=pypost/core/mcp_process_supervisor.py` on the working tree.
- `doc/dev/maintainability_audit.md` (§ Complexity Hotspots, TD table), precedents
  `ai-tasks/PYPOST-1647/60-tech-debt.md`, `ai-tasks/PYPOST-1723/60-tech-debt.md`,
  `ai-tasks/PYPOST-1720/60-tech-debt.md`, `ai-tasks/PYPOST-1620/60-tech-debt.md`.
- Jira reads only (no writes): PYPOST-1626, PYPOST-1637 (descriptions and AC); status,
  priority and SP of PYPOST-1553, 1636, 1645, 1655, 1731, 1732, 1733, 1734, 1735, 1739; open-issue
  JQL text search for `mcp_process_supervisor`, `_attempt_restart`, `_apply_ipc_message`,
  `stop_worker`, `_check_admission`, `get_process_rss_mb`. No open issue lowers the CC / ND of
  those five functions (TD-1).

## Shortcuts Taken

- **Verbatim moves only** (NFR-1, AC-3). Statements, log strings, catch extents and lock scope
  moved unchanged; the three failure-marking blocks and the repeated "restart exhausted"
  predicate stay separate (TD-3). No helper was simplified beyond what the move required.
- **No early return between checks.** Each check helper re-reads its own guard and returns
  `None` (20-architecture.md § Research), so a "handled" flag that would skip later guards
  was not introduced. This keeps the five checks sequential, as before.

## Code Quality Issues

- **Five other over-cap functions in the module** (TD-1), unregistered and unowned.
- **Module length 1518 lines, no `FILE_CAPS` entry** (TD-2); +106 lines from this task.
- **Near-clone failure marking** in checks 3 / 4 / 5 (TD-3).
- **`_MonitorTick` is a mutable accumulator** (TD-9): 19 helpers write records and tick lists
  by side effect; `restarting_events` uses positional/unnamed
  `tuple[str, int, float, _ExitSlot]` elements rather than a `NamedTuple` or dataclass.
- **Broad catches** remain where they were (TD-4); this task adds none.

## Missing Tests

- **Timeout markers:** `tests/test_mcp_monitor_loop_complexity.py` and
  `tests/test_mcp_monitor_loop_characterization.py` both set
  `pytestmark = pytest.mark.timeout(30)` (plus per-test 10 / 20 s); CH-45 / CH-46 drive the
  loop with a tick budget and fakes, no unbounded wait. No `do-testing` blocker.
- **No per-helper unit test.** Intended: behaviour is pinned at the loop level (CH-01..CH-46,
  66 items) so helpers can be reshaped by PYPOST-1735 / PYPOST-1739 without test churn.
- **Restart-failure branches** of `_attempt_restart` / `_handle_restart_failure` (outside the
  monitor) are still thin; [PYPOST-1637](https://pypost.atlassian.net/browse/PYPOST-1637) owns
  them (AC names both functions).
- **Caps equal to measured** is not asserted by the gate (TD-10).
- **Task-scoped complexity test is brittle** against later legitimate changes (TD-11).

## Performance Concerns

- None. One `_MonitorTick` allocation and about 10 bound-method calls per record per 50 ms
  tick replace inline code; lock scope and per-tick I/O are unchanged (NFR-5).

## Technical Debt Items

Blocker means one of PYPOST-1724's own Jira acceptance criteria (AC-1..AC-6) is broken.
Deferred work owned by another issue, or outside the task scope, is never a blocker here.

| ID | Item | Severity | Blocker for PYPOST-1724 | Owner / Jira |
| -- | ---- | -------- | ----------------------- | ------------ |
| TD-1 | Five functions of the module are over the epic caps and not registered (LOC / CC / ND): `_attempt_restart` 119 / 23 / 3, `_apply_ipc_message` 119 / 22 / 3, `stop_worker` 90 / 18 / 3, `_check_admission` 48 / 14 / 4, `get_process_rss_mb` 12 / 5 / 5. `make check-complexity` does not see them | Medium | NON-BLOCKER (out of scope: AC-1 names only `_monitor_loop` and its helpers) | **FU-1** — Jira: [PYPOST-1741](https://pypost.atlassian.net/browse/PYPOST-1741) (Debt, Medium, 8 SP). Not previously owned: PYPOST-1648 names six functions only; PYPOST-1626 splits modules / `FILE_CAPS`; PYPOST-1637 adds tests; PYPOST-1739 moves the spawn but has no CC AC; sibling trackers PYPOST-1732 / 1733 / 1734 cover other modules |
| TD-2 | `mcp_process_supervisor.py` is 1518 lines (1412 at `c11d6d1a`; Jira text of PYPOST-1626 cites 1,303) with no `FILE_CAPS` entry | Medium | NON-BLOCKER (NFR-3: no cap exists, none raised) | [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626) (Medium, To Do). Note: the monitor block `_monitor_loop` .. `_notify_unexpected` (`:863`-`:1284`) plus `_MonitorTick` and the 1647 primitives (`:113`-`:200`) is contiguous (NFR-4) and is the natural first module to cut out; move the registry keys with it |
| TD-3 | Near-clone failure marking kept separate: check 3 `_fail_running_exit` (`:992`, no `restarting` / `cancel_event` / deadline writes, immediate log), check 4 `_enforce_hard_memory_limit` (`:1098`, log first, then writes, condemns), check 5 `_fail_heartbeat_timeout` (`:1196`, writes first, deferred `restart_exhausted` via `_ExitSlot.log`); the `enabled and retry_count >= max_retries` predicate repeats | Low | NON-BLOCKER (NFR-1: write order and log timing differ, pinned by CH-45 / CH-46) | None needed (accepted). A behaviour-changing issue (PYPOST-1735) may unify them once CH tests are adapted; extracting the predicate alone is a safe pure refactor for any later edit |
| TD-4 | `_escalate_kill` (`:113`-`:124`) keeps `except Exception: pass`; the module has 20 `except Exception`, two of them in monitor helpers (`_notify_*`, logged); `_send_heartbeat_probe` catches pipe errors only | Medium | NON-BLOCKER (AC-3 / NFR-1: catches moved with the same extents) | [PYPOST-1655](https://pypost.atlassian.net/browse/PYPOST-1655) (Epic, Medium, To Do) |
| TD-5 | A raising check still ends the monitor thread (no per-record catch); CH-42 / CH-43 pin the defect | Medium | NON-BLOCKER (behaviour fix is out of scope; NFR-1) | [PYPOST-1735](https://pypost.atlassian.net/browse/PYPOST-1735) (Medium, 5 SP, To Do). Seam now: one `try` around the `_inspect_worker` call inside `_monitor_tick`'s `with`, so `_CondemnedProcesses.__exit__` still reaps every queued kill |
| TD-6 | `process.start()` runs under `_lock` in `spawn_worker` (`:379`) and `_spawn_restart_process` (`:1429`) | Medium | NON-BLOCKER (NFR-5: lock scope unchanged) | [PYPOST-1739](https://pypost.atlassian.net/browse/PYPOST-1739) (Medium, To Do). The record-state skip it needs belongs in `_inspect_worker` / `_check_unexpected_exit` |
| TD-7 | RSS sampler (`_check_memory`, `:1053`) and heartbeat `send` (`_send_heartbeat_probe`, `:1225`) still run under `_lock` | Low | NON-BLOCKER (NFR-5) | None needed (accepted as PYPOST-1647 TD-2). Both are now one helper each, so moving them to `_fan_out_tick` is local; note for PYPOST-1735 / PYPOST-1739 |
| TD-8 | "No `is_alive` / `state` / `last_error` / `_read_reaped` inside the lock phase" (self-deadlock, PYPOST-1647 TD-13) is a docstring rule; Step 4 checked it by `grep`, no test guards new helpers | Low | NON-BLOCKER (S1-S6 and CH pass; grep clean) | None needed (accepted), note for PYPOST-1735 / PYPOST-1739: re-run the grep from `30-development.md` § Invariants kept on any new helper |
| TD-9 | `_MonitorTick` (`:192`) is a mutable accumulator; helpers act by side effect; `restarting_events` tuple is positional | Low | NON-BLOCKER (design choice, 20-architecture.md) | None needed (accepted); a named tuple is optional in any later edit |
| TD-10 | `make check-complexity` and the new complexity test check measured `<=` cap, not cap `==` measured; AC-1 equality was checked by hand (Steps 4-5) | Low | NON-BLOCKER | [PYPOST-1731](https://pypost.atlassian.net/browse/PYPOST-1731) (Low, 2 SP, To Do) |
| TD-11 | `tests/test_mcp_monitor_loop_complexity.py` hard-codes `MODULE`, a 35-name baseline and exact PYPOST-1647 primitive caps (`registry == frozen`): a module split, a lowered primitive cap or a new unregistered def in the module fails it | Low | NON-BLOCKER (AC-1 evidence; intended ratchet) | None needed (accepted), note for PYPOST-1626 (update `MODULE` / qualnames), PYPOST-1655 (`_escalate_kill` cap) and FU-1 (register any new def, as the test demands) |
| TD-12 | `baseline_error_count` 250 -> 255 (+5 test-only ERROR records from CH-45 / CH-46; total creep 195 -> 255 since PYPOST-1615) | Low | NON-BLOCKER (all prefixes allowlisted; pin updated with the YAML) | [PYPOST-1645](https://pypost.atlassian.net/browse/PYPOST-1645) (Medium, 5 SP, To Do; ratchet the allowlist down by tagging `caplog`-asserted errors) |
| TD-13 | NON-BLOCKER — pre-existing `FT-6`: `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart` (`Address already in use`), also fails alone at `c11d6d1a` | Medium | NON-BLOCKER — pre-existing | [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553) (Medium, 2 SP, To Do); listed in the PYPOST-1620 baseline |
| TD-14 | NON-BLOCKER — pre-existing load flakes: `*_under_concurrent_load` start timeouts in `tests/test_mcp_process_stress_10x.py` and `tests/test_mcp_process_isolation_repro.py::test_process_mode_variable_isolation_under_concurrent_load` (~37 s, `mcp_process_runner_start_failed ... TimeoutError`) in 12- / 13-file parallel runs; both files pass alone twice | Low | NON-BLOCKER — pre-existing (start path not changed) | [PYPOST-1639](https://pypost.atlassian.net/browse/PYPOST-1639) (High, To Do; stress / isolation modules under parallel load); GUI-side crashes of the full suite: [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) (Highest, To Do) |

**Blocker verdict: 0 BLOCKER items.** AC-1: `_monitor_loop` 2 / 1, 19 helpers `CC <= 8`,
`ND <= 3`, caps = measured, `make check-complexity` 111 entries / 0 violations. AC-2: CH suite
66 / 66 (60 unchanged + CH-45 / CH-46), lock discipline 7 / 7, covering files as before (only
TD-13). AC-3: 12 log emitters identical (Step 6 AST multiset), no signature / callback / IPC
change. AC-4: `make lint`, `make typecheck` (175 known), `make check-baseline-metrics` exit 0.
AC-5: timeout markers present. AC-6: ordering and interplay recorded in the roadmap Step 1.

New Jira issues created (Phase D): **1** (FU-1 → [PYPOST-1741](https://pypost.atlassian.net/browse/PYPOST-1741)).

## Notes for Follow-on Issues

- **PYPOST-1735**: add the per-record catch in `_monitor_tick` around `_inspect_worker`, inside
  `with _CondemnedProcesses() as condemned, self._lock:`; a decided kill must already be in
  `tick.condemned` before a later check can raise. CH-42 / CH-43 flip; the helper split means
  the rest of the CH suite should not change.
- **PYPOST-1739**: the "spawning" skip goes in `_inspect_worker` (or the guards of
  `_check_unexpected_exit` / `_check_heartbeat`); `_queue_due_restart` is the only queue path.
- **PYPOST-1626**: see TD-2 and TD-11; keep the registry keys and CH test imports in step.
- **PYPOST-1637**: complementary; its restart-failure tests touch `_attempt_restart`, which
  FU-1 will reshape. Land PYPOST-1637 first, or FU-1 adds its characterization.

## Follow-up Tasks

### FU-1 (Debt, Medium, 8 SP) — Jira: [PYPOST-1741](https://pypost.atlassian.net/browse/PYPOST-1741)

- **Title:** Lower `McpProcessSupervisor._attempt_restart`, `_apply_ipc_message`,
  `stop_worker`, `_check_admission` and `get_process_rss_mb` to CC < 15 / ND <= 3 and register
  them.
- **Description:** After PYPOST-1724 the supervisor's monitor is within the epic PYPOST-1648
  caps, but five other functions of `pypost/core/mcp_process_supervisor.py` are over them and
  have no `function-complexity-caps.toml` key, so the gate does not see them (LOC / CC / ND):
  `_attempt_restart` 119 / 23 / 3, `_apply_ipc_message` 119 / 22 / 3, `stop_worker`
  90 / 18 / 3, `_check_admission` 48 / 14 / 4, `get_process_rss_mb` 12 / 5 / 5. Pure
  refactor, as PYPOST-1720..PYPOST-1724. Coordinate with PYPOST-1739 (spawn outside the lock
  touches `_attempt_restart` / `_spawn_restart_process`), PYPOST-1637 (restart-failure tests),
  PYPOST-1626 (module split; follow its layout if it lands first) and PYPOST-1655 (catches in
  `stop_worker` / `_apply_ipc_message` keep their extents here). Source:
  `ai-tasks/PYPOST-1724/60-tech-debt.md` TD-1.
- **Acceptance criteria:**
  - The five functions and every extracted helper measure `CC < 15`, `ND <= 3` under
    `make check-complexity`, registered at measured values with `# Target:` comments per
    `doc/dev/function_complexity_gate.md`; no cap is raised.
  - Characterization tests pin IPC message handling (each message type, unknown / stale
    messages), `stop_worker` escalation and timeouts, admission rejections and the restart
    attempt / failure paths before the split, and pass unchanged after it; the PYPOST-1723 CH
    suite and `tests/test_mcp_supervisor_lock_discipline.py` pass unchanged.
  - No log event, format string, callback or IPC message changes; lock scope unchanged.
  - `make lint`, `make typecheck`, `make check-baseline-metrics` exit 0; `make test` has no new
    failures; new tests use `pytest.mark.timeout` and bounded waits.

### Existing owners, no action here

- PYPOST-1626 (TD-2), PYPOST-1655 (TD-4), PYPOST-1735 (TD-5), PYPOST-1739 (TD-6),
  PYPOST-1731 (TD-10), PYPOST-1645 (TD-12), PYPOST-1637 (restart-failure coverage).
- Pre-existing test failures, `NON-BLOCKER — pre-existing`: TD-13 (PYPOST-1553), TD-14
  (PYPOST-1639, PYPOST-1636).
- Accepted, no issue: TD-3, TD-7, TD-8, TD-9, TD-11 (notes above).
