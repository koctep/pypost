# Code Quality and Maintainability Audit

This document summarizes the PyPost code quality and maintainability audits: the current
**PYPOST-1616** re-audit (2026-12-06) and the prior **PYPOST-687** baseline (2026-06-12). It
complements [solid_audit.md](solid_audit.md) (SOLID and regression caps) and cross-references
[test_audit.md](test_audit.md) (suite health).

## Audit Reports

- **Current audit (PYPOST-1616):**
  [ai-tasks/PYPOST-1616/30-audit-report.md](../../ai-tasks/PYPOST-1616/30-audit-report.md)
  | **Follow-up debt:**
  [ai-tasks/PYPOST-1616/60-tech-debt.md](../../ai-tasks/PYPOST-1616/60-tech-debt.md)
- **Historical baseline (PYPOST-687):**
  [ai-tasks/PYPOST-687/30-audit-report.md](../../ai-tasks/PYPOST-687/30-audit-report.md)
  | **Follow-up debt:**
  [ai-tasks/PYPOST-687/60-tech-debt.md](../../ai-tasks/PYPOST-687/60-tech-debt.md)

**Current Date:** 2026-12-06 | **Scope:** Lint and test-lint baselines, `mypy` baseline debt,
module/function size and complexity, `FILE_CAPS` posture, duplication, dead code, exception
handling, thread-safety, cooperative cancellation, and Qt signal/slot lifecycle hygiene

## Executive Summary (PYPOST-1616)

Since PYPOST-687, `pypost/` grew from **141 to 333** Python modules (+136%) and from **~16,425 to
70,191** physical LOC (+327%). All four static Make gates pass, but the audit recorded **12
findings (0 P0, 4 P1, 5 P2, 3 P3)**, concentrated in production concurrency and Qt lifecycle
hygiene, intra-function complexity, and broad exception handling.

| Metric (2026-12-06) | Value |
| --- | --- |
| `pypost/` modules / physical LOC | 333 / 70,191 |
| `make lint` | **PASS** (`0` flake8 errors in `pypost/`; `408` frozen test-lint occurrences) |
| `make typecheck` | **PASS** (`175` frozen `mypy` errors: `23` core, `0` models, `152` ui) |
| `make check-baseline-metrics` | **PASS** (`0` violations; `15 / 18` `FILE_CAPS` under 10% headroom, `3` at 0%) |
| `make verify-ai-tasks` | **PASS** |
| Modules `>= 500` LOC / uncapped | 31 / 29 |
| Functions `>= 80` LOC | 84 (was 12) |
| Functions with McCabe `CC >= 20` | 32 |
| `except Exception` in `pypost/` | 204 (was 29; `1.77` → `2.91` per kLOC) |
| Bare `except:` | 0 |
| `from __future__ import annotations` | 320 / 333 (96.1%) |
| `QThread` subclasses using `CancellationToken` | 3 / 14 |
| `adaptive_thread_join` call sites | 4 |
| `Signal(object)` declarations | 55 / 161 (34.2%) |

**PYPOST-687 reconciliation:** of the 13 recommendations (`R-P1-001`–`R-P3-004`,
PYPOST-728–PYPOST-740), **7 are Resolved** and **6 are Partially Resolved** (`R-P2-002`
`tabs_presenter.py` size, `R-P2-003` fold scanners, `R-P2-004` broad catches, `R-P2-005` `mypy`,
`R-P2-007` `make lint` in CI, `R-P3-002` postponed annotations). None regressed outright; the
regressions are codebase-wide (function length and `except Exception` density).

## Key Findings & Follow-up Debt (PYPOST-1616)

