# PYPOST-1647: Technical Debt Analysis

## Scope and Method

[PYPOST-1647](https://pypost.atlassian.net/browse/PYPOST-1647) applies snapshot-then-act lock
discipline to four locks: L1 supervisor `_lock`, L2 registry `_reconfiguration_lock` (plus the
new per-instance `InstanceOperationGate`, `pypost/core/mcp_instance_operations.py`), L3 env
presenter `_lifecycle_lock` and L4 gateway `_lifecycle_lock`.

Evidence was collected read-only on 2026-12-14 at detached HEAD `87f3c970` plus the working
tree:

- Artifacts `10-requirements.md` (§ Out of Scope, Risks, unlocked `_statuses` writers),
  `20-architecture.md` (K1-K7, Step 7 row), `30-development.md` (Deviations 1-8, Fix loops 1-2,
  § "Out of scope, recorded for Step 7"), `40-code-cleanup.md`, `50-observability.md`.
- Code: `mcp_instance_operations.py:111`-`:151` (release / drain), `mcp_server_registry.py`
  `clear` (`:205`-`:213`), `restore_snapshot` (`:219`-`:231`),
  `_require_process_cleanup_complete` (`:233`), `_forget_instance` (`:1051`),
  `_install_process_runner` (`:1630`), `_worker_instances` writes (`:1573`, `:1653`);
  `mcp_process_supervisor.py` `process.start()` (`:367`, `:1323`), `_memory_sampler` (`:997`),
  heartbeat `send` (`:1136`), `_read_reaped` (`:503`-`:522`); gateway `teardown` (`:223`-`:257`).
- `function-complexity-caps.toml` (92 entries; `_monitor_loop` 59 / 8, `# Target: PYPOST-1724`).
- Jira reads only (no writes): descriptions and AC of PYPOST-1553, 1382, 1621, 1626, 1639,
  1655, 1662, 1682, 1684, 1690, 1724, 1732, 1735, 1736; a JQL text search for open issues on
  `_set_status`, `_statuses`, `restore_snapshot`, `_worker_instances`, `wait_idle`,
  `spawn_worker`, `InstanceOperationGate`, `teardown` found no other owner.

## Shortcuts Taken

- **Out-of-scope L1 / L4 holds kept** (TD-1..TD-3): `process.start()`, the RSS sampler and the
  heartbeat `send` still run under L1; gateway `teardown` still holds L4 across `wait_idle`.
- **Registry teardown paths not gated** (TD-5): `clear` / `restore_snapshot` take L2 only.
- **Reap consistency by waiting** (TD-13, Deviation 8): readers wait on an unbounded
  `reaped.wait()`; the safety rule lives in a docstring, not a runtime guard.

## Code Quality Issues

- `InstanceOperationGate.operation` relies on `assert` (stripped by `-O`) and the private
  `RLock._is_owned()` with `# type: ignore` (TD-8).
- `_worker_instances` only grows (TD-6).
- `_claim_staged_environment` is 5 / 3 (ND at the epic limit) and unregistered (TD-20).

## Missing Tests

- **Timeout markers:** the three new files declare `pytestmark = pytest.mark.timeout(30)`
  (`tests/test_env_presenter_lock_discipline.py:27`,
  `tests/test_mcp_registry_lock_discipline.py:27`,
  `tests/test_mcp_supervisor_lock_discipline.py:33`) and use bounded `acquire` / `join`.
  No `do-testing` blocker.
- **No direct unit tests for `InstanceOperationGate`** (TD-8, Deviation 7): covered only
  through the registry (R6-R15). A `BaseException` in a drained effect is pinned by R15
  (TD-7, fixed in-task).
- **No test of `clear` / `restore_snapshot` racing an operation** (TD-5).

## Performance Concerns

- `process.start()` under L1 serializes spawns and stalls the monitor tick and every L1 reader
  for the spawn time (TD-1); this will cap the parallel start of PYPOST-1684.
- GUI-thread status readers may wait up to one bounded escalation (two 0.2 s joins) while a
  reap is pending (TD-13); at HEAD they waited the same time on L1.

## Technical Debt Items

Blocker means one of PYPOST-1647's own Jira AC (AC-1..AC-5) is broken. Deferred work owned by
another issue, or outside the task scope, is never a blocker for this task.

| ID | Item | Severity | Blocker for PYPOST-1647 | Owner / Jira |
| -- | ---- | -------- | ----------------------- | ------------ |
| TD-1 | `process.start()` (spawn-context fork + exec) runs under L1 in `spawn_worker` (`:367`) and `_spawn_restart_process` (`:1323`). Load-bearing today: the monitor must not see an inserted but unstarted record (check 3 would fail it). Cost: spawns serialize, and the monitor tick and every L1 reader stall for the spawn | Medium | NON-BLOCKER (Step 1 Out of Scope; AC-1 names only the kill) | [PYPOST-1739](https://pypost.atlassian.net/browse/PYPOST-1739) (FU-3). Not owned: PYPOST-1684 covers the GUI-thread `_wait_started` and parallel start, not the L1 hold (its parallel spawn will serialize on L1 until FU-3 lands); PYPOST-1724 forbids behaviour change |
| TD-2 | RSS sampler (`_memory_sampler(pid)`, `:997`, `/proc` read) and heartbeat `parent_conn.send` (`:1136`) run under L1. Both are short; `send` could block only on a full pipe of a hung worker, which the watchdog kills first | Low | NON-BLOCKER (Step 1 Out of Scope; moving them changes where FR-14 exceptions escape, CH-43) | None needed (accepted; bounded in practice), note for [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724) / [PYPOST-1735](https://pypost.atlassian.net/browse/PYPOST-1735): once `_check_memory` / `_maybe_send_heartbeat` exist, the I/O can move to the post-lock phase like the kill |
| TD-3 | Gateway `teardown` (`environment_storage_gateway.py:223`-`:257`) holds L4 across `wait_idle` (`processEvents` loop) and the `incomplete` emits | Low | NON-BLOCKER (Step 1 Out of Scope; GUI thread only; bounded drain) | None needed (accepted), note for [PYPOST-1690](https://pypost.atlassian.net/browse/PYPOST-1690) (owns `wait_idle` `:89` processEvents) and [PYPOST-1382](https://pypost.atlassian.net/browse/PYPOST-1382): a nested `QEventLoop` replacing the poll must not run with L4 held, or a delivered `_on_worker_finished` slot nests L4 inside the drain |
| TD-4 | Unlocked `_set_status` callers keep writing `_statuses` without L2: `start` (missing reference, thread mode), thread-mode `_reconfigure`, `refresh_collection`, `_fail_unresolved_reference`, `refresh_environment`, `status()` promotion `starting` → `running`, `_refresh_async_failure`, thread-manager signal handlers. A promotion on the GUI thread can overwrite a status written by a drained worker event | Low (pre-existing; GUI-thread callers; dict ops atomic) | NON-BLOCKER (Step 1: not lifecycle operations for FR-R2) | [PYPOST-1740](https://pypost.atlassian.net/browse/PYPOST-1740) (FU-4). Not owned: PYPOST-1732 lowers CC of `stop` / `refresh_collection`; PYPOST-1621 moves signals |
| TD-5 | This task introduced a race window: `clear` / `restore_snapshot` (`mcp_server_registry.py:205`, `:219`) are not gated against process start / reconfigure, and their `_runners.clear()` (`:213`, `:231`) can run between `_install_process_runner`'s liveness check and its install, leaving an installed runner with no configuration. The window opened when `runner.start` left L2. The `_require_process_cleanup_complete` (`:233`) `worker_is_alive()` wait under L2 is equivalent to HEAD (the same call blocked on L1 during the kill), so only the race is new | Medium (likelihood low: both run on the GUI thread right after `stop_all`; a racing operation needs the `_watch_reconfiguration` daemon or a pool thread) | NON-BLOCKER (AC-2 holds for the listed operations; teardown / load paths) | [PYPOST-1738](https://pypost.atlassian.net/browse/PYPOST-1738) (FU-2) |
| TD-6 | `_worker_instances` (`:150`) gains one entry per current, candidate and recovery runner (`:1573`, `:1653`) and is never pruned (`_forget_instance` `:1051`, `clear`, `restore_snapshot` leave it) | Low (introduced by PYPOST-1647; bounded growth) | NON-BLOCKER | [PYPOST-1737](https://pypost.atlassian.net/browse/PYPOST-1737) (FU-1) |
| TD-7 | Fixed in-task (PYPOST-1647). A `BaseException` (for example `KeyboardInterrupt`) from a drained effect used to escape `_apply` (catches `Exception` only) inside `_release` with the owner left at depth 1, so every later `operation(id)` from another thread waited forever. `_release` now calls `_abandon` on an escaping `BaseException`: under L2 it pops the owner and calls `notify_all`, then re-raises. The rest of that batch and later deferred effects are dropped with the owner entry, as documented in `_release`. R15 pins it | Low (fixed) | NON-BLOCKER (fixed in-task) | Fixed in-task (PYPOST-1647); R15 in `tests/test_mcp_registry_lock_discipline.py` |
| TD-8 | `InstanceOperationGate` has no direct unit test (Deviation 7); `operation` guards "L2 not held" with `assert` and private `RLock._is_owned()` | Low | NON-BLOCKER (R6-R14 cover it through the registry) | [PYPOST-1737](https://pypost.atlassian.net/browse/PYPOST-1737) (FU-1) |
| TD-9 | K1: cross-instance gate ABBA if a direct slot on T1 (owning X) calls into Y owned by T2 whose slot calls X | Low | NON-BLOCKER (only the daemon slot crosses instances, via `stop_all`, fixed by K5; direct re-entry only on the GUI thread; R11) | None needed (accepted), note for [PYPOST-1682](https://pypost.atlassian.net/browse/PYPOST-1682) (moving Stop off the GUI thread voids the "direct re-entry only on the GUI thread" premise; re-check K1 / K5 and keep `stop_all`'s owned-inline rule) |
| TD-10 | K2: process `_reconfigure` port validation is not atomic with another instance's commit | Low | NON-BLOCKER (GUI-only callers; thread mode already unlocked) | None needed (accepted; `_validate_os_port` still fails a real bind), note for PYPOST-1682 / [PYPOST-1684](https://pypost.atlassian.net/browse/PYPOST-1684) (off-GUI callers make the race real) |
| TD-11 | K3: a presenter-admitted save can be rejected by a gateway teardown begun between L3 release and `save_async` | Low | NON-BLOCKER (GUI thread only; no event pumping in the gap) | None needed (accepted; Step 8 records it in the dev docs) |
| TD-12 | K7: save ordering relies on an unasserted invariant: every presenter entry point runs on the GUI thread (`env_update_accepted` is queued) and `execute_save` follows `plan_save` in the same call | Low | NON-BLOCKER | None needed (accepted; Step 8 documents the invariant next to `plan_save`) |
| TD-13 | Deviation 8 residuals: `_read_reaped` waits on `reaped.wait()` with no timeout; on the monitor thread between `condemned.add` and `__exit__` (for example from a sampler or a 1724 helper) it self-deadlocks the monitor and then every reader. Under L2 it stalls the registry (TD-5 is the one current caller). The rule is a docstring only | Low (escalation bounded; no current misuse except TD-5) | NON-BLOCKER (heartbeat `:301` fixed; S6 / R14 pin it) | None needed (accepted), note for PYPOST-1724 / PYPOST-1735 (TD-19); the L2 caller is FU-2 |
| TD-14 | K6: spurious "already running" for up to 400 ms after a deferred kill; double escalation with `stop_worker` | Low | NON-BLOCKER | None needed (accepted in Step 1 Risks; idempotent escalation) |
| TD-15 | NON-BLOCKER — pre-existing load flake: `tests/test_mcp_process_autorestart_repro.py::test_operator_stop_and_shutdown_cancel_pending_backoff_immediately` (def `:766`) failed once in a combined run (output not captured); passed alone, in 2 more combined runs and both full runs. The single `starting` read after `is_restarting()` races the fan-out at HEAD | Low | NON-BLOCKER (file untouched) | [PYPOST-1736](https://pypost.atlassian.net/browse/PYPOST-1736) (Low, To Do; AC: repro, bounded wait, 10 parallel runs). Note: the registry `restarting` handler may now be deferred to an operation owner (`run_or_defer`), which can widen the window |
| TD-16 | NON-BLOCKER — pre-existing `FT-6`: `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart` (`:896`, `Address already in use`) | Medium | NON-BLOCKER | [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553) (Medium, To Do) |
| TD-17 | NON-BLOCKER — pre-existing: full `make test` 10 failed / 512 passed; all 10 files are in the PYPOST-1620 baseline list (`ai-tasks/PYPOST-1620/60-tech-debt.md`); `test_solid_audit_baseline.py` fails on `http_client.py` LOC | Low | NON-BLOCKER (none names a changed module) | Owners as recorded in PYPOST-1620 Step 7 |
| TD-18 | PYPOST-1621 sequencing: this task lands first. When registry `Signal`s move to observer hooks, notification must stay after L2 release (FR-R1), observers must not be invoked from inside `InstanceOperationGate` holding L2, and the K5 assumption (daemon slot direct on the GUI thread) changes | Low | NON-BLOCKER | None needed (ordering), note for [PYPOST-1621](https://pypost.atlassian.net/browse/PYPOST-1621) (orchestrator may add a Jira comment) |
| TD-19 | PYPOST-1724 / PYPOST-1735 hand-over: see § Notes for follow-on issues | Low | NON-BLOCKER | None needed (notes), for PYPOST-1724 and PYPOST-1735 |
| TD-20 | Accepted deviations: 3 (rollback restores config / manager before `candidate.stop_server()`; end state and emits unchanged), 4 (gateway timeout warning prints flags taken at detach), 5 (`_claim_staged_environment` 5 / 3 unregistered); PYPOST-1732's quoted values are stale (`stop` CC 21 → 16, `_reconfigure_process` 20 / 4 → 18 / 3) | Low | NON-BLOCKER | None needed (accepted), note for [PYPOST-1732](https://pypost.atlassian.net/browse/PYPOST-1732) (re-measure at pickup) |

**Blocker verdict: 0 BLOCKER items.** AC-1..AC-5 hold per `30-development.md` and the Step 5-6
review: probes S1-S6, R1-R14, presenter / gateway E / G pass; the PYPOST-1723 suite (60 items)
is unchanged and green; `make lint`, `make typecheck` (175, none new),
`make check-baseline-metrics`, `make check-complexity` (92 / 0, no cap raised) pass; full
`make test` has no new failure.

New Jira issues proposed: **4** (FU-1..FU-4; to be created by the orchestrator).

## Notes for Follow-on Issues

- **PYPOST-1724** (decompose `_monitor_loop`, unblocked once this task is Done):
  - Start from cap 59 / 8 (Jira text still quotes 340 / 65 / 10 at `:743`; now `:851`).
  - Kills are deferred: replace the planned `_terminate_process` with `condemned.add(process,
    record.reaped)`. Keep `with _CondemnedProcesses() as condemned, self._lock:` (condemned
    outer, so kills run after release and on a raise, FR-S5) and pass `condemned` to the check
    helpers. Check 3 / 5 exitcodes and the `restart_scheduled` / `restart_exhausted` lines go
    through `_ExitSlot` (`.value`, `.log`) so they are read and logged after the kill.
  - Registered with `# Target: PYPOST-1724`: `_escalate_kill` 4 / 3, `_CondemnedProcesses`
    `__init__` / `__enter__` / `add` 1 / 0, `__exit__` 3 / 2, `_reap_condemned` 3 / 2.
    Unregistered: `_spawn_restart_process` 5 / 3, `_set_event` 1 / 0, `_read_reaped` 4 / 3.
  - No helper inside the `with` may call `is_alive` / `state` / `last_error` (`_read_reaped`
    self-deadlock, TD-13). `tests/test_mcp_supervisor_lock_discipline.py` (S1-S6) must pass
    unchanged alongside the characterization suite.
- **PYPOST-1735** (monitor-thread survival): a per-record catch must sit inside the `with`
  so `_CondemnedProcesses.__exit__` still reaps every queued kill and sets every `reaped` event;
  a swallowed error must not skip `condemned.add` for a decided kill. The new ERROR events
  `mcp_worker_condemned_reap_error` and `mcp_worker_restart_process_start_failed` are already
  allowlisted (`baseline_error_count` 250).
- **PYPOST-1684**: L2 is no longer held across `_wait_started` (its stated dependency on this
  task is met), but parallel spawns serialize on L1 until FU-3 lands.
- **PYPOST-1682**: TD-9, TD-10. Use `InstanceOperationGate.operation(id)` for any new stop
  path; never call it with L2 held.

## Follow-up Tasks

### FU-1 (Debt, Medium, 3 SP) — [PYPOST-1737](https://pypost.atlassian.net/browse/PYPOST-1737)

- **Title:** Prune `MCPServerRegistry._worker_instances` and add direct `InstanceOperationGate`
  unit tests with a guard that survives `python -O`.
- **Description:** PYPOST-1647 added `pypost/core/mcp_instance_operations.py`.
  `MCPServerRegistry._worker_instances` is never pruned. The gate has no direct unit test,
  and its "L2 not held" guard is an `assert` on private `RLock._is_owned()`. The
  `BaseException` drain release (TD-7) was fixed in-task (R15).
  Source: `ai-tasks/PYPOST-1647/60-tech-debt.md` TD-6, TD-8.
- **Acceptance criteria:**
  - Worker-map entries of a forgotten instance and of stopped runner generations are removed
    (`_forget_instance`, `clear`, `restore_snapshot`, generation replacement) without breaking
    deferral of late callbacks (R6-R13 pass unchanged); a test pins the map size.
  - A new gate unit test module covers claim, same-thread re-entry, defer and drain order,
    nested operation during drain, and the "L2 held" guard (kept active under `python -O`).
  - Every changed or new function has `CC < 15` and `ND <= 3`, registered at measured values
    with `# Target:` comments per `doc/dev/function_complexity_gate.md`; no cap is raised;
    `make check-complexity`, `make lint`, `make typecheck` exit 0; `make test` has no new
    failures; new tests use `pytest.mark.timeout` and bounded waits.

### FU-2 (Debt, Medium, 5 SP) — [PYPOST-1738](https://pypost.atlassian.net/browse/PYPOST-1738)

- **Title:** Serialize `MCPServerRegistry.clear` / `restore_snapshot` against in-flight
  instance operations and read worker liveness with the registry lock released.
- **Description:** `clear` (`mcp_server_registry.py:205`) and `restore_snapshot` (`:219`) run
  `stop_all` and then replace `_runners`, `_managers`, `_statuses` under L2 only. Since
  PYPOST-1647 runner start / reconfigure run outside L2 under the per-instance gate, so
  `_runners.clear()` can land between `_install_process_runner`'s liveness check and its
  install, leaving a runner with no configuration. `_require_process_cleanup_complete` calls
  `worker_is_alive()` under L2, which waits for a pending supervisor reap with L2 held.
  Coordinate with PYPOST-1621 and PYPOST-1732. Source: PYPOST-1647 TD-5.
- **Acceptance criteria:**
  - `clear` / `restore_snapshot` wait for (or reject, decided in Step 2) any in-flight gate
    operation and block new ones until they finish; a test with a held start / reconfigure on
    another thread shows no runner survives without a configuration.
  - Worker liveness for the cleanup check is read with L2 released; a probe test with a
    record whose `reaped` event is cleared shows L2 acquirable from another thread.
  - Existing registry, reconfigure and lock-discipline suites pass unchanged; caps and gates
    as in FU-1 (`make check-complexity`, `make lint`, `make typecheck`, no new `make test`
    failures, `pytest.mark.timeout` and bounded waits).

### FU-3 (Debt, Medium, 8 SP) — [PYPOST-1739](https://pypost.atlassian.net/browse/PYPOST-1739)

- **Title:** Spawn MCP worker processes outside `McpProcessSupervisor._lock` so a slow spawn
  no longer stalls the monitor tick, status readers and parallel starts.
- **Description:** `spawn_worker` (`mcp_process_supervisor.py:367`) and
  `_spawn_restart_process` (`:1323`) call `process.start()` under L1. The hold keeps the
  monitor from seeing an inserted but unstarted record (check 3 would fail it). Introduce a
  record state the monitor skips (for example "spawning") or insert after start, then publish
  under L1. Land after PYPOST-1724 (helpers) and before or with PYPOST-1684 (parallel start).
  Keep PYPOST-1723 CH tests unchanged. Source: PYPOST-1647 TD-1.
- **Acceptance criteria:**
  - A probe test (spawn double blocking in `start`) shows L1 acquirable from another thread
    during spawn, for both initial spawn and restart; the monitor neither fails nor reaps the
    record being spawned; a concurrent `spawn_worker` of the same id still raises "already
    running".
  - A spawn failure keeps today's logs, status and restart-failure handling (no L1 → L2 edge).
  - The PYPOST-1723 characterization suite and `tests/test_mcp_supervisor_lock_discipline.py`
    pass unchanged; caps and gates as in FU-1.

### FU-4 (Debt, Low, 5 SP) — [PYPOST-1740](https://pypost.atlassian.net/browse/PYPOST-1740)

- **Title:** Route every `MCPServerRegistry` status write through one L2-guarded setter and
  emit `status_changed` after release.
- **Description:** Since PYPOST-1647 lifecycle operations write `_statuses` under L2, but the
  callers listed in `ai-tasks/PYPOST-1647/10-requirements.md` (L2 inventory, "Unlocked
  `_statuses` writers") still write without it: thread-mode `start` / `_reconfigure`,
  `refresh_collection`, `_fail_unresolved_reference`, `refresh_environment`, the `status()`
  promotion `starting` → `running`, `_refresh_async_failure` and the thread-manager handlers.
  A promotion can overwrite a status written by a drained worker event. Coordinate with
  PYPOST-1732 (`refresh_collection`) and PYPOST-1621 (signals). Source: PYPOST-1647 TD-4.
- **Acceptance criteria:**
  - Every `_statuses` write happens under L2 and every `status_changed` emit after release; a
    probe test per writer family shows L2 acquirable from another thread during the emit.
  - A test shows the `status()` promotion does not overwrite a newer `failed` / `starting`
    written by a worker event.
  - Caps and gates as in FU-1.

### Existing owners, no action here

- PYPOST-1736 (TD-15), PYPOST-1553 (TD-16), PYPOST-1620 baseline owners (TD-17).
- Accepted with notes: TD-2 (1724 / 1735), TD-3 (1690 / 1382), TD-9 / TD-10 (1682 / 1684),
  TD-13 and TD-19 (1724 / 1735), TD-18 (1621), TD-20 (1732).
- Accepted, no issue: TD-11, TD-12 (Step 8 docs), TD-14.
- Pre-existing test failures: TD-15, TD-16, TD-17 (NON-BLOCKER — pre-existing).
