# Lock Discipline: Snapshot-Then-Act (PYPOST-1647)

## Overview

Four locks guard the MCP process supervisor, the MCP server registry, the environment presenter,
and the environment storage gateway. Until
[PYPOST-1647](https://pypost.atlassian.net/browse/PYPOST-1647) they were held across process
kills, server start / stop, storage I/O, a modal dialog, and Qt signal emits. One 400 ms kill
stalled the MCP watchdog for every worker; one server stop blocked every worker notification.

The rule now is **snapshot-then-act**: under a lock, decide and copy what to act on; release the
lock; then do the blocking work, the callbacks, and the emits. The same rule already governs
[`ZombieThreadRegistry`](zombie_thread_registry.md) (`reap_once()` / `shutdown()`).

## Architecture

| Lock | Owner | Guards |
| --- | --- | --- |
| L1 | `McpProcessSupervisor._lock` (`pypost/core/mcp_process_supervisor.py`) | Process table `_workers` and every `_WorkerRecord` field |
| L2 | `MCPServerRegistry._reconfiguration_lock` (`pypost/core/mcp_server_registry.py`) | Registry maps (configurations, managers, runners, pending reconfigurations, process cleanup, worker map) and the gate's owner table |
| Gate | `InstanceOperationGate` (`pypost/core/mcp_instance_operations.py`) | One lifecycle operation per MCP instance at a time |
| L3 | `EnvPresenter._lifecycle_lock` (`pypost/ui/presenters/env_presenter*.py`) | Environment list, staged environment, admission / teardown cut-off |
| L4 | `EnvironmentStorageGateway._lifecycle_lock` (`pypost/core/qt/environment_storage_gateway.py`) | Active worker, pending save / load, `_finishing` |

Lock order, with no reverse edge:

- Registry: **gate → L2 → L1**. The supervisor never calls into the registry while it holds L1.
- Environment: **L3 → L4**.

### What may run under each lock

| Lock | Allowed | Not allowed (runs after release) |
| --- | --- | --- |
| L1 | Record reads / writes, kill and restart **decisions**, process spawn (`process.start()`, see [PYPOST-1739](https://pypost.atlassian.net/browse/PYPOST-1739)), RSS sampling and heartbeat `send` (known, out of scope) | Kill escalation (`terminate` / `kill` / `join`), exitcode reads for the fan-out, reader stops, registry callbacks, restart-failure handling |
| L2 | Map reads / writes, claim helpers (`_claim_stop`, `_claim_pending_candidate`, `_commit_process_runner`, ...), gate owner-table updates | Runner / manager `start` / `stop`, liveness reads (`is_running()`), port validation, `_set_status` / `status_changed`, `reconfiguration_finished`, deferred worker effects, logging from the gate |
| Gate | Everything the operation does: blocking calls and emits run inside the gate, with L2 released | Waiting on another instance's gate from a worker callback (callbacks defer instead) |
| L3 | Admission decision, in-memory mutation, deep-copied save plan (`plan_save`), `rebuild_environments` | `load_environments` / `save_environments`, `save_config`, `show_error`, all presenter emits, the creation `completion` callback |
| L4 | Detach / claim of a worker, pending-operation bookkeeping | `finished.wait(...)` and its timeout log, `save_outcome` emits (`coalesced_into_newer_save`) |

## L1: supervisor — deferred kills

`_monitor_tick` (called each 50 ms tick by `_monitor_loop`, split in
[PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724)) enters
`with _CondemnedProcesses() as condemned, self._lock:` and passes a `_MonitorTick` accumulator
through `_inspect_worker` to checks 1–5. The lock exits first, so queued kills run in
`_CondemnedProcesses.__exit__` after L1 is released, on a normal exit and on a raise, before
`_fan_out_tick` runs.

- Checks 4 (`_enforce_hard_memory_limit`) and 5 (`_handle_heartbeat_timeout`) call
  `tick.condemned.add(record.process, record.reaped)`; the state write (`failed` / `starting`)
  and `last_error` stay under L1 at decision time.
- `add` returns an `_ExitSlot`. `_fan_out_tick` (via `_notify_restarting` /
  `_notify_unexpected`) reads `slot.value`, which `__exit__` fills after `_escalate_kill`
  (`terminate`, `join(0.2)`, then `kill`, `join(0.2)`). The check-5 `restart_scheduled` /
  `restart_exhausted` lines are logged then, with the exitcode appended.
- Order after the lock: kills, then reader stops, then restarting callbacks, unexpected-exit
  callbacks, and restart threads.
- A failing reap is contained per entry (`mcp_worker_condemned_reap_error`); `__exit__` sets
  every remaining `reaped` event in a `finally`.
- Restart spawn (`_spawn_restart_process`): a `process.start()` failure is logged under L1, but
  `_handle_restart_failure` (reader stop, registry callbacks) runs after release. This removed
  the only L1 → L2 edge.

### The `_read_reaped` rule

`_WorkerRecord.reaped` is cleared by `add` (under L1) and set once that worker's escalation is
done. `is_alive`, `state`, and `last_error` go through `_read_reaped`: it reads under L1 when no
reap is pending, otherwise it waits on the event **without** L1 and retries. A reader therefore
never sees `failed` for a worker that is still alive, as before the change.

- Never call these readers on the monitor thread between `add` and `__exit__` (for example from
  an `rss_sampler` or any lock-phase helper under `_inspect_worker`): the thread would wait for
  its own reap.
- Never call them under L2: the bounded wait (two 0.2 s joins) would stall L2. The registry reads
  runner liveness after releasing L2 (`_install_process_runner`, `_active_process_runner`).

## L2: registry — `InstanceOperationGate`

L2 guards registry state only. Lifecycle operations on one instance (process `start`, `stop`,
`reconfigure`; `remove`; `_complete_reconfiguration` / `_rollback_reconfiguration`; the
thread-mode `stop` claim) run inside `self._operations.operation(instance_id)`, so their blocking
calls and emits run with L2 released and operations on different instances never wait for each
other.

- **`operation(id)`** waits on a `Condition(L2)` while another thread owns `id`. It asserts the
  caller does not hold L2 (a `Condition.wait` would release a re-entrant hold).
- **Same-thread re-entry.** The owning thread re-enters at once (depth + 1). A direct slot on an
  operation's own `status_changed` emit may call back into the registry for the same instance,
  as with the former RLock (FR-R2a).
- **`run_or_defer(id, effect)`** never waits. Supervisor callbacks (`_on_worker_*`, called on the
  monitor and restart threads) resolve `worker id → instance` through `_instance_for_worker`. If
  another thread owns the instance, the effect is queued and the callback returns
  (`mcp_registry_worker_event_deferred`, DEBUG). The generation filter
  (`_current_instance_for_worker`) is evaluated when the effect is applied.
- **Drain by the finishing thread.** The outermost exit pops the queued batch under L2, applies it
  with L2 released at depth 1 (`mcp_registry_deferred_worker_events_applied`), and repeats until
  the batch is empty; only then does it drop ownership and `notify_all`. This happens on every
  exit path, including a raise. Effects run in arrival order; an `Exception` from one is logged
  (`mcp_registry_deferred_worker_event_error`) and the rest still run.
- **`BaseException` release.** A `BaseException` (for example `KeyboardInterrupt`) from an
  effect abandons the drain: the owner entry is dropped, waiters are woken, and the exception
  propagates. The rest of that batch is dropped with the owner.

### `stop_all` and caller-owned instances (K5)

`stop_all` collects target ids under L2, then submits the ids the calling thread does **not**
own to the thread pool. Ids the caller owns (a slot on one of its own operation's emits called
`stop_all`, for example the daemon's `_fail` slot on a deferred `failed` emit) are stopped
inline, re-entrantly, before `wait(futures, timeout)`. A pool thread would otherwise wait on the
caller's gate until the 10 s timeout.

This is the one deliberate exception to "same outcomes, same emit order" (FR-R4): on that
own-emit path the inline `stop` lands mid-operation, instead of after the operation and a
timeout. The new order is pinned by R13 in `tests/test_mcp_registry_lock_discipline.py`.

## L3 / L4: environment presenter and storage gateway

### Save: plan, then execute

`env_presenter_lifecycle.plan_save` runs under the caller's L3: it applies the teardown
admission check and returns a frozen `_SavePlan` with **deep copies** (`model_copy(deep=True)`)
of the environments and the staged environment, because script updates mutate environments in
place. `execute_save` runs with no lock: a sync save plus its dispositions (a failure emits
`failed` and re-raises), or `save_async` on the encrypted path.

- `on_env_update` is split into `admit_env_update` (under L3: decide, mutate, plan) and
  `publish_env_update` (after release: emits, then `execute_save`).
- Load: `rebuild_environments` runs under L3; `_on_env_changed` and `environments_loaded.emit`
  run after release. Storage callbacks decide under L3 through `_ignore_late_delivery` and emit
  or call `show_error` after release.
- Creation plans inside its own L3 hold and saves after release; `_claim_staged_environment`
  claims the staged environment exactly once, and the `completion` callback runs with no lock.

**GUI-thread invariant (K7).** Two admitted plans must not execute out of order. This holds
because every presenter entry point runs on the GUI thread (`env_update_accepted` is a queued
connection) and `execute_save` runs in the same call, right after `plan_save`. A nested save from
a disposition slot plans and executes after the outer save's I/O; the async path coalesces to the
newest snapshot. Do not call `plan_save` / `execute_save` from a worker thread or split them
across event-loop turns.

**Accepted gap (K3).** A save admitted under L3 can still be rejected by a gateway teardown that
starts between L3 release and `save_async`. Both run on the GUI thread with no event pumping in
that gap, so in practice it does not occur.

### Gateway finish without the lock

`_on_worker_finished` is three steps (FR-E4):

1. `_detach_finished_worker` (L4): take the worker, set `_finishing`, snapshot the pending flags.
2. `_wait_finished_worker` (no lock): `deleteLater()`, `wait(_WORKER_FINISH_WAIT_MS)`, and the
   timeout warning (with the flags taken at detach).
3. `_start_pending_operation` (L4, in a `finally`): clear `_finishing` and start the queued
   operation exactly once.

`has_pending_work()` includes `_finishing`, and `load_async` / `save_async` queue while
`_worker_busy()`, so a request in the gap coalesces into one worker. `save_async` emits
`coalesced_into_newer_save` after leaving L4.

## Usage rules for new code

- Under any of L1-L4: no blocking call, no callback into another component, no Qt `emit`, no
  modal dialog. Copy what you need, release, then act.
- New registry lifecycle code for one instance goes inside `self._operations.operation(id)`; take
  L2 only in short claim helpers. Do not enter the gate with L2 held.
- New supervisor callbacks into the registry go through `run_or_defer`, never `operation`.
- New supervisor kill sites use `condemned.add(...)`; new state readers use `_read_reaped`.
- Save paths in the presenter use `plan_save` under L3 and `execute_save` after release.

## Configuration

None. No setting, environment variable, log text, or metric changed. New DEBUG events:
`mcp_registry_worker_event_deferred`, `mcp_registry_deferred_worker_events_applied`; new ERROR
events: `mcp_registry_deferred_worker_event_error`, `mcp_worker_condemned_reap_error`.

## Troubleshooting

| Symptom | Cause / action |
| --- | --- |
| `AssertionError: gate entered with the registry lock held` | A caller holds L2 while entering `operation(id)`. Move the gate outside the `with self._reconfiguration_lock` block |
| A status read (`state`, `is_alive`) on the monitor thread hangs | It runs between `condemned.add` and `__exit__` (for example in a sampler) and waits for its own reap. Read the record fields directly under L1 there |
| A worker event appears late (`mcp_registry_worker_event_deferred`) | Expected while an operation owns the instance; the finishing thread applies it after the operation's last emit |
| `stop_all` from a slot logs `mcp_registry_concurrent_teardown_timed_out` | Another thread's operation owns a target and does not finish in time; look for a cross-instance gate cycle between two threads (K1) |
| Probe test reports `held_at` sites | A blocking call or emit was added under a lock; move it after release |

Known debt (Step 7, [60-tech-debt.md](../../ai-tasks/PYPOST-1647/60-tech-debt.md)):
[PYPOST-1737](https://pypost.atlassian.net/browse/PYPOST-1737) (worker-map pruning and direct
gate unit tests), [PYPOST-1738](https://pypost.atlassian.net/browse/PYPOST-1738) (`clear` /
`restore_snapshot` gating), [PYPOST-1739](https://pypost.atlassian.net/browse/PYPOST-1739)
(spawn outside L1), [PYPOST-1740](https://pypost.atlassian.net/browse/PYPOST-1740) (guarded
`_statuses` writes).

## Tests

```bash
make test PYTEST_ARGS="tests/test_mcp_supervisor_lock_discipline.py \
  tests/test_mcp_registry_lock_discipline.py tests/test_env_presenter_lock_discipline.py"
```

Each probe holds a fake's blocking call (or a slot) and, from another thread, does a bounded
`acquire` of the lock under test; it fails with the `held_at` sites if the lock is still held.

| File | Cases |
| --- | --- |
| `tests/test_mcp_supervisor_lock_discipline.py` | S1-S6: kills, reader stops, callbacks after L1; restart-failure path; reap fault containment |
| `tests/test_mcp_registry_lock_discipline.py` | R1-R15: start / stop / reconfigure / remove after L2; deferral and drain; same-thread re-entry (R10, HEAD journal); K5 `stop_all` (R13); liveness read without L2 (R14); `BaseException` release (R15) |
| `tests/test_env_presenter_lock_discipline.py` | E1-E4 (presenter I/O, emits, dialog, creation after L3), E5 (slot sees new variables), G1-G3 (gateway emits and finish after L4; coalescing) |

The monitor loop
[characterization suite](mcp_process_isolation.md#monitor-loop-characterization-suite-pypost-1723-pypost-1724)
passes unchanged. Design: [20-architecture.md](../../ai-tasks/PYPOST-1647/20-architecture.md).

## Related documentation

- [MCP Process vs Thread Execution Mode](mcp_process_isolation.md)
- [Multiple Independent MCP Servers](mcp_server_registry.md)
- [Async Environment Storage](environment_storage_async.md)
- [Uniform Presenter Teardown Contract](presenter_teardown.md)
- [Zombie Thread Registry and Reaper](zombie_thread_registry.md)
