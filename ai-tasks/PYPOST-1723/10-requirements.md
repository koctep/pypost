# PYPOST-1723: Characterization tests for `McpProcessSupervisor._monitor_loop` transitions

## Goals

Epic [PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648) (audit PYPOST-1616 finding
`F-P1-003`, P1 — High) must bring `McpProcessSupervisor._monitor_loop`
(`pypost/core/mcp_process_supervisor.py:743`, span 743–1082, 340 LOC, `CC 65`, `ND 10`, hotspot
row 2) below `CC 15` / `ND <= 3`. Two issues will rewrite this body:
[PYPOST-1647](https://pypost.atlassian.net/browse/PYPOST-1647) (`TD-2`, moves
`terminate` / `join` / `kill` out of `_lock`) and
[PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724) (`DCF-2b`, splits it into
per-check helpers). The loop is the only watchdog for process-mode MCP workers: it reaps crashed
workers, schedules backoff restarts, kills workers over the memory ceiling, and kills hung
workers that stop answering heartbeats.

Business value: users keep a self-healing MCP server pool while maintainers refactor it. Today no
test drives the loop body directly (only spawned-worker repro tests reach it, with timing and port
noise), so a refactor could silently drop a restart, kill, log, or callback. This child (`DCF-2a`)
pins every transition at the observable level first. It changes no product code.

**Implementation language**: Python (pytest; fake worker processes and pipes, no real
processes).

## User Stories

- As a **maintainer** of PYPOST-1647 / PYPOST-1724, I want a fast, deterministic suite that
  fails when a monitor transition changes, so that I can refactor the loop safely.
- As a **reviewer**, I want each transition's state, callbacks, kill calls, and log lines pinned,
  so that "no behaviour change" is checked by tests, not by reading 340 lines.
- As an **operator** of process-mode MCP servers, I want crashed, runaway, and hung workers to be
  handled exactly as today (same restarts, kills, logs, and notifications) after the refactors.

## Definition of Done

AC-n map 1:1 to the Jira acceptance criteria.

- **AC-1 — Complexity N/A.** No production code changes; `CC` / `ND` of `_monitor_loop` belong
  to PYPOST-1724. `function-complexity-caps.toml:138` (`65 / 10`, `# Target: PYPOST-1724 (after
  PYPOST-1723).`) stays untouched; `make check-complexity` stays green.
- **AC-2 — Characterization suite.** New `tests/test_mcp_monitor_loop_characterization.py` pins
  the transitions FR-1..FR-11 (OOM kill, heartbeat timeout, restart scheduling, exit reaping,
  counter reset, callbacks) and passes on HEAD `c7327154`. The 9 covering files (§ Existing Test
  Coverage) pass unchanged: no new failure versus the baseline (the pre-existing `FT-6` failure in
  `test_mcp_process_autorestart_repro.py:896` stays out of scope).
- **AC-3 — No production change.** `git diff` of `pypost/` is empty; public signatures,
  signals, log event names, and IPC messages of `McpProcessSupervisor` are unchanged.
- **AC-4 — Quality gates.** `make lint`, `make typecheck`, and `make check-baseline-metrics`
  exit 0; `make test` has no new failures; mypy-baseline totals and `FILE_CAPS` values do not
  increase.
- **AC-5 — Test hygiene.** The new module declares `@pytest.mark.timeout` (unit tier) and uses
  only bounded waits (`Event.wait(timeout=…)`, iteration caps); no unbounded `sleep` or `join`
  (`do-testing`).
- **AC-6 — Ordering recorded.** The roadmap records: no prerequisite; PYPOST-1647 is To Do and
  not started, so this child lands before it; PYPOST-1724 stays blocked by PYPOST-1647 and this
  issue.

## Task Description

### Problem

