# PYPOST-1723: Technical Debt Analysis

## Scope and Method

[PYPOST-1723](https://pypost.atlassian.net/browse/PYPOST-1723) is test-only. It adds
`tests/test_mcp_monitor_loop_characterization.py` (CH-01..CH-44, 60 items) for
`McpProcessSupervisor._monitor_loop` (`pypost/core/mcp_process_supervisor.py:743`-`:1082`,
340 / 65 / 10, unchanged). It also adds six supervisor ERROR rules to
`tests/expected_log_allowlist.yaml` (`baseline_error_count` 195 -> 231). No `pypost/` or
registry change.

Evidence was collected read-only on 2026-12-13 at detached HEAD `c7327154` plus the working tree:

- Artifacts `10-requirements.md` .. `50-observability.md` (FR-14, NFR-2 / NFR-3, Risks, Step 3
  log contract and covering-file runs).
- `scripts/verify_test_log_guardrails.py:73`-`:84`: allowed ERROR lines still count toward
  `baseline_error_count`; rules only remove lines from the "unlisted" list.
- `function-complexity-caps.toml` (`_monitor_loop` `65 / 10`, `# Target: PYPOST-1724`) and
  `doc/dev/function_complexity_gate.md:161` (caps are never raised).
- Jira reads only: JQL of open issues naming the monitor, supervisor, watchdog, excepthook,
  guardrail, flake, autorestart; descriptions and AC of PYPOST-1647, PYPOST-1724 (links: blocked
  by PYPOST-1647 and PYPOST-1723), PYPOST-1655, PYPOST-1662, PYPOST-1637, PYPOST-1645,
  PYPOST-1635, PYPOST-1639, PYPOST-1553, PYPOST-1636, PYPOST-1682, PYPOST-1583.

## Shortcuts Taken

- **FR-14 pinned, not fixed** (TD-1). The task is a safety net with no production change, so
  the known defect is pinned as-is by CH-42 / CH-43; their docstrings cite a placeholder (TD-2).
- **Mutation matrix run by hand** (TD-8). The 28 mutation runs that prove suite strength are
  recorded in `25-failing-repro.md`; there is no make target to repeat them.

## Code Quality Issues

- **Seams on private names** (TD-3). Per NFR-2 the suite writes `_workers` under `_lock`,
  replaces `_monitor_stop` with `TickBudget` (`:238`; one `wait()` call = one tick), and
  patches `_attempt_restart`. PYPOST-1724's plan keeps
  `while not self._monitor_stop.wait(0.05): self._monitor_tick(...)`, and its AC-2 requires
  this suite to pass unchanged. PYPOST-1647's AC rename none of these names.
- **Pinned swallow sites** (TD-10). CH-26 (`:1017`) and CH-29 (`:1083`) pin the broad kill
  catches (`:935`, `:968`) and the listed `send` errors (`:1043`). When PYPOST-1655 narrows
  them, these tests change on purpose.

## Missing Tests

- **Timeout markers:** `pytestmark = pytest.mark.timeout(30)` (CH-01 10 s, CH-40..CH-42 20 s);
  fakes only, no process, port, `/proc` or `qapp`; bounded `Event.wait(5.0)`. No `do-testing`
  blocker.
- **Metrics** (TD-9): none exist; the suite pins their absence (FR-13). PYPOST-1662 adds them.
- **Covering-file ERROR count** (TD-4): not measured (Step 3 § Log contract).
- **Pre-existing failures and load flakes** (TD-5..TD-7): see the table.

## Performance Concerns

- None. The suite runs in about 1.4 s and starts no process or thread beyond four CH.

## Technical Debt Items

Blocker means one of PYPOST-1723's own Jira acceptance criteria is broken. Deferred work owned
by another issue, or outside the task scope, is never a blocker for this task.

| ID | Item | Severity | Blocker for PYPOST-1723 | Owner / Jira |
| -- | ---- | -------- | ----------------------- | ------------ |
| TD-1 | FR-14: an exception from the RSS sampler (`self._memory_sampler`, constructor arg `rss_sampler`, `:887`), `is_alive()` (`:790`, `:878`, `:946`), `pid` (`:765`, `:880`) or a non-listed `send` error (`:1040`) ends the monitor thread; traceback only via `threading.excepthook`; queued callbacks and restarts of that tick are lost; supervision (crash restart, OOM kill, heartbeat) stops for the session | Medium (impact high; likelihood low: the default sampler catches `OSError` / `ValueError`) | NON-BLOCKER (pinned as-is by FR-14; fix is out of scope) | [PYPOST-1735](https://pypost.atlassian.net/browse/PYPOST-1735) (FU-1, below). Not owned: PYPOST-1647 AC move kills out of `_lock`; PYPOST-1724 forbids behaviour change; PYPOST-1655 narrows catches and adds none; PYPOST-1662 adds counters; PYPOST-1637 covers restart-failure branches |
| TD-2 | Placeholder "Debt issue filed in Step 7 of PYPOST-1723" in `KNOWN_DEFECT_FR14` (`:42`-`:45`), CH-42 (`:1458`), CH-43 (`:1499`) | Low | NON-BLOCKER | Not debt: replaced with PYPOST-1735 in all three places before commit (done) |
| TD-3 | Suite coupled to `_workers`, `_lock`, `_WorkerRecord`, `_monitor_stop`, `_attempt_restart`; `TickBudget` assumes one `_monitor_stop.wait()` per tick | Low | NON-BLOCKER (NFR-2 seams) | None needed (accepted; intended pinning; PYPOST-1724 AC-2 keeps the suite unchanged), note for [PYPOST-1647](https://pypost.atlassian.net/browse/PYPOST-1647) (keep the names or edit only the harness seams; CH-23/24/31/32 pin exitcode-after-kill, so a change there is 1647's to justify, `20-architecture.md:262`) |
| TD-4 | Supervisor ERROR lines already emitted by the covering files (autorestart `:533`, heartbeat `:254`, resource limits `:456`) are unmeasured; the six rules now list them, but whether the 195 base already counts them is unknown; the guardrail script has no make target | Low | NON-BLOCKER (AC-2 holds; the rules only shrink the unlisted set) | [PYPOST-1645](https://pypost.atlassian.net/browse/PYPOST-1645) (Medium, To Do; AC: lower `baseline_error_count` with the guardrail passing cleanly, which needs a measured full-run count; its text cites 195, now 231) and [PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635) (Highest, To Do; AC: Makefile exposes `verify_test_log_guardrails.py`) |
| TD-5 | NON-BLOCKER — pre-existing load flake: `tests/test_mcp_process_stress_10x.py::test_mcp_process_10x_parallel_startup_barrier_synchronization` (def `:122`, timeout at `:159` `wait_for_state(..., 'running', timeout=15.0)`) in an 8-worker run; 5 / 5 alone | Low | NON-BLOCKER (file untouched) | [PYPOST-1639](https://pypost.atlassian.net/browse/PYPOST-1639) (High, To Do; AC: repeated 8-worker `make test` / `make test-cov` show 0 failures in the 4 MCP process stress / isolation modules, this file included) |
| TD-6 | NON-BLOCKER — pre-existing load flake: `tests/test_mcp_process_autorestart_repro.py::test_operator_stop_and_shutdown_cancel_pending_backoff_immediately` (def `:766`), single read at `:838` saw `'running' == 'starting'`; passes alone | Low | NON-BLOCKER (file untouched) | [PYPOST-1736](https://pypost.atlassian.net/browse/PYPOST-1736) (FU-2, below). Not owned: PYPOST-1553 is only `:896`; PYPOST-1639 leaves autorestart to PYPOST-1553 and lists 4 other modules; PYPOST-1636 is GUI crashes |
| TD-7 | NON-BLOCKER — pre-existing `FT-6`: `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart` (`:896`, `OSError: [Errno 98]` at `:939`) | Medium | NON-BLOCKER | [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553) (Medium, To Do) |
| TD-8 | Mutation matrix (28 runs) is manual, not repeatable by a make target | Low | NON-BLOCKER | None needed (accepted; one-off strength proof in `25-failing-repro.md`; PYPOST-1724 reruns the suite unchanged) |
| TD-9 | Suite asserts no metric (FR-13); supervisor counters do not exist | Low | NON-BLOCKER | [PYPOST-1662](https://pypost.atlassian.net/browse/PYPOST-1662) (High, To Do; AC: reason counters at `:800`, `:823`, `:914`, `:953`, `:1017`) |
| TD-10 | CH-26 / CH-29 pin broad kill catches (`:935`, `:968`) and the `send` swallow (`:1043`) | Low | NON-BLOCKER | [PYPOST-1655](https://pypost.atlassian.net/browse/PYPOST-1655) (Epic, To Do; 7 silent supervisor sites; AC: explicit types, a test per narrowed catch) |
| TD-11 | `doc/dev/mcp_process_isolation.md:555` says the loop ticks every 100 ms; code waits 50 ms (CH-02) | Low | NON-BLOCKER | Not debt: Step 8 of this task fixes it |
| TD-12 | PYPOST-1724 blocked by PYPOST-1647 (To Do, outside sprint 2133; links verified), so epic PYPOST-1648 cannot finish row 2 in sprint 2133 | Low | NON-BLOCKER (AC-6 recorded) | Not debt: ordering owned by [PYPOST-1647](https://pypost.atlassian.net/browse/PYPOST-1647) / [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724) |

**Blocker verdict: 0 BLOCKER items.** AC: suite green on `c7327154` (60 items, 20 / 20 and
5 / 5 repeat runs), 28 / 28 mutations killed, no `pypost/` or registry diff, `_monitor_loop`
65 / 10 unchanged, 9 covering files without new failures when run alone, lint / typecheck
(baseline) / `check-complexity` / `check-baseline-metrics` OK, ordering recorded (AC-6).

New Jira issues proposed: **2** (FU-1, FU-2; to be created by the orchestrator).

## Follow-up Tasks

### FU-1 (Debt, Medium, 5 SP) — [PYPOST-1735](https://pypost.atlassian.net/browse/PYPOST-1735)

- **Title:** Keep the `McpProcessSupervisor` monitor thread alive when a per-worker check
  raises, and log the error with a traceback.
- **Description:** FR-14 of PYPOST-1723: an exception from `rss_sampler`, `process.is_alive()`,
  `process.pid` or a `send` error outside `(BrokenPipeError, OSError, EOFError, ValueError)`
  escapes `_monitor_loop` and ends thread `mcp-process-supervisor`. The traceback reaches only
  `threading.excepthook`; callbacks and restarts queued in that tick are lost, and crash
  restart, OOM kill and the heartbeat watchdog stop for every worker until restart of the app.
  Land after PYPOST-1724: the catch belongs in the per-record helper (`_inspect_worker` /
  `_monitor_tick`); a `try`/`except` in today's body adds +1 CC per handler (66 > cap 65;
  `function_complexity_gate.md:87`), and caps are never raised.
  Coordinate with PYPOST-1655 (the new catch must be a documented last-resort boundary),
  PYPOST-1662 (a reason counter may follow), PYPOST-1645 (allowlist). Source:
  `ai-tasks/PYPOST-1723/60-tech-debt.md` TD-1.
- **Acceptance criteria:**
  - A raising check of one worker no longer ends the monitor thread: one ERROR line with
    traceback on the `pypost.core.mcp_process_supervisor` logger names the worker; other
    workers of the same tick are still inspected; that tick's callbacks and restarts run.
  - A worker whose check raises on every tick logs at most one ERROR until its check succeeds
    again; its resulting state is decided in Step 2 and pinned by a test.
  - CH-42 and CH-43 in `tests/test_mcp_monitor_loop_characterization.py` are flipped to assert
    the new behaviour and `KNOWN_DEFECT_FR14` is removed; all other CH pass unchanged; new or
    changed tests use `pytest.mark.timeout` and bounded waits.
  - Every changed or extracted function has `CC < 15` and `ND <= 3`, registered at measured
    values with `# Target:` comments and an owner row in `doc/dev/function_complexity_gate.md`;
    no cap is raised; `make check-complexity` exits 0.
  - The new ERROR prefix is in `tests/expected_log_allowlist.yaml` with a measured
    `baseline_error_count` change; `make lint`, `make typecheck`, `make check-baseline-metrics`
    exit 0; `make test` has no new failures.

### FU-2 (Debt, Low, 3 SP) — [PYPOST-1736](https://pypost.atlassian.net/browse/PYPOST-1736)

- **Title:** Make `test_operator_stop_and_shutdown_cancel_pending_backoff_immediately` wait for
  the registry `starting` state instead of reading it once.
- **Description:** In PYPOST-1723 Step 3, one 8-worker `make test` of the 9 MCP process files
  failed this test (`tests/test_mcp_process_autorestart_repro.py`, def `:766`) at `:838`:
  `assert registry.status("srv-stop").state == "starting"` read `'running'` right after the
  `is_restarting` wait. It passes alone. Find the race (registry status vs supervisor state
  under load) and replace the single read with a bounded wait or a deterministic sync point.
  Coordinate with PYPOST-1553 (`:896`, same file) and PYPOST-1639 (load flakes in the stress
  files). Source: `ai-tasks/PYPOST-1723/60-tech-debt.md` TD-6.
- **Acceptance criteria:**
  - A Step 3 repro shows the race (injected delay or repeated parallel runs) before the fix.
  - The test keeps its intent (stop(id) and stop_all() cancel the backoff in < 1.0 s with no
    respawn) and uses only bounded waits with `pytest.mark.timeout`.
  - 10 repeated 8-worker `make test` runs of the file together with
    `tests/test_mcp_process_stress_10x.py` show 0 failures of this test; `make lint` exits 0.

### Existing owners, no action here

- PYPOST-1645 + PYPOST-1635 (TD-4), PYPOST-1639 (TD-5), PYPOST-1553 (TD-7), PYPOST-1662
  (TD-9), PYPOST-1655 (TD-10), PYPOST-1647 / PYPOST-1724 (TD-12).
- Accepted, no issue: TD-3 (note for PYPOST-1647), TD-8.
- Not debt: TD-2 (PYPOST-1735 inserted), TD-11 (Step 8), TD-12 (ordering).
- Pre-existing test failures: TD-5, TD-6, TD-7 (NON-BLOCKER — pre-existing).
