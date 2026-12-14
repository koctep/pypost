# PYPOST-1647: Step 4 development

## Summary

- Base: HEAD `87f3c970`, detached; no git or Jira writes. Order L1 → L3 / L4 → L2, as planned.
  Each part was green before the next one started.
- The three Step 3 files and `tests/test_mcp_monitor_loop_characterization.py` pass unchanged.
  No Step 3 test was edited, and none was found to be wrong.
- No cap was raised. `_monitor_loop` is lowered to the measured value. 18 entries are new.

## What changed, per lock

### L1: supervisor (`pypost/core/mcp_process_supervisor.py`)

- New module-level `_escalate_kill(process)` holds today's escalation (`Exception` swallowed).
- New `_ExitSlot(value, log)` and `_CondemnedProcesses` (`add`, `__exit__` returns `None`).
- `_monitor_loop` uses `with _CondemnedProcesses() as condemned, self._lock:`. The lock exits
  first, so the queued kills run after release, before `_stop_reader`, and on a raise (FR-S1,
  FR-S4, FR-S5).
- Checks 4 and 5 call `condemned.add(record.process)`. Check 3 wraps its exitcode in
  `_ExitSlot`. The fan-out reads `.value`, so the exitcode is read after the kill (FR-S3).
- The check-5 `restart_scheduled` / `restart_exhausted` lines are stored in `exit_slot.log`.
  `__exit__` logs them after the kill with the exitcode appended. Text and level are unchanged.
- Reap consistency (added after the first full run, see Deviation 8):
  - `_WorkerRecord.reaped` (an Event, set by default) is cleared by `condemned.add(process,
    record.reaped)` under L1.
  - `__exit__` sets it in a `finally` after the escalation.
  - `is_alive`, `state` and `last_error` go through `_read_reaped`. It reads under L1 only when
    no reap is pending; otherwise it waits on the event without the lock and retries.
- FR-S6: the new `_spawn_restart_process(record, spec) -> bool` owns the `with L1` spawn
  block. On a `process.start()` failure it logs under L1, then calls the unchanged
  `_handle_restart_failure` after release. The L1 → L2 edge is gone.

### L2: registry (`mcp_server_registry.py`, new `pypost/core/mcp_instance_operations.py`)

- `InstanceOperationGate(lock)` keeps an owner table `id → _Owner(thread, depth, deferred)`,
  guarded by L2 through a `Condition(L2)`. Its API:
  - `operation(id)`: asserts that L2 is not held, waits while another thread owns `id`, and
    lets the owner thread re-enter (FR-R2a).
  - `run_or_defer(id, effect)`: never waits. A `None` id runs at once (FR-R5).
  - `owned_by_current_thread()`.
- Release, on every exit path: depth > 1 only decrements. An outermost exit pops the deferred
  batch under L2 and applies it outside L2 at depth 1, then repeats. It drops the owner and
  calls `notify_all` only when the batch is empty. An effect error logs
  `mcp_registry_deferred_worker_event_error`.
- Gated calls: process `start`, `stop` and `reconfigure`; `remove`;
  `_complete_reconfiguration` / `_rollback_reconfiguration`; the thread-mode `stop` claim.
- Under L2 only, through the new helpers: `_claim_stop`, `_process_runners_to_stop`,
  `_store_process_cleanup`, `_forget_instance`, `_claim_pending_candidate` (FR-R3, commit or
  restore), `_active_process_runner`, `_new_process_runner`, `_commit_process_runner`,
  `_install_process_runner`, `_instance_for_worker` (worker map) and
  `_current_instance_for_worker` (generation filter).
- After release, in today's order: runner and manager start / stop, reclaim,
  `_validate_os_port`, `_set_status`, `reconfiguration_finished.emit` (FR-R1, FR-R4).
- `_on_worker_*` call `run_or_defer(_instance_for_worker(id), partial(_handle_worker_*, …))`.
  The worker map `_worker_instances` is written for current, candidate and recovery runners.
