# PYPOST-1647: Snapshot-then-act lock discipline in the supervisor, registry and env presenter

## Goals

Audit PYPOST-1616 finding `F-P1-002` (P1 — High, `TD-2`,
`ai-tasks/PYPOST-1616/60-tech-debt.md:93`, `30-audit-report.md:337`): three high-concurrency
components run slow or re-entrant work while holding a lock. Process kills and joins, storage
I/O, MCP server stop / start, and Qt signal emits all run inside the critical section.
`ZombieThreadRegistry` already follows the target pattern: copy state under the lock, then act
after releasing it.

Business value:

- **MCP worker health.** The monitor thread holds the supervisor lock for up to 400 ms per
  condemned worker. During that time no other worker is checked, and every caller of the
  supervisor waits: registry status reads, `stop_worker`, IPC replies from reader threads.
- **MCP server control.** One instance's stop, start, or reconfiguration holds the
  registry-wide lock for seconds (process stop budget, port-bindable wait of up to 10 s). Worker
  restart and exit notifications for **every** instance wait behind it. This also stalls the
  supervisor monitor fan-out that delivers them.
- **Environment editing.** Disk I/O, config saves, a modal error dialog, and signal emits run
  under the presenter lock. A slot that re-enters the presenter, or hands work to another thread
  that needs the lock, can see half-applied state or deadlock.

Implementation also unblocks PYPOST-1724 (`DCF-2b`, decompose `_monitor_loop`), which Jira
links as blocked by this issue.

**Implementation language**: Python 3 (PySide6; pytest with fakes and lock probes).

## User Stories

- As an **operator** of process-mode MCP servers, I want a runaway or hung worker to be killed
  without freezing health checks and control of my other servers.
- As a **user** editing MCP servers, I want stopping or reconfiguring one server to leave
  status updates of the other servers live, with the same end results as today.
- As a **user** editing environments, I want saves and reloads to behave exactly as today, with
  no UI stall or deadlock caused by a slot that runs while a lock is held.
- As a **maintainer** of PYPOST-1724 / PYPOST-1621 / PYPOST-1732, I want each lock to guard
  only state, with tests that fail if a blocking call or emit moves back under it.

## Definition of Done

AC-n map 1:1 to the Jira acceptance criteria. FR / NFR are below.

- **AC-1 — Supervisor.** `_monitor_loop` decides kills and collects the condemned processes
  under `_lock`. It calls `terminate()` / `join()` / `kill()` only after releasing the lock, like
  the existing `readers_to_stop` (FR-S1..FR-S5). Extended by FR-S6: no supervisor callback runs
  under `_lock`.
- **AC-2 — Registry.** Server stop / start (thread managers and process runners), candidate
  reclaim, `reconfiguration_finished.emit` and `status_changed.emit` run outside
  `_reconfiguration_lock`. The lock guards only state mutation. A per-instance in-progress state
  keeps the operations on one instance serialized (FR-R1..FR-R6).
- **AC-3 — EnvPresenter / gateway.** Storage I/O (`load_environments`, `save_environments`,
  `save_config`) and environment emits run outside the presenter `_lifecycle_lock`.
  `EnvironmentStorageGateway._on_worker_finished` does not hold its lock across
  `finished.wait(...)` (FR-E1..FR-E6).
- **AC-4 — Proof.** Deterministic tests show that no listed blocking call or emit runs while
  its lock is held. Each test uses a probe: a process / runner / storage / worker double or a
  slot that tries to take the same lock from **another** thread with a bounded `acquire`. The
  existing restart, reconfiguration, and environment tests pass unchanged (NFR-2), including all
  60 items of `tests/test_mcp_monitor_loop_characterization.py`.
- **AC-5 — Gates.** `make lint`, `make typecheck` and `make check-baseline-metrics` exit 0.
  `make check-complexity` stays green with no cap raised (NFR-4). `make test` shows no new
  failure against the baseline. New tests declare `@pytest.mark.timeout` and use only bounded
  waits.

## Task Description

### Problem

Line numbers are HEAD `87f3c970`. "Under X" means the calling thread holds lock X.

#### Lock inventory

**L1 — `McpProcessSupervisor._lock`** (`threading.RLock`,
`pypost/core/mcp_process_supervisor.py:120`).

- Guards: `_workers` and every `_WorkerRecord` field (`state`, `last_error`, `retry_count`,
  `restarting`, `next_retry_deadline`, `process`, `parent_conn`, `reader_stop`,
  `reader_thread`, `started_at`, heartbeat and RSS fields, `spec`). `cancel_event` and
  `started_event` are thread-safe Events, set and cleared under the lock.
