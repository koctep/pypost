# PYPOST-1724: Decompose `McpProcessSupervisor._monitor_loop` into per-check monitor helpers

## Goals

Epic [PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648) (audit PYPOST-1616 finding
`F-P1-003`, P1 — High) requires every product function to stay below `CC 15` and at `ND <= 3`.
`McpProcessSupervisor._monitor_loop` (`pypost/core/mcp_process_supervisor.py:851`, span
851–1178, 328 LOC, `CC 59`, `ND 8` at `c11d6d1a`; audit 340 / 65 / 10 at `:743`) is hotspot
row 2 (`DCF-2b`). It is the watchdog of every MCP worker process: each 50 ms tick it resets
retry counters, launches due restarts, reaps unexpected exits, enforces the memory ceiling,
and runs the heartbeat watchdog, then notifies the registry outside the lock. All five checks,
the restart scheduling (twice), and the post-lock fan-out sit in one 8-deep block.

Business value: maintainers can change one watchdog rule (for example the memory ceiling)
without reading the other four, and the follow-ups that need a per-check seam (PYPOST-1735
monitor-thread survival, PYPOST-1739 spawn outside the lock, PYPOST-1647 TD-2 I/O out of the
lock) become small changes. Users and operators see exactly the same restarts, failures,
callbacks, IPC messages, and logs. This is a behaviour-preserving refactor only.

**Implementation language**: Python.

## User Stories

- As a **maintainer**, I want one small helper per monitor check and one for the post-lock
  fan-out, so that I can change a watchdog rule in isolation.
- As a **reviewer**, I want `make check-complexity` to prove the limits, so that I do not have
  to count branches by hand.
- As a **user** running local or proxy MCP servers, I want crashed, hung, or oversized workers
  to be restarted or failed exactly as before.
- As the **owner of PYPOST-1735 / PYPOST-1739**, I want a per-record seam inside the lock
  phase, so that my change touches one helper instead of the whole loop.

## Definition of Done

AC-n map 1:1 to the Jira acceptance criteria.

- **AC-1 — Complexity limits proven.** `McpProcessSupervisor._monitor_loop` and every helper
  extracted from it (closures included) measure `CC < 15` and `ND <= 3` with
  `make check-complexity`. In `function-complexity-caps.toml` the target's cap (59 / 8) is
  lowered to its new measured value and every new helper is registered. The helper list from
  `make complexity-report MODULE=pypost/core/mcp_process_supervisor.py` is recorded in the
  roadmap. PYPOST-1717 is Done, so the "unverifiable — no make target" fallback does not
  apply.
- **AC-2 — Behaviour pinned before and after.** `tests/test_mcp_monitor_loop_characterization.py`
  (PYPOST-1723, CH-01..CH-44, 60 items) passes on `c11d6d1a` and unchanged after the refactor;
  cases are added only for paths PYPOST-1647 introduced (FR-13). The 9 covering files pass
  unchanged: `test_mcp_process_autorestart_repro.py`, `test_mcp_ipc_heartbeat_watchdog_repro.py`,
  `test_mcp_process_resource_limits_repro.py`, `test_mcp_process_isolation_repro.py`,
  `test_mcp_process_tool_refresh_repro.py`, `test_mcp_process_proxy_repro.py`,
  `test_mcp_ipc_protocol_version_repro.py`, `test_pypost_1563_failing_repro.py`,
  `test_mcp_process_stress_10x.py`. Also unchanged: `tests/test_mcp_supervisor_lock_discipline.py`
  (PYPOST-1647 S1–S6, per its hand-over note).
- **AC-3 — No visible change.** Public signatures, callbacks (`on_unexpected_exit`,
  `on_worker_restarting`), log event names and format strings, and IPC messages (`HEARTBEAT`)
  of `McpProcessSupervisor` are unchanged.
- **AC-4 — Quality gates.** `make lint`, `make typecheck`, and `make check-baseline-metrics`
  exit 0; `make test` has no new failures; mypy-baseline totals and `FILE_CAPS` values do not
  increase.
- **AC-5 — Test hygiene.** New or changed tests use `@pytest.mark.timeout` and bounded waits
  (`do-testing`).
