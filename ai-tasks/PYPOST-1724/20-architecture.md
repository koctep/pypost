# PYPOST-1724: Decompose `McpProcessSupervisor._monitor_loop` into per-check monitor helpers

## Research

- Input: `ai-tasks/PYPOST-1724/10-requirements.md` (FR-1..FR-13, NFR-1..NFR-6, AC-1..AC-6),
  approved at Step 1. Every invariant there is binding for this design.
- Code read at detached HEAD `c11d6d1a`: `pypost/core/mcp_process_supervisor.py`
  (1412 lines). Target `McpProcessSupervisor._monitor_loop` `:851–1178`, 328 / 59 / 8
  (LOC / CC / ND), registry cap 59 / 8. Collaborators, all unchanged by this task:
  `_set_event` `:78`, `_escalate_kill` `:113` (broad catch, PYPOST-1655), `_ExitSlot` `:127`
  (`value`, `log`), `_CondemnedProcesses` `:138` (`add` clears `reaped`, `__exit__` reaps in
  queue order and sets every `reaped` in a `finally`), `_reap_condemned` `:172` (fills the
  slot, emits `slot.log` with the exitcode appended, logs `mcp_worker_condemned_reap_error`),
  `_read_reaped` `:503` (behind `is_alive` / `state` / `last_error`; waits on `reaped`),
  `_send` `:643` (takes `_lock` itself), `_stop_reader` `:697`, `_attempt_restart` `:1180`,
  `_spawn_restart_process` `:1300`, `_handle_restart_failure` `:1350`.
- References: precedent `ai-tasks/PYPOST-1721/20-architecture.md` (helper table, registry
  plan, red complexity test); `ai-tasks/PYPOST-1672/20-architecture.md` § DCF-2b (original
  helper plan); `doc/dev/lock_discipline.md` § L1 and § The `_read_reaped` rule;
  `doc/dev/function_complexity_gate.md` (counting rules: `+1` per `if` / `elif` / `for` /
  `while` / `except` / conditional expression, `+(n-1)` per `BoolOp`; `with` and `try` add no
  CC; ND counts `if` / `for` / `while` / `try` / `with`; an `elif` is flat).
- Tests read: `tests/test_mcp_monitor_loop_characterization.py` (CH-01..CH-44, 60 items;
  harness `TickBudget`, `NowProbe`, `RssScript.handlers`, `Journal`) and
  `tests/test_mcp_supervisor_lock_discipline.py` (S1–S6). Baseline re-run at `c11d6d1a`:
  `make test PYTEST_ARGS="<both files> -q"` → 2 / 2 files passed.
- Name check (FR-1): no existing member is called or contains `_monitor_tick`,
  `_inspect_worker`, `_reset_healthy_retry_counter`, `_queue_due_restart`, `_check_memory`,
  `_check_heartbeat`, `_check_unexpected_exit`, `_schedule_restart`, `_running_and_alive`,
  `_fan_out_tick`, `_notify_`. No new name contains the substrings `_stop_reader`,
  `_start_reader`, `_attempt_restart`, `_read_reaped`, `_reap_condemned`, `_escalate_kill`,
  so `grep` for each existing member stays unambiguous. `_check_*` shares only the prefix with
  `_check_admission`; `_send_heartbeat_probe` is not `_send` (which takes `_lock`).
- Patterns: Extract Method, Replace Nested Conditional with Guard Clauses (Fowler);
  Introduce Parameter Object for the per-tick lists (`_MonitorTick`); characterization before
  a legacy refactor (Feathers). The gate and suites are in-repo; no external research is
  needed beyond these.

### Current structure of `_monitor_loop` (at `c11d6d1a`)

Tick header `:853–859`: `while not self._monitor_stop.wait(0.05):`, `now = time.monotonic()`,
four empty lists `unexpected`, `restarting_events`, `restart_attempts`, `readers_to_stop`.
Lock phase `:861–1140`: `with _CondemnedProcesses() as condemned, self._lock:` then
`for instance_id, record in list(self._workers.items()):` and five checks in a row. There is
**no `continue`**: every check runs on every record, guarded by its own condition, which
re-reads the record after the earlier checks wrote it.