- Acquired at `:166`, `:214`, `:219`, `:257`, `:319`, `:356`, `:400`, `:407`, `:412`, `:424`,
  `:492`, `:509`, `:536`, `:552`, `:637`, `:650`, `:675`, `:752` (monitor tick), `:1100`,
  `:1114`, `:1188`, `:1207` and `:1247`.
- Threads: monitor `mcp-process-supervisor`, reader `mcp-ipc-reader-*`, restart
  `mcp-restart-*`, and the registry callers (GUI thread, `stop_all` pool).
- Blocking work or callbacks under L1:

| Site | Call under L1 | In scope |
| --- | --- | --- |
| `:928`-`:936` (OOM, check 4) | `is_alive`, `terminate`, `join(0.2)`, `kill`, `join(0.2)` | Yes (AC-1) |
| `:961`-`:969` (heartbeat timeout, check 5) | same escalation | Yes (AC-1) |
| `:1136` (`_attempt_restart` start failure, inside `:1114`) | `_handle_restart_failure`, which runs `_stop_reader` (`:1283`, join up to 1.0 s) and registry callbacks (`:1287`-`:1303`) while L1 is still held | Yes (FR-S6) |
| `:278`, `:1129` | `process.start()` (spawn) | No (see Out of Scope) |
| `:887` | `rss_sampler(pid)` (`/proc` read) | No |
| `:1040` | heartbeat `parent_conn.send` | No |

**L2 — `MCPServerRegistry._reconfiguration_lock`** (`threading.RLock`,
`pypost/core/mcp_server_registry.py:144`).

- Guards: `_configurations`, `_managers`, `_runners`, `_process_cleanup`,
  `_pending_reconfigurations`, and `_statuses` **only** when `_set_status` is called from an L2
  section.
- Unlocked `_statuses` writers today: these `_set_status` callers run without L2.
  - `:278` (`start`, missing reference) and `:298` (thread-mode `start`).
  - `:537` (thread-mode `_reconfigure`).
  - `:595`-`:666` (`refresh_collection`) and `:890` / `:907` (`_fail_unresolved_reference`,
    `refresh_environment`).
  - `:1056` / `:1062` (`status()` promotes `starting` → `running`).
  - `:1091` / `:1106` (`_refresh_async_failure`).
  - `:1682`-`:1696` (thread-manager signal handlers).

  Treatment: they stay unlocked. This task neither adds L2 to them nor moves their emits, which
  already run outside L2. They are not lifecycle operations for FR-R2. Step 7 records the
  unguarded `_statuses` writes as debt.
- Acquired at `:202`, `:216`, `:286`, `:303`, `:335`, `:396`, `:472`, `:521`, `:1001`, `:1285`,
  `:1326`, `:1430`, `:1554`, `:1560` and `:1604`.
- Threads: GUI (start / stop / reconfigure / remove; Qt-delivered `status_changed` /
  `start_failed` of a candidate), the `_watch_reconfiguration` daemon, the `stop_all` pool, and
  the supervisor monitor / restart threads (worker callbacks).
- Nesting: L2 → L1 happens today (runner `is_running`, `worker_is_alive`, `stop`, `start`;
  `supervisor.last_error` at `:1654`). L1 → L2 happens only at `:1136` (FR-S6).
- Blocking work or emits under L2. Every `_set_status` call emits `status_changed` (`:1712`).

| Site | Call under L2 | In scope |
| --- | --- | --- |
| `:286` `start` (process) | `_start_process_runner` → `runner.start` → `spawn_worker` (waits up to `start_timeout`); `_set_status` emits | Yes |
| `:303` `stop` (process) | `runner.stop()` → `stop_worker` (stop budget); `_set_status` emits | Yes |
| `:335` `stop` | `_set_status("stopped")` emit; stop calls already outside | Yes (emit only) |
| `:472` `reconfigure` (process) | whole `_reconfigure`: validation, `_validate_os_port` bind probe, then `_reconfigure_process` | Yes |
| `:1430` `_reconfigure_process` | `previous.stop()`, `candidate.start()`, `recovery.start()`, `_reclaim_process_candidate` (`:1500` `runner.stop()`), `_set_status`, `reconfiguration_finished.emit` (`:1488`, `:1494`) | Yes |
| `:1285` `_complete_reconfiguration` | `previous_manager.stop_server()` (joins, port wait up to 10 s), `_set_status`, `reconfiguration_finished.emit` (`:1294`) | Yes |
| `:1326` `_rollback_reconfiguration` | `candidate.stop_server()`, `_start_manager` (server start), `_set_status`, `reconfiguration_finished.emit` (`:1346`, `:1356`, `:1362`) | Yes |
| `:1001` `remove` | `candidate_manager.stop_server()`, nested `stop()` | Yes |
| `:1554` / `:1560` / `:1604` worker callbacks | `_set_status` emits; `runner.mark_failed`; L2 → L1 `last_error` read | Yes (emit only) |
| `:202`, `:216` `clear` / `restore_snapshot` | `worker_is_alive` (short L1 read), no emit | No (state only) |
| `:396`, `:521` | snapshot / pending insert only | No (already compliant) |