- **AC-6 — Ordering recorded.** The roadmap records PYPOST-1647 Done (`c11d6d1a`, hard),
  PYPOST-1723 Done (`87f3c970`, hard), PYPOST-1717 Done (soft), and that this child lands
  before PYPOST-1626 or follows its layout; the interplay with PYPOST-1655, PYPOST-1637,
  PYPOST-1735, and PYPOST-1739 is noted.

## Task Description

### Problem

One `while` body holds: per-tick lists, the `_CondemnedProcesses` + `_lock` block, a loop
over a snapshot of `_workers`, five sequential checks on the same record (each with its own
guard), restart scheduling written twice with different log timing, failure marking written
three times with small differences, the memory soft / hard limit ladder (the `ND 8` path), the
heartbeat timeout / send ladder, and a four-stage post-lock fan-out.

### Scope

- `pypost/core/mcp_process_supervisor.py`: split `_monitor_loop` into private helpers placed
  directly after it (reference plan in `ai-tasks/PYPOST-1672/20-architecture.md` § DCF-2b,
  adapted to the PYPOST-1647 shape; final names in Step 2).
- `tests/test_mcp_monitor_loop_characterization.py`: cases added only (FR-13); no existing
  case edited.
- `function-complexity-caps.toml`: target cap lowered, helpers registered, each change with a
  ticket / measured value / reason comment (`doc/dev/function_complexity_gate.md`
  § Refactoring a Registered Function).

### Out of Scope

- Any behaviour change or bug fix. A bug found during the refactor becomes a separate Jira
  issue. In particular: an exception inside a tick still ends the monitor thread (CH-42 /
  CH-43 known defect, PYPOST-1735); `process.start()` under the lock (PYPOST-1739);
  `_memory_sampler` and heartbeat `send` under the lock (PYPOST-1647 TD-2).
- Narrowing or moving the broad `except Exception: pass` in `_escalate_kill` (PYPOST-1655).
- Changing the PYPOST-1647 primitives `_escalate_kill`, `_ExitSlot`, `_CondemnedProcesses`,
  `_reap_condemned`, `_read_reaped`, `_set_event` (their registry keys stay as they are
  unless their measured value changes, which is not expected).
