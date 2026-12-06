# Architecture and Package Boundary Audit

This document summarizes the PyPost architecture and package boundary audits: the current
**PYPOST-1613** audit (2026-12-06) and the prior **PYPOST-684** baseline (2026-06-12).
The audit verifies layer separation, dependency direction, service/protocol ownership,
presentation boundaries, and headless/MCP/agent runtime isolation across `main.py`, `daemon.py`,
`pypost/core/`, `pypost/core/qt/`, `pypost/models/`, `pypost/ui/`, `pypost/agent/`, and
`pypost/fixtures/`. It complements the SOLID audit in [solid_audit.md](solid_audit.md) (PYPOST-40).

## Audit Reports

- **Current audit (PYPOST-1613):**
  [ai-tasks/PYPOST-1613/30-audit-report.md](../../ai-tasks/PYPOST-1613/30-audit-report.md)
  | **Follow-up debt:**
  [ai-tasks/PYPOST-1613/60-tech-debt.md](../../ai-tasks/PYPOST-1613/60-tech-debt.md)
- **Historical baseline (PYPOST-684):**
  [ai-tasks/PYPOST-684/30-audit-report.md](../../ai-tasks/PYPOST-684/30-audit-report.md)
  | **Follow-up debt:**
  [ai-tasks/PYPOST-684/60-tech-debt.md](../../ai-tasks/PYPOST-684/60-tech-debt.md)

**Current Date:** 2026-12-06 | **Scope:** 333 Python modules across `pypost/` (+192 / +136% vs 141
modules in PYPOST-684 on 2026-06-12)

## Executive Summary (PYPOST-1613)

PyPost has grown from **141** Python modules in June 2026 (`PYPOST-684`) to **333** modules
(**+136%**), adding headless daemon execution (`pypost/daemon.py`), an agent automation harness
(`pypost/agent/`), Git-backed collection libraries (`LibraryManagerService`, `GitLibraryService`),
a WebSocket client and probe stack, and multi-server process-isolated MCP supervision
(`MCPServerRegistry`, `McpProcessSupervisor`).

**Overall Architectural Verdict:** **Structurally sound at the entry-point and data boundaries,
with targeted boundary erosion in MCP registry Qt coupling, library protocol wiring, UI
dialog/widget separation, and unmonitored module growth.**

- **Zero P0 (Critical) findings:** `pypost.daemon` imports cleanly without initializing
  `PySide6.QtWidgets`, `PySide6.QtGui`, `pypost.ui`, `pypost.agent`, or `pypost.main`. All prior
  `core → ui` runtime inversions (`StyleManager`, `request_sync`) remain resolved (`0` `core → ui`
  edges exist), and `pypost/fixtures/` has `0` production imports.
- **Four P1 (High) findings (`F-P1-001`–`F-P1-004`):**
  1. `pypost/core/mcp_server_registry.py` and `pypost/core/mcp_server_runner.py` re-introduced
     top-level `PySide6.QtCore` and `core.qt` imports into non-`qt/` `pypost/core/`.
  2. `pypost/core/websocket_mcp_tools.py` lazily imports `PySide6.QtCore` and
     `core.qt.websocket_probe_runner` and pumps `QCoreApplication.processEvents()`, pulling Qt into
     an ostensibly Qt-free core module and `mcp_worker_process` child workers.
  3. `LibraryManagerProtocol` is bypassed by concrete `LibraryManagerService` /
     `GitLibraryService` coupling and duplicate unshared instantiations across `MainWindow`,
     `McpServerSettingsController`, `CollectionImportActions`, and `LibraryPresenter`.
  4. Multiple UI dialogs and widgets (`LibraryManagerDialog`, `McpServersDialog`,
     `EncryptionMigrationSection`, `EnvironmentListWidget`, `HistoryPanel`, `McpClientTab`,
     `WebSocketTab`) construct presenters, import presenter helpers, or embed business/persistence
     orchestration.