| # | Lines | Guard (evaluation order) | Writes and effects (in order) |
| --- | --- | --- | --- |
| 1 | `:863–882` | `state == "running"` and `started_at is not None` and `now - started_at >= healthy_reset_window_s` and `retry_count > 0` | `retry_count = 0`; `pid` read (`None` without process); INFO `mcp_worker_restart_counter_reset` |
| 2 | `:884–892` | `restarting` and `next_retry_deadline is not None` and `now >= deadline` and `not cancel_event.is_set()` | `next_retry_deadline = None`; `restart_attempts.append(record)` |
| 3 | `:894–981` | `state in ("starting", "running")` and `not restarting` and `process is not None` and `not process.is_alive()` | `exitcode = process.exitcode` (once), `exit_slot = _ExitSlot(exitcode)`; then: **starting** `:903–916` → `failed`, `last_error`, `started_event.set()`, ERROR `unexpected_exit prior_state=starting` (nothing queued); **running, exhausted / disabled** `:918–952` → `failed`, `last_error`, ERROR `restart_exhausted` (enabled) else ERROR `unexpected_exit prior_state=running`, `unexpected`, `readers_to_stop`; **running, else** `:953–981` → seven scheduling writes, INFO `restart_scheduled` **at once**, `restarting_events`, `readers_to_stop` |
| 4 | `:983–1039` | `state == "running"` and `not restarting` and `process is not None` and `process.is_alive()`; then `pid` read, `pid is not None` and `now - last_rss_sample_at >= memory_sample_interval_s` | `last_rss_sample_at = now`; `rss = _memory_sampler(pid)`; `rss_mb = rss`; if `rss is not None`: soft rule `:1000–1019` (WARNING once, latch; reset below limit) then hard rule `:1021–1039` (ERROR `memory_exceeded`, `failed`, `last_error`, `restarting = False`, `cancel_event.set()`, deadline `None`, `condemned.add`, `readers_to_stop`, `unexpected`) |
| 5 | `:1041–1140` | `_heartbeat_policy.enabled` and the check-4 liveness guard | **timeout** `:1049–1121` (`pending nonce` and `now - pending_sent_at > timeout_s`): ERROR `heartbeat_timeout`, `condemned.add`, nonce `None`, `pending_sent_at = 0.0`, `last_error`; restart allowed `:1069–1101` → seven scheduling writes, `exit_slot.log = (INFO, "... reason=heartbeat_timeout", args)` (**deferred**), `restarting_events`, `readers_to_stop`; else `:1102–1121` → `failed`, `restarting = False`, `cancel_event.set()`, deadline `None`, `exit_slot.log = (ERROR, exhausted, args)` when enabled and exhausted, `unexpected`, `readers_to_stop`; **send** `:1123–1140` (no pending nonce and first send or interval due): nonce, three writes, `parent_conn.send(make_message("HEARTBEAT", ...))`, four error types swallowed |

Later checks see earlier writes on the same record: check 1 `retry_count = 0` feeds check 3's
exhausted test; check 2 leaves `restarting` true so 3–5 stay off; check 3 sets `failed` or
`restarting` so 4 and 5 short-circuit before `is_alive()`; check 4's hard kill sets `failed`
so check 5 short-circuits (CH-44).

Post-lock fan-out `:1142–1178`, after `_lock` exits and then `_CondemnedProcesses.__exit__`
(kills in queue order, slots filled, deferred lines logged, `reaped` set): (1) `_stop_reader`
per `readers_to_stop`; (2) `on_worker_restarting(id, attempt, delay_s, slot.value)` per event
when set, `logger.exception("mcp_supervisor_restarting_callback_error ...")`; (3)
`on_unexpected_exit(id, slot.value)` when set, `mcp_supervisor_unexpected_exit_callback_error`;
(4) one daemon `threading.Thread(target=self._attempt_restart, args=(rec,),
name=f"mcp-restart-{rec.instance_id}")` per due restart.

## Implementation Plan

1. **Step 3** — append CH-45 and CH-46 (§ Test strategy) to
   `tests/test_mcp_monitor_loop_characterization.py`, green on `c11d6d1a`; add the red
   complexity test `tests/test_mcp_monitor_loop_complexity.py`; record a pre-change run of
   the 9 covering files (known load flakes per the requirements). No production edit.
2. **Step 4** — re-check `git log` on the module, `function-complexity-caps.toml`, and both
   suites (PYPOST-1626, PYPOST-1735, PYPOST-1739, PYPOST-1637); `make complexity-report`
   (before); add `_MonitorTick`; extract in this order, running both supervisor suites after
   each: `_fan_out_tick` + `_notify_*`; `_monitor_tick` + `_inspect_worker`; checks 1, 2;
   `_schedule_restart`; check 3 helpers; `_running_and_alive`; check 4 helpers; check 5
   helpers. Then `make complexity-report` (after), registry update (§ Registry plan), roadmap
   (helper list, catch locations for FR-12, AC-6 ordering), `make check-complexity`,
   `make lint`, `make typecheck`, `make check-baseline-metrics`, `make test`.
