# Roadmap: PYPOST-1647

## Task Metadata

- **Implementation language**: Python (lock discipline in `pypost/core/mcp_process_supervisor.py`,
  `pypost/core/mcp_server_registry.py`, `pypost/ui/presenters/env_presenter*.py`,
  `pypost/core/qt/environment_storage_gateway.py`; pytest lock-probe tests with fakes)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Artifact: `ai-tasks/PYPOST-1647/10-requirements.md`.
  - Business reason: audit PYPOST-1616 `F-P1-002` / `TD-2` (P1). Today a 400 ms kill per worker
    stalls the MCP watchdog. Per-instance server stop / start (seconds) blocks every worker
    notification. Storage I/O, a modal dialog, and emits run under the env presenter lock.
    This task also unblocks PYPOST-1724 (Jira "blocks" link).
  - Sources read:
    - Jira: PYPOST-1647 (In Progress, sprint 2133, 5 AC, 0 comments), PYPOST-1621 (To Do, no
      sprint), and a JQL of open issues naming the four classes.
    - Prior tasks: PYPOST-1616 `60-tech-debt.md:93` and `30-audit-report.md:337`; PYPOST-1723
      `20-architecture.md` (CH matrix, `:262`) and `60-tech-debt.md` TD-3.
    - Code at `87f3c970`: the four lock owners, `env_presenter_creation.py`, the process
      runner, `MCPServerManager.stop_server`, and the env update wiring.
    - Gate config: `function-complexity-caps.toml` and `FILE_CAPS`.
  - Lock inventory: L1 supervisor `_lock`, L2 registry `_reconfiguration_lock`, L3 presenter
    `_lifecycle_lock`, L4 gateway `_lifecycle_lock`. For each lock the inventory lists the
    guarded state, every acquisition `file:line`, and every blocking call or emit under it,
    marked in or out of scope.
  - Findings beyond Jira text:
    - (a) `_attempt_restart` start-failure path (`:1136`) runs reader stop and registry
      callbacks under L1. This is the only L1 → L2 nesting, an ABBA risk (FR-S6, in scope).
    - (b) Process `start` / `stop` / `remove` and `status_changed` emits also run under L2
      (in scope).
    - (c) `env_presenter_creation.py` holds L3 across a sync save (in scope).
    - (d) `process.start()`, `rss_sampler`, heartbeat `send` under L1, and gateway `teardown`
      `wait_idle` under L4, are out of scope, for Step 7.
  - Characterization: no PYPOST-1723 CH changes. Exitcode-after-kill (CH-23/24/26/31-33/44) is
    kept by FR-S3 / FR-S4 (kill phase first in the fan-out). The only allowed observable
    difference is cross-worker log interleaving in a tick with a kill, which no CH pins.
  - Complexity baseline (`make complexity-report`): `_monitor_loop` 340 / 65 / 10 = cap
    `65 / 10` (`:138`). It is the only touched function in the registry. No cap is raised; the
    cap is lowered if the measured value drops. 24 unregistered touched functions are listed
    with HEAD values, not to grow.
  - File cap: `env_presenter.py` 468 / 482 lines (14 headroom).
  - Ordering: PYPOST-1621 To Do, no commit, so this task lands first; 1621 must keep
    notify-after-release. PYPOST-1724 follows. PYPOST-1732 re-measures `stop` /
    `_reconfigure_process` afterwards.
  - Step 3 shape: red probe tests, one per in-scope row (another thread does a bounded
    `acquire` from inside a fake's blocking call or a slot). They are red at HEAD.
  - Q&A resolved by the executor: emits in scope; a second op waits, not rejects; no lost kill;
    creation module in scope; FR-S6 in scope; cap ratchet only.
  - Review: FAIL (3 gaps) → fixed by the executor:
    - (1) New FR-R2a: a same-thread nested call from an operation's own emit proceeds
      re-entrantly, as with today's RLock. Its end state equals the HEAD measurement.
    - (2) FR-R2 is limited to operations that hold L2 today. Thread mode adds no waiting beyond
      the FR-R3 claim. The unlocked `_set_status` callers are listed and stay unlocked (Step 7
      debt).
    - (3) FR-R5: callbacks never block the monitor or restart thread. With an operation in
      progress they are deferred and applied "as if delivered after the operation completes",
      with a bounded-return test.
  - Review: FAIL (3 registry gaps) → executor fix loop → re-review FAIL (FR-R2 callback
    exception; FR-R5 drain thread / timing / raise path) → fixed by orchestrator → PASS
- [x] **STEP 2: High-Level Architecture Design**
  - Artifact: `ai-tasks/PYPOST-1647/20-architecture.md`.
  - Lock hierarchy: registry gate → L2 → L1, and L3 → L4. No blocking call, callback or emit
    runs under L1-L4. Order of work: L1 → L3 / L4 → L2.
  - L1:
    - `_CondemnedProcesses` / `_ExitSlot` reap after release, including on a raise.
    - `_monitor_loop` widens to `with condemned, self._lock:` (scratch measure 59 / 8, from
      65 / 10).
    - FR-S6: `_spawn_restart_process`. No CH changes; CH → invariant map recorded.
  - L2: new `InstanceOperationGate`, a per-instance owner table on L2 with a Condition.
    - Same thread re-enters (FR-R2a).
    - `run_or_defer` for worker callbacks (FR-R5). The finishing owner drains on every exit
      path.
    - Claim helpers under L2 (FR-R3). Blocking calls and emits run after release (FR-R1, FR-R4).
  - L3 / L4:
    - `plan_save` / `execute_save`, with bodies moved to `env_presenter_lifecycle.py`
      (`env_presenter.py` about 400 / 482 lines).
    - The gateway finish is split into detach → wait without the lock → claim pending, with a
      `_finishing` flag.
  - Step 3 plan: 23 cases in 3 files. 19 are red at HEAD (probes S1-S5, R1-R8, E1-E4, G1-G2).
    4 are green guards (R9-R11, E5).
  - Review: FAIL (8 gaps) → fixed by the executor:
    - New registry methods are registered with `# Target: PYPOST-1647.`. Added to the NFR-2
      table: reconcile-complexity, `check_function_complexity` and lifecycle-observability.
    - The drain keeps depth ≥ 1; only an outermost exit with an empty batch drops the owner
      (R12).
    - The three registry slots are listed. For K5 (daemon `_fail` → `stop_all`), `stop_all`
      stops caller-owned instances inline (R13).
    - R7 now asserts a bounded return; S5 uses an `entered` handshake.
    - `_SavePlan` deep-copies; K7 records the GUI-thread ordering invariant.
    - G3 covers the FR-E4 gap, coalescing to one worker.
    - LOC aligned to 324; `__exit__` returns `None`; `operation()` asserts L2 is not held.
    - Step 3 plan is now 26 cases: 22 red (S1-S5, R1-R8, R12, R13, E1-E4, G1-G3) and 4 green
      guards.
  - Risks K1-K6 and the rejected alternatives are recorded.
  - Review: FAIL (8 gaps) → executor fix loop → re-review FAIL (inline `stop_all` order vs
    pool / timeout / error capture; own-emit FR-R4 change, R13 two variants) → fixed by
    orchestrator (FR-R4 exception recorded in `10-requirements.md`) → PASS
- [x] **STEP 3: Failing Repro Test**
  - Artifact: `ai-tasks/PYPOST-1647/25-failing-repro.md` (case map, HEAD failures, FR-R2a
    measured values, deviations).
  - Supervisor (L1): `tests/test_mcp_supervisor_lock_discipline.py`, S1-S5, 6 items, all red.
  - Registry (L2): `tests/test_mcp_registry_lock_discipline.py`, R1-R13 with R13 (a) / (b).
    23 items: 20 red; R9, R10, R11 are green guards.
  - Presenter / gateway (L3 / L4): `tests/test_env_presenter_lock_discipline.py`, E1-E5 and
    G1-G3. 17 items after the fix loop, which added a G2 pending-load variant: 16 red; E5
    is a green guard.
  - Red reason: the probe's bounded acquire failed (`held_at` lists the sites), a bounded
    return expired, or G3 started two workers. Each file ran 3 times with an identical
    partition. `test_mcp_monitor_loop_characterization.py` is green. `make lint` passes. No
    production change.
  - FR-R2a measured at HEAD and pinned in `R10_HEAD_JOURNAL`: `starting`, nested stop,
    `stopped`, `runner.start`, `running`. End state is `running`.
  - Deviation: registry slots connect with `Qt.DirectConnection`, because PySide queues
    plain-callable slots emitted off the GUI thread. This is a K5 note for Step 4.
  - Review: FAIL (4 gaps) → fixed by the executor:
    - S5 race: the holder now waits 0.5 s.
    - Outcome asserts added to E1-E4, R2 and R3.
    - `20-architecture.md` Qt research bullet, K1 and K5 amended.
    - Optional G2 load variant added.
    - Each file was re-run 3 times with an identical partition and identical failure
      reasons.
  - Review: FAIL (4 gaps: S5 racy reason; E1-E4 / R2 / R3 outcome asserts; architecture Qt
    slot-threading amendment) → executor fix loop → orchestrator re-ran: 42 red / 4 green
    → PASS
- [x] **STEP 4: Development**
  - Artifact: `ai-tasks/PYPOST-1647/30-development.md` (per-lock changes, complexity table,
    gate results, deviations).
  - [x] L1: `_CondemnedProcesses` / `_ExitSlot` / `_escalate_kill` reap after release, including
    on a raise. FR-S6 `_spawn_restart_process`. `_monitor_loop` cap lowered from 65 / 10 to
    59 / 8, and the 5 new helpers are registered. S1-S5 and the characterization suite are
    green.
  - [x] L3 / L4:
    - `plan_save` / `execute_save` with deep-copied plans.
    - Load, update and storage-callback bodies moved to `env_presenter_lifecycle.py`
      (`env_presenter.py` is 406 / 482 lines).
    - Creation claims once.
    - Gateway: detach → wait without the lock → claim, with `_finishing`.
    - E1-E5 and G1-G3 are green.
  - [x] L2:
    - New `pypost/core/mcp_instance_operations.py` `InstanceOperationGate`: re-entrant,
      `run_or_defer`, drain at depth 1.
    - The registry gates its operations and acts after release.
    - `stop_all` handles K5 inline.
    - 13 helpers are registered.
    - R1-R13 are green.
  - [x] Gates: lint, typecheck, check-baseline-metrics and check-complexity (91 / 0) pass. Each
    Step 3 file passed 3 of 3 runs.
  - [x] Full `make test`:
    - Run 1 found a new heartbeat-watchdog failure: a reader saw `failed` before the deferred
      reap.
    - Fixed with the `reaped` event and `_read_reaped` (deviation 8 in `30-development.md`).
    - Run 2: 10 failures, all in the baseline; none new.
  - Review: FAIL (4 gaps) → fix loop 1 by the executor:
    - (1) Registry liveness reads now run with L2 released. New test: R14 `[start]` /
      `[reconfigure]`.
    - (2) `_reap_condemned` contains a per-entry fault, and `__exit__` releases every reader
      in a `finally`. New test: S6.
    - (3) Deviation 8 now records its rationale and rejected alternatives.
    - (4) The garbled toml comments are fixed. `_active_process_runner` cap lowered from 4 / 2
      to 4 / 1; `_reap_condemned` registered (92 / 0).
    - Optional fix: gateway `wait_idle` polls every 10 ms instead of spinning.
    - Recorded for Step 7: `clear` / `restore_snapshot` read under L2, and one unexplained
      autorestart operator-stop failure under load (not reproduced in 3 re-runs).
  - Re-review: FAIL (2 gaps) → fix loop 2 by the executor:
    - CI log allowlist: 5 rules added; `baseline_error_count` raised from 231 to 249 (18
      measured).
    - Guardrail pin updated.
    - Step 7 row extended with the ungated `_runners.clear()` window.
  - Review: FAIL (4 gaps: liveness read under L2; reap failure could hang readers; deviation 8
    rationale; toml comments) → fix loop 1 → re-review FAIL (12 un-allowlisted ERROR lines;
    `clear` / `restore_snapshot` window) → fix loop 2 → orchestrator re-ran guardrail + 3 suites
    green → PASS
- [x] **STEP 5: Code Cleanup**
  - Artifact: `ai-tasks/PYPOST-1647/40-code-cleanup.md`.
  - Docstrings added or corrected: gate `_Owner` / `_apply` and the logger rationale;
    registry `_forget_instance`; the 3 gateway finish helpers; lifecycle save / select
    helpers; test module docstrings now name S6 and R14.
  - Dead code: `execute_save` no longer returns its always-`True` value; the
    `validation_logger` alias is removed; the `_set_event` forward-reference lambda is
    dropped.
  - No behaviour or assertion change. No registered CC / ND changed (92 / 0).
  - Gates: `make lint` and `make typecheck` (175, none new) pass. The Step 3 files, the
    characterization suite, registry, guardrail and env / gateway suites are green. Only the
    known FT-6 `:896` fails.
  - Review: PASS (combined Steps 5-6 review)
- [x] **STEP 6: Observability**
  - Artifact: `ai-tasks/PYPOST-1647/50-observability.md`: an event inventory with level,
    logger, fields and secret safety.
  - Added 2 DEBUG lines to the gate, both logged with L2 released:
    `mcp_registry_worker_event_deferred` and `mcp_registry_deferred_worker_events_applied`.
    The gate wait and the reap wait get no log; the reason is recorded. No metric change.
  - New test `test_gate_defers_logs_and_contains_effect_error` covers the deferral logs,
    arrival order and the `deferred_worker_event_error` containment.
  - Allowlist: new rule `mcp_registry_deferred_worker_event_error`; baseline 249 → 250; the
    guardrail pin is updated.
  - Review: PASS (combined Steps 5-6 review; deferred-effect containment verified;
    `mcp_registry_unexpected_child_exit` thread note added by orchestrator)
- [x] **STEP 7: Technical Debt Analysis**
  - Artifact: `ai-tasks/PYPOST-1647/60-tech-debt.md` (TD-1..TD-20; 0 BLOCKER).
  - Jira reads only: 1553, 1382, 1621, 1626, 1639, 1655, 1662, 1682, 1684, 1690, 1724, 1732,
    1735, 1736 (owners verified against description / AC).
  - Debt issues created by the orchestrator: PYPOST-1737 (FU-1, worker-map pruning + gate unit
    tests, Medium, 3 SP), PYPOST-1738 (FU-2, clear / restore gating, Medium, 5 SP),
    PYPOST-1739 (FU-3, spawn outside L1, Medium, 8 SP), PYPOST-1740 (FU-4, guarded `_statuses`
    writes, Low, 5 SP). TD-7 (gate `BaseException` drain) fixed in-task with test R15.
  - Review: FAIL (gate `BaseException` owner leak is a regression of this task → fix
    in-task; TD-5 / TD-6 relabelled) → executor fix + R15 → orchestrator verified → PASS
- [x] **STEP 8: Dev Docs**
  - Artifact: `ai-tasks/PYPOST-1647/70-dev-docs.md` (file table, validation, checklist).
  - New `doc/dev/lock_discipline.md`, linked from `doc/dev/README.md`: lock order gate → L2 →
    L1 and L3 → L4; per-lock allowed work; gate re-entry, deferral, drain and `BaseException`
    release; deferred kills and the `_read_reaped` rule; `stop_all` K5 (FR-R4 exception);
    plan / execute save with the GUI-thread invariant (TD-12) and the K3 gap (TD-11); gateway
    finish without L4; follow-ups PYPOST-1737..1740.
  - Updated: `mcp_process_isolation.md` (reconfiguration serialization, supervisor bullet,
    watchdog escalation, characterization suite passes unchanged, `59 / 8`),
    `mcp_server_registry.md` (gate, `stop_all` K5), `mcp_concurrent_multiserver.md` and
    `collection_scoped_variables.md` (RLock text), `environment_storage_async.md`,
    `presenter_teardown.md`, `function_complexity_gate.md` (92 entries, owner rows),
    `maintainability_audit.md` (TD-2 Done, PYPOST-1724 unblocked, `stop` / `_reconfigure_process`
    re-measured).
  - Verified unchanged: dated audit snapshots; `test_log_guardrails.md` `165` is illustrative.
  - Gates: `make lint`, `make check-complexity` (92 / 0), `make verify-ai-tasks` pass.
  - Review: FAIL (3 gaps: thread-mode gate overclaim in two docs; E5 label) → fixed by
    orchestrator → PASS
- [x] **COMMIT: Commit Changes**
  - `make check`: lint OK, complexity 92 / 0 violations, test 511 passed / 11 failed: 10
    baseline files plus `test_mcp_process_reconfigure_repro.py` (`running_pair` port rebind at
    `:101` under load; same assertion failed during PYPOST-1723 with no production change;
    3 / 3 green alone; reported on PYPOST-1636).

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1647/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1647/20-architecture.md`

### STEP 3: Failing Repro

- Automated red lock-probe test(s) under `tests/`

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1647/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1647/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1647/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
