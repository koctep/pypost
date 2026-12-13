# PYPOST-1723: Characterization suite for `McpProcessSupervisor._monitor_loop`

## Research

- Input: `ai-tasks/PYPOST-1723/10-requirements.md` (FR-1..FR-14, NFR-1..NFR-6, AC-1..AC-6),
  approved at Step 1; all binding. Test-only task: this step designs the test harness, not
  production code (td-20 "modules" = test fixtures and fakes below).
- Code read at detached HEAD `c7327154`: `pypost/core/mcp_process_supervisor.py` —
  `_WorkerRecord` (`:78`), `__init__` (`:105`, thread start `:145`-`:150`), `shutdown` (`:507`),
  `_stop_reader` (`:589`), `_monitor_loop` (`:743`-`:1082`), `_attempt_restart` (`:1084`);
  `make_message` / `MSG_V = 1` (`mcp_worker_ipc.py:9`, `:79`); the three policies
  (`pypost/models/settings.py:13`, `:33`, `:56`). Policy facts the design relies on: restart
  `enabled` defaults to `False`; heartbeat `enabled` defaults to `True` (so the harness passes
  it explicitly); `memory_sample_interval_s > 0`; `timeout_s >= interval_s`;
  `backoff_for_attempt(n) = min(max, initial * mult ** (n - 1))`.
- Seams available without a production change: `_monitor_loop` reads `self._monitor_stop`
  on every iteration (`:745`), so a replacement object drives N ticks synchronously after the
  constructor's real thread is stopped; `self._attempt_restart` is resolved at `Thread`
  creation (`:1078`), so an instance attribute records restart launches; `rss_sampler` is a
  constructor argument and is called after `record.last_rss_sample_at = now` (`:884`), which
  exposes the tick's `now` to a test hook (used for exact boundaries, § Probe worker).
- Log guardrail: CI runs pytest with `--log-file=pytest.log --log-file-level=WARNING`
  (`.github/workflows/test.yml:141`-`:151`; file format from `log_format`, `pyproject.toml:109`)
  and `scripts/verify_test_log_guardrails.py` fails on unlisted ERROR lines or a count above
  `baseline_error_count + error_margin` (`195 + 5`). caplog does not stop propagation to the
  file handler. `tests/expected_log_allowlist.yaml` has no `pypost.core.mcp_process_supervisor`
  rule. Precedent for intentional ERROR tests: PYPOST-1346 / PYPOST-1564 added rules and bumped
  the baseline in the same change.
- Tooling: pytest 8.4.2, pytest-timeout 2.4.0, Python 3.13. An uncaught exception in a
  `threading.Thread` goes to `threading.excepthook` (Python >= 3.8); pytest's
  `threadexception` plugin turns it into `PytestUnhandledThreadExceptionWarning` unless the test
  installs its own hook for the duration (precedent of hook capture:
  `tests/test_pypost_1286_failing_repro.py:179`, `sys.excepthook`).
- Precedents: `ai-tasks/PYPOST-1722/20-architecture.md`, `ai-tasks/PYPOST-1721/20-architecture.md`
  (characterization suite green on HEAD, pinned via exact log text, bounded waits).
- Doc drift found: `doc/dev/mcp_process_isolation.md:555` says the monitor polls "every 100 ms";
  the code waits `0.05` s (`:745`). Fixed in Step 8 (doc only).

## Implementation Plan