3. Steps 5–8 as usual; Step 8 updates the owner row of `_monitor_loop` in
   `doc/dev/function_complexity_gate.md` and the L1 section of `doc/dev/lock_discipline.md`
   (helper names only; the rules do not change).

**Mandatory — Failing Repro (next Step 3):** `N/A — no behavioral change` for a behavioural
red test: the task is a pure refactor (NFR-1), so no behaviour can be shown wrong first.
Step 3 is a characterization step: CH-45 / CH-46 are added green on `c11d6d1a` and must stay
green unchanged after Step 4. Following sibling precedent (PYPOST-1718..PYPOST-1722, `td-25`
forbids `xfail` / `skip`), the only red element is the AC-1 gate check
`tests/test_mcp_monitor_loop_complexity.py` (`pytestmark = pytest.mark.timeout(30)`, gate
loaded in-process like `tests/test_mcp_worker_main_complexity.py`). It asserts: (1)
`McpProcessSupervisor._monitor_loop` measures and is capped at `cc < 15`, `nd <= 3`; (2)
every measured qualname not in the frozen set of module qualnames at `c11d6d1a` (listed in
the test) is registered, `cc < 15`, `nd <= 3`, `<=` its cap, and at least one exists; (3)
the PYPOST-1647 primitives (`_escalate_kill`, `_CondemnedProcesses.*`, `_reap_condemned`)
keep their registered caps. It must not assert the whole module (`_check_admission`,
`stop_worker`, `_apply_ipc_message`, `_attempt_restart`, `get_process_rss_mb` are over the
limits and out of scope). It fails now for the intended reason (59 / 8, no helper) and
passes after Step 4.

## Architecture

### Module diagram

```mermaid
flowchart TD
    L["_monitor_loop: while wait(0.05): _monitor_tick(time.monotonic())"]
    L --> T["_monitor_tick(now)"]
    T -->|"with _CondemnedProcesses() as condemned, _lock"| I["_inspect_worker x record (snapshot)"]
    I --> C1["1 _reset_healthy_retry_counter"]
    I --> C2["2 _queue_due_restart"]
    I --> C3["3 _check_unexpected_exit"]
    I --> C4["4 _check_memory"]
    I --> C5["5 _check_heartbeat"]
    C3 --> R3["_handle_running_exit"] --> F3["_fail_running_exit"]
    R3 --> S["_schedule_restart (7 writes)"]
    C4 --> A["_running_and_alive"]
    C5 --> A
    C4 --> M1["_update_soft_memory_warning"]
    C4 --> M2["_enforce_hard_memory_limit"]
    C5 --> H["_handle_heartbeat_timeout"] --> F5["_fail_heartbeat_timeout"]
    H --> S
    C5 --> P["_send_heartbeat_probe"]
    T -->|"after lock and condemned exit"| O["_fan_out_tick"]
    O --> SR["_stop_reader (unchanged)"]
    O --> NR["_notify_restarting"]
    O --> NU["_notify_unexpected"]
    O --> TH["Thread(target=_attempt_restart)"]
```

### Placement and contracts

- `_MonitorTick` is a module-level `@dataclass` placed directly after `_reap_condemned`, with
  the other tick primitives it composes (`_ExitSlot`, `_CondemnedProcesses`); FR-1 allows a
  private per-tick value type in the module. It has no `def`, so it gets no registry key.
- All 19 helpers are private methods of `McpProcessSupervisor` placed directly after
  `_monitor_loop`, before `_attempt_restart`, in the order of the tables below (FR-1, NFR-4).
  No new module, import, lock, log event, metric, or catch (NFR-5, FR-12).
- Collaborators are read as `self.<attr>` / module globals at the point of use, exactly as
  now (`self._restart_policy`, `self._resource_limits`, `self._heartbeat_policy`,
  `self._memory_sampler`, `self._on_worker_restarting`, `self._on_unexpected_exit`,
  `self._attempt_restart`, `uuid.uuid4`, `make_message`), so instance-level monkeypatching
  in the suites keeps working. Nothing is cached in `_MonitorTick` except `now`.
- Every guard is moved **verbatim** and inverted as `if not (<guard>): return`, which keeps
  the operand order and short circuit, hence the number of `is_alive()` / `pid` /
  `exitcode` / `is_set()` calls (NFR-1).
- Every log call keeps level, format string, and argument order byte-identical; only the
  `funcName` / `lineno` record attributes change.

```python
@dataclass
class _MonitorTick:
    """Decisions of one ``_monitor_loop`` tick: made under ``_lock``, acted on after it."""

    now: float
    condemned: _CondemnedProcesses
    unexpected: list[tuple[str, _ExitSlot]] = field(default_factory=list)
    restarting_events: list[tuple[str, int, float, _ExitSlot]] = field(default_factory=list)
    restart_attempts: list[_WorkerRecord] = field(default_factory=list)
    readers_to_stop: list[_WorkerRecord] = field(default_factory=list)
```