- **Six P2 (Medium) & Three P3 (Low) findings (`F-P2-001`–`F-P2-006`, `F-P3-001`–`F-P3-003`):**
  2 top-level and 6 runtime circular import SCCs, partial composition-root leaks (`MainWindow`,
  `DaemonRuntime`), `MetricsTrackerProtocol` optional-guard regressions in `WebSocketPresenter` and
  `MCPServerRegistry`, 17 unmonitored modules above 700 LOC (led by `mcp_server_registry.py` at
  1,714 LOC and `library_presenter.py` at 1,708 LOC), ADR and `doc/dev/` drift, and 3 UI
  subpackages omitted from `[tool.setuptools] packages` in `pyproject.toml`.

## Current Module Inventory & Quality Gates

### Module Inventory Delta (`PYPOST-684` → `PYPOST-1613`)

| Subsystem / Layer | PYPOST-684 (2026-06) | PYPOST-1613 (2026-12) | Delta | Notes |
| --- | ---: | ---: | ---: | --- |
| Root (`main.py`, `daemon.py`, `__init__.py`, `__main__.py`, `version.py`) | 2 | 5 | +3 | Added `daemon.py`, `__main__.py` |
| `pypost/core/` (non-`qt/`) | 68 *(combined)* | 136 | — | Includes 10 `core/key_sources/` modules |
| `pypost/core/qt/` | — *(not split)* | 22 | — | Total `core/`: **158** (+90 vs 68) |
| `pypost/models/` | 6 | 12 | +6 | Library, WebSocket, MCP client models |
| `pypost/ui/` | 61 | 142 | +81 | `widgets/` 66, `presenters/` 31, `dialogs/` 11, root 17, `delegates/` 5, `styles/` 3, `models/` 3, `workers/` 3, `views/` 2, `theme/` 1 |
| `pypost/agent/` | 0 | 11 | +11 | Lifecycle, attach IPC, UI actions MCP sidecar |
| `pypost/fixtures/` | 1 | 5 | +4 | Test-only fixtures (`utils/` 3 → 0 removed) |
| **Total** | **141** | **333** | **+192 (+136%)** | Verified across live `pypost/` tree |

### Quality Gates & Baseline Metrics Snapshot

| Gate / Check | Command | Outcome | Observed Baseline |
| --- | --- | --- | --- |
| Baseline LOC caps | `make check-baseline-metrics` | **PASS** | All 18 capped files within `FILE_CAPS`; `MainWindow` 462 LOC / class 414 LOC; `collections_presenter.py` at 535/535 |
| Static typecheck | `make typecheck` | **PASS** | `175` known baseline errors (`core`: 23, `models`: 0, `ui`: 152); `agent/`, `main.py`, `daemon.py` unmonitored |
| Static lint & docs | `make lint` | **PASS** | `flake8` clean; test baseline `408` accepted legacy occurrences; 17 MD files + 19 link files OK |

### Unmonitored Module Size Outliers (`F-P2-004`)

Of **55** modules exceeding 250 LOC, **37** are unmonitored by `scripts/audit_baseline_metrics.py`
`FILE_CAPS`, and **17** unmonitored modules exceed 700 LOC (plus `pypost/core/request_service.py` at
444 LOC with `cap=None`):

