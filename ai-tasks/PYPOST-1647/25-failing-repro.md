# PYPOST-1647: Step 3 failing repro

## Summary

- Three new files, tests only, no production change. HEAD is `87f3c970`.
  - `tests/test_mcp_supervisor_lock_discipline.py`: S1-S5, 6 items.
  - `tests/test_mcp_registry_lock_discipline.py`: R1-R13, 23 items.
  - `tests/test_env_presenter_lock_discipline.py`: E1-E5 and G1-G3 (G2 with save and load
    branches), 17 items.
- The 26 planned cases become 46 items. At HEAD, 42 items are red and 4 green guards are green
  (R9, R10, R11, E5).
- Every file has `pytestmark = pytest.mark.timeout(30)`. Waits are bounded with
  `acquire(timeout=0.5)`, probe `join(2.0)`, `Event.wait(timeout)` and helper `join(1.0..10.0)`.
  There is no `sleep`.
- Helper threads are joined in `finally`. The registry fixture `no_leaked_threads` joins every
  thread a test starts and fails on leftovers. The real supervisor monitor threads are stopped
  and joined.
- Probe: a helper thread runs `lock.acquire(timeout=0.5)`, records the result and releases.
  `held_at()` lists the sites where the lock was held. Each red test first asserts the exact
  probe site list, which proves the path ran, then asserts `held_at() == []`.

## Determinism

Each file ran 3 times with
`td-log run test --task PYPOST-1647 -- make test PYTEST_ARGS="tests/<file>.py"`. The failed set
was identical in all three runs.

Fix loop (review FAIL, 4 gaps): S5 was racy. Both sides waited 1.0 s, so the failing assertion
alternated between `callback_l2` and `holder_l1`. The fix shortens the holder's L1 wait to
0.5 s. After the fix, each file was re-run 3 times. Both the partition and each red test's
failing `file:line` and message were identical in all three runs.

| File | Run 1 / 2 / 3 | Duration |
| --- | --- | --- |
| supervisor | 6 failed | 9.9 s each |
| registry | 20 failed, 3 passed | 30.0-30.3 s |
| env presenter | 16 failed, 1 passed (after fix loop) | 19.3 s |

`tests/test_mcp_monitor_loop_characterization.py` ran once and passed; it is untouched.
`make lint` passes.

## Case map (HEAD result and observed failure)

### Supervisor L1 (`sup._lock`)

| Case | Test | HEAD | Observed failure |
| --- | --- | --- | --- |
| S1 | `test_s1_hard_memory_kill_runs_after_lock_release` | red | `kill escalation ran while sup._lock was held`: `held_at` = `w1.terminate`, `w1.join`, `w1.kill`, `w1.join` |
| S2 | `test_s2_heartbeat_timeout_kill_runs_after_lock_release` | red | same four sites (journal shows the kill; callback exitcode `-9`) |
| S3 | `test_s3_decided_kill_survives_a_later_tick_exception` | red | `w1 terminate ran while sup._lock was held`: `('w1.terminate', False)` |
| S4 | `test_s4_..._after_release[scheduled]`, `[exhausted]` | red | `restart-failure handling ran while sup._lock was held`: `reader.join`, `callback.restarting` / `callback.unexpected` |
| S5 | `test_s5_restart_failure_callback_cannot_deadlock_with_registry_lock` | red | `l2 holder could not take sup._lock: callback runs under L1 (ABBA)`: `holder_l1=False`. The holder waits 0.5 s and the callback 1.0 s, so the holder always gives up first and `callback_l2` is then `True` |

### Registry L2 (`_reconfiguration_lock`)