### Target and tick orchestration

```python
def _monitor_loop(self) -> None:
    """Watch child liveness, reset windows, and backoff retries."""
    while not self._monitor_stop.wait(0.05):
        self._monitor_tick(time.monotonic())

def _monitor_tick(self, now: float) -> None:
    """One watchdog pass: decide under ``_lock``, then kill, release, and notify."""
    # Kills decided under the lock run in __exit__, after the lock is released.
    with _CondemnedProcesses() as condemned, self._lock:
        tick = _MonitorTick(now, condemned)
        for instance_id, record in list(self._workers.items()):
            self._inspect_worker(instance_id, record, tick)
    self._fan_out_tick(tick)

def _inspect_worker(self, instance_id: str, record: _WorkerRecord, tick: _MonitorTick) -> None:
    """Run checks 1-5 on one record, in order; each sees the earlier checks' writes."""
    self._reset_healthy_retry_counter(instance_id, record, tick.now)
    self._queue_due_restart(record, tick)
    self._check_unexpected_exit(instance_id, record, tick)
    self._check_memory(instance_id, record, tick)
    self._check_heartbeat(instance_id, record, tick)
```

- **`condemned` lifetime (FR-4, FR-11).** The `with` line is kept verbatim (it is quoted in
  `doc/dev/lock_discipline.md`): `condemned` is entered before `_lock` and exits after it, so
  queued kills run once `_lock` is free, also on a raise from any check (S3). `_fan_out_tick`
  runs only after both exits, so every slot is filled and every deferred line is logged
  before the first reader stop. On a raise `_fan_out_tick` is skipped, as now (CH-42 / 43).
- **`now` (FR-3).** `time.monotonic()` is read once per tick, after the `wait`, and only
  `tick.now` is used below. Lists start empty per tick (new `_MonitorTick`).
- **No early continue.** The current loop has none; each check's guard re-reads the record.
  The helpers therefore return `None`, not a "handled, skip the rest" `bool`: a skip would
  stop evaluating later guards and is equivalent only by a per-pair proof (and wrong after
  check 1, whose `retry_count = 0` check 3 reads). The disabling writes are listed in
  § Current structure; CH-44, CH-13, CH-19 pin them.
- **Per-record seam.** `_inspect_worker` is the seam PYPOST-1735 wraps (per-record catch) and
  PYPOST-1739 splits (spawn outside the lock); this task adds no catch there.

### Lock-phase helpers (run under `_lock`)

`tick` = `_MonitorTick`; `iid` = `instance_id: str`; `rec` = `record: _WorkerRecord`. CC / ND
are estimates under the gate rules; Step 4 measures them. Lines are at `c11d6d1a`.