| Module | Total LOC | Dominant Class / Scope |
| --- | ---: | --- |
| `pypost/core/mcp_server_registry.py` | 1,714 | `MCPServerRegistry` (1,632 LOC) |
| `pypost/ui/presenters/library_presenter.py` | 1,708 | `LibraryPresenter` (1,549 LOC) |
| `pypost/ui/dialogs/mcp_servers_dialog.py` | 1,520 | `_McpServerEditor` (1,066 LOC), `McpServersDialog` (373 LOC) |
| `pypost/core/mcp_process_supervisor.py` | 1,303 | `McpProcessSupervisor` (1,202 LOC) |
| `pypost/core/git_service.py` | 1,224 | `GitLibraryService` (1,146 LOC) |
| `pypost/ui/widgets/websocket/stream_view.py` | 1,170 | `WebSocketStreamView` (559 LOC), `StreamDetailPane` (263 LOC) |
| `pypost/ui/widgets/library_manager_panel.py` | 920 | `LibraryListWidget` (404 LOC), `LibraryDetailWidget` (261 LOC) |
| `pypost/ui/mcp_persistence_transaction.py` | 857 | MCP config transaction orchestration |
| `pypost/core/metrics_registry.py` | 851 | `MetricsRegistry` (748 LOC) |
| `pypost/ui/widgets/websocket/presets_panel.py` | 832 | `WebSocketPresetsPanel` (761 LOC) |
| `pypost/ui/dialogs/import_collection_variables_dialog.py` | 822 | `ImportCollectionVariablesDialog` (725 LOC) |
| `pypost/ui/presenters/collection_import_actions.py` | 779 | `CollectionImportActions` (699 LOC) |
| `pypost/ui/dialogs/library_dialogs.py` | 767 | `LibraryManagerDialog` (411 LOC) |
| `pypost/core/encryption_migration.py` | 752 | `EncryptionMigrationService` (590 LOC) |
| `pypost/core/library_collection_import.py` | 738 | `LibraryCollectionImportService` (544 LOC) |
| `pypost/core/metrics_otel.py` | 737 | `OtelMetricsTracker` (675 LOC) |
| `pypost/ui/widgets/request_editor.py` | 734 | `RequestWidget` (422 LOC) |

## Layer Map & Dependency Boundaries

| Layer | Package | Primary role | Allowed / Observed Upward Deps |
| --- | --- | --- | --- |
| GUI composition root | `pypost/main.py` | Wire shared GUI services & launch `MainWindow` | `ui/`, `core/`, `core/qt/`, `models/`, deferred `agent/` |
| Headless daemon root | `pypost/daemon.py` | Headless MCP + Prometheus daemon entry | `core/`, `core/qt/` (`DaemonRuntime`), zero `ui/`/`agent/` |
| Agent harness | `pypost/agent/` | Lifecycle, attach IPC, UI-actions MCP sidecar | `main.py`, `ui/`, `core/`, `models/` |
| Presentation | `pypost/ui/` | PySide6 windows, presenters, dialogs, widgets | `core/`, `core/qt/`, `models/` |
| Core (Qt-free) | `pypost/core/` | Request lifecycle, HTTP, templating, storage, libraries, MCP, metrics | `models/` *(regression: 3 files import `PySide6.QtCore`/`core.qt`)* |
| Qt integration | `pypost/core/qt/` | Threads, signals, timers, WebSocket/daemon Qt glue | `core/`, `models/` (zero `QtWidgets`/`QtGui`/`ui/`) |
| Data | `pypost/models/` | Pydantic/dataclass schemas only | stdlib / Pydantic *(internal `models ↔ websocket` cycle)* |
| Test fixtures | `pypost/fixtures/` | MCP/integration test helpers | Not imported by production (`0` edges) |

**Intended dependency direction** (dependencies point inward):

```text
main.py    →  ui/, core/, core/qt/, models/  (deferred attach IPC in agent/)
daemon.py  →  core/qt/, core/                (headless; no QtWidgets/QtGui/ui/agent)
agent/     →  main.py, ui/, core/, models/   (never imported by core/ui/daemon)
ui/        →  core/, core/qt/, models/
core/qt/   →  core/, models/                 (non-widget Qt glue only)
core/      →  models/                        (Qt-free business logic)
models/    →  (stdlib / schema libs only)
```

### Boundary Verification Highlights

- **Qt-free `pypost/core/` sweep:** `134` of `136` non-`qt` `core/` modules import cleanly in an
  isolated subprocess with `PySide6` blocked; only `mcp_server_registry.py` and
  `mcp_server_runner.py` raise `ImportError` (`F-P1-001`), while `websocket_mcp_tools.py` defers
  `PySide6.QtCore` and `core.qt.websocket_probe_runner` (`F-P1-002`).
- **Headless `pypost/daemon.py`:** Transitive AST closure reaches `109` `pypost.*` modules with
  `0` `ui/`, `agent/`, `main.py`, `fixtures/`, `QtWidgets`, or `QtGui` imports.
- **Circular imports (Tarjan SCC):** `2` top-level cycles (`models.models ↔ models.websocket`;
  `ui.presenters.__init__` ↔ `collections_presenter` / `env_presenter` / `tabs_presenter`) and
  `6` full runtime SCCs (`F-P2-001`).