1. **Step 3** — write `tests/test_mcp_monitor_loop_characterization.py` (Jira "Affected
   files") per § Architecture, green on `c7327154`; add C2 allowlist rules (§ Log contract);
   run the mutation matrix (§ Step 3 proof plan) and repeated runs; record in
   `25-failing-repro.md`.
2. **Step 4** — no source change; run gates and record them (§ Steps 4-8).
3. **Steps 5-8** — test-module cleanup, observability record, debt record (FR-14 Debt issue),
   doc rows.

**Mandatory — Failing Repro (next Step 3):** `N/A — no behavioral change` for a red test: no
production code changes and no defect is in scope (FR-14 is pinned as-is, not fixed). Step 3
instead proves the suite's strength by a **mutation matrix**: each of the 27 scratch mutations
of `_monitor_loop` must make the named CH test fail; the module is restored byte-identical after
each (`git diff --exit-code pypost/`). Sequencing: harness design (this step) → green suite +
mutation matrix + stability runs (Step 3) → gates only (Step 4).

## Architecture

### Module diagram

```text
tests/test_mcp_monitor_loop_characterization.py
 ├─ Fakes: FakeProcess, FakeConn, FakeReaderThread, Journal
 ├─ Drivers: TickBudget (sync mode), threaded mode (real "mcp-process-supervisor" thread)
 ├─ Probes: RssScript (sampler by pid), NowProbe (probe worker), ExceptHookCapture
 ├─ Fixture: harness(...) → Harness(sup, journal, restarts, callbacks) + teardown
 └─ CH-01..CH-43 tests
          │ constructor args: callbacks, 3 policies, rss_sampler
          │ seams: _workers / _lock / _WorkerRecord, _monitor_stop, _monitor_thread,
          │        _attempt_restart (instance attr), _monitor_loop (call)
          ▼
pypost/core/mcp_process_supervisor.py (unchanged)  ── logger → caplog / pytest.log
tests/expected_log_allowlist.yaml (+6 rules, baseline += measured N)
```

No conftest change; every helper lives in the test module. The suite never names a PYPOST-1724
helper nor patches `_stop_reader`, `time`, or `uuid` (NFR-2, NFR-3).

### Fakes and probes

| Name | Contract |
| --- | --- |
| `Journal` | Thread-safe `list[tuple]` shared by all fakes and recorders; gives the cross-collaborator order (FR-11) |
| `FakeProcess(pid=4242, alive=True, exitcode=None, on_terminate="die", raise_on={})` | `pid` property, `exitcode`, `is_alive()`; `terminate()`, `join(timeout)`, `kill()` append `(iid, "terminate")`, `(iid, "join", t)`, `(iid, "kill")` to the journal; `on_terminate`: `"die"` (alive False, exitcode -15), `"ignore"` (only `kill` sets exitcode -9), `"raise"` (`OSError`); `raise_on` maps `is_alive` / `pid` to an exception (FR-14) |
| `FakeConn(send_error=None, close_error=None)` | `send(msg)` stores msgs, raises `send_error` if set; `close()` journals `(iid, "close")`, raises `close_error` if set |
| `FakeReaderThread(alive=True)` | `is_alive()`, `join(timeout)` journals `(iid, "reader_join", t)` |
| `RssScript` | The `rss_sampler`: `calls: list[int]`; per-pid queue of values or callables `(sup) -> float or None`; default `None`; raises on demand (FR-14) |
| `NowProbe` | Inserts worker `"a-probe"` first (running, alive, pid 1); its sampler entry reads `rec.last_rss_sample_at` (= the tick's `now`), runs a one-shot hook (first tick unless stated) that writes boundary fields of a later record and asserts the exactness guard `now - (now - w) == w`; records each `now`, re-arms itself (`last_rss_sample_at = 0.0`) so it samples every tick; returns `None` |
| `restarts` recorder | `sup._attempt_restart = recorder`: journals `(iid, "attempt_restart")`, stores `threading.current_thread()` (name, daemon), sets an `Event` |
| Callback recorders | `on_unexpected_exit` / `on_worker_restarting` journal `("cb_unexpected", iid, exitcode)` / `("cb_restarting", iid, attempt, delay, exitcode)`, set Events; can be told to raise `RuntimeError` |
| `ExceptHookCapture` | `monkeypatch.setattr(threading, "excepthook", capture)`: stores `args`, sets an `Event` |

`add_worker(h, iid, **fields)` builds a `_WorkerRecord(iid, FakeProcess, FakeConn, ...)` and
inserts it under `sup._lock` in one assignment (safe with the real thread running).
Timestamps are relative: `t0 = time.monotonic()` read before the tick; `started_at = t0 - 100`
etc. (NFR-3, no clock patch). Default harness policies: restart `enabled=True`,
`max_retries=3`, `initial_backoff_s=0.25`, `backoff_multiplier=2.0`, `max_backoff_s=8.0`,
`healthy_reset_window_s=30.0`; limits soft / hard `0` (off), `memory_sample_interval_s=1.0`;
heartbeat `enabled=False` (on only in FR-9/FR-10 tests: `interval_s=1.0`, `timeout_s=2.0`).

### Drive modes

- **Sync (default, deterministic).** The fixture builds the supervisor, sets the original
  `_monitor_stop`, joins `_monitor_thread` (`timeout=2.0`, assert stopped), then each
  `run_ticks(h, n)` assigns `sup._monitor_stop = TickBudget(n)` and calls `sup._monitor_loop()`
  in the test thread. `TickBudget.wait(timeout)` records `timeout`, returns `False` n times then
  `True` (no sleep); `set()` / `is_set()` end the budget early. A tick budget is the positive
  sync point for negative assertions ("after 3 ticks, no launch"). Restart threads are real:
  the recorder's Event is awaited (`wait(timeout=5.0)`) and the thread joined
  (`join(timeout=2.0)`).
- **Threaded (Jira-prescribed, TD-11).** Real constructor thread; records inserted under
  `_lock`; every wait is `Event.wait(timeout=5.0)` on a callback, restart recorder, sampler, or
  excepthook event; negative checks key on a later observed event (a second worker's callback
  or a sampler call count reaching k). Used only where the real thread is the subject (CH-01,
  CH-40..CH-42).
- **Teardown (both).** `sup._monitor_stop.set()` (whatever object is current), join the real
  thread and any restart thread with `timeout=2.0`; no `shutdown()` call (out of scope; it
  would drive `stop_worker` on fakes).

### Log contract (NFR-4 decision: C1 + C2)

- **C1:** `caplog.set_level(logging.INFO, logger="pypost.core.mcp_process_supervisor")` (one
  logger, C5); helper `lines(caplog)` returns `[(levelname, getMessage())]` for that logger;
  sync tests assert the **exact list** (full formatted text, order, no extra line). Floating
  fields that depend on the clock (`uptime_s`) are matched by regex `\d+\.\d{2}`. Callback-error
  lines also assert `exc_info[0] is RuntimeError` (traceback present).
- **C2:** CI's `--log-file` still captures the suite's ERROR lines, and no supervisor rule
  exists, so Step 3 adds six rules for logger `pypost.core.mcp_process_supervisor`:
  `mcp_worker_unexpected_exit`, `mcp_worker_restart_exhausted`, `mcp_worker_memory_exceeded`,
  `mcp_worker_heartbeat_timeout`, `mcp_supervisor_restarting_callback_error`,
  `mcp_supervisor_unexpected_exit_callback_error`; and raises `baseline_error_count` by the ERROR
  count measured from `make test PYTEST_ARGS="tests/test_mcp_monitor_loop_characterization.py
  -o log_cli=false --log-file=<scratch>/pytest.log --log-file-level=WARNING"` (expected ~25),
  with a `# PYPOST-1723: +N` header comment like PYPOST-1346 / PYPOST-1564. FR-14 emits no
  module-logger line (excepthook only), so it adds nothing.

### Case matrix (CH-n → FR)

S = sync, T = threaded. "Exact log" = exact `lines(caplog)` list. Process / conn effects are
read from the journal. Default worker `w1`, pid 4242.

| CH | Test (`test_…`) | FR | Mode | Setup → exact assertions |
| --- | --- | --- | --- | --- |
| 01 | `thread_identity_and_stop` | 1 | T | fresh sup: thread name `mcp-process-supervisor`, daemon, alive; set stop → `join(2.0)` → not alive |
| 02 | `tick_waits_50ms_and_stop_ends_after_current_tick` | 1 | S | budget 3: every recorded wait timeout `== 0.05`, 4 waits, probe saw 3 increasing `now`; probe hook calls `budget.set()` in tick 1 → returns after tick 1 (1 probe call) |
| 03 | `empty_table_has_no_effect` | 1 | S | 3 ticks, no workers: no callbacks, no restart, no log line |
| 04 | `counter_reset_after_healthy_window` | 2 | S | running, `started_at=t0-100`, retry 2 → retry 0; one INFO `mcp_worker_restart_counter_reset instance_id=w1 pid=4242 uptime_s=<\d+\.\d{2}> previous_retry_count=2`; state, deadline, callbacks unchanged |
| 05 | `counter_reset_not_applied` (param) | 2 | S | retry 0 / uptime < window / state `starting` (alive) / `started_at=None` → retry unchanged, no line |
| 06 | `counter_reset_logs_pid_none_without_process` | 2 | S | `process=None`, running, retry 1 → `pid=None` in line |
| 07 | `counter_reset_window_boundary_is_inclusive` | 2, 12 | S | probe sets `w1.started_at = now - 30.0` → reset (`>=`) |
| 08 | `due_restart_launches_once` | 3 | S | restarting, deadline `t0-1` → deadline `None`; 3 ticks → one `attempt_restart` with the same record; thread name `mcp-restart-w1`, daemon |
| 09 | `cancelled_restart_keeps_deadline` | 3 | S | as 08 + `cancel_event` set → deadline kept, 3 ticks, no launch |
| 10 | `restart_deadline_boundary_is_inclusive` | 3 | S | future deadline: 3 ticks no launch; probe sets deadline `= now` → launched |
| 11 | `scheduled_restart_launches_in_a_later_tick` | 3, 5 | S | crash → tick 1 schedules, no launch; deadline moved to `t0-1`, tick 2 → one launch |
| 12 | `exit_while_starting_fails_and_wakes_starter` | 4 | S | starting, dead, exitcode 3, restart on: state `failed`, `last_error == "worker exited during start (exitcode=3)"`, `started_event` set, retry unchanged; exact log `[ERROR mcp_worker_unexpected_exit instance_id=w1 pid=4242 exitcode=3 prior_state=starting]`; no callback, no `close`, `reader_stop` clear, no launch |
| 13 | `restarting_dead_worker_is_not_reaped` | 3, 4 | S | starting + restarting, dead, future deadline → all fields unchanged, no line |
| 14 | `exit_while_running_schedules_restart` | 5 | S | running, dead, exitcode 1, retry 1, `last_error="old"`, `cancel_event` and `started_event` set, limits + heartbeat on → retry 2, `delay 0.5`, `t0+0.5 <= deadline <= t1+0.5`, restarting, state `starting`, both events clear, `last_error == "old"`; exact log `[INFO mcp_worker_restart_scheduled instance_id=w1 attempt=2 max_retries=3 delay_s=0.50 exitcode=1]`; journal `close`, `reader_join 1.0`, `cb_restarting(w1,2,0.5,1)`; `reader_thread is None`; sampler not called, no HEARTBEAT (checks 4-5 skipped) |
| 15 | `exit_while_running_exhausted_fails` | 5 | S | retry 3 = max, deadline sentinel `123.0`, `cancel_event` clear → state `failed`, `last_error == "unexpected worker exit (exitcode=1)"`, restarting False, deadline `123.0`, cancel clear; exact `[ERROR mcp_worker_restart_exhausted instance_id=w1 attempts=3 max_retries=3 exitcode=1]`; journal `close`, `cb_unexpected(w1,1)`; no `cb_restarting` |
| 16 | `exit_while_running_zero_retries_logs_attempts_zero` | 5 | S | `max_retries=0` → `attempts=0 max_retries=0` exhausted line, failed |
| 17 | `exit_while_running_restart_disabled` (param exitcode 1 / `None`) | 5 | S | restart off, `retry_count=3` (= max) → exact `[ERROR mcp_worker_unexpected_exit instance_id=w1 pid=4242 exitcode=<1/None> prior_state=running]`; no exhausted line; `cb_unexpected` |
| 18 | `rss_sampled_on_interval` | 6 | S | sampler 50.0: tick 1 sampled once with 4242, `rss_mb 50.0`, `last_rss_sample_at` in `[t0,t1]`; tick 2 not sampled; `None` sample → `rss_mb None`, no line |
| 19 | `rss_not_sampled` (param) | 6 | S | `pid=None` / restarting / starting → sampler never called |
| 20 | `rss_sample_interval_boundary_is_inclusive` | 6 | S | probe sets `w1.last_rss_sample_at = now - 1.0` → `w1` sampled in that tick |
| 21 | `soft_limit_warns_once_and_rearms` | 7 | S | soft 100; one tick at a time with `last_rss_sample_at` reset to 0: 150 → WARNING `mcp_worker_memory_warning instance_id=w1 pid=4242 rss_mb=150.0 soft_limit_mb=100.0`, warned; 150 → no line; 50 → warned False, no line; 100 → warns again (`>=`); no kill, no callback |
| 22 | `soft_limit_zero_disables_warning` | 7 | S | soft 0, rss 1e6 → no line, warned False |
| 23 | `hard_limit_kills_with_terminate` (param rss 250 / 200) | 8 | S | soft 100, hard 200, restart on with retries → exact `[WARNING …memory_warning…, ERROR mcp_worker_memory_exceeded instance_id=w1 pid=4242 rss_mb=<250.0/200.0> hard_limit_mb=200.0]`; state `failed`, `last_error == "memory_limit_exceeded"`, restarting False, cancel set, deadline `None`; journal `terminate`, `join 0.2`, `close`, `cb_unexpected(w1,-15)`; no kill, no `cb_restarting`, no launch over 3 ticks |
| 24 | `hard_limit_escalates_to_kill` | 8 | S | `on_terminate="ignore"` → `terminate`, `join 0.2`, `kill`, `join 0.2`; `cb_unexpected(w1,-9)` |
| 25 | `hard_limit_on_already_dead_process` | 8 | S | sampler callable sets `alive=False, exitcode=0`, returns 250 → no `terminate` / `kill`; `cb_unexpected(w1,0)` |
| 26 | `hard_limit_kill_error_is_swallowed` | 8 | S | `on_terminate="raise"` → no `kill`, `close`, `cb_unexpected(w1,None)`; log list unchanged (no extra line) |
| 27 | `heartbeat_sent_with_single_pending_nonce` | 9 | S | HB on, fresh running → one msg `{"v": 1, "type": "HEARTBEAT", "nonce": n}`, `n` matches `^[0-9a-f]{16}$`, pending nonce `n`, `pending_sent_at == last_sent_at` in `[t0,t1]`; tick 2 → still one msg |
| 28 | `heartbeat_interval_gate` | 9 | S | pending `None`, `last_sent_at=t0` → no send over 2 ticks; probe sets `last_sent_at = now - 1.0` → sent (`>=`) |
| 29 | `heartbeat_send_errors_are_swallowed` (param 4 types) | 9 | S | `send_error` ∈ BrokenPipe / OS / EOF / Value → loop returns normally after 2 ticks, nonce pending, no line |
| 30 | `heartbeat_disabled_never_sends_or_times_out` | 9, 10 | S | HB off, pending nonce `sent_at=t0-100` → no send, no timeout, state running |
| 31 | `heartbeat_timeout_schedules_restart` | 10 | S | pending, `sent_at=t0-10`, retry 0 → exact `[ERROR mcp_worker_heartbeat_timeout instance_id=w1 pid=4242 timeout_s=2.00, INFO mcp_worker_restart_scheduled instance_id=w1 attempt=1 max_retries=3 delay_s=0.25 exitcode=-15 reason=heartbeat_timeout]`; pending `None`, sent_at `0.0`, `last_error == "heartbeat timeout (2.0s)"`, retry 1, restarting, state `starting`; journal `terminate`, `join 0.2`, `close`, `cb_restarting(w1,1,0.25,-15)` |
| 32 | `heartbeat_timeout_exhausted_fails` | 10 | S | retry 3 = max, `on_terminate="ignore"` → exact `[ERROR …heartbeat_timeout…, ERROR mcp_worker_restart_exhausted instance_id=w1 attempts=3 max_retries=3 exitcode=-9]`; state `failed`, restarting False, cancel set, deadline `None`; kill escalation; `cb_unexpected(w1,-9)` |
| 33 | `heartbeat_timeout_restart_disabled_fails_quietly` | 10 | S | restart off, `retry_count=3` (= max) → only the `heartbeat_timeout` line; failed; `cb_unexpected(w1,-15)` |
| 34 | `heartbeat_timeout_boundary_is_strict` | 10 | S | probe sets pending `sent_at = now - 2.0` → no timeout line, no send, nonce kept (timeout itself: CH-31) |
| 35 | `fan_out_order_after_the_lock` | 11, 12 | S | `w1` crash → restart, `w2` crash → exhausted, `w3` due restart; 1-tick budget; journal exactly `close w1`, `close w2`, `cb_restarting w1`, `cb_unexpected w2`, `attempt_restart w3` |
| 36 | `none_callbacks_are_skipped` | 11 | S | sup without callbacks, same three workers → transitions, closes, launch; only transition log lines |
| 37 | `callback_errors_are_logged_and_fan_out_continues` | 11 | S | both callbacks raise; 2 restarting + 2 unexpected events + 1 launch → all 4 callbacks invoked in order, launch happens, ERROR `mcp_supervisor_restarting_callback_error instance_id=…` / `mcp_supervisor_unexpected_exit_callback_error instance_id=…` with `RuntimeError` exc_info; `initial_backoff_s=8.0` (= max), budget of 3 ticks completes |
| 38 | `stop_reader_effects` (param) | 11 | S | `reader_stop` set, `close` once; `close_error` swallowed; live reader joined `1.0`; dead reader not joined; `reader_thread None` |
| 39 | `workers_are_independent` | 12 | S | `w1` crash (fail), `w2` healthy running, `w3` starting alive → `w2` / `w3` field snapshots unchanged (except `w2` RSS sample fields), callbacks only for `w1` |
| 40 | `threaded_crash_restart_round_trip` | 1, 3, 5 | T | running dies → `cb_restarting` event, then (`initial_backoff_s=0.05`) restart recorder event; thread `mcp-restart-w1`, daemon |
| 41 | `threaded_callback_error_does_not_stop_watchdog` | 11 | T | `w1` callback raises → error line; then `w2` dies → its callback event set; monitor thread alive |
| 42 | `threaded_uncaught_tick_exception_kills_monitor` | 14 | T | known defect (comment cites the Step 7 Debt issue; no `xfail`): `w0` due restart inserted first, `w1` crash (restart off) and `w2` (sampler raises `RuntimeError`) inserted in one `with sup._lock:` hold → excepthook event; `args.thread.name == "mcp-process-supervisor"`, `exc_type is RuntimeError`; thread not alive after `join(2.0)`; no module-logger line for it; `cb_unexpected` never called; `w1` state `failed`, no `close`; `sup._lock.acquire(timeout=1.0)` from a helper thread is `True`; `w0` `next_retry_deadline is None` and the restart recorder never called (after joining any `mcp-restart-*` thread) |
| 43 | `uncaught_tick_exception_sources` (param) | 14 | S | same known-defect comment; `w0` due restart inserted first, `w1` crash queued, then raise from sampler / `is_alive` / `pid` / `send` `RuntimeError` (heartbeat on, `interval_s=1.0`, `timeout_s=2.0`) → `pytest.raises(RuntimeError)` around `_monitor_loop()`; `cb_unexpected` not called, `w1` no `close`; lock acquirable from another thread; `w0` `next_retry_deadline is None`, restart recorder never called |
| 44 | `memory_check_runs_before_heartbeat_in_same_tick` | 10, 12 order | S | Step 3 fix loop (check order 4 → 5, `10-requirements.md:89`): running alive, hard 200, rss 250, HB on, pending nonce `sent_at=t0-10`, restart on with retries left → exact `[ERROR mcp_worker_memory_exceeded instance_id=w1 pid=4242 rss_mb=250.0 hard_limit_mb=200.0]` (no `heartbeat_timeout` / `restart_scheduled`); state `failed`, `last_error == "memory_limit_exceeded"`, restarting False, retry 0, nonce kept; journal `terminate`, `join 0.2`, `close`, `cb_unexpected(w1,-15)`; no `cb_restarting`, no launch |

FR-13 (no metrics): no CH; by design the suite asserts no metric (PYPOST-1662 adds them with
its own tests). Step 1 coverage gaps → CH: `:800` 12, `:833` 17, `:989` 31, `:1017` 32,
`:1058` / `:1069` 37, 41; every `last_error` 12, 14, 15, 23, 31; `started_event` 12, 14;
kill order / terminate-only / already-dead 23-26, 31-32; HB restart-off 33; HEARTBEAT shape,
single nonce, boundaries, send errors 27-29, 34; soft re-arm, `None` sample, `pid None`,
interval 18-21; restart thread name / once / cancel 08-09, 40; fan-out order 35; `None`
callbacks 36; FR-12 07, 35, 39; FR-1 stop 01-02.

Timeouts: `pytestmark = pytest.mark.timeout(30)` (unit tier); `Event.wait(timeout=5.0)`,
`join(timeout=2.0)`, `Lock.acquire(timeout=1.0)`, `TickBudget` capped at 20 ticks. No `sleep`.

### Step 3 proof plan (mutation matrix, NFR-6)

Each mutation is a scratch edit of `_monitor_loop`; run
`make test PYTEST_ARGS="tests/test_mcp_monitor_loop_characterization.py -q"`; record the
failing tests; restore from a scratch copy and check `git diff --exit-code pypost/`.

| M | Mutation (FR) | Killing CH |
| --- | --- | --- |
| 01 | `wait(0.05)` → `wait(0.1)` (1) | 02 |
| 02 | reset window `>=` → `>` (2) | 07 |
| 03 | drop `retry_count > 0` (2) | 05 |
| 04 | drop `not cancel_event.is_set()` (3) | 09 |
| 05 | drop `next_retry_deadline = None` in check 2 (3) | 08 |
| 06 | due-restart `>=` → `>` (3) | 10 |
| 07 | FR-4 drop `started_event.set()` (4) | 12 |
| 08 | FR-4 append to `unexpected` (4) | 12 |
| 09 | FR-5 `backoff_for_attempt(retry_count - 1)` (5) | 14 |
| 10 | FR-5 drop `started_event.clear()` (5) | 14 |
| 11 | FR-5 fail guard `>=` → `>` (5) | 15 |
| 12 | FR-5 exhausted log guard drops `enabled and` (5) | 17 |
| 13 | drop `last_rss_sample_at = now` (6) | 18 |
| 14 | sample interval `>=` → `>` (6) | 20 |
| 15 | drop `soft_limit_warned = True` (7) | 21 |
| 16 | drop the soft re-arm branch (7) | 21 |
| 17 | FR-8 drop `proc_to_kill.kill()` (8) | 24 |
| 18 | FR-8 read exitcode before the escalation (8) | 23 |
| 19 | FR-8 drop `cancel_event.set()` (8) | 23 |
| 20 | drop `ValueError` from the send catch (9) | 29 |
| 21 | interval `>=` → `>` (9) | 28 |
| 22 | timeout `>` → `>=` (10) | 34 |
| 23 | drop `reason=heartbeat_timeout` (10) | 31 |
| 24 | swap restarting / unexpected callback loops (11) | 35 |
| 25 | move reader stop after the callbacks; or drop callback `try` (11) | 35; 37 |
| 26 | per-record `try / except Exception: logger.exception` (14 fix) | 42, 43 |
| 27 | iterate `reversed(list(self._workers.items()))` (12) | 35, 07 |
| 28 | swap check 4 (memory) with check 5 (heartbeat) (order; Step 3 fix loop) | 44 |

A mutation that no CH kills is a gap: add or strengthen a CH and re-run, recorded in
`25-failing-repro.md`. Stability: 20 consecutive `make test PYTEST_ARGS=<module>` runs with no
failure, plus the 9 covering files once (AC-2; `:896` `FT-6` stays the only known failure).

### Steps 4-8 for a test-only task

- **Step 4:** no source change. `30-development.md` records `make lint`, `make typecheck`,
  `make check-baseline-metrics`, `make check-complexity`, `make test` (no new failures), the 9
  covering files, empty `git diff` of `pypost/` and `function-complexity-caps.toml`, and
  `make complexity-report MODULE=pypost/core/mcp_process_supervisor.py` (still 340 / 65 / 10).
- **Step 5:** `40-code-cleanup.md`, test module and allowlist only.
- **Step 6:** `50-observability.md`: no new logs or metrics; the 12 pinned log sites → CH.
- **Step 7:** `60-tech-debt.md`: FR-14 Debt issue (uncaught tick exception kills the watchdog;
  its fix flips CH-42 / CH-43; the test comments get its key in the same step); TD-11 closed
  by sync mode; TD-12 (qualname-only anchors); seam contract for PYPOST-1724 (below).
- **Step 8:** `function_complexity_gate.md:168`/`:179` (PYPOST-1723 Done, suite path on the
  `_monitor_loop` row); `maintainability_audit.md:206` (PYPOST-1723 Done);
  `mcp_process_isolation.md:555` ("100 ms" → "50 ms", link to the suite and its seams).

### Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Flakiness of the real thread (TD-11) | 39 of 43 CH run in sync mode with no clock dependence; threaded CH wait only on events; 20-run stability check |
| Float boundary not exact | Dyadic windows (`0.5`, `1.0`, `2.0`, `30.0`) and the probe's exactness guard fail loudly, never silently |
| PYPOST-1724 removes a seam | Seams are only `_monitor_loop`, `_monitor_stop` (read per iteration), `_monitor_thread`, `_workers`, `_lock`, `_WorkerRecord`, `_attempt_restart`; Step 7 / 8 record them as the contract 1724 keeps. The probe needs "check 4 of a record runs before checks of later records" (FR-12 order) and `last_rss_sample_at` set before the sampler call |
| PYPOST-1647 moves the kill out of `_lock` | Suite is lock-agnostic (no held-lock assertion; lock-release only in FR-14 via another thread); exitcode-after-kill (CH-23/24/31/32) stays binding: a change is 1647's to justify |
| Guardrail count / unlisted lines | C2 rules + measured baseline bump in the same change |
| pytest thread-exception warning | CH-42 installs its own `threading.excepthook` before the fault, restored by monkeypatch |

## Q&A

- **Q:** Why not patch `time.monotonic` for boundaries? **A:** NFR-3 forbids clock patching;
  the probe worker reads the tick's real `now` from `last_rss_sample_at`.
- **Q:** Why sync mode when Jira says "real thread"? **A:** NFR-2 allows a tick-budget
  `_monitor_stop`; sync mode removes timing races. The real thread stays covered by CH-01,
  CH-40..CH-42.
- **Q:** C1 only? **A:** No: caplog does not stop the CI log file from seeing ERROR lines;
  without C2 the guardrail fails (§ Log contract).
- **Q:** Does editing `tests/expected_log_allowlist.yaml` break "no test edits"? **A:** No: it
  is not one of the 9 covering files; NFR-4 delegated the decision here.