| Helper (signature) | Owns (verbatim move unless stated) | From | Est. CC / ND |
| --- | --- | --- | --- |
| `_monitor_tick(self, now: float) -> None` | `with` line, tick creation, snapshot loop, then `_fan_out_tick` | `:854–862`, `:1142` | 2 / 2 |
| `_inspect_worker(self, iid, rec, tick) -> None` | Checks 1–5 in order, no early return | `:863`, `:884`, `:894`, `:983`, `:1041` | 1 / 0 |
| `_reset_healthy_retry_counter(self, iid, rec, now: float) -> None` | Check 1: guard; `prev_count`, `uptime_s`, `retry_count = 0`, then `pid` read (a raising `pid` still leaves the reset, CH-43), INFO `mcp_worker_restart_counter_reset` | `:863–882` | 6 / 1 |
| `_queue_due_restart(self, rec, tick) -> None` | Check 2: guard (`cancel_event.is_set()` last); deadline `None`; `tick.restart_attempts.append` | `:884–892` | 5 / 1 |
| `_check_unexpected_exit(self, iid, rec, tick) -> None` | Check 3: guard (`is_alive()` last); one `exitcode` read; `_ExitSlot(exitcode)`; `starting` branch inline (no queueing); `elif state == "running"` → `_handle_running_exit` | `:894–917` | 7 / 1 |
| `_handle_running_exit(self, iid, rec, exitcode, exit_slot, tick) -> None` | `if not enabled or retry_count >= max_retries:` → `_fail_running_exit`, return; else `delay_s = _schedule_restart(rec, tick.now)`, **immediate** INFO `mcp_worker_restart_scheduled ... exitcode=%s` (format string unchanged), `restarting_events.append`, `readers_to_stop.append` | `:917–922`, `:953–981` | 3 / 1 |
| `_fail_running_exit(self, iid, rec, exitcode, exit_slot, tick) -> None` | `failed`, `last_error`; ERROR `restart_exhausted` when enabled and exhausted, else ERROR `unexpected_exit prior_state=running`; `unexpected.append`, `readers_to_stop.append` | `:923–952` | 3 / 1 |
| `_schedule_restart(self, rec, now: float) -> float` | FR-10 writes only, in order: `retry_count += 1`, `delay_s = backoff_for_attempt(...)`, deadline, `restarting = True`, `state = "starting"`, `cancel_event.clear()`, `started_event.clear()`; returns `delay_s`. **No log, no queueing**: both log timings stay in the callers | `:954–962`, `:1073–1080` | 1 / 0 |
| `@staticmethod _running_and_alive(rec) -> bool` | Exact-clone liveness guard of checks 4 / 5: `state == "running" and not restarting and process is not None and process.is_alive()` (the process method, never `self.is_alive`) | `:984–989`, `:1044–1048` | 4 / 0 |
| `_check_memory(self, iid, rec, tick) -> None` | Check 4: `if not self._running_and_alive(rec): return`; `pid` read; interval guard; `last_rss_sample_at = now`; one sampler call; `rss_mb = rss`; `if rss is None: return`; soft helper, then hard helper | `:983–999` | 5 / 1 |
| `_update_soft_memory_warning(self, iid, rec, pid: int, rss: float) -> None` | Soft `if` / `elif` ladder with the `soft_limit_warned` latch and WARNING `mcp_worker_memory_warning` | `:1000–1019` | 6 / 2 |
| `_enforce_hard_memory_limit(self, iid, rec, pid: int, rss: float, tick) -> None` | Hard guard; ERROR `memory_exceeded` first; `failed`, `last_error`, `restarting = False`, `cancel_event.set()`, deadline `None`; `tick.condemned.add(rec.process, rec.reaped)`; `readers_to_stop`, then `unexpected` | `:1021–1039` | 3 / 1 |
| `_check_heartbeat(self, iid, rec, tick) -> None` | Check 5: `if not (self._heartbeat_policy.enabled and self._running_and_alive(rec)): return` (policy first, FR-9); timeout `if` → `_handle_heartbeat_timeout`; `elif` send guard → `_send_heartbeat_probe(rec, tick.now)` | `:1041–1053`, `:1123–1130` | 8 / 1 |
| `_handle_heartbeat_timeout(self, iid, rec, tick) -> None` | ERROR `heartbeat_timeout`; `exit_slot = tick.condemned.add(...)`; nonce `None`, `pending_sent_at = 0.0`, `last_error`; if restart allowed: `delay_s = _schedule_restart(rec, tick.now)`, **deferred** `exit_slot.log = (logging.INFO, "... exitcode=%s reason=heartbeat_timeout", (iid, retry_count, max_retries, delay_s))` (format string unchanged), `restarting_events`, `readers_to_stop`; else `_fail_heartbeat_timeout` | `:1049–1101` | 3 / 1 |
| `_fail_heartbeat_timeout(self, iid, rec, exit_slot, tick) -> None` | `failed`, `restarting = False`, `cancel_event.set()`, deadline `None`; deferred ERROR exhausted `exit_slot.log` when enabled and exhausted; `unexpected`, then `readers_to_stop` | `:1102–1121` | 3 / 1 |
| `_send_heartbeat_probe(self, rec, now: float) -> None` | `nonce = uuid.uuid4().hex[:16]`; pending nonce, `pending_sent_at`, `last_sent_at`; `rec.parent_conn.send(make_message("HEARTBEAT", nonce=nonce))` directly (not `self._send`, which takes `_lock`); `except (BrokenPipeError, OSError, EOFError, ValueError): pass` | `:1131–1140` | 2 / 1 |

### Post-lock helpers (run after `_lock` and `condemned` exit)

| Helper (signature) | Owns | From | Est. CC / ND |
| --- | --- | --- | --- |
| `_fan_out_tick(self, tick) -> None` | In order: `for rec in tick.readers_to_stop: self._stop_reader(rec)`; `_notify_restarting(tick)`; `_notify_unexpected(tick)`; `for rec in tick.restart_attempts: threading.Thread(target=self._attempt_restart, args=(rec,), name=f"mcp-restart-{rec.instance_id}", daemon=True).start()` | `:1142–1144`, `:1171–1178` | 3 / 1 |
| `_notify_restarting(self, tick) -> None` | Per event: `if self._on_worker_restarting is not None:` `try` call with `slot.value`; `except Exception: logger.exception("mcp_supervisor_restarting_callback_error ...")` (verbatim) | `:1146–1158` | 4 / 3 |
| `_notify_unexpected(self, tick) -> None` | Same for `on_unexpected_exit(id, slot.value)`, `mcp_supervisor_unexpected_exit_callback_error` | `:1160–1169` | 4 / 3 |