One 340-line `while` → `with self._lock` → `for record` body runs five checks per worker
(retry-counter reset, due restart, unexpected-exit reaping, RSS limits, heartbeat watchdog) and
then four post-lock fan-outs. Kill escalation and restart scheduling are each written twice with
different log formats. Coverage comes only from end-to-end repro tests with real worker
processes, which pin 6 of the 12 log sites and none of the kill order, fan-out order, callback
errors, or most `last_error` texts.

### Scope

- New `tests/test_mcp_monitor_loop_characterization.py` (Jira "Affected files").
- Task artifacts under `ai-tasks/PYPOST-1723/`; Step 8 doc updates under `doc/dev/`.

### Out of Scope

- Any change under `pypost/` (including bugs found while characterizing: they become separate
  Jira issues) and `function-complexity-caps.toml`.
- The decomposition (PYPOST-1724), lock discipline (PYPOST-1647), narrowing the broad
  `except Exception: pass` around the kill (`:935`, `:968`; PYPOST-1655), failure counters
  (PYPOST-1662), coverage work outside the loop (PYPOST-1637).
- `_attempt_restart` / `_handle_restart_failure` bodies (the loop only launches the thread),
  `_apply_ipc_message` (pong handling), `spawn_worker`, `stop_worker`, `shutdown`.
- The frozen gate fixture `tests/fixtures/complexity/mcp_process_supervisor_monitor_loop.py.txt`.
- Editing the 9 covering files.

### Functional Requirements (invariants to pin)

Line numbers are HEAD `c7327154`. "Tick" is one loop iteration: `now = time.monotonic()` read
once (`:746`), every record of `list(self._workers.items())` visited in insertion order under
`_lock`, checks 1→5 applied to each record in that order (a later check sees earlier writes),
then the fan-outs. Logger: `pypost.core.mcp_process_supervisor`. "Kill escalation" (`:927`–`:936`,
`:960`–`:969`): iff `is_alive()`: `terminate()`, `join(timeout=0.2)`, then iff still alive
`kill()`, `join(timeout=0.2)`; any `Exception` is swallowed; the exitcode used afterwards is read
after the escalation.

- **FR-1 — Loop and stop.** `while not self._monitor_stop.wait(0.05)` (`:745`): a tick runs
  about every 50 ms; once `_monitor_stop` is set the loop returns after the current tick. The
  thread is started by `__init__` (`:145`–`:150`), name `mcp-process-supervisor`, daemon. An
  empty worker table produces no effect.
- **FR-2 — Counter reset (check 1, `:755`–`:773`).** Iff `state == "running"`, `started_at` is
  set, `now - started_at >= healthy_reset_window_s`, and `retry_count > 0`: `retry_count = 0`
  and INFO `"mcp_worker_restart_counter_reset instance_id=%s pid=%s uptime_s=%.2f
  previous_retry_count=%d"` (`:766`; pid `None` if no process). Nothing else changes; a count
  of 0 logs nothing.
- **FR-3 — Due restart (check 2, `:776`–`:783`).** Iff `restarting`, `next_retry_deadline` set,
  `now >= next_retry_deadline`, and `cancel_event` not set: `next_retry_deadline = None` and the
  record is queued. After the callbacks, one daemon thread `mcp-restart-<instance_id>` runs
  `self._attempt_restart(record)` (`:1076`–`:1082`) — once per deadline. A set `cancel_event`
  keeps the deadline and launches nothing. Check 2 runs before check 3, so a restart scheduled
  in a tick is launched in a later tick at the earliest.
- **FR-4 — Exit while starting (check 3, `:793`–`:806`).** Iff `state == "starting"`, not
  `restarting`, process present and `is_alive()` false: `state = "failed"`, `last_error =
  "worker exited during start (exitcode=<exitcode>)"`, `started_event` set, ERROR
  `"mcp_worker_unexpected_exit instance_id=%s pid=%s exitcode=%s prior_state=starting"`
  (`:800`). No callback, no reader stop (pipe not closed), no restart.