All items below are open except `TD-2` (PYPOST-1647, Done: see
[Lock Discipline](lock_discipline.md)) and `TD-3` (PYPOST-1648, all eight children
`PYPOST-1717`–`PYPOST-1724` Done: see [Complexity Hotspots](#complexity-hotspots)).

| Debt | Jira | Priority | Findings | Scope |
| --- | --- | --- | --- | --- |
| `TD-1` | [PYPOST-1646](https://pypost.atlassian.net/browse/PYPOST-1646) | High | `F-P1-001`, `F-P1-004` | Unsafe `QThread` wrapper disposal and post-close callback races in UI owners; `HistoryPanel` / `HistoryManager` teardown fencing (`TD-1256-04`) |
| `TD-2` | [PYPOST-1647](https://pypost.atlassian.net/browse/PYPOST-1647) | High | `F-P1-002` | Process kills, sync I/O, and Qt `emit(...)` held under locks in `McpProcessSupervisor`, `MCPServerRegistry`, `EnvPresenter`. **Done**: snapshot-then-act ([Lock Discipline](lock_discipline.md)); follow-ups PYPOST-1737..PYPOST-1740 |
| `TD-3` | [PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648) | High | `F-P1-003` | Decompose extreme-complexity functions (`LibraryVariableResolver.resolve` `CC=79`, `_monitor_loop` `CC=65` / `ND=10`, `worker_main`). **Done**: all eight children (`PYPOST-1717`–`PYPOST-1724`, planned by [PYPOST-1672](https://pypost.atlassian.net/browse/PYPOST-1672)) completed; see [Complexity Hotspots](#complexity-hotspots) |
| `TD-4` | [PYPOST-1649](https://pypost.atlassian.net/browse/PYPOST-1649) | High | `F-P1-004` | Route timed-out joins through `adaptive_thread_join` / `ZombieThreadRegistry`; raise `CancellationToken` adoption |
| `TD-5` | [PYPOST-1650](https://pypost.atlassian.net/browse/PYPOST-1650) | Medium | `F-P2-001` | Burn down the `23` `pypost/core/` `mypy` errors; honest `\| None` returns in `tabs_presenter.py` |
| `TD-6` | [PYPOST-1651](https://pypost.atlassian.net/browse/PYPOST-1651) | Medium | `F-P2-001`, `F-P3-003` | Burn down the `152` `pypost/ui/` `mypy` errors; split or rename `mixins.py` |
| `TD-7` | [PYPOST-1652](https://pypost.atlassian.net/browse/PYPOST-1652) | Medium | `F-P2-002` | Restore `FILE_CAPS` headroom, cap five uncapped 500–999 LOC modules, parameter objects |
| `TD-8` | [PYPOST-1653](https://pypost.atlassian.net/browse/PYPOST-1653) | Medium | `F-P2-003` | Consolidate triplicated save orchestrators, tab close/rename, save shortcuts, fold-scanner loops |
| `TD-9` | [PYPOST-1654](https://pypost.atlassian.net/browse/PYPOST-1654) | Medium | `F-P2-004`, `F-P3-003` | Restore tracebacks on `22` broad-catch `logger.error` calls; log in `LibraryOperationWorker` |
| `TD-10` | [PYPOST-1655](https://pypost.atlassian.net/browse/PYPOST-1655) | Medium | `F-P2-004` | Narrow broad catches and centralize library messages. PYPOST-1759 moved all 24 sites to shared helpers. |
| `TD-11` | [PYPOST-1656](https://pypost.atlassian.net/browse/PYPOST-1656) | Medium | `F-P2-005` | Narrow `Signal(object)` payloads; explicit `.disconnect()` on short-lived disposal paths |
| `TD-12` | [PYPOST-1657](https://pypost.atlassian.net/browse/PYPOST-1657) | Low | `F-P3-001`, `F-P3-002` | Remove `197` LOC of dead legacy shims and `11` unused helpers; fix static-analysis doc and convention drift |

**Covered by existing tickets (no new issue):**
[PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626) (`MYPY_PATHS` onboarding of
`pypost/agent/`, `main.py`, `daemon.py`; splitting and capping the `>1,000` LOC modules),
[PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635) (CI parity for `lint-tests` and
`make typecheck`), and [PYPOST-1645](https://pypost.atlassian.net/browse/PYPOST-1645)
(high-signal `F811` / `F401` / `F841` test-lint burn-down). Log-severity policy is cross-referenced
to the sibling observability audit [PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617).

**Known doc drift:** [static_type_checking.md](static_type_checking.md) still cites `180` known
`mypy` errors; the live baseline is `175`. The fix is tracked in
[PYPOST-1657](https://pypost.atlassian.net/browse/PYPOST-1657) (`TD-12`). Treat `make typecheck`
output as authoritative.

## Concurrency and Qt Lifecycle Conventions

PYPOST-1616 added thread-safety, cooperative cancellation, and Qt signal/slot lifecycle hygiene as
audit pillars. The conventions already exist; adoption is incomplete. When adding or changing a
background worker or a lifecycle owner:

- **Joins:** use `adaptive_thread_join` and hand a timed-out worker to `ZombieThreadRegistry`
  instead of a raw bounded `.wait()` / `.join()`. See
  [zombie_thread_registry.md](zombie_thread_registry.md).
- **Cancellation:** check `CancellationToken` or `isInterruptionRequested()` in `QThread.run()`.
  Do not drop the last Python reference to a running `QThread`.
- **Teardown:** implement the idempotent `teardown(timeout_ms=...) -> TeardownResult` contract and
  guard late slots with `if self._teardown_started: return`. See
  [presenter_teardown.md](presenter_teardown.md).
- **Locks:** snapshot state under the lock, release it, then run process kills, joins, storage
  I/O, and Qt `emit(...)` outside the critical section (`ZombieThreadRegistry` pattern).
- **Signals and timers:** prefer concrete `Signal(...)` payload types over `object`; pass a
  receiver context to `QTimer.singleShot(...)` so Qt drops the callback if the receiver is gone.

Verified positive controls: `0` bare `except:`, `0` unreachable statements, `0` shadowed native
`finished` / `destroyed` signals, and `0` unbounded zero-argument `.wait()` / `.join()` calls in
`pypost/`. Known gaps are tracked in `TD-1`, `TD-2`, `TD-4`, and `TD-11` above.

## Historical Baseline (PYPOST-687, 2026-06-12)

| Metric | Value |
| --- | --- |
| `pypost/` modules | 141 |
| `pypost/` LOC | ~16,425 |
| `make lint` | **FAIL** (4 flake8 errors; fixed in PYPOST-729 / PYPOST-737) |
| SOLID cap check | **FAIL** (3 violations; fixed in PYPOST-728) |
| Functions ≥80 LOC | 12 |
| `except Exception` in `pypost/` | 29 |

Since PYPOST-40, **MainWindow shrank from 1,040 to 383 LOC** and presenters own most orchestration.
MetricsManager and `template_service` globals were replaced with injection. **Regressions:** caps
exceeded on `main_window` and `template_service`; lint no longer clean.

## Lint Hygiene

```bash
make lint        # test-lint baseline, flake8 on pypost/, user-doc lint and link checks
make typecheck   # mypy baseline gate on pypost/core, pypost/models, pypost/ui
```

`make lint` runs `lint-tests` first (`scripts/check_test_lint_baseline.py`, `408` frozen legacy
occurrences in `test-lint-baseline.json`), then `flake8 --jobs=1 pypost/`, then the user-doc
linters. As of PYPOST-1616 the `pypost/` flake8 run is clean.

Historical failures (2026-06-12 audit) — **all remediated in PYPOST-729**:

| File | Issue | Status |
| --- | --- | --- |
| `encryption_migration.py` | Unused variable `error_prefix` (F841) | **Done** — [PYPOST-737](https://pypost.atlassian.net/browse/PYPOST-737) |
| `qt/encryption_migration_worker.py` | Unused import `MigrationReport` (F401) | **Done** — [PYPOST-737](https://pypost.atlassian.net/browse/PYPOST-737) |
| `mixins.py` | Trailing blank line at EOF (W391) | **Done** — [PYPOST-729](https://pypost.atlassian.net/browse/PYPOST-729) |
| `request_editor.py` | Line too long (E501) | **Done** — [PYPOST-729](https://pypost.atlassian.net/browse/PYPOST-729) |

CI parity is only partial: `.github/workflows/test.yml` runs `flake8 pypost/` and the user-doc
linters directly ([PYPOST-736](https://pypost.atlassian.net/browse/PYPOST-736)), but it omits
`lint-tests` and has no standalone `make typecheck` step. Closing that gap is tracked in
[PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635).

## SOLID Regression Caps

```bash
make check-baseline-metrics   # scripts/audit_baseline_metrics.py --check
```

The PYPOST-687 cap failures (`main_window.py` 383/300, `MainWindow` class 343/260,
`template_service.py` 204/200) were resolved in PYPOST-728. On 2026-12-06 (PYPOST-1616) the gate
passes across all `18` `FILE_CAPS` entries plus the `MainWindow` class cap, but headroom is nearly
exhausted:

| Module | LOC | Cap | Headroom |
| --- | ---: | ---: | --- |
| `core/collection_item_dispatch.py` | 83 | 83 | **0%** |
| `core/qt/worker.py` | 180 | 180 | **0%** |
| `ui/presenters/collections_presenter.py` | 535 | 535 | **0%** |
| `core/template_service.py` | 264 | 265 | 0.4% |
| `core/mcp_server_impl.py` | 403 | 407 | 1.0% |
| `core/websocket_registry.py` | 129 | 131 | 1.5% |
| `ui/main_window.py` (`MainWindow` class) | 462 (414) | 477 (426) | 3.1% (2.8%) |
| `ui/presenters/tabs_presenter.py` | 1,080 | 1,165 | 7.3% |
| `core/qt/metrics.py` | 63 | 70 | 10.0% |

The full table is in
[§ 4.1 of the PYPOST-1616 report](../../ai-tasks/PYPOST-1616/30-audit-report.md). Of the `31`
modules at `>= 500` LOC, `29` are uncapped. Restoring headroom and capping five 500–999 LOC
modules is tracked in [PYPOST-1652](https://pypost.atlassian.net/browse/PYPOST-1652); splitting
and capping the `>1,000` LOC modules is tracked in
[PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626). On 2026-12-18,
[PYPOST-1751](https://pypost.atlassian.net/browse/PYPOST-1751) registered limits
for the five 500–999 LOC modules.

See [solid_audit.md](solid_audit.md) for cap refresh procedure.

### TD-7 delivery order

The [PYPOST-1674 plan](../../ai-tasks/PYPOST-1674/20-architecture.md) divides the work
into four [sprint issues](../../ai-tasks/PYPOST-1674/30-development.md). Start with
PYPOST-1748, which groups collection action dependencies into typed parameter objects.
Then remeasure the presenter for PYPOST-1749 and the import actions for PYPOST-1751.
PYPOST-1750 can migrate the MCP dialog and editor constructors independently.

Run `make check-baseline-metrics` against `FILE_CAPS` in
`scripts/audit_baseline_metrics.py`. No environment changes are required.
A passing check only establishes that monitored files fit their caps. For PYPOST-1749,
compare each of the six physical line counts with the plan's maximum of 90% of its
existing cap. If a file exceeds that target, extract a cohesive helper and remeasure.
For PYPOST-1751, set each of the five new caps to 110% of its current line count,
rounded up. Use fresh measurements whenever the audit snapshot differs from the code.

## Complexity Hotspots

Top function hotspots on 2026-12-06 (PYPOST-1616, McCabe `CC` and max nesting depth `ND`). The
table is the historical baseline; current values are in `function-complexity-caps.toml`:

| Function | LOC | `CC` | `ND` |
| --- | ---: | ---: | ---: |
| `core/variable_resolver.py` `LibraryVariableResolver.resolve` | 267 | 79 | 5 |
| `core/mcp_process_supervisor.py` `McpProcessSupervisor._monitor_loop` | 340 | 65 | 10 |
| `core/mcp_worker_process.py` `worker_main` | 209 | 45 | 5 |
| `ui/dialogs/mcp_servers_dialog.py` `_McpServerEditor.__init__` | 229 | 43 | 4 |
| `core/mcp_server_registry.py` `MCPServerRegistry.reconcile_references` | 169 | 40 | 4 |

These values are reproducible at `024814c4` with `make complexity-report MODULE=<path>`, and
`make check-complexity` keeps each registered function within its cap. See
[Function Complexity Gate](function_complexity_gate.md) for the counting rules, the registry,
and the ratchet policy.

Decomposition is tracked in [PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648). The
planning task [PYPOST-1672](https://pypost.atlassian.net/browse/PYPOST-1672) split the epic
into eight Debt children in sprint 2133 (`31` SP). All eight children (`PYPOST-1717` through
`PYPOST-1724`) are Done — all six extreme-complexity hotspots now measure below `CC < 15`,
`ND <= 3`. Scope, acceptance criteria, and dependencies are in the
[decomposition notes](../../ai-tasks/PYPOST-1648/decomposition-notes.md). Execution order:

1. [PYPOST-1717](https://pypost.atlassian.net/browse/PYPOST-1717): `make check-complexity` gate
   for `CC` / `ND`, first. In parallel,
   [PYPOST-1723](https://pypost.atlassian.net/browse/PYPOST-1723) adds characterization tests
   for `_monitor_loop` (tests only). Done: `tests/test_mcp_monitor_loop_characterization.py`
   (CH-01..CH-44) is in place before PYPOST-1647 starts; `_monitor_loop` stays `65` / `10`.
   Follow-ups: [PYPOST-1735](https://pypost.atlassian.net/browse/PYPOST-1735) (a raising check
   ends the monitor thread; pinned as a known defect) and
   [PYPOST-1736](https://pypost.atlassian.net/browse/PYPOST-1736) (autorestart `:766` flake
   under load).
2. One child per function, in this order:
   [PYPOST-1718](https://pypost.atlassian.net/browse/PYPOST-1718) `resolve` (Done: measured
   `CC 4` / `ND 1`, was `79` / `5`; its helpers are registered at `CC <= 11`, `ND <= 3`),
   [PYPOST-1719](https://pypost.atlassian.net/browse/PYPOST-1719) `_on_ssl_errors` (Done:
   measured `CC 2` / `ND 1`, was `19` / `6`; its eight module-level helpers are registered at
   `CC <= 6`, `ND <= 2`),
   [PYPOST-1720](https://pypost.atlassian.net/browse/PYPOST-1720) `worker_main` (Done: measured
   `CC 4` / `ND 2`, was `45` / `5`; `_WorkerSession`, its seven message handlers, and three
   module-level helpers are registered at `CC <= 6`, `ND <= 2`),
   [PYPOST-1721](https://pypost.atlassian.net/browse/PYPOST-1721) `reconcile_references` (Done:
   measured `CC 3` / `ND 2`, was `40` / `4`; its nine per-kind and shared helpers are
   registered at `CC <= 8`, `ND <= 1`),
   [PYPOST-1722](https://pypost.atlassian.net/browse/PYPOST-1722) `_McpServerEditor.__init__`
   (Done: measured `CC 1` / `ND 0`, was `43` / `4`; its 17 section-builder helpers are
   registered at `CC <= 7`, `ND <= 2`).
3. [PYPOST-1724](https://pypost.atlassian.net/browse/PYPOST-1724): `_monitor_loop`
   decomposition (Done: measured `CC 2` / `ND 1`, was `59` / `8` after
   [PYPOST-1647](https://pypost.atlassian.net/browse/PYPOST-1647) and `65` / `10` in the audit;
   `_MonitorTick` is the per-tick dataclass accumulator, and the 19 private per-check and
   fan-out helpers are registered at `CC <= 8`, `ND <= 3`, alongside the six PYPOST-1647
   deferred-kill helpers `_escalate_kill`, `_CondemnedProcesses.*`, and `_reap_condemned`).

`LibraryVariableResolver.resolve_detailed_variables` (`CC 15` / `ND 3`) is not registered yet;
[PYPOST-1728](https://pypost.atlassian.net/browse/PYPOST-1728) tracks it. Four other
`MCPServerRegistry` methods are over the cap and not registered yet: `stop` (`16` / `3`, was
`21` / `3` before PYPOST-1647), `refresh_collection` (`18` / `4`), `_reconfigure_process`
(`18` / `3`, was `20` / `4`), and
`_validate_replacement_references` (`13` / `4`);
[PYPOST-1732](https://pypost.atlassian.net/browse/PYPOST-1732) tracks them. In
`mcp_servers_dialog.py`, seven other `_McpServerEditor` methods are over the cap and not
registered yet (`_on_configure_variables_clicked` `28` / `3` .. `_on_library_profile_changed`
`9` / `4`); [PYPOST-1734](https://pypost.atlassian.net/browse/PYPOST-1734) tracks them.
`McpServersDialog._builtin_collection_description` (`6` / `4`) and
`_library_collection_description` (`12` / `4`) are over the `ND` cap;
[PYPOST-1733](https://pypost.atlassian.net/browse/PYPOST-1733) tracks them. In
`mcp_process_supervisor.py`, five other functions are over the cap and not registered yet:
`_attempt_restart` (`23` / `3`), `_apply_ipc_message` (`22` / `3`), `stop_worker` (`18` / `3`),
`_check_admission` (`14` / `4`), and `get_process_rss_mb` (`5` / `5`);
[PYPOST-1741](https://pypost.atlassian.net/browse/PYPOST-1741) tracks them.

The PYPOST-687 hotspot `_rewrite_environments` (225 LOC) was split into helpers in PYPOST-730 and is
now 81 LOC.

PYPOST-687 hotspots (2026-06-12), kept for reference:

| File / function | LOC | Notes |
| --- | ---: | --- |
| `tabs_presenter.py` | 715 | Tab/send/save orchestration (1,080 LOC on 2026-12-06) |
| `encryption_migration.py` | 656 | Migration orchestration (752 LOC on 2026-12-06) |
| `_rewrite_environments` | 225 | Single longest function (split in PYPOST-730) |
| `request_service._execute_http_with_retry` | 145 | HTTP retry loop |

`metrics_registry._init_metrics` was split into domain helpers (`_init_gui_metrics`,
`_init_http_metrics`, `_init_mcp_metrics`, `_init_encryption_metrics`) in PYPOST-746.

`settings_dialog.py` improved from 423 to **188 LOC** via settings section widgets (PYPOST-374
follow-up).

## Error Handling

PyPost uses three intentional patterns for failure paths. Pick one based on whether the user
must act, whether the failure is user-initiated, and whether the code path is an optional
probe. Full naming rules for log lines are in [logging.md](logging.md).

### Layer rules

| Layer | Responsibility |
| --- | --- |
| `models/` | Raise typed errors (`ExecutionError`, `EnvironmentEncryptionError`, …); no logging |
| `core/` | Catch, log, return safe defaults or propagate; **never** show Qt dialogs |
| `core/qt/` | Workers emit failure signals; log on worker-side errors |
| `ui/` | Presenters choose log-only vs log+dialog; call `collection_item_dialogs` helpers |

**No bare `except:`** anywhere in `pypost/`. Prefer typed exceptions. For each required
`except Exception`, explain why in a preceding `# Last-resort boundary:` comment.
Re-raise or log the traceback. When messages or source lines could reveal secrets,
use [`safe_traceback(exc)`](logging.md#secret-safe-tracebacks) with a fixed event name.
Use `logger.exception` only when the full traceback is safe.

### Pattern 1 — Log-only

**When:** Background or automatic work failed, but the app can continue with a safe default and
the user does not need a blocking modal.

**Do:**

- Log at `error` or `warning` with a stable event name and `key=value` context (see
  [logging.md](logging.md)).
- Apply a degraded but usable UI state (empty list, skip metric, status-bar hint).
- Do **not** open `QMessageBox`.

**Examples:**

| Module | Behavior |
| --- | --- |
| `EnvPresenter._on_storage_load_failed` | `storage_load_failed` log → empty environment list |
| `CollectionsAsyncLoader` | `collection_storage_async_load_failed` log → presenter handles empty state |
| `TabsPresenter._handle_copy_curl_request` | `copy_curl_failed` log → status bar message (non-modal) |
| `storage.py` corrupt file read | `logger.warning` → skip file, continue loading others |

Persistence file-level vs per-record behavior is documented in
[environment_encryption_at_rest.md](environment_encryption_at_rest.md).

### Pattern 2 — Log + dialog

**When:** The user initiated an action (save, rename, send, delete) and must know it failed, or
must confirm a destructive step.

**Do:**

1. Log the failure with context, following the traceback rules above.
2. Show a dialog via `pypost/ui/collection_item_dialogs.py`. Library dialogs now
   delegate all messages and confirmations to [shared helpers](library_manager_ui.md#library-message-helpers).
3. Keep dialog **titles and bodies** in helpers or `environment_messages.py`; presenters pass
   domain facts only.

**Examples:**

| Module | Log event | Dialog helper |
| --- | --- | --- |
| `CollectionTreeActions` rename/delete | `collection_item_rename_failed`, … | `show_rename_failure`, `show_delete_failure` |
| `EnvPresenter._on_storage_save_failed` | `storage_save_failed` | `show_env_save_failed` |
| `TabsPresenterWorker._on_request_error` | `request_error` | `show_request_error`, `show_request_failed_error` |
| `McpControlsPresenter` MCP start | `mcp_server_start_failed_ui` | `show_mcp_server_start_failed` |

Helper catalog: [collection_tree_actions.md](collection_tree_actions.md#collection_item_dialogs).
Structured HTTP/MCP failures use `ExecutionError` / `ErrorCategory` from `models/errors.py` —
see [request_execution.md](request_execution.md).

**Cancelled requests** are not errors: log at `info` (`request_cancelled`) and return without a
dialog.

### Pattern 3 — Silent pass

**When:** Failure is expected on an optional probe, cleanup path, or parse fallback; surfacing
an error would be noise.

**Do:**

- Use a **narrow** exception type (`json.JSONDecodeError`, `ImportError`, `OSError` on close).
- Prefer `pass` or return `None` / default; optional `logger.debug` when diagnostics help.
- Add a one-line comment if the intent is non-obvious.

**Examples:**

| Module | Reason |
| --- | --- |
| `RequestService._execute_mcp` | Body may not be JSON; non-dict body falls through to `list_tools` |
| `AlertManager.close` | Handler `close()` may raise `OSError` during teardown |
| `key_sources/keyring.py` | Keyring unavailable or lookup failed → try next source |
| `bind_address_validation.py` | Optional address probe |

Do **not** use silent pass for persistence, encryption, or user data mutations — those belong in
log-only or log+dialog.

### Decision checklist

1. Did the user click something that should succeed or fail visibly? → **Log + dialog**
2. Is this background load/save/sync where a modal would interrupt workflow? → **Log-only**
   (+ safe default UI)
3. Is this probing optional input shape or tearing down resources? → **Silent pass**
   (typed catch, no user message)
4. Can you catch a **specific** exception instead of `Exception`? → Do so (R-P2-004)

### Inventory (2026-06-12 audit)

- **~29 `except Exception`** — mostly storage, alerts, I/O; narrowing tracked in
  [PYPOST-733](https://pypost.atlassian.net/browse/PYPOST-733) and R-P2-004
- **PYPOST-733** narrowed persistence handlers in `storage.py` and `alert_manager.py`; one
  intentional last-resort `except Exception` remains in `deserialize_environment_records`
- **~37 modules** log errors; **~20 QMessageBox** call sites centralized in
  `collection_item_dialogs.py` (PYPOST-539)

### Inventory (2026-12-06 re-audit, PYPOST-1616)

- **204 `except Exception`** plus `4` `except BaseException` across `490` handlers (`2.91` per
  kLOC, up from `1.77`). The original PYPOST-733 targets stayed clean; the growth is in newer
  subsystems (`mcp_process_supervisor.py` `20`, `library_presenter.py` `17`,
  `mcp_persistence_transaction.py` `13`, `mcp_server_registry.py` `12`). Narrowing is tracked in
  [PYPOST-1655](https://pypost.atlassian.net/browse/PYPOST-1655).
- **22 broad catches log with `logger.error` but no `exc_info=True`**, so the traceback is lost,
  and `LibraryOperationWorker.run()` emits `operation_failed` without logging. Both are tracked in
  [PYPOST-1654](https://pypost.atlassian.net/browse/PYPOST-1654). Follow the layer rules
  above when restoring tracebacks.
- The December audit counted 80 direct `QMessageBox` calls, including 53 in
  `collection_item_dialogs.py` and 24 in `library_dialogs.py`. See the current count below.
- Layer rules hold for `models/` (no broad catches, no logging) and `core/` (no Qt dialogs).

Convention documented in **PYPOST-739** (R-P3-003).

### Message box inventory after PYPOST-1759

There are **65 direct `QMessageBox` calls** in `pypost/`, counting constructors and
static message calls. The shared `collection_item_dialogs.py` owns 62,
`mcp_servers_dialog.py` has two and `environment_variables_widget.py` has one.
`library_dialogs.py` has zero. Nine shared call sites serve the 24 original messages.
The [library guide](library_manager_ui.md#library-message-helpers) describes the
compatibility tests and confirmation defaults.

### TD-10 delivery order

The [PYPOST-1675 plan](../../ai-tasks/PYPOST-1675/20-architecture.md) divides the work on broad
catches and library dialogs into four [sprint issues](../../ai-tasks/PYPOST-1675/30-development.md):

1. PYPOST-1756 (persistence transaction) comes first. It also adds a traceback helper that leaves
   out the exception message, and the test that limits `except Exception` in `pypost/`.
2. PYPOST-1757 (supervisor, WebSocket transport) and PYPOST-1758 (registry, library presenter,
   library file readers) use both. They can follow in either order.
3. PYPOST-1759 moved library message boxes to shared helpers independently.

On 2026-12-18 `pypost/` had 205 `except Exception` handlers against the limit of 204. The expected
count after all four issues is 187. In the modules of PYPOST-1756, PYPOST-1757 and PYPOST-1758, a
handler that stays broad needs a comment that starts with `Last-resort boundary:` and must log a
traceback or re-raise. PYPOST-1759 does not change the handlers in `library_dialogs.py`; their
logging belongs to PYPOST-1654.

## PYPOST-40 Alignment

| Theme | Status |
| --- | --- |
| MainWindow decomposition | Done — cap breach resolved in PYPOST-728 (462 / 477 LOC on 2026-12-06) |
| Metrics / template injection | Resolved |
| RequestService injection | Partial — documented in [testability.md](testability.md) |
| Fold scanner duplication | Partial — shared `scan_utils.py` extracted (PYPOST-732); JSON/XML `_scan_regions` loops remain ([PYPOST-1653](https://pypost.atlassian.net/browse/PYPOST-1653)) |

## Follow-up Work

- **PYPOST-1616 (current):** `12` Debt issues
  [PYPOST-1646](https://pypost.atlassian.net/browse/PYPOST-1646)–[PYPOST-1657](https://pypost.atlassian.net/browse/PYPOST-1657)
  (`4` High, `7` Medium, `1` Low), listed in
  [Key Findings & Follow-up Debt](#key-findings--follow-up-debt-pypost-1616) and in
  [ai-tasks/PYPOST-1616/60-tech-debt.md](../../ai-tasks/PYPOST-1616/60-tech-debt.md).
- **PYPOST-687 (baseline):** prioritized remediation (2 P1, 7 P2, 4 P3) in
  [ai-tasks/PYPOST-687/60-tech-debt.md](../../ai-tasks/PYPOST-687/60-tech-debt.md), tracked as
  PYPOST-728–PYPOST-740. PYPOST-1616 found 7 of the 13 recommendations resolved and 6 partially
  resolved.

## Related Audits

Sibling Code Audit summaries — hub:
[documentation_audit.md § Code Audit Hub](documentation_audit.md#code-audit-hub).

- [Architecture and Package Boundary Audit (PYPOST-684 / PYPOST-1613)](architecture_audit.md)
- [Security and Secrets Handling Audit (PYPOST-685 / PYPOST-1614)](security_audit.md)
- [Test Coverage and Quality Audit (PYPOST-686 / PYPOST-1615)](test_audit.md)
- [Observability and Logging Audit (PYPOST-688)](observability_audit.md)
- [Performance and Scalability Audit (PYPOST-689)](performance_audit.md)
- [Documentation and ADR Alignment Audit (PYPOST-690)](documentation_audit.md)
- [Dependencies and Supply Chain Audit (PYPOST-691)](dependencies_audit.md)