Totals: target 59 / 8 → est. **2 / 1**; 19 helpers, max CC 8 (`_check_heartbeat`), max ND 3
(the two notify loops, `for` > `if` > `try`, moved verbatim). All within `CC < 15`,
`ND <= 3`. If Step 4 wants headroom for PYPOST-1735, the notify loops may use
`if ... is None: continue` (ND 2, same calls and reads); not required.

### Lock rule per helper (FR-4, NFR-5, TD-13)

- **Under `_lock`** (called only from `_monitor_tick`'s `with` body): `_inspect_worker`,
  checks 1–5 and their sub-helpers, `_schedule_restart`, `_running_and_alive`. None of them
  calls `McpProcessSupervisor.is_alive` / `.state` / `.last_error` / `_read_reaped` / `_send`
  (self-deadlock on `reaped` or a second `_lock` take), `_stop_reader`, a callback, or
  `Thread.start`. They call only `record.process.is_alive()` / `.pid` / `.exitcode`,
  `_memory_sampler`, `backoff_for_attempt`, `condemned.add`, `parent_conn.send`, `uuid`,
  `make_message`, and `logger`. `_memory_sampler` and `send` stay under the lock
  (PYPOST-1647 TD-2, out of scope).
- **After release**: `_fan_out_tick`, `_notify_restarting`, `_notify_unexpected`. Kill
  escalation stays in the unchanged `_CondemnedProcesses.__exit__`.
- No helper takes or releases a lock; the only `with` stays in `_monitor_tick`.

### Restart-scheduled log paths (FR-10)

| Path | Where the line is produced | Timing | Format string (unchanged) |
| --- | --- | --- | --- |
| Check 3 (crash while running) | `_handle_running_exit`, `logger.info(...)` right after `_schedule_restart` | Under `_lock`, before any reader stop | `"mcp_worker_restart_scheduled instance_id=%s attempt=%d max_retries=%d delay_s=%.2f exitcode=%s"` |
| Check 5 (heartbeat timeout) | `_handle_heartbeat_timeout` stores `exit_slot.log`; `_reap_condemned` emits it | After the kill, with the real exitcode appended, before the fan-out | same text plus `" reason=heartbeat_timeout"` |
| Check 5 exhausted | `_fail_heartbeat_timeout` stores `exit_slot.log` (ERROR) | As above | `"mcp_worker_restart_exhausted instance_id=%s attempts=%d max_retries=%d exitcode=%s"` |

`_schedule_restart` holds only the seven writes, so it cannot unify timing or format.

### Near-clones kept separate (FR-10, Risks)

- Failure marking: check 3 writes `state`, `last_error` only; check 4 writes `state`,
  `last_error`, `restarting`, `cancel_event`, deadline; check 5 writes `last_error` earlier,
  then `state`, `restarting`, `cancel_event`, deadline. A shared `_mark_worker_failed`
  (§ DCF-2b) would reorder writes, so each stays in its own helper.
- Queue appends differ in order (`unexpected` / `readers_to_stop`); each helper keeps its
  current order although only per-list order is observable.
- § DCF-2b deltas: `_terminate_process` dropped (kills go through `condemned.add`);
  `_stop_readers` renamed into `_fan_out_tick`'s loop (near-collision); `_mark_worker_failed`
  dropped (above); `_maybe_send_heartbeat` → `_send_heartbeat_probe` (guard stays in
  `_check_heartbeat`; not confused with `_send`); `_fail_start_exit` inlined in
  `_check_unexpected_exit` (one branch, CC 7 total).

### Registry plan (`function-complexity-caps.toml`)

Only this child's keys change; values below are estimates, Step 4 writes the **measured**
values (`cc <= 14`, `nd <= 3`). Convention as PYPOST-1720 / PYPOST-1721.

- Lower `pypost/core/mcp_process_supervisor.py::McpProcessSupervisor._monitor_loop` from
  59 / 8 to the measured value (est. 2 / 1); append `# PYPOST-1724: lowered 59 / 8 -> <cc> /
  <nd> after per-check helper split (base c11d6d1a).`; the `Target:` line becomes
  `# Target: PYPOST-1724.`
- Add one key per helper, directly after the `_monitor_loop` entry and before
  `_escalate_kill`, in source order: `McpProcessSupervisor._monitor_tick`,
  `._inspect_worker`, `._reset_healthy_retry_counter`, `._queue_due_restart`,
  `._check_unexpected_exit`, `._handle_running_exit`, `._fail_running_exit`,
  `._schedule_restart`, `._running_and_alive`, `._check_memory`,
  `._update_soft_memory_warning`, `._enforce_hard_memory_limit`, `._check_heartbeat`,
  `._handle_heartbeat_timeout`, `._fail_heartbeat_timeout`, `._send_heartbeat_probe`,
  `._fan_out_tick`, `._notify_restarting`, `._notify_unexpected` (19 keys), each with
  `# PYPOST-1724: extracted from _monitor_loop; measured <cc> / <nd> (base c11d6d1a).` and
  `# Target: PYPOST-1724.`
- Unchanged: `_escalate_kill`, `_CondemnedProcesses.*`, `_reap_condemned` (expected to
  re-measure equal); no key for `_MonitorTick`, `_read_reaped`, `_stop_reader`,
  `_attempt_restart`, `_spawn_restart_process`, `_handle_restart_failure`.
- Gate fixture `tests/fixtures/complexity/mcp_process_supervisor_monitor_loop.py.txt` and
  `tests/test_check_function_complexity.py` untouched.

### Test strategy

Before any production edit (FR-13), and unchanged after Step 4:

- `tests/test_mcp_monitor_loop_characterization.py` (CH-01..CH-44, 60 items; + CH-45 / 46);
- `tests/test_mcp_supervisor_lock_discipline.py` (S1–S6);
- the 9 covering files of AC-2 (run once before the change to record load flakes:
  autorestart `:766` / `:838`, `stress_10x`, `FT-6` alone).

Coverage audit of PYPOST-1647 paths (CH suite plus S1–S6):

| PYPOST-1647 path | Pinned by | Gap |
| --- | --- | --- |
| Kill after release, checks 4 / 5 | S1, S2 (lock probe) | — |
| Kill escalation shapes (terminate, kill, dead, error swallowed) | CH-23..CH-26, CH-31..CH-33 | — |
| Kill survives a later tick raise | S3 | — |
| Check 4 before check 5 (no double kill) | CH-44 | — |
| Reap fault contained, later kills run, `reaped` set | S6 | — |
| Deferred check-5 line carries the post-kill exitcode | CH-31 (`-15`), CH-32 (`-9`), CH-33 (no line) | Value proves "after the kill", but log order vs reader close / callback is not asserted (`lines()` and `journal` are separate) → **CH-46** |
| Check-3 line immediate (under the lock, before reader close) | CH-14 (content only) | Order not asserted → **CH-46** |
| `reaped` cleared between `add` and `__exit__` (checks 4 / 5); check 3 never condemns | none (`reaped` is not read in the CH suite; S6 only checks it is set after) | **CH-45** |

Proposed additions (Step 3; appended, no existing case edited; green on `c11d6d1a`;
module `timeout` mark as in the file; no waits beyond the existing bounded joins):

- **CH-45 — `reaped` during the lock phase.** Parametrized `memory` / `heartbeat` / `exit`:
  `w1` hits the hard limit (CH-23 shape) / a heartbeat timeout (CH-31 shape) / a crash while
  running (CH-14 shape); a probe worker inserted after `w1` has an `RssScript.handlers`
  callback that records `w1.reaped.is_set()` and `w1.state` during the same tick (under the
  lock). Expect `(False, "failed")` / `(False, "starting")` / `(True, "starting")`; after the
  tick `w1.reaped.is_set()` is `True` in all three.
- **CH-46 — log timing vs kill and fan-out.** A `logging.Handler` on the module logger
  appends `("log", levelname, message)` to `h.journal`. Parametrized: `hb_scheduled` →
  `log ERROR heartbeat_timeout, terminate, join, log INFO restart_scheduled ... exitcode=-15
  reason=heartbeat_timeout, close, cb_restarting`; `hb_exhausted` → `log ERROR
  heartbeat_timeout, terminate, join, kill, join, log ERROR restart_exhausted ... exitcode=-9,
  close, cb_unexpected`; `exit_scheduled` (check 3) → `log INFO restart_scheduled ...
  exitcode=1 (lock held), close, cb_restarting`; the handler journals
  `not lock_acquirable(h.sup._lock)` per line (bounded 1 s probe), so the check-3 line is held
  and the deferred check-5 lines are free.

Mutation sanity (Step 3 records it): moving the check-5 line into the fan-out fails CH-46;
calling `condemned.add` with a fresh `Event` fails CH-45; condemning in check 3 fails
CH-45 `exit`.

### Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| A helper reads a value before an earlier check wrote it, or skips a later guard | No early return between checks; `_inspect_worker` calls all five in order; verbatim guards; CH-04..CH-44 |
| `is_alive()` / `pid` / `exitcode` call count changes | Guards inverted with `not (...)`, operand order kept; `_running_and_alive` is the exact clone, called once per check; CH-19, CH-30, CH-43 |
| Log timing unified (immediate vs deferred) | `_schedule_restart` has no log; two call sites keep their own line; CH-14, CH-31, CH-32, CH-46 |
| Self-deadlock (`is_alive` / `state` / `last_error` / `_send` under `_lock`) | § Lock rule; Step 4 review greps the lock-phase helpers for `self.is_alive`, `self.state(`, `self.last_error(`, `_read_reaped`, `self._send(`; CH-45 reads `reaped` only |
| `condemned` no longer outer to `_lock`, or fan-out before reap | `with` line verbatim in `_monitor_tick`; `_fan_out_tick` after the block; S1–S3, S6, CH-46 |
| Fan-out order or thread name changes | `_fan_out_tick` order readers → restarting → unexpected → threads; CH-35, CH-01, CH-40 |
| Late-bound collaborators cached (monkeypatched in suites) | Read `self.<attr>` at use; `_MonitorTick` stores only `now`, `condemned`, lists |
| Exceptions swallowed or added | No new `try`; only the `send` catch and two callback catches move; S3, CH-42, CH-43 |
| Near-clone merge reorders writes | Failure marking kept per check (§ Near-clones) |
| Name confusion (`_stop_reader`, `_send`, `_check_admission`) | § Research name check; fan-out loop inline, `_send_heartbeat_probe` |
| Concurrent edits (PYPOST-1626 split, PYPOST-1735, PYPOST-1739, PYPOST-1637) | Re-check HEAD before Step 4; helpers form one block after the target, `_MonitorTick` with the 1647 primitives; if 1626 lands first follow its layout and move keys (caps never raised) |
| Module growth (no `FILE_CAPS` entry) | ~19 short methods, est. +60–90 lines; record the line count in Step 4 |
| mypy | Typed signatures (`_WorkerRecord`, `_MonitorTick`, `_ExitSlot`, `int`, `float`); `make typecheck`; module has no baseline entry |

### AC traceability

| AC | Covered by |
| --- | --- |
| AC-1 limits proven | Helper table estimates; § Registry plan; red `tests/test_mcp_monitor_loop_complexity.py`; `make check-complexity`; helper list in roadmap (Step 4) |
| AC-2 behaviour pinned | § Test strategy: CH-01..CH-44 unchanged, CH-45 / CH-46 added (FR-13), S1–S6 and 9 covering files unchanged |
| AC-3 no visible change | Target name / signature / docstring kept; verbatim logs and format strings; callbacks, `HEARTBEAT`, thread names unchanged |
| AC-4 quality gates | Step 4 runs `make lint`, `make typecheck`, `make check-baseline-metrics`, `make test`; no `FILE_CAPS` / mypy-baseline entry touched |
| AC-5 test hygiene | CH-45 / CH-46 and the complexity test carry `timeout` marks, no unbounded waits |
| AC-6 ordering | Roadmap Step 1 records it; § Risks keeps PYPOST-1626 / 1735 / 1739 / 1637 / 1655 interplay |

### Alternatives considered

- **`bool` "handled" return per check** — no `continue` exists today; a skip changes which
  guards run and is wrong after check 1. Rejected.
- **`_schedule_restart` with a log-mode parameter** — couples two timings in one helper;
  callers already differ in what follows. Rejected.
- **Shared `_mark_worker_failed`** — would reorder record writes (§ Near-clones). Rejected.
- **`_MonitorTick` as a method-owning class (fan-out on the tick)** — the fan-out needs
  supervisor callbacks and `_stop_reader`; a plain value type keeps one owner. Rejected.
- **Loop inline in `_monitor_loop` (no `_monitor_tick`)** — ND 3 and no tick seam for
  PYPOST-1735. Rejected.

## Q&A

- **Q:** Why is the behavioural failing repro `N/A`? **A:** No behaviour changes (NFR-1); the
  red element is the AC-1 complexity assertion, the characterization stays green (FR-13).
- **Q:** Why add CH-45 / CH-46 at all? **A:** FR-13 asks Step 2 to list unpinned PYPOST-1647
  paths; `reaped` clearing and log order relative to the fan-out are the two found.
- **Q:** Does `reaped` read from a sampler callback break the TD-13 rule? **A:** No: CH-45 reads
  the `Event` directly, never `McpProcessSupervisor.is_alive` / `state` / `last_error`.
- **Q:** Why is `_MonitorTick` not placed after `_monitor_loop`? **A:** It is a module-level type
  (FR-1 option) and sits with `_ExitSlot` / `_CondemnedProcesses`, which it holds; PYPOST-1626
  moves both blocks with the supervisor.