- `stop_all` (K5) submits the ids the calling thread does not own to the pool first. It then
  stops the owned ids inline through `_worker_stop`, and only then runs
  `wait(futures, timeout)`.
- `_publish_instance_metrics` counts over `tuple(self._statuses.values())`.

### L3 / L4: presenter and gateway

- The bodies of `load_environments`, `_save_environments` and `on_env_update` moved to
  `env_presenter_lifecycle.py`. The presenter keeps one-line delegates. `env_presenter.py` is
  now 406 lines, under its 482-line cap.
- `plan_save` takes the admission and a `model_copy(deep=True)` snapshot under the caller's L3
  and returns `_SavePlan | None`. `execute_save` runs with no lock: a sync save plus
  dispositions (the re-raise is kept), or `save_async`.
- `on_env_update` is split into `admit_env_update` (under L3: decide, mutate, plan) and
  `publish_env_update` (after release).
- New `rebuild_environments` runs under L3 and returns the index.
  `apply_loaded_environments` keeps its behaviour. Callers run `_on_env_changed` and
  `environments_loaded.emit` after release.
- The storage `on_*` callbacks decide under L3, through the new `_ignore_late_delivery` (same
  log line and metric), and emit or call `show_error` after release.
- Creation plans inside its own L3 hold and saves after release.
  `finish_environment_creation` claims exactly once through the new
  `_claim_staged_environment`. The completion callback runs with no lock.
- Gateway:
  - `save_async` emits `coalesced_into_newer_save` after its `with` (FR-E3).
  - `_on_worker_finished` is now `_detach_finished_worker` (L4, sets `_finishing`), then the
    wait and its timeout log with no lock, then `_start_pending_operation` in a `finally` (L4,
    clears `_finishing`, claims once) (FR-E4).
  - `has_pending_work` includes `_finishing`. `load_async` and `save_async` queue while
    `_worker_busy()`, so a request in the gap coalesces (G3).

## Complexity (LOC / CC / ND; `make complexity-report`)

| Function | HEAD `87f3c970` | After |
| --- | --- | --- |
| `McpProcessSupervisor._monitor_loop` (cap 65 / 10 → 59 / 8) | 340 / 65 / 10 | 328 / 59 / 8 |
| `_attempt_restart` / `_handle_restart_failure` | 156 / 26 / 3, 63 / 11 / 3 | 119 / 23 / 3, unchanged |
| new `_spawn_restart_process` (unregistered) | — | 49 / 5 / 3 |
| new `_escalate_kill`; `_CondemnedProcesses.__init__` / `__enter__` / `add` / `__exit__` | — | 4 / 3; 1 / 0, 1 / 0, 1 / 0, 3 / 2 |
| registry `start` / `stop` / `reconfigure` / `_reconfigure` / `remove` | 5 / 2, 21 / 3, 2 / 2, 10 / 1, 2 / 2 | 5 / 2, 16 / 3, 2 / 2, 10 / 1, 2 / 2 |
| `_complete_reconfiguration` / `_rollback_reconfiguration` / `_reconfigure_process` | 3 / 2, 5 / 2, 20 / 4 | 2 / 2, 2 / 2, 18 / 3 |
| `_reclaim_process_candidate` / `_start_process_runner` | 3 / 2, 5 / 1 | 3 / 2, 3 / 1 |
| `_on_worker_*` / `_handle_worker_restarting` / `_restarted` / `_unexpected_exit` | 1 / 1, 8 / 1, 6 / 1, 11 / 1 | 1 / 0, 6 / 1, 4 / 1, 9 / 1 |
| 13 new registry helpers (registered, `# Target: PYPOST-1647.`) | — | 1-4 / 1-2 each |
| `InstanceOperationGate` methods (unregistered) | — | ≤ 3 / 2 each |
| `EnvPresenter.load_environments` / `_save_environments` / `on_env_update` / `_on_env_changed` | 3 / 2, 8 / 3, 9 / 3, 7 / 1 | 1 / 0, 1 / 0, 1 / 0, unchanged |
| lifecycle `apply_loaded` / `on_storage_load_completed` / `_load_failed` / `_save_failed` | 4 / 2, 3 / 2, 2 / 2, 3 / 2 | 1 / 0, 3 / 2, 2 / 2, 3 / 2 |
| new lifecycle `plan_save`, `execute_save`, `load_environments`, `admit_env_update`, `publish_env_update`, `rebuild_environments` | — | 4 / 1, 3 / 1, 3 / 2, 8 / 1, 6 / 2, 3 / 2 |
| creation `create_workspace_environment` / `finish_environment_creation`; new `_claim_staged_environment` | 11 / 2, 5 / 2; — | 11 / 2, 3 / 1; 5 / 3 |
| gateway `_on_worker_finished` / `save_async` / `load_async` / `has_pending_work` | 5 / 3, 6 / 2, 4 / 2, 3 / 1 | 1 / 1, 5 / 2, 3 / 2, 4 / 1 |
| new gateway `_worker_busy` / `_detach_finished_worker` / `_wait_finished_worker` / `_start_pending_operation` | — | 3 / 0, 1 / 1, 3 / 1, 3 / 2 |

