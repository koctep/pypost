# PYPOST-1647: Snapshot-then-act lock discipline (supervisor, registry, env presenter)

## Research

- Binding input: `10-requirements.md` (PASS: FR-S*, FR-R1..R6, FR-E*, NFR, L1-L4). Code and
  `make complexity-report` at HEAD `87f3c970`.
- Precedents and patterns:
  - `ZombieThreadRegistry` (snapshot-then-act) and the PYPOST-1723 CH matrix.
  - Monitor Object: a per-key owner table on a `threading.Condition` over the existing L2 RLock.
- Qt ([Threads and QObjects](https://doc.qt.io/qt-6/threads-qobject.html)):
  - AutoConnection is direct on the receiver's thread and queued elsewhere.
  - PySide queues a plain-callable slot to the thread that connected it; slots run directly
    only when that thread emits. This includes the non-QObject `McpServerSettingsController`
    slot (corrected in Step 3, which observed it). The tests use `Qt.DirectConnection` to
    model the same-thread case (FR-R2a / FR-R6, risk K1).
- Scratch measurement: a supervisor copy with both `try` escalations replaced and the `with`
  widened (§ L1) measures `_monitor_loop` 324 / 59 / 8 (HEAD 340 / 65 / 10).
- Complexity tests:
  - `test_mcp_registry_reconcile_complexity.py:123-140` fails on any unregistered new
    `MCPServerRegistry.*` def, so every new registry method is registered.
  - `test_check_function_complexity.py:60` measures a frozen `.txt` fixture, so it is
    unaffected.
  - No other `*_complexity.py` test covers the supervisor, presenter or gateway.
- Registry slots on `status_changed` / `reconfiguration_finished`:
  - `DaemonRuntime._on_registry_status` (QObject): on `failed` it calls `_fail` → `shutdown` →
    `stop_all`.
  - `McpControlsPresenter` (QObject, `:109`) reads statuses.
  - `McpServerSettingsController` (plain callable) persists config.

## Implementation Plan

Order: L1 → L3 / L4 → L2, each part green before the next (requirements § Risks).

**Mandatory — Failing Repro (Step 3).**

- Three new files, fakes only, `pytestmark = pytest.mark.timeout(30)`, no `sleep`.
- A probe is a double or slot that runs `lock.acquire(timeout=0.5)` on a helper thread
  (`join(2.0)`), records the result and releases. The test asserts the acquire succeeded.
- "Red" means the test fails at HEAD for the intended reason: the probe could not acquire, or a
  bounded wait expired.

| Id | File / case | Probe or assertion | HEAD |
| --- | --- | --- | --- |
| S1 | `tests/test_mcp_supervisor_lock_discipline.py`: hard-memory kill, sync `_monitor_loop` (tick budget) | fake process `terminate` / `join` / `kill` probe `sup._lock` | red |
| S2 | same: heartbeat-timeout kill (`on_terminate="ignore"`) | same probes; journal shows the kill | red |
| S3 | same: FR-S5, `w1` hard kill then `w2` sampler raises | `pytest.raises(RuntimeError)`; `w1` `terminate` called with probe acquired | red |
| S4 | same: FR-S6, fake ctx `Process.start` raises in `_attempt_restart` | restarting / unexpected callbacks and reader `join` probe `sup._lock` | red |
| S5 | same: FR-S6 ABBA repro | a helper holds external RLock `l2`. The callback sets `entered`, then `l2.acquire(timeout=1)`. The helper waits `entered.wait(2)`, then runs `sup._lock.acquire(timeout=1)` and releases `l2`. Both acquires must succeed | red |
| R1 | `tests/test_mcp_registry_lock_discipline.py`, process mode, `ProcessServerRunner` monkeypatched to a fake: `start` | fake `runner.start`, `status_changed` slot probe `_reconfiguration_lock` | red |
| R2 | same: process `stop`, including the cleanup-deadline raise | `runner.stop` and slot probes | red |
| R3 | same: process `reconfigure` | `_validate_os_port` (monkeypatched), `previous.stop`, `candidate.start`, reclaim `stop`, `reconfiguration_finished` slot | red |
| R4 | same, thread mode, fake managers: `_complete_reconfiguration`, `_rollback_reconfiguration` (3 branches), `remove`, thread `stop` emit | `stop_server` / `start_server` doubles, both slots | red |
| R5 | same: worker callbacks, no operation in progress | `status_changed` slot probe | red |
| R6 | same: FR-R5, op held in `runner.stop` on an Event; helper calls `_on_worker_unexpected_exit` for the same and another instance | each returns within `join(1.0)` while held; after release, status, message and emit order = "op then callback" | red |
| R7 | same: FR-R5 raise path (held `stop` returns `False`) | helper's callback returns within `join(1.0)` while `stop` is held; deferred emit recorded before `pytest.raises` exits | red |
| R12 | same: drain re-entrancy. Op on A is held; two callbacks for A are deferred (each returns within `join(1.0)`); thread B queues `start(A)`. Effect 1's slot calls `stop(A)` on the draining thread | emits are ordered: op, effect 1, nested stop, effect 2, then B. B starts only after the batch | red |
| R13 | same: K5, two variants. (a) A worker callback for A is deferred while an op on A is held, then drained at depth 1; its `failed` reaches a daemon-like slot that calls `stop_all(timeout=1.0)`. (b) Own emit: the slot fires on the `failed` emitted by `_start_process_runner` | each returns within `join(3.0)`; no `mcp_registry_concurrent_teardown_timed_out`; A ends `stopped`; the emit order is asserted in both variants (for (b), the deliberate FR-R4 change in K5) | red |
| R8 | same: FR-R2 other instance, `start(B)` while `stop(A)` held | returns within `join(1.0)` | red |
| R9 | same: FR-R2 same instance from two threads | B not done after `wait(0.3)` while A held; done after release | green guard |
| R10 | same: FR-R2a, slot on `status_changed("starting")` in process `start` calls `stop` on the same thread | within `join(2.0)`; end status, runner and emits equal the values Step 3 measures at HEAD | green guard |
| R11 | same: FR-R6, slots call `status()` and `start` of another instance | within `join(2.0)` | green guard |
| E1 | `tests/test_env_presenter_lock_discipline.py` (fixture as `test_env_presenter.py`): sync `load_environments` | storage `load_environments`, `save_config`, `environments_loaded` / `env_*` / `environment_selected` slots probe `presenter._lifecycle_lock` | red |
| E2 | same: `_save_environments` sync and async; `on_env_update` (persisted, failed + re-raise, no selection, rejected after cut-off) | `save_environments`, `gateway.save_async` spy, disposition and `environment_updated` slots | red |
| E3 | same: `on_storage_load_completed` / `load_failed` / `save_failed` | slots, `show_error` double | red |
| E4 | same: `create_workspace_environment`, sync and failing save | storage save and `completion` probe | red |
| G1 | same: gateway `save_async` coalesced (fake running worker) | `save_outcome` slot probes `gateway._lifecycle_lock` | red |
| G2 | same: `_on_worker_finished`, fake finished worker plus a pending save | fake `wait` probes L4 and asserts `has_pending_work()`; pending save starts once with its sequences | red |
| G3 | same: FR-E4 gap. Fake `wait` calls `save_async(newer, (s2,))` while save `(s1,)` is pending | `s1` gets `coalesced_into_newer_save`; exactly one worker starts, with the newer snapshot and `(s2,)` | red |
| E5 | same: FR-E6, `environment_updated` slot reads `environment_by_id` | sees the new variables | green guard |

| Must pass unchanged (NFR-2) | Notes |
| --- | --- |
| `test_mcp_monitor_loop_characterization.py` (60), `test_mcp_process_autorestart_repro.py`, `test_mcp_ipc_heartbeat_watchdog_repro.py`, `test_mcp_process_resource_limits_repro.py` | CH map in § L1 |
| `test_mcp_server_registry.py` (FR-R3 `:591`, `:620`), `test_mcp_process_reconfigure_repro.py` | restart and reconfiguration |
| `test_env_presenter.py`, `test_environment_storage_gateway.py`, `test_storage_gateway_h3_stress.py`, `test_env_presenter_mcp_controller_seam.py` | env |
| `test_mcp_builtin_paired_env.py`, `test_workspace_environment_import_repro.py` | call `_apply_loaded_environments` / `_save_environments`: names and behaviour kept |
| `test_mcp_registry_reconcile_complexity.py`, `test_check_function_complexity.py` | new registry methods registered; frozen fixture |
| `test_lifecycle_observability.py` (`:198`, `:201`) | `lifecycle_late_delivery_ignored` stays on the `env_presenter_lifecycle` logger; `show_env_save_failed` stays injected from `env_presenter` |

| Step | Plan |
| --- | --- |
| 4 | Three iterations (L1, L3 / L4, L2). Lower the `_monitor_loop` cap to measured and register its helpers. `make lint`, `typecheck`, `check-baseline-metrics`, `check-complexity`, `test`; 20-run stability of the new files |
| 5 | Cleanup, `40-code-cleanup.md` |
| 6 | Verify log texts unchanged; only new event `mcp_registry_deferred_worker_event_error`; metrics stay PYPOST-1662 |
| 7 | Debt: out-of-scope rows, unlocked `_statuses` writers, K1-K7, worker-map pruning; record notify-after-release on PYPOST-1621 |
| 8 | `doc/dev/`: lock hierarchy and the gate; complexity-gate owner row for `_monitor_loop` |

## Architecture

Lock hierarchy after the change:

- Registry: gate → L2 → L1. Presenter: L3 → L4. No reverse edges.
- No blocking call, callback or emit runs while any of L1-L4 is held. Callbacks never wait on a
  gate: they defer.

### L1: supervisor (`mcp_process_supervisor.py`)

| Element | Design |
| --- | --- |
| `_ExitSlot` (new dataclass) | `value: int \| None`, `log: tuple[level, fmt, args] \| None` |
| `_CondemnedProcesses` (new) | `add(process) -> _ExitSlot`; `__exit__` returns `None` (never suppresses) and runs after L1 is released, on normal exit and on a raise (FR-S5). Per queued process, in visit order: `_escalate_kill(process)` (today's escalation, `Exception` swallowed), `slot.value = process.exitcode`, then log `slot.log` with the exitcode appended (FR-S3) |
| `_monitor_loop` | `with _CondemnedProcesses() as condemned, self._lock:` is one `with` node, so ND does not grow. The lock exits first, so kills run before `_stop_reader` (FR-S4). Both `try` escalations become `exit_slot = condemned.add(record.process)`. Check 4 queues `(id, exit_slot)`. Check 5 stores its `restart_scheduled` / `restart_exhausted` line in `exit_slot.log`. Check 3 wraps its exitcode in `_ExitSlot(exitcode)`. The fan-out reads `.value`. All record writes stay under L1 (FR-S2) |
| `_spawn_restart_process(record, spec) -> bool` (FR-S6) | The `with L1` spawn block of `_attempt_restart`: `try: start / except: log, keep error / else: spawned log, close, start reader, return True`. After release it calls the unchanged `_handle_restart_failure` and returns `False`. The caller runs `if not ...: return`. The L1 → L2 edge is gone |

| CH | Invariant it guards in this design |
| --- | --- |
| 23, 24, 26, 31, 32, 33, 44 | exitcode read after the escalation (slot filled before the fan-out) |
| 23, 24, 31, 32 | journal `terminate`, `join`, (`kill`, `join`), `close`, callback: reap before `_stop_reader` |
| 25 / 26 | already-dead: no `terminate` / escalation error swallowed, no extra line |
| 23, 31, 32, 33 | exact per-worker log list (post-reap line keeps text and level) |
| 44 | memory before heartbeat: check 4's `state="failed"` gates check 5, even though the process is still alive |
| 35, 36, 37 / 42, 43 / 01, 02 | fan-out order / FR-14 raise path (no kill queued, lock free) / tick cadence |

### L2: registry (`mcp_server_registry.py`, new `pypost/core/mcp_instance_operations.py`)

| Element | Design |
| --- | --- |
| `InstanceOperationGate(lock)` | Owner table `id → _Owner(thread ident, depth, deferred)`, guarded by L2, with a `Condition(L2)` |
| `operation(id)` (context manager) | Asserts L2 is not held on entry (`not lock._is_owned()`): `Condition.wait` fully releases an RLock. Waits while another thread owns `id`. The same thread adds depth with no wait (FR-R2a). Release is in `finally` |
| `run_or_defer(id, effect)` | Under L2: if another thread owns `id`, append and return (FR-R5). Otherwise claim, run, release |
| Release / drain | Exit at depth > 1 only decrements. Outermost exit, on every path, keeps depth at 1 while draining: pop the batch under L2, apply it outside L2, repeat. A nested operation from an effect's slot goes 1 → 2 → 1 and never drains or drops the owner. Only an outermost exit that finds an empty batch drops the owner and calls `notify_all`. An effect error logs `mcp_registry_deferred_worker_event_error` and never escapes |
| Gated (FR-R2) | Process `start`, `stop` and `reconfigure` (replace `with L2`); `remove`; complete / rollback; thread `stop` claim (`_claim_stop`) |
| L2-only helpers | `_claim_pending_candidate` (check `is candidate`, pop, commit or restore config and manager: the FR-R3 claim); `_claim_stop`; `_stop_process_runners` plus the cleanup store; `_install_process_runner` (supervisor, runner, worker map); `_commit_process_candidate`; reclaim append; `_forget_instance`; `_instance_for_worker` |
| Act after release (FR-R1, FR-R4) | `stop_server`, `_start_manager`, `runner.start` / `stop`, reclaim, `_validate_os_port`, `_set_status`, `reconfiguration_finished.emit`, in today's order inside the gate |
| Worker callbacks | `_on_worker_*` → `run_or_defer(_worker_instances.get(worker_id), partial(_handle_worker_*, …))`. The map is written for the current, candidate and recovery runners. Unknown ids apply at once, and the handler filters them. The generation filter runs at application time, and deferred emits run on the draining thread |
| `stop_all` (K5) | Other ids are submitted to the pool first; then instances owned by the calling thread (`gate.owned_by_current_thread()`) run inline (re-entrant) through `_worker_stop`, with errors captured and logged as today; then `wait(futures, timeout)`. A slot on the owner thread therefore never waits on its own gate, and other instances never wait behind the inline stop |
| Metrics | `_publish_instance_metrics` counts over `tuple(self._statuses.values())` |

### L3 / L4: presenter and gateway

Phases: admit and snapshot under L3 → I/O with no lock → apply state under L3 → emits,
`_on_env_changed`, dialog and completion with no lock.

| Element | Design |
| --- | --- |
| Placement | The bodies of `load_environments`, `_save_environments` and `on_env_update` move to `env_presenter_lifecycle.py`. Presenter methods become one-line delegates (468 → about 400 lines, cap 482). Moved log lines use the `pypost.ui.presenters.env_presenter` logger, as `validation_logger` does |
| `plan_save` / `execute_save` | `plan_save` runs under the caller's L3 (admission plus snapshot) and returns `_SavePlan \| None`. The snapshot holds `model_copy(deep=True)` copies, like `environment_storage_gateway.py:126`, because `on_env_update` mutates in place. `execute_save` runs with no lock: sync save plus dispositions (re-raise kept), or `gateway.save_async`. `on_env_update` and creation plan inside their own L3 hold (atomic admission) and execute after release |
| Load paths | New `rebuild_environments` (list and selector) runs under L3 and returns the index. `apply_loaded_environments` keeps its behaviour. Callers run `_on_env_changed` and `environments_loaded.emit` after release |
| Creation | `finish_environment_creation` claims the candidate and completion under L3 (exactly once). `discard_pending_environment`, logs and `completion` run after release |
| `save_failed` | Decide under L3; `show_error` after release |
| Gateway FR-E3 | `save_async` emits `coalesced_into_newer_save` after its `with` |
| Gateway FR-E4 | `_detach_finished_worker` (L4: `_worker=None`, clear active sequences, `_finishing=True`, log-flag snapshot) → `deleteLater`, `wait(100)` and timeout log with no lock → `_start_pending_operation` (L4: `_finishing=False`, claim and start the pending save or load once). `has_pending_work` includes `_finishing`. `load_async` / `save_async` treat it as busy (`_worker_busy()`), so a gap request coalesces |

### Complexity (LOC / CC / ND; caps never raised)

| Function | HEAD | Planned |
| --- | --- | --- |
| `McpProcessSupervisor._monitor_loop` (cap 65 / 10) | 340 / 65 / 10 | ≈ 324 / 59 / 8 (scratch); cap lowered to measured, comment cites PYPOST-1647 |
| new `_escalate_kill`, `_CondemnedProcesses.__enter__` / `add` / `__exit__` | — | ≤ 4 / 3, 1 / 0, 1 / 0, 3 / 2; registered at measured, `# Target: PYPOST-1724.` |
| `_attempt_restart` / `_handle_restart_failure` / new `_spawn_restart_process` | 156 / 26 / 3, 63 / 11 / 3, — | ≈ 24 / 3, unchanged, ≤ 5 / 3 |
| registry `start` / `stop` / `reconfigure` / `_reconfigure` / `remove` | 5 / 2, 21 / 3, 2 / 2, 10 / 1, 2 / 2 | ≤ 5 / 2, ≤ 18 / 3, 2 / 2, unchanged, 2 / 2 |
| `_complete_reconfiguration` / `_rollback_reconfiguration` / `_reconfigure_process` | 3 / 2, 5 / 2, 20 / 4 | ≤ 2 / 2, ≤ 4 / 2, ≤ 20 / 3 |
| `_reclaim_process_candidate` / `_start_process_runner` | 3 / 2, 5 / 1 | 3 / 2, ≤ 4 / 1 |
| `_on_worker_*` / `_handle_worker_restarting` / `_restarted` / `_unexpected_exit` | 1 / 1, 8 / 1, 6 / 1, 11 / 1 | 1 / 0, ≤ 6 / 1, ≤ 4 / 1, ≤ 9 / 1 |
| new `MCPServerRegistry` helpers (`_claim_pending_candidate`, `_claim_stop`, `_stop_process_runners`, `_install_process_runner`, `_commit_process_candidate`, `_forget_instance`, `_instance_for_worker`, …) | — | each ≤ 5 / 3; registered at measured, `# Target: PYPOST-1647.` |
| `InstanceOperationGate` methods (new module) | — | each ≤ 5 / 3 (unregistered) |
| `EnvPresenter.load_environments` / `_save_environments` / `on_env_update` / `_on_env_changed` | 3 / 2, 8 / 3, 9 / 3, 7 / 1 | 1 / 0 delegates; unchanged |
| lifecycle `apply_loaded_environments` / `on_storage_load_completed` / `_load_failed` / `_save_failed` | 4 / 2, 3 / 2, 2 / 2, 3 / 2 | ≤ 2 / 1, ≤ 3 / 2, 2 / 2, 3 / 2 |
| new lifecycle `load_environments`, `plan_save`, `execute_save`, update admit / publish | — | each ≤ 8 / 3 |
| creation `create_workspace_environment` / `finish_environment_creation` | 11 / 2, 5 / 2 | ≤ 11 / 2, ≤ 5 / 2 |
| gateway `_on_worker_finished` / `save_async` / `load_async` / `has_pending_work` | 5 / 3, 6 / 2, 4 / 2, 3 / 1 | 1 / 0 + 3 helpers ≤ 3 / 2, ≤ 6 / 2, ≤ 4 / 2, 4 / 1 (not in NFR-4 table) |

### Risks and alternatives

| Id | Risk | Mitigation |
| --- | --- | --- |
| K1 | A direct slot on thread T1 (owning gate X) calls into instance Y owned by T2, whose slot calls into X: a gate ABBA | Of the three slots, only the daemon's crosses instances, through `stop_all` (K5 fix). All three slots are queued off the GUI thread, so direct re-entry happens only on the GUI thread, and the controller only persists config. R11; Step 7 |
| K2 | Process `_reconfigure` port validation is no longer atomic with another instance's commit | GUI-only callers; thread mode already unlocked; Step 7 |
| K3 | A presenter-admitted save can be rejected by a gateway teardown begun between release and `save_async` | GUI-thread only, no event pumping in the gap; Step 7 |
| K4 | Process `stop_all` really runs in parallel now; cross-instance log interleaving changes | No test pins it; faster teardown is the intent |
| K5 | A deferred `failed` is emitted on the draining main thread, so the daemon slot runs directly (today it is queued from the monitor). `_fail` → `stop_all` → the pool's `stop(A)` would wait on gate(A) for the 10 s timeout. Today's own-emit path has the same wait under L2. Deliberate FR-R4 change: on the own-emit path the inline `stop(A)` now lands mid-operation. For example, a `_reconfigure_process` reject emits `failed`, then `stop_all` stops A inline (`stopped`), then `reconfiguration_finished(False)`; today the stop runs after the op, following the 10 s timeout. R13 (b) pins the new order. The daemon slot (`daemon_runtime.py:146`, AutoConnection) is direct because both the own-emit and the drain run on the GUI thread; no production connection type changes | `stop_all` stops caller-owned instances inline (§ L2); R13. Same-instance slots re-enter (FR-R2a); R6 / R7 / R12 pin the order |
| K7 | Two admitted save plans executed out of order | Invariant: all presenter entry points run on the GUI thread (`env_update_accepted` is queued). `execute_save` runs in the same call right after `plan_save`. A nested save from a disposition slot plans and executes after the outer save's I/O. The async path coalesces to the newest snapshot. Step 7 records the invariant |
| K6 | Spurious "already running"; double escalation | Accepted in Step 1 |

| Rejected alternative | Reason |
| --- | --- |
| Per-instance `RLock` with a non-blocking callback try | Check-and-enqueue is not atomic with release-and-drain, so events can be lost |
| "Busy" error for concurrent operations | FR-R2 forbids it |
| `try/finally` around the `_monitor_loop` lock | ND 11, above the cap |
| Reaper thread, or releasing L1 per record | Breaks FR-S4 / FR-S2 |
| Queued Qt re-delivery of worker callbacks | No event loop in headless tests; thread changes |
| Claiming the gateway pending operation before the wait | Opens a false-idle window (FR-E4) |

## Q&A

- **Q:** Why a new module for the gate? **A:** The registry is already 1721 lines. The gate is
  generic and testable on its own.
- **Q:** Is the gate's wait unbounded? **A:** Yes, like today's L2 wait (FR-R2: no new timeout).
  Only tests use bounded waits.