| Case | Test | HEAD | Observed failure |
| --- | --- | --- | --- |
| R1 | `test_r1_process_start_runs_runner_and_emits_after_release` | red | `held_at` = `emit:A:starting`, `runner.start:A`, `emit:A:running` |
| R2 | `test_r2_...[stopped]`, `[cleanup-deadline]` | red | `runner.stop:A`, `emit:A:stopped` / `emit:A:failed` (raise asserted) |
| R3 | `test_r3_process_reconfigure_acts_after_release[commit]`, `[reject]` | red | 6 sites: `validate_os_port`, starting emit, candidate start, previous stop or reclaim stop, running emit, `finished` |
| R4 | `test_r4_..._paths_act_after_release[complete]`, `[rollback-previous-running]`, `[rollback-missing-reference]`, `[rollback-restart-previous]`, `[remove]`; `test_r4_thread_mode_stop_emits_after_release` | red | `stop_server` / `start_proxy_server` doubles and both slots held; thread `stop`: `emit:A:stopped` only |
| R5 | `test_r5_worker_callback_emits_after_release[unexpected-exit]`, `[restarting]`, `[restarted]` | red | `worker callback emitted under L2`: `emit:A:<state>` |
| R6 | `test_r6_worker_callbacks_do_not_wait_for_a_held_stop` | red | `worker callback blocked ... (L2 held)`: `{'same': False, 'other': False}` |
| R7 | `test_r7_deferred_callback_applied_before_held_stop_raises` | red | `{'same': False}` (callback did not return within `join(1.0)`) |
| R8 | `test_r8_other_instance_start_does_not_wait_for_a_held_stop` | red | `start(B) waited for stop(A) (L2 held)` |
| R12 | `test_r12_deferred_batch_drains_reentrantly_before_a_queued_operation` | red | `{'effect-1': False, 'effect-2': False}` |
| R13 (a) | `test_r13a_drained_failure_slot_stop_all_stops_owner_inline` | red | `{'callback': False}` |
| R13 (b) | `test_r13b_own_failed_emit_slot_stop_all_stops_owner_inline` | red | `stop_all waited on the instance its thread owns`: `mcp_registry_concurrent_teardown_timed_out ... timeout=1.0` logged |
| R9 | `test_r9_same_instance_operations_from_two_threads_serialize` | green guard | — |
| R10 | `test_r10_same_thread_nested_stop_from_own_emit_is_reentrant` | green guard | — |
| R11 | `test_r11_slots_may_read_status_and_start_another_instance` | green guard | — |

### Presenter L3 and gateway L4

| Case | Test | HEAD | Observed failure |
| --- | --- | --- | --- |
| E1 | `test_e1_sync_load_runs_io_and_emits_after_release` | red | 7 sites held: `storage.load_environments`, `save_config`, 3 `env_*`, `environment_selected`, `environments_loaded` |
| E2 | `test_e2_save_environments_...[sync]`, `[async]`; `test_e2_env_update_persisted_...`; `test_e2_env_update_failed_save_reraises_...`; `test_e2_env_update_dispositions_...[no-selection]`, `[rejected-after-cutoff]` | red | storage save, `gateway.save_async` spy, `disposition:*`, `environment_updated` and the selection sites held |
| E3 | `test_e3_storage_load_completed_...`, `test_e3_storage_load_failed_...`, `test_e3_storage_save_failed_dialog_...` | red | selection sites plus `environments_loaded`; `show_error` held |
| E4 | `test_e4_create_workspace_environment_...[persisted]`, `[failed]` | red | `storage.save_environments`, `completion` held |
| G1 | `test_g1_coalesced_outcome_emits_after_gateway_release` | red | `save_outcome:coalesced_into_newer_save` held |
| G2 | `test_g2_worker_finish_wait_runs_after_gateway_release`; `test_g2_queued_load_finish_wait_runs_after_gateway_release` (optional pending-load branch) | red | `finish wait ran under the gateway lock`: `worker.wait` |
| G3 | `test_g3_save_during_finish_gap_coalesces_into_one_worker` | red | `finish gap started a second worker`: starts `[Newer (2,), Older (1,)]` |
| E5 | `test_e5_environment_updated_slot_sees_new_variables` | green guard | — |

## FR-R2a measured at HEAD (R10 expected values)

Script: in process mode, a direct slot on `status_changed("A", "starting")` calls `stop("A")`
on the thread running `start("A")`. The values measured at `87f3c970` are pinned as
`R10_HEAD_JOURNAL`:

- Journal: `emit starting` → `runner.stop A` → `emit stopped` → `runner.start A` →
  `emit running`.
- End status: `McpServerStatus("A", "running", "")`.
- Runner: one runner, still `runner_for("A")` and running. No `_process_cleanup` entry.
- The nested stop ran on the operation thread and returned within `join(2.0)`.

## Deviations and notes

1. **Slots use `Qt.DirectConnection` (registry file).** A PySide `AutoConnection` to a plain
   callable queues an emit from a non-GUI `threading.Thread`. With no event loop, the slot is
   never delivered. This was observed in the first run: R9-R13 emits went missing. The
   FR-R2a, FR-R6 and K5 cases need a slot that runs on the emitting thread, so every test slot
   connects with `DirectConnection`. **Note for Step 4 / K5:** in production a plain-callable
   slot on an off-GUI-thread emit is queued, not direct. Step 2's research premise ("plain
   callables run on the emitting thread") does not hold for this PySide build.
2. **Bounded-return cases hold the operation on the test thread.** R6, R7, R8 and R12 start
   their helper threads from inside the held runner double and `join(1.0)` them there. This
   replaces a separate operation thread plus a release Event, and it is deterministic. R7
   snapshots the emits in an `except` clause just before the exception leaves `stop`. R9 keeps
   the planned Event handshake.
3. **R13 journals are filtered to instance A** (`Env.of("A")`). `stop_all` also stops the
   idle instance B on a pool thread, and the timing of that interleaving is not part of the
   assertion.
4. **R12 effect 2 is observed as `mark_failed`.** After the nested `stop`, the status is
   `stopped`, so `unexpected_exit` emits nothing; the runner `mark_failed` journal entry pins
   its position. The planned order is unchanged: op, effect 1, nested stop, effect 2, queued
   start.
5. **R4 rollback branch 2** uses a local configuration with an unresolvable collection, so
   `_runtime_inputs` returns `None`. **R3** uses a monkeypatched
   `MCPServerRegistry._validate_os_port`.
6. **Probe sites at HEAD.** Sites that are already compliant at HEAD acquire `True` and are
   still listed: S1/S2 callbacks, the R4 thread-stop `stop_server`, and the S4 reader join
   order. This proves the full path ran.
7. **caplog (C1).**
   - Non-allowlisted ERROR lines are asserted with caplog: supervisor
     `mcp_worker_restart_process_start_failed` (S4, S5), registry
     `mcp_registry_unexpected_child_exit` (R5-R7), and lifecycle `storage_load_failed` /
     `storage_save_failed` (E3).
   - Other ERROR lines are allowlisted (`memory_exceeded`, `heartbeat_timeout`,
     `restart_exhausted`) or follow C3, with strong behavioural assertions.
8. **Seams.** The tests use only the HEAD surface plus private seams the architecture names
   (`_lock`, `_workers`, `_monitor_loop`, `_monitor_stop`, `_ctx`, `_attempt_restart`,
   `_reconfiguration_lock`, `_lifecycle_lock`, `_start_operation`, `_worker`). They import no
   new Step 4 symbol (`InstanceOperationGate` is exercised only through behaviour).
9. **Outcome asserts (fix loop).** E1, E2, E3 and E4 assert what was loaded or saved: ids,
   variables, `Paired` saved or not, and that the staged copy is cleared. R2 asserts status
   and the `_process_cleanup` entry; R3 asserts the committed port, runner generation and
   status. These run before the probe assertions and pass at HEAD, so they are checked against
   HEAD values.
10. **Architecture amended** (`20-architecture.md`): the Qt research bullet, K1 and K5 now
    describe PySide queuing and the GUI-thread daemon slot. No production connection type
    changes.
11. **Post-fix expectations not executable at HEAD.** The exact emit orders in R6, R7, R12 and
   R13 follow the Step 2 design: drain at depth 1, `stop_all` inline for the owner. The review
   should cross-check them against `20-architecture.md` § L2.