**L3 — `EnvPresenter._lifecycle_lock`** (`threading.RLock`,
`pypost/ui/presenters/env_presenter.py:86`).

- Guards: `_environments`, `_staged_environment`, `_creation_completion`,
  `_creation_sequence`, `_pending_env_manager_refresh`, the admission flags
  `_root_teardown_started` / `_teardown_started`, and the selector contents.
- Acquired at `env_presenter.py:223`, `:237`, `:258`, `:314`; `env_presenter_lifecycle.py:30`,
  `:44`, `:95`, `:119`, `:136`; `env_presenter_creation.py:21`.
- Threads: every acquisition comes from the GUI thread in production (request updates arrive
  through the queued `env_update_accepted`, `main_window_signals.py:62`). The risk is
  re-entrancy, plus slots that hand work to threads which take the lock.
- Blocking work or emits under L3:

| Site | Call under L3 | In scope |
| --- | --- | --- |
| `env_presenter.py:245`, `:247` `load_environments` | `_storage.load_environments()`; `apply_loaded_environments` → `_on_env_changed` (`save_config` `:420`, emits `:429`-`:436`); `environments_loaded.emit` | Yes |
| `:258`-`:284` `_save_environments` | `_storage.save_environments` (`:277`); `environment_update_disposition.emit` (`:280`, `:283`); `gateway.save_async`, which can emit `save_outcome` synchronously → disposition | Yes |
| `:314`-`:342` `on_env_update` | `environment_update_disposition.emit` (`:318`, `:342`); sync save; `environment_updated.emit` (`:339`); `_on_env_changed` (`:340`) | Yes |
| `env_presenter_lifecycle.py:95`-`:110` | `apply_loaded_environments`; `_on_env_changed`; `environments_loaded.emit` | Yes |
| `env_presenter_lifecycle.py:119`-`:132` | same plus `environments_loaded.emit` | Yes |
| `env_presenter_lifecycle.py:136`-`:149` | `show_error` modal dialog (nested event loop) | Yes |
| `env_presenter_creation.py:21`-`:62` | `_save_environments` (sync save); `finish_environment_creation` → `completion` callback | Yes |
| `env_presenter_lifecycle.py:30`, `:44`; `env_presenter.py:223` | flag writes, `gateway.begin_teardown` (flag) | No (state only) |

**L4 — `EnvironmentStorageGateway._lifecycle_lock`** (`threading.RLock`,
`pypost/core/qt/environment_storage_gateway.py:54`).

- Guards: `_worker`, `_pending_load`, `_pending_save`, `_pending_save_sequences`,
  `_active_save_sequences`, `_terminal_save_sequences`, `_teardown_started` and
  `_teardown_result`.
- Acquired at `:60`, `:64`, `:99`, `:120`, `:141`, `:149`, `:183`, `:196`, `:213` and `:269`.
- Threads: GUI thread; worker signals arrive queued.
- Blocking work or emits under L4:

| Site | Call under L4 | In scope |
| --- | --- | --- |
| `:268`-`:297` `_on_worker_finished` | `finished.wait(100 ms)` (`:275`); `_start_operation` (`QThread.start`) | Yes (wait, AC-3) |
| `:120`-`:137` `save_async` | `save_outcome.emit(..., "coalesced_into_newer_save")` (`:137`) → presenter disposition emit | Yes (FR-E3) |
| `:213`-`:266` `teardown` | `wait_idle` (`processEvents` loop, up to the budget); `save_outcome` "incomplete" (`:236`) | No (see Out of Scope) |

### Scope

- `pypost/core/mcp_process_supervisor.py`, `pypost/core/mcp_server_registry.py`,
  `pypost/ui/presenters/env_presenter.py`, `env_presenter_lifecycle.py`,
  `env_presenter_creation.py` (not named in Jira: it holds L3 across the sync save, so AC-3
  needs it), `pypost/core/qt/environment_storage_gateway.py`.
- New tests under `tests/`. `function-complexity-caps.toml` changes only to lower or add entries
  (NFR-4). Task artifacts. Step 8 `doc/dev/` updates.

### Functional Requirements

#### Supervisor (L1)