- **FR-5 — Exit while running (check 3, `:807`–`:871`).** Same liveness guard with
  `state == "running"`:
  - **Restart** iff `enabled` and `retry_count < max_retries`: `retry_count += 1`,
    `delay_s = backoff_for_attempt(retry_count)`, `next_retry_deadline = now + delay_s`,
    `restarting = True`, `state = "starting"`, `cancel_event` and `started_event` cleared,
    INFO `"mcp_worker_restart_scheduled instance_id=%s attempt=%d max_retries=%d delay_s=%.2f
    exitcode=%s"` (`:853`), queued restarting callback `(id, attempt, delay_s, exitcode)` and
    reader stop. `last_error` unchanged.
  - **Fail** otherwise: `state = "failed"`, `last_error = "unexpected worker exit
    (exitcode=<exitcode>)"`; ERROR `"mcp_worker_restart_exhausted instance_id=%s attempts=%d
    max_retries=%d exitcode=%s"` (`:823`) iff `enabled` (so `max_retries=0` logs `attempts=0`),
    else ERROR `"mcp_worker_unexpected_exit instance_id=%s pid=%s exitcode=%s
    prior_state=running"` (`:833`); queued unexpected callback `(id, exitcode)` and reader stop.
    `restarting`, `cancel_event`, and `next_retry_deadline` are not touched.
  - Checks 4 and 5 then skip this record in the same tick (state / `restarting` changed).
- **FR-6 — RSS sampling (check 4, `:874`–`:888`).** Iff `running`, not `restarting`, alive,
  `pid is not None`, and `now - last_rss_sample_at >= memory_sample_interval_s`:
  `last_rss_sample_at = now`, `rss_sampler(pid)` called once, `rss_mb` = its result (also
  `None`). A `None` sample has no further effect.
- **FR-7 — Soft limit (`:890`–`:908`).** With `soft_memory_limit_mb > 0`: `rss >= soft` and not
  yet warned → WARNING `"mcp_worker_memory_warning instance_id=%s pid=%d rss_mb=%.1f
  soft_limit_mb=%.1f"` (`:895`) and `soft_limit_warned = True` (no repeat while above);
  `rss < soft` → `soft_limit_warned = False` (re-arm, no log). No kill, no callback. A limit of 0
  disables it.
- **FR-8 — Hard limit (`:910`–`:938`).** With `hard_memory_limit_mb > 0` and `rss >= hard`
  (evaluated after FR-7, so both can log in one tick, WARNING first): ERROR
  `"mcp_worker_memory_exceeded instance_id=%s pid=%d rss_mb=%.1f hard_limit_mb=%.1f"` (`:914`);
  `state = "failed"`, `last_error = "memory_limit_exceeded"`, `restarting = False`,
  `cancel_event` set, `next_retry_deadline = None`; kill escalation; reader stop; unexpected
  callback `(id, exitcode after the kill)`. Never a restart, whatever the restart policy.
- **FR-9 — Heartbeat send (check 5, `:1027`–`:1044`).** With `heartbeat_policy.enabled`,
  `running`, not `restarting`, alive, no pending nonce, and (`last_heartbeat_sent_at == 0.0` or
  `now - last_heartbeat_sent_at >= interval_s`): a 16-hex-char nonce from `uuid4`,
  `pending_heartbeat_nonce` = nonce, `pending_heartbeat_sent_at = last_heartbeat_sent_at = now`,
  `parent_conn.send({"v": MSG_V, "type": "HEARTBEAT", "nonce": nonce})`. `BrokenPipeError`,
  `OSError`, `EOFError`, `ValueError` from `send` are swallowed and the nonce stays pending. No
  second send while a nonce is pending. Disabled policy: no send, no timeout.