`make check-complexity`: 91 entries, 0 violations. Before the change there were 73.

## Gate results

| Gate | Result |
| --- | --- |
| Step 3 files (each run 3 times): supervisor 6, registry 23, env presenter 17 items | green 3 of 3 (all items, unchanged files) |
| `test_mcp_monitor_loop_characterization.py` (60) | green, unchanged |
| NFR-2 suites: autorestart, heartbeat watchdog, resource limits, server registry, process reconfigure, env presenter, storage gateway, H3 stress, controller seam, paired env, workspace import, reconcile complexity, `check_function_complexity`, lifecycle observability | green, except the known FT-6 `test_mcp_process_autorestart_repro.py:896` (PYPOST-1553, `Address already in use`) |
| `make lint`, `make typecheck` (175 known errors, none new), `make check-baseline-metrics`, `make check-complexity` (91 / 0), `make verify-ai-tasks` | pass |
| Full `make test`, run 1 | 11 failed / 511 passed / 7 skipped. New compared with the baseline: the heartbeat watchdog file (`:301`). It touches L1, and Deviation 8 fixes it |
| Full `make test`, run 2 (after the fix) | 10 failed / 512 passed / 7 skipped. **No new failure.** All 10 are in the baseline list |

- Failure diff against the baseline (`p1620-fail.txt`, 11 files): none are new.
- `test_env_dialog.py` passes now: it is a baseline load flake, and this task does not touch it.
- `test_solid_audit_baseline.py` still fails for its baseline reason: the `http_client.py` line
  count, a file this task does not touch.
- No other failure names a changed module.

## Deviations from the design

1. Supervisor helpers are registered with `# Target: PYPOST-1724.`, as the architecture table
   gives, not PYPOST-1647: they are `_monitor_loop` decomposition material.
   `_CondemnedProcesses.__init__` (1 / 0) is registered too.
2. The arch list of registry helpers is extended and two are renamed:
   - Arch `_commit_process_candidate` is `_commit_process_runner`, which also installs the
     recovery runner.
   - Arch `_instance_for_worker` covers two helpers: `_instance_for_worker` is the worker-map
     lookup (the gate key) and `_current_instance_for_worker` is the generation filter.
   - `_stop_process_runners` is split with `_process_runners_to_stop` to stay ≤ 5 / 3.
   - `_store_process_cleanup`, `_active_process_runner`, `_new_process_runner` and
     `_restore_previous_manager` are also new.

   All of them are registered at their measured values.
3. Rollback now restores the previous configuration and manager at claim time, under L2,
   before `candidate.stop_server()`. At HEAD the restore came after the stop, under the same
   lock hold. End state and emits are unchanged, and no test observes the order.