- **FR-S1 — Kill after release.** The OOM (check 4) and heartbeat-timeout (check 5) paths
  record the process to escalate while L1 is held. After L1 is released, the tick runs the
  unchanged escalation on that same process object: iff `is_alive()`: `terminate()`,
  `join(timeout=0.2)`, then iff still alive `kill()`, `join(timeout=0.2)`. Any `Exception` is
  swallowed. No `terminate` / `join` / `kill` / escalation `is_alive` call runs under L1.
- **FR-S2 — Decisions and state unchanged.** Every record write in the tick stays as today and
  under L1, decided from the tick's `now`: `state`, `last_error`, `restarting`,
  `cancel_event`, `next_retry_deadline`, `retry_count`, `started_event`, heartbeat fields. This
  includes the check order 1→5 and "a later check sees earlier writes" (CH-44).
- **FR-S3 — Exitcode after the kill.** The exitcode in the restarting / unexpected callback
  tuple, and in the `mcp_worker_restart_scheduled ... reason=heartbeat_timeout` (`:989`) and
  heartbeat `mcp_worker_restart_exhausted` (`:1017`) log lines, is read after the escalation,
  as today (CH-23/24/26/31/32/33/44). Log text, level, and per-worker order stay as they are.
  `memory_warning` comes before `memory_exceeded`, and `heartbeat_timeout` comes before
  `restart_scheduled` / `restart_exhausted`.
- **FR-S4 — Fan-out order.** After L1 is released:
  1. Kill escalations, in record visit order.
  2. `_stop_reader` per queued record.
  3. Restarting callbacks.
  4. Unexpected-exit callbacks.
  5. Restart threads.

  Each queue keeps record visit order. Steps 2-5 are today's FR-11 (PYPOST-1723) unchanged.
  Escalation before reader stop keeps the CH-23/31 journal (`terminate`, `join 0.2`, `close`,
  callback). Every escalation of a tick finishes before the next tick starts, so a restart
  scheduled by a heartbeat timeout can never launch before its old process is reaped.
- **FR-S5 — No lost kill.** If a later record raises in the same tick (FR-14 / CH-42 / CH-43
  path), an escalation already decided in that tick still runs. Today the kill has already
  happened at that point, so losing it would leave a condemned worker running. Everything else
  stays as FR-14 pins it: queued callbacks, reader stops, and restarts are lost, the monitor
  thread ends, and L1 is released. PYPOST-1735 owns the thread-survival fix.
- **FR-S6 — No callback under L1.** The `_attempt_restart` process-start failure path (`:1136`)
  no longer runs `_handle_restart_failure`'s `_stop_reader` or callbacks under L1. The resulting
  state, logs, and callback arguments are unchanged. This removes the only L1 → L2 nesting. The
  only lock order left is L2 → L1, which prevents an ABBA deadlock with the registry callbacks.

#### Registry (L2)

- **FR-R1 — Act after release.** In `start`, `stop`, `remove`, `reconfigure` (process),
  `_reconfigure_process`, `_complete_reconfiguration`, `_rollback_reconfiguration` and the three
  worker callbacks, L2 is held only to read or mutate the guarded state (claim, commit, or
  rollback records). None of these runs under L2:
  - `stop_server`, `start_server` / `start_proxy_server` (`_start_manager`);
  - `runner.start` / `runner.stop`, `_reclaim_process_candidate`;
  - `_validate_os_port`;
  - `reconfiguration_finished.emit`, `status_changed.emit`.
- **FR-R2 — Per-instance serialization, only where L2 serializes today.** The serialized
  operations are those that hold L2 across their work today:
  - process-mode `start` (`:286`), `stop` (`:303`) and `reconfigure` (`:472` / `:1430`);
  - `remove` (`:1001`), and `_complete_reconfiguration` / `_rollback_reconfiguration`
    (`:1285` / `:1326`);
  - the worker callbacks (`:1554`, `:1560`, `:1604`; see FR-R5).

  Two of these on the same instance, from different threads, never interleave. The later caller
  waits for the earlier one to finish, as it does today, except worker callbacks, which return at
  once and are deferred (FR-R5). It is not rejected and gets no new error
  type or timeout. Operations on different instances no longer wait for each other's blocking
  calls. The registry-wide `stop_all` keeps its parallel teardown.

  Thread mode adds no new waiting beyond the FR-R3 claim. Thread-mode `start` (`:288`-`:299`),
  the `_reconfigure` body (`:477`-`:543`) and the blocking tail of `stop` (`:342`-`:380`) run
  without L2 today, and they stay unserialized. The one wait they keep is in the claim step of
  `stop` (`:335`) and `remove`. That step waits for an in-progress complete / rollback of the
  same instance, as it waits on L2 today.