- **FR-10 — Heartbeat timeout (`:948`–`:1026`).** Same guard; iff a nonce is pending and
  `now - pending_heartbeat_sent_at > timeout_s` (strict): ERROR `"mcp_worker_heartbeat_timeout
  instance_id=%s pid=%s timeout_s=%.2f"` (`:953`); kill escalation; pending nonce `None`,
  sent-at `0.0`; `last_error = f"heartbeat timeout ({timeout_s}s)"`; then:
  - **Restart** iff `enabled` and `retry_count < max_retries`: as FR-5 restart, with INFO
    `"mcp_worker_restart_scheduled instance_id=%s attempt=%d max_retries=%d delay_s=%.2f
    exitcode=%s reason=heartbeat_timeout"` (`:989`); restarting callback and reader stop.
  - **Fail** otherwise: `state = "failed"`, `restarting = False`, `cancel_event` set,
    `next_retry_deadline = None`; ERROR `"mcp_worker_restart_exhausted instance_id=%s
    attempts=%d max_retries=%d exitcode=%s"` (`:1017`) iff `enabled` (disabled: only the
    `:953` line); unexpected callback `(id, exitcode)` and reader stop.
- **FR-11 — Fan-out after the lock (`:1047`–`:1082`), in this order.** (1) `_stop_reader` per
  queued record in queue order (sets `reader_stop`, closes `parent_conn`, swallowing errors,
  joins a live reader thread up to 1.0 s, clears `reader_thread`); (2) restarting callbacks
  in queue order; (3) unexpected-exit callbacks in queue order; (4) restart threads (FR-3).
  A `None` callback is skipped. A callback `Exception` is logged with traceback —
  `"mcp_supervisor_restarting_callback_error instance_id=%s"` (`:1058`) /
  `"mcp_supervisor_unexpected_exit_callback_error instance_id=%s"` (`:1069`), level ERROR via
  `logger.exception` — and the remaining callbacks, threads, and later ticks still run.
- **FR-12 — Multiple workers.** Records are handled independently in insertion order; one
  worker's transition does not change another's state; one tick may queue events for several.
- **FR-13 — Metrics.** The loop emits no metrics (no counter / histogram in the module); the
  suite asserts none. PYPOST-1662 may add them later.
- **FR-14 — Uncaught tick exception (known defect, pinned as-is).** An exception from
  `rss_sampler`, `is_alive()`, `pid`, or a non-listed `send` error type is not caught: it ends
  the monitor thread and its traceback goes to stderr through `threading.excepthook`, not the
  module logger. Callbacks and restarts already queued in that tick are lost; `_lock` is
  released. The suite pins this current behaviour in a test marked as a known defect (comment
  citing the Debt issue filed in Step 7; no `xfail`, which td-25 forbids); the fix flips that
  test. This also guards PYPOST-1724 against silently adding catches.

### Non-Functional Requirements

- **NFR-1 — Deterministic and bounded.** No real process, socket, port, or `/proc` read: fake
  process (`pid`, `exitcode`, `is_alive`, `terminate`, `join`, `kill`, recording calls), fake
  `parent_conn` (`send`, `close`), injected policies and `rss_sampler`. Every wait is an
  `Event.wait(timeout)` or capped loop; per-test timeout via `@pytest.mark.timeout` (unit tier,
  10–30 s); each test stops its monitor thread (`_monitor_stop.set()` + bounded `join`) in
  teardown. Repeated runs (Step 3 / 4) show no flake (TD-11).
- **NFR-2 — Drive the loop through `_monitor_loop` only.** Allowed seams: the constructor
  arguments named in the Jira seam, `_workers` / `_lock` / `_WorkerRecord` (insert records),
  `_monitor_stop` (stop; may be replaced by a tick-budget event to run N ticks synchronously),
  and `_attempt_restart` (patched to record). The suite must not call or patch any PYPOST-1724
  helper name, so it passes unchanged after the split.
- **NFR-3 — Lock-agnostic (PYPOST-1647).** Assert states, callbacks, kill calls and their
  order, and log lines; never whether `_lock` is held, and never "kill happens before lock
  release". Timestamps are made relative to `time.monotonic()` instead of patching the clock.