## Key Findings & Tracked Follow-ups (PYPOST-1613)

All 13 findings from [30-audit-report.md](../../ai-tasks/PYPOST-1613/30-audit-report.md) are
tracked in [60-tech-debt.md](../../ai-tasks/PYPOST-1613/60-tech-debt.md) via six consolidated new
Jira `Debt` issues (`PYPOST-1621`–`PYPOST-1626`), reused existing Jira tickets, and one
cross-referenced Code Audit story (`PYPOST-1619`).

| ID | Severity | Finding | Primary Location(s) | Follow-up Jira |
| --- | --- | --- | --- | --- |
| `F-P1-001` | **P1** | Top-level `PySide6.QtCore` & `core.qt.mcp_server` bleed into non-Qt `core/` | `pypost/core/mcp_server_registry.py`, `pypost/core/mcp_server_runner.py` | [PYPOST-1621](https://pypost.atlassian.net/browse/PYPOST-1621) (`TD-1`) |
| `F-P1-002` | **P1** | Deferred `PySide6.QtCore` (`processEvents()`) & `WebSocketProbeRunner` in `websocket_mcp_tools.py` | `pypost/core/websocket_mcp_tools.py`, `pypost/core/mcp_worker_process.py` | [PYPOST-1621](https://pypost.atlassian.net/browse/PYPOST-1621) (`TD-1`) |
| `F-P1-003` | **P1** | `LibraryManagerProtocol` bypassed by concrete coupling & 3 duplicate `LibraryManagerService` instances | `pypost/ui/main_window.py`, `pypost/ui/mcp_server_controller.py`, `pypost/ui/presenters/{collection_import_actions,library_presenter}.py`, `pypost/core/mcp_server_registry.py` | [PYPOST-1622](https://pypost.atlassian.net/browse/PYPOST-1622) (`TD-2`), building on [PYPOST-1591](https://pypost.atlassian.net/browse/PYPOST-1591), [PYPOST-1592](https://pypost.atlassian.net/browse/PYPOST-1592), [PYPOST-1593](https://pypost.atlassian.net/browse/PYPOST-1593) |
| `F-P1-004` | **P1** | Dialogs/widgets construct presenters or embed business/persistence orchestration; reverse `tab_dirty` imports | `pypost/ui/dialogs/{library_dialogs,mcp_servers_dialog,settings_dialog}.py`, `pypost/ui/widgets/{settings/encryption_migration_section,environments/environment_list_widget,history_panel}.py`, `mcp_client_tab.py`, `websocket_tab.py` | [PYPOST-1623](https://pypost.atlassian.net/browse/PYPOST-1623) (`TD-3`) |
| `F-P2-001` | **P2** | 2 top-level & 6 runtime SCC circular import clusters | `pypost/models/{models,websocket}.py`, `ui/presenters/` cluster, `settings_dialog ↔ ui/widgets/settings/`, `core/key_sources/`, `template_service`, `cancellation` | [PYPOST-1624](https://pypost.atlassian.net/browse/PYPOST-1624) (`TD-4`) |
| `F-P2-002` | **P2** | Partial composition-root leaks (`MainWindow`, `mixins.py:23`), missing `library_service` in `DaemonRuntime`, private `_process_supervisor` teardown reach-through | `pypost/ui/main_window.py`, `pypost/ui/widgets/mixins.py`, `pypost/core/qt/daemon_runtime.py`, `pypost/core/mcp_server_registry.py` | [PYPOST-1622](https://pypost.atlassian.net/browse/PYPOST-1622) (`TD-2`) |
| `F-P2-003` | **P2** | `MetricsTrackerProtocol` optional-guard regressions & concrete `QtWebSocketTransport()` in `WebSocketProbeRunner` | `pypost/ui/presenters/websocket_presenter.py`, `pypost/core/mcp_server_registry.py`, `pypost/core/qt/websocket_probe_runner.py` | [PYPOST-1625](https://pypost.atlassian.net/browse/PYPOST-1625) (`TD-5`) |
| `F-P2-004` | **P2** | 17 unmonitored modules >700 LOC outside `FILE_CAPS` & stale `baseline-metrics.md` snapshot | `scripts/audit_baseline_metrics.py`, `ai-tasks/PYPOST-376/baseline-metrics.md`, `mcp_server_registry.py`, `library_presenter.py`, `mcp_servers_dialog.py`, etc. | [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626) (`TD-6`), complementing [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554) & [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475) |
| `F-P2-005` | **P2** | UI `QThread` worker placement fragmentation (`ui/workers/`, `ui/presenters/` vs `core/qt/`) & private `_merge_url_and_params` import | `pypost/ui/workers/`, `pypost/ui/presenters/{mcp_client_worker,websocket_presenter}.py`, `connection_editor.py` | [PYPOST-1623](https://pypost.atlassian.net/browse/PYPOST-1623) (`TD-3`) |
| `F-P2-006` | **P2** | `doc/adr/README.md` missing 5 post-`PYPOST-684` subsystems & `doc/dev/` drift (`HistoryPresenter` ghost, stale counts) | `doc/adr/README.md`, `doc/dev/{architecture,presenter_architecture,testability}.md` | Cross-referenced to [PYPOST-1619](https://pypost.atlassian.net/browse/PYPOST-1619) |
| `F-P3-001` | **P3** | `pyproject.toml` omits `pypost.ui.{models,views,workers}`; `ui/{styles,theme}/` lack `__init__.py` | `pyproject.toml:53-60`, `pypost/ui/{models,views,workers,styles,theme}/` | [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474) |
| `F-P3-002` | **P3** | `mypy` typecheck gate excludes `pypost/agent/`, `pypost/main.py`, `pypost/daemon.py` | `pyproject.toml:76`, `scripts/check_mypy_baseline.py:26` | [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626) (`TD-6`) |
| `F-P3-003` | **P3** | Inbound MCP execution omits `HistoryManager` (accepted design asymmetry) | `pypost/core/mcp_server_impl.py:316-322` | Accepted / Tracked ([PYPOST-701](https://pypost.atlassian.net/browse/PYPOST-701)) |

### Consolidated Follow-up Debt Items (`PYPOST-1621`–`PYPOST-1626`)

- **[PYPOST-1621](https://pypost.atlassian.net/browse/PYPOST-1621) (`TD-1`, High):** Decouple
  non-Qt `pypost/core/` MCP registry, runner, and `websocket_mcp_tools.py` from `PySide6` and
  `core.qt` (`F-P1-001`, `F-P1-002`).
- **[PYPOST-1622](https://pypost.atlassian.net/browse/PYPOST-1622) (`TD-2`, High):** Centralize
  `LibraryManagerService` & remaining service composition in `compose_app()`, enforce
  `LibraryManagerProtocol`, inject `library_service` into `DaemonRuntime`, and give
  `MCPServerRegistry.stop_all()` ownership of `_process_supervisor.shutdown()` (`F-P1-003`,
  `F-P2-002`).
- **[PYPOST-1623](https://pypost.atlassian.net/browse/PYPOST-1623) (`TD-3`, High):** Restore MVP
  presentation boundaries across UI dialogs/widgets (`LibraryManagerDialog`, `McpServersDialog`,
  `EncryptionMigrationSection`, `EnvironmentListWidget`, `HistoryPanel`, `tab_dirty`,
  `_merge_url_and_params`) and unify core-service `QThread` worker placement in `core/qt/`
  (`F-P1-004`, `F-P2-005`).
- **[PYPOST-1624](https://pypost.atlassian.net/browse/PYPOST-1624) (`TD-4`, Medium):** Eliminate
  all 2 top-level and 6 runtime circular import SCCs (`models`, `ui/presenters/`,
  `settings_dialog ↔ ui/widgets/settings/`, `key_sources`, `template_service`, `cancellation`)
  (`F-P2-001`).
- **[PYPOST-1625](https://pypost.atlassian.net/browse/PYPOST-1625) (`TD-5`, Medium):** Normalize
  `MetricsTrackerProtocol` via `resolve_metrics()` in `WebSocketPresenter` and `MCPServerRegistry`,
  and inject a `WebSocketTransport` factory into `WebSocketProbeRunner` (`F-P2-003`).
- **[PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626) (`TD-6`, Medium):** Decompose
  unmonitored >1,000 LOC modules, expand `scripts/audit_baseline_metrics.py` `FILE_CAPS`
  (complementing `PYPOST-1554` / `PYPOST-1475`), and extend `mypy` coverage to `pypost/agent/`,
  `pypost/main.py`, and `pypost/daemon.py` (`F-P2-004`, `F-P3-002`).

## Delta from PYPOST-684 (2026-06-12) to PYPOST-1613 (2026-12-06)

The table below preserves the verified `PYPOST-684` historical findings (`L-001`–`L-006`,
`D-001`–`D-006`) and their prior remediation tickets (`PYPOST-692`–`PYPOST-702`) alongside their
status verified in `PYPOST-1613`:

| PYPOST-684 Item | Prior Follow-up | Status in PYPOST-1613 | Verification Evidence |
| --- | --- | --- | --- |
| `L-004` / `D-001`: `StyleManager` core → ui | [PYPOST-692](https://pypost.atlassian.net/browse/PYPOST-692) | **Remediated & Holding** | `pypost/core/style_manager.py` deleted; moved to `pypost/ui/styles/style_manager.py`; `0` `core → ui` edges. |
| `L-001` / `D-004`: Qt in `core/` | [PYPOST-693](https://pypost.atlassian.net/browse/PYPOST-693) | **Partially Resolved / Regressed** | `22` Qt glue modules isolated in `core/qt/`, but `mcp_server_registry.py`, `mcp_server_runner.py`, and `websocket_mcp_tools.py` re-introduced `PySide6.QtCore`/`core.qt` imports (`F-P1-001`, `F-P1-002`). |
| `S-HIST-003` / `MainWindow` DI | [PYPOST-694](https://pypost.atlassian.net/browse/PYPOST-694), [PYPOST-695](https://pypost.atlassian.net/browse/PYPOST-695) | **Remediated & Holding** | `compose_app()` in `pypost/main.py` injects `HistoryManager`, `StorageManager`, `RequestManager`, `MCPServerManager` (`StateManager`, `StyleManager`, `LibraryManagerService` remain outside `compose_app()`). |
| `L-003`: `request_sync.is_tab_dirty` in core | [PYPOST-696](https://pypost.atlassian.net/browse/PYPOST-696) | **Remediated & Holding** | `pypost/core/request_sync.py` removed; split into `core/request_persisted_fields.py` and `ui/presenters/tab_dirty.py`. |
| `S-TMPL-003`: Dual `TemplateService` hover | [PYPOST-697](https://pypost.atlassian.net/browse/PYPOST-697) | **Partially Resolved** | `MainWindow.__init__:69` wires `compose_app()` instance into `VariableHoverResolver`; `ui/widgets/mixins.py:23` retains module-level fallback (`F-P2-002`). |
| `S-HTTP-003`: `RequestWorker` injection | [PYPOST-698](https://pypost.atlassian.net/browse/PYPOST-698) | **Remediated & Holding** | `RequestWorker` (`core/qt/worker.py:51-52`) accepts `service` and `service_factory` (`ExecuteRequestProtocol`). |
| `L-006`: Unused `utils/` package | [PYPOST-699](https://pypost.atlassian.net/browse/PYPOST-699) | **Remediated & Holding** | `pypost/utils/` removed completely. |
| `S-TMPL-004`: `template_service.py` LOC cap | [PYPOST-700](https://pypost.atlassian.net/browse/PYPOST-700) | **Holding** | `264` LOC vs `265` cap (helpers split to `template_service_render.py`). |
| `S-HIST-004`: MCP inbound no history | [PYPOST-701](https://pypost.atlassian.net/browse/PYPOST-701) | **Accepted / Unchanged** | `MCPServerImpl._create_request_service()` intentionally omits `history_manager` (`F-P3-003`). |
| `R-P3-004`: `main.py` duplicate `PyPostStyle` | [PYPOST-702](https://pypost.atlassian.net/browse/PYPOST-702) | **Remediated & Holding** | `main.py` delegates styling to `MainWindow.apply_settings()` → `StyleManager`. |
| `L-002`: Presenter pattern | — | **Partially Regressed** | Core presenters hold, but new dialogs/widgets (`LibraryManagerDialog`, `McpServersDialog`, `HistoryPanel`, etc.) eroded boundaries (`F-P1-004`). |
| `L-005`: `fixtures/` isolated | — | **Holding** | Zero production imports of `pypost.fixtures`. |
| `D-002` / `D-003` / `D-005`: `models/`, `TYPE_CHECKING`, smoke | — | **Holding (new `models` SCC)** | `models/` has zero upward imports; internal `models.py ↔ websocket.py` cycle added (`F-P2-001`). |
| `D-006`: Protocol seams | — | **Partially Resolved** | `ExecuteRequestProtocol`, `HTTPClientProtocol`, `StorageInterface`, `KeySource`, `UiDriveSession` hold; `LibraryManagerProtocol` and `MetricsTrackerProtocol` have bypasses (`F-P1-003`, `F-P2-003`). |

## ADR Conformance & Documentation Alignment

- **`ADR-001`–`ADR-010` (`doc/adr/README.md`):** `ADR-003`, `ADR-006`, `ADR-007`, `ADR-008`,
  `ADR-009`, and `ADR-010` remain **Conforming**; `ADR-001`, `ADR-002`, and `ADR-005` are **Mostly
  Conforming** with caveats (`F-P1-003`, `F-P1-004`, `F-P2-002`, `F-P2-003`, `F-P2-004`);
  `ADR-004` has **Drifted** due to `PySide6.QtCore`/`core.qt` imports in `mcp_server_registry.py`
  and `mcp_server_runner.py` (`F-P1-001`).
- **Documentation & ADR alignment (`F-P2-006`, cross-referenced to
  [PYPOST-1619](https://pypost.atlassian.net/browse/PYPOST-1619)):**
  - `doc/adr/README.md` lacks ADR rows for 5 post-`PYPOST-684` subsystems: headless daemon
    (`pypost/daemon.py`), agent lifecycle/attach IPC (`pypost/agent/`), collection/Git library
    manager (`LibraryManagerService`, `GitLibraryService`), WebSocket client/probe stack, and
    process-isolated MCP workers (`McpProcessSupervisor`).
  - `doc/dev/architecture.md` still lists the June 2026 module count (141 vs 333 live),
    `doc/dev/presenter_architecture.md:88` references a non-existent `HistoryPresenter`, and
    `doc/dev/testability.md` omits `MainWindow(mcp_registry=...)` in its composition table.

## Related

- [Architecture Overview](architecture.md)
- [Architecture Decision Records (ADR) Index](../adr/README.md)
- [Presenter Architecture and Interaction Model](presenter_architecture.md)
- [SOLID and Maintainability Audit](solid_audit.md)
- [Unit Testability Patterns](testability.md)
- [Dual Runtime Distribution Modes and Headless Daemon](daemon.md)
- [Agent App Lifecycle](agent_lifecycle.md)
- [MCP Integration](mcp_integration.md)
- [MCP Process vs Thread Execution Mode](mcp_process_isolation.md)
- [WebSocket Subsystem Architecture](websocket_architecture.md)
- [Request Execution](request_execution.md)

## Related Audits

Sibling Code Audit summaries — hub:
[documentation_audit.md § Code Audit Hub](documentation_audit.md#code-audit-hub).

- [Security and Secrets Handling Audit (PYPOST-685)](security_audit.md)
- [Test Coverage and Quality Audit (PYPOST-686)](test_audit.md)
- [Code Quality and Maintainability Audit (PYPOST-687)](maintainability_audit.md)
- [Observability and Logging Audit (PYPOST-688)](observability_audit.md)
- [Performance and Scalability Audit (PYPOST-689)](performance_audit.md)
- [Documentation and ADR Alignment Audit (PYPOST-690)](documentation_audit.md)
- [Dependencies and Supply Chain Audit (PYPOST-691)](dependencies_audit.md)