- **FR-R2a — Same-thread nested call (re-entrant, as today).** An operation's own emit can
  reach a direct-connected slot, such as `status_changed("starting")` at `:1447`, `:1532` or
  `:537`. If that slot calls a lifecycle method for the same instance on the same thread, the
  call proceeds immediately and re-entrantly. It does not wait and it is not deferred, which
  matches today's RLock behaviour. The outer operation then continues.
  - Rationale: FR-R4 requires today's outcomes. Waiting would self-deadlock, which FR-R6
    forbids. Deferring would change the end state.
  - Testable: in Step 3, a slot on `status_changed("starting")` during a process-mode `start`
    calls `stop` on the same instance. It returns within a bounded time, without deadlock. The
    final status, runner, and emit sequence equal the values measured for the same script at
    HEAD `87f3c970`, which Step 3 records as the expected values.
- **FR-R3 — Exactly-once commit / rollback.** For a pending thread-mode reconfiguration, only
  one of complete / rollback / stop / remove acts on the candidate. That is the first to claim
  it, as today. Pinned by `tests/test_mcp_server_registry.py:591`, and by `:620`, where a
  completion racing Stop ends `stopped` with `candidate.stop_server` called once.
- **FR-R4 — Same outcomes.** For every input, end state equals today's serialized result:
  configuration, manager, runner, `_process_cleanup`, and status (state and message text). Emit
  arguments and order per operation stay too, for example `status_changed("starting")` →
  `("running")` → `reconfiguration_finished(id, True)`. This covers the rejected-reconfiguration
  phases (`previous_stop`, `candidate_start`, `candidate_liveness`, `restore`) and their log
  lines. One deliberate exception (Step 2 K5): when a slot on an operation's own `failed` emit
  calls `stop_all`, the instance owned by that thread is stopped inline, mid-operation, instead
  of after the operation and a 10 s timeout; the new emit order is pinned by a test.
- **FR-R5 — Worker events during an operation.** Supervisor callbacks (`_on_worker_*`) are
  invoked on the monitor and restart threads.
  - They never block on any registry operation's blocking call, whether for the same instance or
    another one. Otherwise one instance's stop budget would stall the monitor fan-out for every
    other worker in that tick (§ Goals).
  - With no operation in progress on the instance, the callback is applied immediately, as
    today.
  - With an operation in progress on the same instance, delivery is deferred. The callback
    returns at once. The thread that finishes the outermost operation applies the deferred
    effects in arrival order: after that operation's last emit, before it returns, and on every
    exit path, including a raise (for example process `stop` at `mcp_server_registry.py:314`).
    The resulting emits run on that thread. Today the callback blocks on L2 and then runs, so
    the observable end state and emit order are the same.
  - The generation filter (worker id → current runner) is evaluated at application time.
  - Deferred events are never lost: they are applied in arrival order. Callbacks still never
    raise into the supervisor.
  - Testable: hold an operation inside a runner-`stop` double on an Event, then call
    `_on_worker_unexpected_exit` (same and other instance) from a helper thread. The call
    returns within a bounded time (for example 1 s) while the operation is still blocked. After
    the operation is released, status, message, and emit order equal the "operation, then
    callback" sequence. A second case makes the held operation raise; its deferred callbacks
    are still applied before the exception leaves the operation.
- **FR-R6 — Re-entrancy.** A slot connected to `status_changed` or `reconfiguration_finished`
  may call registry methods (status reads, start / stop of the same or another instance)
  without deadlock. The controller connection is at `pypost/ui/mcp_server_controller.py:110`.

#### Environment presenter and gateway (L3, L4)

- **FR-E1 — I/O after release.** `_storage.load_environments`, `_storage.save_environments`,
  `_config_manager.save_config` and the `show_error` dialog do not run under L3. The admission
  decision (teardown cut-off) and the snapshot to persist are still taken atomically under L3.
  An operation admitted before the cut-off completes, and one requested after it is rejected
  with today's log line and disposition.
- **FR-E2 — Emits after release.** No emit runs under L3: `environments_loaded`,
  `environment_updated`, `environment_update_disposition`, `env_variables_changed`,
  `env_keys_changed`, `env_hidden_keys_changed`, `environment_selected`,
  `environment_manager_closed`. The same holds for the creation `completion` callback. That
  includes emits reaching the presenter synchronously through gateway `save_outcome`.
- **FR-E3 — Gateway emits after release.** `save_async` emits `coalesced_into_newer_save`
  outside L4.