- **NFR-4 — Log assertions.** Event prefix, level, and full formatted text per FR (caplog on
  the module logger, rule C1 of `do-testing`); tracebacks asserted for FR-11. ERROR lines emitted
  by the suite must satisfy the CI log guardrail (`scripts/verify_test_log_guardrails.py`,
  `tests/expected_log_allowlist.yaml` has no supervisor rule today): Step 2 decides C1-only vs
  adding C2 allowlist rules.
- **NFR-5 — Make-only; no production or registry edit** (`AGENTS.md`).
- **NFR-6 — Mutation-proven strength.** Each FR group has at least one test that fails when the
  pinned behaviour is mutated in a scratch edit of `_monitor_loop` (Step 3), and the module is
  restored byte-identical (`git diff --exit-code pypost/`).

### Main Entities (business view)

- **Supervisor**: owns process-mode MCP workers and the monitor thread.
- **Worker record**: one worker's state (`starting` / `running` / `failed` / `stopped`),
  `last_error`, retry counter, backoff deadline, memory sample, heartbeat bookkeeping.
- **Policies**: restart (enabled, retries, backoff, healthy window), resource limits (soft /
  hard RSS, sample interval), heartbeat (enabled, interval, timeout).
- **Collaborators**: worker process, IPC pipe, RSS sampler, restart / unexpected-exit
  callbacks (the registry), restart attempt thread.

### Use Cases (transitions)

1. A crashed running worker is restarted after a backoff, or marked failed when restarts are
   off or exhausted, and the registry is told.
2. A worker that dies while starting is failed and its starter is woken.
3. A worker over the soft memory limit is warned once; over the hard limit it is killed and
   failed for good.
4. A worker that stops answering heartbeats is killed and restarted or failed.
5. A worker healthy for the reset window gets a fresh retry budget.
6. A failing registry callback never stops the watchdog.

### Existing Test Coverage

`make test` of the 9 Jira files at `c7327154`: 8 / 9 files pass; the autorestart file fails only
in `:896` with `OSError: [Errno 98]` (also when run alone) = baseline `FT-6`
(`ai-tasks/PYPOST-1620/60-tech-debt.md:107`, owner PYPOST-1553). All 55 tests construct a real
supervisor with spawned workers, so the monitor thread runs; 15 tests in 5 files reach a
transition (14 pass at HEAD; `:896` is FT-6):

- `test_mcp_process_autorestart_repro.py` (7 tests, timeout 60): `:258` disabled policy fails
  (FR-5 fail), `:327` backoff restart (FR-5, FR-3), `:533` exhaustion (`:823`), `:651` counter
  reset (`:766`), `:766` stop / shutdown cancel pending backoff (FR-5 restart); `:896` start
  failure (fails at HEAD, `FT-6`).
- `test_mcp_ipc_heartbeat_watchdog_repro.py` (6, timeout 60): `:184` send / pong (FR-9),
  `:254` timeout → failed (`:953`), `:323` disabled watchdog, `:380` timeout + restart (FR-10);
  `:464` inserts a `_WorkerRecord` for the pong mismatch (outside the loop).
- `test_mcp_process_resource_limits_repro.py` (7, timeout 60): `:379` soft warning (`:895`),
  `:456` hard kill (`:914`), `:549` admission exhaustion during backoff.
- `test_mcp_process_isolation_repro.py` (6): `:185` crash isolation (FR-5, FR-12).
- `test_mcp_process_tool_refresh_repro.py` (5): `:681` exited worker (FR-5).
- No transition asserted: `test_mcp_process_proxy_repro.py` (3),
  `test_mcp_ipc_protocol_version_repro.py` (7; `:222`, `:264` insert records for the reader
  path), `test_pypost_1563_failing_repro.py` (9), `test_mcp_process_stress_10x.py` (5).