4. The gateway timeout warning prints the pending flags taken at detach, not after the wait.
   The text is unchanged.
5. `_claim_staged_environment` is 5 / 3 (ND 3 at the epic limit). It is unregistered,
   because the architecture registers only the supervisor and registry helpers.
6. The gate logs on the `pypost.core.mcp_server_registry` logger, so the new event stays on
   the registry logger.
7. No extra unit test was added for `InstanceOperationGate`: R6-R13 cover its claim,
   deferral, drain re-entrancy and K5 through the registry. This is a Step 5 / 7 candidate.
8. Not in the design: the reap-consistency wait (§ L1).
   - Defect: the first full `make test` failed
     the heartbeat-watchdog hung-worker test (`test_mcp_ipc_heartbeat_watchdog_repro.py:301`,
     `worker_is_alive() is True`). With the kill deferred, `state = "failed"` and
     `last_error` became visible under L1 while the condemned worker was still being reaped.
     `wait_for_state("failed")` could poll inside that window. At HEAD the decision and the
     kill were atomic under L1.
   - Fix: readers wait for the bounded escalation without the lock. This keeps HEAD's
     "never failed and still alive" view without holding L1 across the kill.
   - Verification: the heartbeat file then passed 3 of 3 runs, along with S1-S5, the
     characterization suite and the other L1 suites.
   - New unregistered helpers: `_set_event` 1 / 0 and `_read_reaped` 4 / 3. The registered
     values are unchanged.
   - Rejected alternatives:
     - Write `state` / `last_error` only after the kill. This breaks FR-S2, which keeps every
       record write under L1 at decision time, and CH-44, where check 4's `failed` gates
       check 5 in the same tick.
     - Have `is_alive` return `False` while a kill is pending. The rejected-reconfiguration
       restore check (`previous.worker_is_alive()`, `mcp_server_registry.py:1519`) would then
       start a recovery worker while the old worker still holds the port.
   - Interaction with L2 (fix loop): the wait is bounded (two 0.2 s joins per worker) but
     must never run under L2. `_install_process_runner` and `_active_process_runner` read
     `is_running()` / `is_restarting()` under L2. A restart-thread callback would then block
     on the L2 lookup in `_instance_for_worker` (FR-R5).
     - Fix: both helpers read the runner under L2, check liveness after release (the gate
       still serializes the instance), then commit under L2.
     - Proof: R14 (start and reconfigure) uses a real supervisor record with `reaped` cleared.
       The wait's probe acquires L2.
   - Reader rule, now in the `_read_reaped` docstring: never call it on the monitor thread
     between `add` and `__exit__` (self-deadlock), and never call it under L2.

## Fix loop 1 (review FAIL, 4 gaps)

| Gap | Change | Proof |
| --- | --- | --- |
| 1 | `_install_process_runner` / `_active_process_runner`: liveness read with L2 released | new R14 `[start]`, `[reconfigure]` in `test_mcp_registry_lock_discipline.py` (new tests only) |
| 2 | `__exit__` sets every remaining `reaped` in a `finally`. The new `_reap_condemned` contains a per-entry fault and logs `mcp_worker_condemned_reap_error` (new ERROR event, Step 6). `_read_reaped` docstring updated | new S6 in `test_mcp_supervisor_lock_discipline.py`: `w1` reap raises; `w2` still killed; readers return in `join(1.0)` |
| 3 | Deviation 8 rationale, alternatives and L2 interaction | above |
| 4 | Garbled toml comments reworded | `make check-complexity` |
| opt. | Gateway `wait_idle` with no app and no worker (the `_finishing` gap) polls every 10 ms instead of spinning | gateway, H3 stress and E / G suites green |

- Complexity: `_active_process_runner` measures 4 / 1 now, so its cap is lowered from 4 / 2 to
  4 / 1.
- `_install_process_runner` is 4 / 2 and `__exit__` is 3 / 2, both unchanged.
- `_reap_condemned` 3 / 2 is registered with `# Target: PYPOST-1724.`, which makes 92 entries
  with 0 violations.