- **FR-E4 — Gateway finish.** `_on_worker_finished` detaches the finished worker and claims any
  pending operation under L4. It calls `finished.wait(_WORKER_FINISH_WAIT_MS)` and logs its
  timeout outside L4. A queued save / load still starts exactly once, keeps its sequences, and
  starts only after the finished worker is detached. `has_pending_work()` never reports idle
  while a queued operation is unclaimed.
- **FR-E5 — Same observable sequence.** Per operation, emits and dispositions keep today's
  order and arguments. Examples: `environment_updated` before the `env_*` / `environment_selected`
  emits in `on_env_update`; `failed` dispositions plus re-raise on a sync save error;
  `persisted` after a sync save. Admission and teardown results (`TeardownResult`, dispositions,
  late-delivery suppression and its metric) are unchanged.
- **FR-E6 — Re-entrancy.** A slot of any listed signal may call presenter methods (for example
  `reload_current_env`, `environment_by_id`) and see fully applied state.

### Non-Functional Requirements

- **NFR-1 — Deterministic proof (AC-4).** At least one probe test per in-scope row. The probe
  thread does `lock.acquire(timeout=…)` from a thread other than the caller, because all four
  locks are re-entrant. It records the result and releases, and the test asserts it acquired.
  Probe doubles:
  - L1: fake process `terminate` / `kill` / `join`;
  - L2: manager / runner `start` / `stop` and slots on both signals;
  - L3: storage `load` / `save`, `save_config`, `show_error` and the signal slots;
  - L4: worker `wait`, `save_outcome` slot.

  These tests are red at HEAD (Step 3) and green after Step 4. Fakes only, no spawned process.
  Per-test `@pytest.mark.timeout` (unit tier), bounded `Event.wait` / `join` / `acquire`, no
  bare `sleep` (`do-testing`). Each test stops the threads it starts.
- **NFR-2 — Unchanged suites.** These pass without edits:
  - `tests/test_mcp_monitor_loop_characterization.py` (60 items) and the other PYPOST-1723
    covering files (`test_mcp_process_autorestart_repro.py`,
    `test_mcp_ipc_heartbeat_watchdog_repro.py`, `test_mcp_process_resource_limits_repro.py`);
  - `test_mcp_server_registry.py`, `test_mcp_process_reconfigure_repro.py`;
  - `test_env_presenter.py`, `test_environment_storage_gateway.py`,
    `test_storage_gateway_h3_stress.py`, `test_env_presenter_mcp_controller_seam.py`.

  Known baseline failures stay out of scope: `FT-6` (autorestart `:896`, PYPOST-1553) and the
  load flakes listed in PYPOST-1723 Step 7 (PYPOST-1736, PYPOST-1639, PYPOST-1636).
- **NFR-3 — Public surface unchanged.** Public method signatures, signal signatures, log event
  names and texts, IPC messages, and metric names stay the same. Private seams used by the
  characterization suite keep their names: `_workers`, `_lock`, `_WorkerRecord`,
  `_monitor_stop`, `_monitor_loop`, `_monitor_thread`, `_attempt_restart` (PYPOST-1723 TD-3).
- **NFR-4 — Complexity ratchet** (`function-complexity-caps.toml`; caps are never raised).
  - Registered: `McpProcessSupervisor._monitor_loop` cap `65 / 10` (`:138`), measured
    340 / 65 / 10. If it drops, the cap is lowered to the measured value, with a comment that
    cites PYPOST-1647. Any helper extracted from it is registered at `cc <= 14`, `nd <= 3`.
  - No other touched function is registered. The touched unregistered functions below must not
    exceed their HEAD CC / ND. New helpers stay at `cc <= 14`, `nd <= 3`.

| Function (LOC / CC / ND at `87f3c970`) | Function (LOC / CC / ND) |
| --- | --- |
| `McpProcessSupervisor._attempt_restart` 156 / 26 / 3 | `MCPServerRegistry.stop` 81 / 21 / 3 |
| `McpProcessSupervisor._handle_restart_failure` 63 / 11 / 3 | `MCPServerRegistry._reconfigure_process` 71 / 20 / 4 |
| `MCPServerRegistry.start` 36 / 5 / 2 | `MCPServerRegistry._reconfigure` 67 / 10 / 1 |
| `MCPServerRegistry.reconfigure` 7 / 2 / 2 | `MCPServerRegistry._complete_reconfiguration` 13 / 3 / 2 |
| `MCPServerRegistry._rollback_reconfiguration` 40 / 5 / 2 | `MCPServerRegistry.remove` 11 / 2 / 2 |
| `MCPServerRegistry._start_process_runner` 43 / 5 / 1 | `MCPServerRegistry._reclaim_process_candidate` 10 / 3 / 2 |
| `MCPServerRegistry._handle_worker_unexpected_exit` 40 / 11 / 1 | `MCPServerRegistry._on_worker_*` 5-3 / 1 / 1 |
| `EnvPresenter.load_environments` 13 / 3 / 2 | `EnvPresenter._save_environments` 33 / 8 / 3 |
| `EnvPresenter.on_env_update` 37 / 9 / 3 | `EnvPresenter._on_env_changed` 41 / 7 / 1 |
| `env_presenter_lifecycle.on_storage_load_completed` 17 / 3 / 2 | `env_presenter_lifecycle.on_storage_load_failed` 15 / 2 / 2 |
| `env_presenter_lifecycle.on_storage_save_failed` 15 / 3 / 2 | `env_presenter_creation.create_workspace_environment` 46 / 11 / 2 |
| `EnvironmentStorageGateway._on_worker_finished` 30 / 5 / 3 | `EnvironmentStorageGateway.save_async` 26 / 6 / 2 |