- **Gaps** (the new suite covers them): ERROR `:800` and `:833` texts (no test names
  `mcp_worker_unexpected_exit`); `:989` `reason=heartbeat_timeout`; `:1017`; `:1058` / `:1069`
  and callback continuation; every `last_error` text; `started_event` set and no callback for
  FR-4; kill escalation order, terminate-only and already-dead variants; heartbeat timeout with
  restart disabled (no exhausted line); HEARTBEAT message shape, single pending nonce, interval
  `>=` vs timeout `>` boundaries, swallowed send errors; soft re-arm, `None` sample, `pid None`,
  sample interval; restart thread name, once-only launch, `cancel_event` suppression; fan-out
  order; `None` callbacks; FR-12 independence; FR-1 stop.

### Steps 3–8 for a test-only task

- **Step 2** designs the test harness (fakes, drive mode per NFR-2, case matrix FR → test,
  NFR-4 decision); no production design.
- **Step 3** has no red element: nothing in `pypost/` changes and no defect is in scope. It
  delivers the green suite and `25-failing-repro.md` with the mutation matrix (NFR-6) and
  repeated-run results.
- **Step 4** changes no source: it runs AC-2 / AC-4 gates and records them with an empty
  `pypost/` and registry diff.
- **Step 5** cleans only the test module; **Step 6** records "no new logs / metrics" and the
  pinned sites; **Step 7** records debt found (see Risks); **Step 8** updates `doc/dev` status
  rows for PYPOST-1723.

### Risks

- **Timing (TD-11).** The real thread ticks every 50 ms; waits must key on events (callback,
  fake `kill`, patched `_attempt_restart`, sampler call) not sleeps. Negative assertions need a
  positive sync point (tick budget or a later observed event).
- **Behaviour that kills the watchdog (pinned as a known defect, FR-14).** An exception from
  `rss_sampler`, `is_alive()`, `pid`, or a non-listed `send` error type is not caught: it ends
  the monitor thread and its traceback goes to stderr through `threading.excepthook`, not the
  module logger. Callbacks and restarts already queued in that tick are lost; `_lock` is
  released. FR-14 pins this current behaviour; Step 7 files the Debt issue whose fix flips that
  test.
- **PYPOST-1647 may change observable details.** Moving the kill out of `_lock` must keep
  "exitcode read after the kill" for FR-8 / FR-10 callbacks and logs; if 1647 changes it, that
  is a behaviour change 1647 must justify, not a test fix here.
- **Overlaps (Jira JQL, open issues naming the supervisor, 2026-12-12):** PYPOST-1647 (To Do,
  rewrites lock scope), PYPOST-1724 (To Do, blocked; adds cases only for paths 1647 introduces),
  PYPOST-1655 (broad catches `:935`, `:968`), PYPOST-1662 (failure counters), PYPOST-1637
  (supervisor coverage, complementary), PYPOST-1626 (module split), PYPOST-1684 (parallel
  worker start). PYPOST-1682 (GUI-thread stop / restart) does not name the supervisor. None is
  In Progress; the module last changed in `ab9f7ee4` (PYPOST-1565).
- **Stale anchors (TD-12).** Line numbers are HEAD `c7327154`; tests reference qualnames and
  event names only.

## Q&A

- **Q:** Why tests without a fix? **A:** They are the hard prerequisite of PYPOST-1724 and the
  safety net for PYPOST-1647 (Jira "Dependencies & Coordination").
- **Q:** Real thread or synchronous ticks? **A:** Jira prescribes the real thread with bounded
  event waits; NFR-2 also allows a tick-budget `_monitor_stop` for ordering / negative cases.
  Step 2 chooses per case.
- **Q:** Does the `FT-6` failure block AC-2? **A:** No; it is a pre-existing port-contention
  failure with an owner (PYPOST-1553) and does not involve the loop.
- **Q:** Are Jira comments relevant? **A:** PYPOST-1723 has none; PYPOST-1724's comment
  (re-anchor on qualnames after PYPOST-1647) is reflected in NFR-2 and Risks.
