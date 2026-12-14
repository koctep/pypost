# PYPOST-1647: Dev Docs

## Updates

PYPOST-1647 applies snapshot-then-act to four locks (L1 supervisor `_lock`, L2 registry
`_reconfiguration_lock` plus the new per-instance `InstanceOperationGate`, L3 presenter and L4
gateway `_lifecycle_lock`). The docs described the old behaviour: start / stop / reconfigure
"serialized by the registry lifecycle lock", an RLock that guards whole operations, and a
gateway finish that waits under its lock. Step 8 adds one central doc and points the existing
docs at it instead of duplicating the rules (20-architecture.md § "Steps 4-8", row 8; TD-11 /
TD-12 in `60-tech-debt.md`).

| File | Change | Why |
| --- | --- | --- |
| `doc/dev/lock_discipline.md` | **New**: lock inventory L1-L4 + gate; order gate → L2 → L1 and L3 → L4; allowed / not-allowed table per lock; deferred kills (`_CondemnedProcesses`, `_ExitSlot`, fan-out order, reap fault containment, FR-S6); `_read_reaped` rule (readers wait; never on the monitor thread between `add` and `__exit__`, never under L2); gate (same-thread re-entry, `run_or_defer`, drain by the finishing thread at depth 1, `BaseException` release); `stop_all` K5 inline stop as the deliberate FR-R4 exception (R13); `plan_save` / `execute_save` with deep copies and the GUI-thread invariant (K7 / TD-12); accepted K3 gap (TD-11); gateway finish without L4; rules for new code; troubleshooting; tests S1-S6 / R1-R15 / E1-E5 / G1-G3; follow-ups PYPOST-1737..1740 | AC: describe the new behaviour; one place to link |
| `doc/dev/README.md` (§ Setup and architecture) | **Added** index entry after the Zombie Thread Registry | Discoverability |
| `doc/dev/mcp_process_isolation.md` (§ Live process reconfiguration) | **Updated**: serialization by the per-instance gate, L2 only for claims, deferred worker notifications | Old text named the registry lock |
| same (§ `McpProcessSupervisor`, § Watchdog timeout escalation) | **Added** lock-discipline bullet; escalation "decided under the lock, run after it" | Kills no longer run under `_lock` |
| same (§ Monitor loop characterization suite, § Related) | **Added**: suite passes unchanged; kills first in the fan-out, exitcode still after escalation; only cross-worker log interleaving differs; `59` / `8`; link | 30-development.md gate results |
| `doc/dev/mcp_server_registry.md` (§ PYPOST-1434 stop / `stop_all`) | **Added** gate paragraph and the `stop_all` caller-owned (K5) bullet | `stop_all` now stops owned ids inline |
| `doc/dev/mcp_concurrent_multiserver.md` (`:113`), `doc/dev/collection_scoped_variables.md` (`:725`) | **Updated** "Reentrancy Protection": RLock guards registry state only; operations serialized by the gate | Old text said the RLock synchronizes whole operations |
| `doc/dev/environment_storage_async.md` (§ Worker finish teardown, § `EnvPresenter` integration) | **Updated**: detach / wait without lock / claim with `_finishing`; `has_pending_work` and queueing in the gap; presenter plan / execute note | FR-E1, FR-E4 |
| `doc/dev/presenter_teardown.md` (§ Environment presenter and storage) | **Added**: admission + snapshot under the lock, I/O and emits after; K3 accepted gap | TD-11 |
| `doc/dev/function_complexity_gate.md` | **Updated**: summary examples `73` → `92` entries; `_monitor_loop` row (PYPOST-1724 unblocked, `65 / 10` → `59 / 8`); new owner rows for the 6 supervisor helpers (`Target: PYPOST-1724`) and 13 registry helpers (`Target: PYPOST-1647`) | `make check-complexity`: `92 entries checked, 0 violations` |
| `doc/dev/maintainability_audit.md` | **Updated**: `TD-2` Done (follow-ups PYPOST-1737..1740); PYPOST-1724 unblocked; `stop` `21 / 3` → `16 / 3`, `_reconfigure_process` `20 / 4` → `18 / 3` (PYPOST-1732 still owns them) | Measured by `make complexity-report` |
| `doc/dev/performance_audit.md` (`:178`, `:381-382`), `doc/dev/architecture_audit.md`, `doc/dev/observability_audit.md` | Verified, unchanged | Dated audit snapshots that name PYPOST-1647 as the owner, not current-value claims |
| `doc/dev/test_log_guardrails.md` (`:123`, `:133`) | Verified, unchanged | `165` is an illustrative YAML example; the real baseline (`250`) lives in `tests/expected_log_allowlist.yaml` |
| `doc/dev/zombie_thread_registry.md` | Verified, unchanged; linked from the new doc as the precedent | Same snapshot-then-act pattern |

Not edited: `pypost/`, `tests/`, `function-complexity-caps.toml`.

## Validation

Run from the repository root on 2026-12-14 after the doc edits.

| Command | Exit | Output |
| --- | ---: | --- |
| `make lint` | `0` | `Test lint OK (408 accepted legacy occurrences).`; flake8 clean; `Markdown lint OK (17 files checked).`; `Relative link check OK (19 files checked).` |
| `make check-complexity` | `0` | `check-complexity: 92 entries checked, 0 violations` |
| `make verify-ai-tasks` | `0` | `ai-tasks artifacts baseline OK (570 completed tasks; 2 grandfathered legacy gaps)` |

Added / changed non-table lines in `doc/dev/` were checked read-only: `0` over `100`
characters. Relative links in the changed docs resolve; new anchors were checked against the
headings of `lock_discipline.md`.

## Acceptance Checklist (Step 8)

- [x] Lock order, per-lock allowed / not-allowed work, gate semantics, deferred kills and
  `_read_reaped`, `stop_all` K5, save plan / execute with the GUI-thread invariant, gateway
  finish without the lock: `doc/dev/lock_discipline.md`.
- [x] TD-11 (K3) and TD-12 (K7) recorded next to `plan_save`.
- [x] Stale "registry lock serializes operations" text corrected in four docs.
- [x] Characterization suite: passes unchanged, recorded.
- [x] Complexity gate and maintainability audit reflect `59 / 8` and the new entries.
- [x] Lines within `100` characters outside tables; `make lint`, `make verify-ai-tasks` pass.

## Related Docs

- [doc/dev/lock_discipline.md](../../doc/dev/lock_discipline.md)
- [doc/dev/mcp_process_isolation.md](../../doc/dev/mcp_process_isolation.md)
- [doc/dev/mcp_server_registry.md](../../doc/dev/mcp_server_registry.md)
- [doc/dev/environment_storage_async.md](../../doc/dev/environment_storage_async.md)
- [doc/dev/function_complexity_gate.md](../../doc/dev/function_complexity_gate.md)
- [doc/dev/maintainability_audit.md](../../doc/dev/maintainability_audit.md)
- [60-tech-debt.md](60-tech-debt.md)