- **NFR-5 — File caps.** `pypost/ui/presenters/env_presenter.py` is 468 of 482 total lines
  (`scripts/audit_baseline_metrics.py` `FILE_CAPS`). There are only 14 lines of headroom, so
  new presenter logic goes to the lifecycle / creation modules. The other touched files are
  uncapped.
- **NFR-6 — Make-only; no new dependency** (`AGENTS.md`). Gates: `make lint`,
  `make typecheck` (baseline, no new errors), `make check-baseline-metrics`,
  `make check-complexity`, `make test`, `make verify-ai-tasks`.

### Main Entities (business view)

- **Supervisor / worker record / condemned process**: a worker the monitor decided to kill
  (memory or heartbeat) whose process is still to be reaped.
- **Registry / MCP server instance / lifecycle operation**: start, stop, remove, reconfigure,
  complete, or rollback. Each instance has at most one operation in progress, and
  **generations** (current, candidate, retired) decide whose worker events count.
- **Environment presenter / storage gateway**: environments list, staged copy, update sequence
  and disposition, admission cut-off.
- **Lock probe**: a test double that proves a lock is free at the moment of a blocking call or
  emit.

### Use Cases

1. Two process workers exceed the memory limit in one tick. Both are killed after the lock is
   released, and health reads of a third worker do not wait 800 ms.
2. A hung worker times out. It is killed, then rescheduled with the post-kill exitcode in the
   log and callback.
3. The user stops server A, which waits for its stop budget. Server B's crash notification and
   status update are delivered meanwhile.
4. A thread-mode reconfiguration's completion races a Stop. The end state is `stopped` and the
   candidate is stopped once.
5. A request script updates variables. The save runs and `environment_updated` reaches the MCP
   controls, and a slot that reads the presenter sees the new values.
6. A save completes while another is queued. The queued save starts once, and the 100 ms
   finish-wait runs with the gateway lock free.

### Out of Scope

- `process.start()` under L1 in `spawn_worker` (`:278`) and `_attempt_restart` (`:1129`). The
  hold is load-bearing: the monitor must not see an inserted but unstarted record, because
  check 3 would fail it. Recorded for Step 7.
- `rss_sampler` (`:887`) and heartbeat `send` (`:1040`) under L1. Jira AC-1 names only the
  kill. Moving them changes where FR-14 exceptions escape (CH-43). Recorded for Step 7 with
  PYPOST-1724 / PYPOST-1735.
- Gateway `teardown` holding L4 across `wait_idle` and the `incomplete` emit (`:213`-`:266`).
  These run on the GUI thread only, as a deliberate bounded drain that Jira does not name.
  Recorded for Step 7 next to PYPOST-1382 (`wait_idle` refactor).
- Decomposing `_monitor_loop` (PYPOST-1724) beyond what FR-S1 needs. Lowering `stop` /
  `_reconfigure_process` complexity (PYPOST-1732). Qt decoupling of the registry (PYPOST-1621).
  Moving Stop off the GUI thread (PYPOST-1682). Keeping the monitor alive on exceptions
  (PYPOST-1735). Narrowing the kill `except Exception` (PYPOST-1655). Metrics (PYPOST-1662).
- `HistoryManager._lifecycle_lock` and other locks not listed in the inventory.
- Editing any NFR-2 test file.

### Constraints