- R14 and S6 would fail on the pre-fix code: under L2 the R14 probe cannot acquire, and in S6
  the tick raises with `w2` left unkilled.
- Gates passed:
  - The 3 Step 3 files with the new cases.
  - The PYPOST-1723 suite (characterization, autorestart, heartbeat, resource limits).
  - `test_mcp_server_registry.py`, reconfigure repro, reconcile-complexity and
    lifecycle-observability.
  - The env and gateway suites.
  - `make lint`, `make typecheck` (175, none new), `make check-complexity` and
    `make verify-ai-tasks`.
  - Only FT-6 (`:896`) fails.
- Unexplained once: in one combined run,
  `test_operator_stop_and_shutdown_cancel_pending_backoff_immediately` failed. I did not
  capture its output. It passed alone, in 2 more combined runs, and in both full runs.
  - Its `status == "starting"` assertion right after `is_restarting()` already races the
    monitor fan-out at HEAD: `_stop_reader` and then the callback run after L1 is released.
  - It is recorded for Step 7 triage with the PYPOST-1723 load-flake family.

## Out of scope, recorded for Step 7

| Row | Note |
| --- | --- |
| `clear` / `restore_snapshot` (`mcp_server_registry.py:208` / `:222`) | `_require_process_cleanup_complete` calls `runner.worker_is_alive()` under L2. With a pending reap this waits under L2 for one bounded escalation. Both are GUI teardown / load paths that run right after `stop_all`. They are also ungated against process start / reconfigure. `clear()` / `restore_snapshot()` call `_runners.clear()` (`:213` / `:231`) under L2 only, so they can run between `_install_process_runner`'s liveness check and its install. That leaves an installed runner with no configuration. The window opened when `runner.start` moved outside L2 |
| autorestart operator-stop flake | see Fix loop 1 |

## Fix loop 2 (review FAIL, 2 gaps)

- CI log guardrail (`tests/expected_log_allowlist.yaml`):
  - 5 new rules:
    - supervisor `mcp_worker_restart_process_start_failed` and
      `mcp_worker_condemned_reap_error`;
    - registry `mcp_registry_unexpected_child_exit`;
    - lifecycle-logger `storage_save_failed` and `storage_load_failed`.
  - `baseline_error_count` raised from 231 to 249. The 18 ERROR lines are supervisor 10,
    registry 6 and env presenter 2, each file measured with `-o log_cli=false
    --log-file-level=WARNING`.
  - The pin at `tests/test_verify_test_log_guardrails.py:43` is updated.
- No existing ERROR site changed logger:
  - `storage_*_failed` were already on the lifecycle logger at HEAD.
  - The moved presenter lines keep the `pypost.ui.presenters.env_presenter` name and are INFO /
    DEBUG.
  - The deferred supervisor lines keep their logger.
- The `clear` / `restore_snapshot` Step 7 row now covers the ungated `_runners.clear()` window.

## In-task fix from the Step 7 review (TD-7)

- `InstanceOperationGate._release` now handles a `BaseException` escaping a drained effect
  (`Exception` is still logged and contained). It calls the new `_abandon`, which pops the
  owner under L2 and calls `notify_all`, then re-raises on the draining thread.
- The rest of that batch, and any effect deferred after it, are dropped with the owner entry.
  This is documented in `_release`. Before the fix, later `operation(id)` calls waited forever;
  HEAD's RLock `with` released on any exception.
- New test R15 in `tests/test_mcp_registry_lock_discipline.py`. A custom `BaseException`
  propagates out of `stop(A)`, and `start(A)` from another thread then returns within
  `join(1.0)`. R15 emits no ERROR line, so the allowlist is unchanged at 250.
- Complexity: `_release` is 4 / 2 and `_abandon` 1 / 1. Both are unregistered, as the
  architecture specifies for gate methods, and the caps are unchanged.