- `_attempt_restart`, `_spawn_restart_process`, `_handle_restart_failure`, `stop_worker`,
  `_apply_ipc_message`, `_check_admission`, `get_process_rss_mb` (other over-limit rows are
  not this child's keys).
- Splitting the module (PYPOST-1626); new log events or metrics.
- The frozen gate fixture `tests/fixtures/complexity/mcp_process_supervisor_monitor_loop.py.txt`
  and `tests/test_check_function_complexity.py` (they pin the gate, not this module).

### Functional Requirements

Line numbers are at `c11d6d1a`; qualnames are the anchor.

- **FR-1 — Helpers.** The per-check logic, the restart / failure marking, and the post-lock
  fan-out live in private members of `McpProcessSupervisor` (or a private per-tick value
  type in the module) placed directly after `_monitor_loop`. The target keeps its name,
  signature `(self) -> None`, docstring, and role as the monitor thread target started in
  `__init__` (`:235`). New names must not collide with existing members: `_stop_reader`,
  `_start_reader`, `_attempt_restart`, `_spawn_restart_process`, `_handle_restart_failure`,
  `_read_reaped`, `_reap_condemned`, `_escalate_kill`.
- **FR-2 — Limits.** The target and every new helper measure `CC < 15` and `ND <= 3` with
  `make check-complexity`.
- **FR-3 — Tick loop.** Each tick starts with exactly one `self._monitor_stop.wait(0.05)`
  (timeout `0.05`, CH-02 asserts the timeouts; the suites replace `_monitor_stop` with a
  tick budget and call `_monitor_loop()` directly); the loop ends when it returns `True`.
  `time.monotonic()` is read once per tick and that `now` is used by every record and check.
  Per-tick collections (unexpected exits, restarting events, restart attempts, readers to
  stop) start empty each tick.
- **FR-4 — Lock phase.** Enter `_CondemnedProcesses()` before `self._lock` (condemned outer),
  so queued kills run after the lock is released, also on a raise (PYPOST-1647 FR-S1, FR-S5).
  Iterate a snapshot `list(self._workers.items())` in insertion order. Per record, run checks
  1–5 in this order; each later check sees the earlier writes on the same record (for
  example check 3 setting `failed` or `restarting` disables checks 4 and 5; check 4 failing a
  worker disables check 5, CH-44). No code inside the lock calls the supervisor readers
  `McpProcessSupervisor.is_alive` / `.state` / `.last_error` (any `_read_reaped` caller;
  `record.process.is_alive()` is required) (they wait on `reaped`, self-deadlock, PYPOST-1647
  TD-13). `_memory_sampler(pid)` and `parent_conn.send` stay inside the lock phase.
- **FR-5 — Check 1, counter reset.** When `state == "running"`, `started_at` is set,
  `now - started_at >= healthy_reset_window_s`, and `retry_count > 0`: set `retry_count = 0`
  and log INFO `mcp_worker_restart_counter_reset instance_id=%s pid=%s uptime_s=%.2f
  previous_retry_count=%d` (`pid` is `None` without a process).
- **FR-6 — Check 2, due restart.** When `restarting`, `next_retry_deadline` is set,
  `now >= next_retry_deadline`, and `cancel_event` is not set: clear the deadline and queue
  the record for a restart attempt.
- **FR-7 — Check 3, unexpected exit.** When `state` is `starting` or `running`, not
  `restarting`, a process exists and `process.is_alive()` is false: read `process.exitcode`
  once into a pre-filled exit slot (no kill).
  - `starting`: `failed`, `last_error = "worker exited during start (exitcode=<code>)"`,
    `started_event.set()`, ERROR `mcp_worker_unexpected_exit ... prior_state=starting`; the
    record is **not** queued for reader stop or the unexpected callback.
  - `running`, restart disabled or `retry_count >= max_retries`: `failed`,
    `last_error = "unexpected worker exit (exitcode=<code>)"`, ERROR
    `mcp_worker_restart_exhausted instance_id=%s attempts=%d max_retries=%d exitcode=%s` when
    the policy is enabled, else ERROR `mcp_worker_unexpected_exit ... prior_state=running`;
    queue unexpected callback, then reader stop.
  - `running`, otherwise: schedule a restart (FR-10) with an INFO
    `mcp_worker_restart_scheduled instance_id=%s attempt=%d max_retries=%d delay_s=%.2f
    exitcode=%s` logged at once (under the lock); queue the restarting event, then reader stop.
- **FR-8 — Check 4, memory.** When `running`, not `restarting`, a process exists and is
  alive, `pid` is not `None`, and `now - last_rss_sample_at >= memory_sample_interval_s`: set
  `last_rss_sample_at = now`, call `_memory_sampler(pid)` once, store the result in `rss_mb`
  (also `None`). With a value: soft limit (`> 0.0`) reached → WARNING
  `mcp_worker_memory_warning ...` once until reset (latch `soft_limit_warned`); below an
  enabled soft limit → latch reset. Hard limit (`> 0.0`) reached, checked after the soft rule:
  ERROR `mcp_worker_memory_exceeded ...` first, then `failed`,
  `last_error = "memory_limit_exceeded"`, `restarting = False`, `cancel_event.set()`,
  deadline cleared, `condemned.add(process, reaped)`, queue reader stop, then unexpected
  callback. No restart is scheduled.
- **FR-9 — Check 5, heartbeat.** Only with the heartbeat policy enabled (tested first, so
  `process.is_alive()` is not called when it is disabled) and the same liveness
  guard as check 4.
  - Timeout (`pending_heartbeat_nonce` set and `now - pending_heartbeat_sent_at > timeout_s`,
    strict): ERROR `mcp_worker_heartbeat_timeout ...` at once; `condemned.add`; clear the nonce
    and set `pending_heartbeat_sent_at = 0.0`; `last_error = "heartbeat timeout (<timeout>s)"`.
    Restart enabled and `retry_count < max_retries` → schedule a restart (FR-10) whose INFO
    line is the format of FR-7 plus `" reason=heartbeat_timeout"`, stored in the slot's `log`
    and emitted after the kill with the exitcode appended; queue restarting event, then reader
    stop. Otherwise `failed`, `restarting = False`, `cancel_event.set()`, deadline cleared;
    when the policy is enabled and exhausted, the FR-7 exhausted ERROR line is deferred the
    same way (none when restart is disabled); queue unexpected callback, then reader stop.
  - Else, no pending nonce and (`last_heartbeat_sent_at == 0.0` or
    `now - last_heartbeat_sent_at >= interval_s`): nonce `uuid.uuid4().hex[:16]`, set pending
    nonce, `pending_heartbeat_sent_at` and `last_heartbeat_sent_at` to `now`, then
    `parent_conn.send(make_message("HEARTBEAT", nonce=nonce))`; only `BrokenPipeError`,
    `OSError`, `EOFError`, `ValueError` are swallowed.
- **FR-10 — Restart scheduling (shared rule, two log timings).** In order: `retry_count += 1`,
  `delay_s = backoff_for_attempt(retry_count)`, `next_retry_deadline = now + delay_s`,
  `restarting = True`, `state = "starting"`, `cancel_event.clear()`, `started_event.clear()`,
  then the log of FR-7 (immediate) or FR-9 (deferred). The restarting event carries
  `(instance_id, retry_count, delay_s, exit_slot)`. The two format strings stay distinct and
  byte-identical; a shared helper is allowed only if it keeps both timings.
- **FR-11 — Post-lock fan-out.** After `_lock` is released, `_CondemnedProcesses.__exit__`
  escalates every queued kill in queue order (fills slot exitcodes, emits deferred lines,
  sets `reaped`). Then, in this order and each in queue order: `_stop_reader(record)` for
  every queued record; `on_worker_restarting(id, attempt, delay_s, slot.value)` when set,
  an exception logged with `logger.exception("mcp_supervisor_restarting_callback_error
  instance_id=%s")`; `on_unexpected_exit(id, slot.value)` when set, an exception logged with
  `mcp_supervisor_unexpected_exit_callback_error instance_id=%s`; one
  `threading.Thread(target=self._attempt_restart, args=(record,),
  name=f"mcp-restart-{instance_id}", daemon=True).start()` per due restart.
- **FR-12 — Exceptions.** Only the catches listed in FR-9 and FR-11 exist in the tick; the
  broad `except Exception: pass` stays in `_escalate_kill` (`:113–124`, moved out of
  `_monitor_loop` by PYPOST-1647; PYPOST-1655 owns narrowing) and `_reap_condemned` keeps its
  logged catch. Any other exception (sampler, `is_alive`, `pid`, a non-listed `send` error,
  `_stop_reader`, thread start) propagates out of `_monitor_loop` after queued kills ran, and
  ends the monitor thread (CH-42 / CH-43, pinned as-is). Step 4 records where every catch
  ends up (for PYPOST-1655 and PYPOST-1735).
- **FR-13 — Registry and evidence.** Lower the target cap to its measured value; register
  each new helper at its measured value (`cc <= 14`, `nd <= 3`) with `# Target: PYPOST-1724.`;
  caps are never raised. The PYPOST-1723 suite, the lock-discipline suite, and the 9 covering
  files pass on `c11d6d1a` before any production edit and unchanged after. Step 2 lists any
  PYPOST-1647 path not yet pinned (candidates: deferred check-5 lines emitted after
  `terminate` with the real exitcode; `reaped` cleared during the lock phase for checks 4
  and 5); Step 3 / Step 4 add CH cases only for those.

### Non-Functional Requirements

- **NFR-1 — No behaviour change**: same record writes in the same order, same collaborator
  calls (`is_alive`, `exitcode`, `pid`, sampler, `send`, `backoff_for_attempt`,
  `condemned.add`, `_stop_reader`, callbacks, thread start) in the same order and count, same
  logs (level, format, arguments, timing relative to the kill), same exceptions.
- **NFR-2 — Make-only**: all checks run through `make` targets (`AGENTS.md`).
- **NFR-3 — No regressions in gates**: mypy-baseline totals and `FILE_CAPS` do not increase.
  The module has no `FILE_CAPS` entry and no mypy-baseline entry (1412 lines at
  `c11d6d1a`), so added lines meet no cap; keep growth modest.
- **NFR-4 — Co-location**: helpers stay next to the target so PYPOST-1626 can move them as
  one block; no new module.
- **NFR-5 — Locking**: lock scope unchanged — the same work runs under `_lock` and the same
  work after it; no new lock, no lock taken inside a helper. PYPOST-1647 rules in
  `doc/dev/lock_discipline.md` hold.
- **NFR-6 — Thread names and timing**: restart threads keep `mcp-restart-<id>`; the tick
  period stays `0.05` s.

### Main Entities (business view)

- **Worker record**: one MCP worker process with lifecycle state (`starting`, `running`,
  `failed`), retry counter and deadline, memory sample, and heartbeat bookkeeping.
- **Policies**: restart (enabled, max retries, backoff, healthy reset window), resource limits
  (sample interval, soft / hard memory), heartbeat (enabled, interval, timeout).
- **Monitor tick**: one pass over all records; decisions under the lock, effects after it.
- **Condemned process**: a worker whose kill was decided in the tick and runs after release.
- **Listeners**: the registry callbacks for "restarting" and "unexpected exit".

### Use Cases

1. A running worker crashes: it is restarted with backoff, or failed when retries run out.
2. A worker exceeds the hard memory limit: it is killed and failed, never restarted.
3. A worker stops answering heartbeats: it is killed, then restarted or failed.
4. A worker stays healthy past the reset window: its retry counter returns to zero.
5. A worker dies during start: it is failed and the waiting starter is released.

### Existing Test Coverage

- `tests/test_mcp_monitor_loop_characterization.py` (PYPOST-1723): CH-01..CH-44, 60 items,
  drives `_monitor_loop` synchronously with a tick budget; covers every check, guard,
  latch, log line, fan-out order (`test_fan_out_order_after_the_lock`), thread names, check
  order 4 → 5 (CH-44), and the exception defect (CH-42 / CH-43).
- `tests/test_mcp_supervisor_lock_discipline.py` (PYPOST-1647): S1 / S2 kill after release
  for checks 4 / 5, S3 decided kill survives a later tick exception, S6 a failing reap still
  kills the rest and releases readers (S4 / S5 cover `_attempt_restart`).
- The 9 covering files of AC-2 (real processes; PYPOST-1723 recorded load flakes in
  autorestart `:766` / `:838` and stress_10x, and `FT-6` failing alone; compare with a
  pre-change run).
- Baseline at `c11d6d1a`: both supervisor suites green (2 / 2 files).

### Risks

- **Sequential checks on one record**: a helper that reads a value before an earlier check
  wrote it, or that re-reads `is_alive()` a different number of times, changes behaviour.
- **Fan-out order** and **restart thread names** (FR-11, NFR-6).
- **Log timing**: check 3 logs under the lock; check 5 restart / exhausted lines are emitted
  after the kill through the slot. Merging the two scheduling paths must not unify timing or
  format.
- **Near-clones**: three failure-marking variants differ (check 3 does not set `restarting`
  / `cancel_event`; checks 4 / 5 do; check 3 `starting` queues nothing). Deduplicate only
  exact clones.
- **Self-deadlock**: calling `is_alive` / `state` / `last_error` inside the lock phase
  (PYPOST-1647 TD-13).
- **Kill on raise**: helpers must keep `condemned` outer to `_lock`, or a raise would skip
  reaping and leave `reaped` cleared.
- **Concurrent edits**: PYPOST-1626 (module split), PYPOST-1735 (per-record catch inside the
  `with`, lands after), PYPOST-1739 (spawn outside the lock, lands after and needs the
  helpers), PYPOST-1637 (more supervisor tests). Re-check HEAD before Step 4.
- **Name collision**: the § DCF-2b name `_stop_readers` is one letter from `_stop_reader`.

## Q&A

- **Q:** Why refactor without a behaviour change? **A:** Epic PYPOST-1648 targets
  maintainability debt (`F-P1-003`); behaviour fixes are separate issues (Jira NFR-1).
- **Q:** Is PYPOST-1647 Done and did it change the shape? **A:** Yes, `c11d6d1a`. Kills are
  queued in `_CondemnedProcesses` and run after release; exitcodes and check-5 log lines go
  through `_ExitSlot`; restart failures are handled in `_handle_restart_failure`. The
  § DCF-2b `_terminate_process` helper is replaced by `condemned.add`.
- **Q:** Where is the broad catch of PYPOST-1655 now? **A:** In module-level `_escalate_kill`
  (`:113–124`); `_monitor_loop` itself has only the narrow `send` catch and the two logged
  callback catches.
- **Q:** Is `make check-complexity` available? **A:** Yes (PYPOST-1717 Done);
  `make complexity-report` at `c11d6d1a` measures `_monitor_loop` 328 / 59 / 8, equal to its
  registry cap.