- **PYPOST-1723 characterization suite (binding).** No CH has to change:
  - CH-23/24/26/31/32/33/44 assert exitcode after the kill and the journal order `terminate`,
    `join`, (`kill`, `join`), `close`, callback. FR-S3 and FR-S4 keep both.
  - CH-25 (already-dead process: no `terminate`) and CH-26 (`terminate` raises: swallowed,
    exitcode `None`) hold, because the escalation code is unchanged.
  - CH-35..37 have no kill in their fan-out.
  - CH-42/43 queue no kill, so FR-S5 adds nothing they observe.
  - Allowed change: in a tick with a kill escalation, the **cross-worker** interleaving of log
    lines may change. A heartbeat worker's `restart_scheduled` / `restart_exhausted` line moves
    after the escalation, behind lines that other workers log later in the same tick. No CH
    combines a kill with a second logging worker, so none is affected. This is the necessary
    cost of FR-S3, which keeps the exitcode in the text.
  - The suite stays lock-agnostic; L1-free assertions live in the new probe tests.
- **Ordering.**
  - PYPOST-1621 is To Do (no sprint, no commit; `git log` has no `PYPOST-1621`), so this task
    lands first. 1621 must keep FR-R1 (notify after release) when it moves signals to
    observers; Step 7 records that on 1621.
  - PYPOST-1724 (To Do, blocked by this issue) follows and takes over any extracted kill helper.
  - PYPOST-1732 (To Do) re-measures `stop` / `_reconfigure_process` after this task.

### Risks

- **Spurious "already running".** For up to 400 ms after release, a condemned process is still
  alive. A manual `spawn_worker` of the same instance in that window raises "already running";
  today it would wait for L1. Accepted: the window opens before the registry is told of the
  failure, the error surfaces as a normal `failed` status, and a retry succeeds. Step 7 records
  it.
- **Double escalation.** `stop_worker` may race the deferred kill on the same process. Both
  paths are idempotent (`terminate` / `kill` of a dead process, bounded joins). Same as today
  for reader-thread stops.
- **Registry generations.** Releasing L2 mid-operation exposes intermediate state to worker
  callbacks and other threads. FR-R2, FR-R3 and FR-R5 make this a design obligation for Step 2,
  pinned by `:591` / `:620` and the new probes.
- **Admission races.** For example, `begin_root_teardown` between decision and I/O. FR-E1
  keeps decision and snapshot atomic. Production entry points are GUI-thread (queued).
- **Timing flakes.** Probes use bounded acquires on a helper thread, never sleeps. Use the
  20-run stability check (precedent PYPOST-1723).
- **Scope size (8 SP, three subsystems).** Step 2 may order the work as supervisor →
  presenter / gateway → registry, with gates after each part.

## Q&A

Resolved by the Step 1 executor (no user questions open).

- **Q:** Are registry `status_changed` emits in scope, though AC-2 names only
  `reconfiguration_finished`? **A:** Yes. AC-2 says the lock "guards only state mutation" and
  the summary covers "Qt emits". Every `_set_status` call emits.
- **Q:** Does a second operation on a busy instance wait or fail? **A:** From another thread,
  it waits, but only for operations that hold L2 today. Callers (UI, `stop_all`) have no
  handling for a new "busy" error (FR-R2). From the same thread, through the operation's own
  emit, it proceeds re-entrantly as with today's RLock (FR-R2a). Supervisor callbacks never
  wait: they are deferred (FR-R5).
- **Q:** Must deferred kills survive a mid-tick exception? **A:** Yes (FR-S5). Otherwise
  PYPOST-1647 would turn today's "killed, then thread dies" into "left running, marked failed".
- **Q:** Does any PYPOST-1723 CH legitimately change? **A:** No (§ Constraints). The only
  allowed difference is cross-worker log interleaving in kill ticks, and no CH pins it.
- **Q:** Is `env_presenter_creation.py` in scope though Jira omits it? **A:** Yes. It holds L3
  across the sync save and the completion callback, so AC-3 cannot hold without it.
- **Q:** Is `_attempt_restart` (`:1136`) in scope though AC-1 names only `_monitor_loop`?
  **A:** Yes (FR-S6). It is the only L1 → L2 nesting, and lock-order safety is the point of
  "snapshot-then-act in McpProcessSupervisor". The change is small and unregistered.
- **Q:** Should this task lower the `_monitor_loop` cap? **A:** Only if the measured value
  drops (ratchet). PYPOST-1724 owns reaching `cc < 15`.
- **Q:** Sources? **A:** Jira PYPOST-1647 (description, 5 AC, 0 comments; In Progress, sprint
  2133), PYPOST-1621 (To Do), JQL of open issues naming the four classes (PYPOST-1735, 1732,
  1724, 1689, 1682, 1649, 1637, 1621, 1582, 1504, 1382); PYPOST-1616 `TD-2`; PYPOST-1723
  `20-architecture.md:262`, `60-tech-debt.md` TD-3; code at `87f3c970`;
  `make complexity-report` of the six modules.
