# PYPOST-1613: Architecture and Package Boundaries Audit Report

- **Task:** PYPOST-1613 — Audit — architecture and package boundaries
- **Date:** 2026-12-06
- **Scope:** `pypost/core/`, `pypost/models/`, `pypost/ui/`, `pypost/agent/`, `pypost/main.py`, `pypost/daemon.py`, `pypost/fixtures/` (isolation check), `doc/adr/`, `pyproject.toml`, and maintainability baselines
- **Baselines:** `doc/adr/README.md` (`ADR-001`–`ADR-010`), `doc/dev/architecture.md`, `doc/dev/testability.md`, `doc/dev/presenter_architecture.md`, `doc/dev/daemon.md`, `doc/dev/agent_lifecycle.md`, `doc/dev/mcp_integration.md`, `doc/dev/solid_audit.md`, `scripts/audit_baseline_metrics.py`, `mypy-baseline.json`, `ai-tasks/PYPOST-684/30-audit-report.md`
- **Methodology:** Automated read-only Python `ast` import-graph scan across all 333 `.py` files under `pypost/`, Tarjan SCC cycle analysis (top-level vs full runtime), headless import smoke tests with `sys.modules` and `PySide6`-blocked subprocess checks, `make` quality gate execution, manual protocol/presentation/lifecycle seam tracing, and `PYPOST-684` delta verification. Zero production or test files modified.

---

## 1. Executive Summary

PyPost has grown from **141** Python modules in June 2026 (`PYPOST-684`) to **333** modules (+136%), adding headless daemon execution (`pypost/daemon.py`), an agent automation harness (`pypost/agent/`), Git-backed collection libraries (`LibraryManagerService`, `GitLibraryService`), a WebSocket client/probe stack, and multi-server process-isolated MCP supervision (`MCPServerRegistry`, `McpProcessSupervisor`).

**Overall Architectural Verdict:** **Structurally sound at the entry-point and data boundaries, with targeted boundary erosion in MCP registry Qt coupling, library protocol wiring, UI dialog/widget separation, and unmonitored module growth.**

- **Zero P0 (Critical) issues:** `pypost.daemon` imports cleanly without initializing `PySide6.QtWidgets`, `PySide6.QtGui`, `pypost.ui`, `pypost.agent`, or `pypost.main`. All prior `core → ui` runtime inversions (`StyleManager`, `request_sync`) remain resolved (`0` `core → ui` edges exist today), and `pypost/fixtures/` has `0` production imports.
- **Four P1 (High) findings:**
  1. `pypost/core/mcp_server_registry.py` and `pypost/core/mcp_server_runner.py` re-introduced direct top-level `PySide6.QtCore` and `core.qt` imports into non-`qt/` `pypost/core/`, making them the only 2 of 136 non-`qt` core modules that fail to import when `PySide6` is absent.
  2. `pypost/core/websocket_mcp_tools.py` lazily imports `PySide6.QtCore` and `core.qt.websocket_probe_runner` and pumps `QCoreApplication.processEvents()`, pulling Qt into an ostensibly Qt-free core module even inside `mcp_worker_process` child processes.
  3. `LibraryManagerProtocol` is honored by `LibraryCollectionImportService` and `CollectionsPresenter`, but bypassed by concrete `LibraryManagerService` / `GitLibraryService` coupling and uninjected duplicate instantiations across `MainWindow`, `McpServerSettingsController`, `CollectionImportActions`, and `LibraryPresenter`.
  4. Multiple UI dialogs and widgets (`LibraryManagerDialog`, `McpServersDialog`, `EncryptionMigrationSection`, `EnvironmentListWidget`, `HistoryPanel`, `McpClientTab`, `WebSocketTab`) either construct presenters directly, import presenter helpers, or embed business/persistence orchestration.
- **Six P2 (Medium) & Three P3 (Low) findings:** 2 top-level and 6 runtime SCC import cycles, partial composition-root leaks (`MainWindow`, `DaemonRuntime`), `MetricsTrackerProtocol` optional-guard regressions in `WebSocketPresenter` and `MCPServerRegistry`, 17 unmonitored modules above 700 LOC (led by `mcp_server_registry.py` at 1,714 LOC and `library_presenter.py` at 1,708 LOC), ADR/dev-doc drift (`HistoryPresenter` documented but absent; 5 major post-ADR subsystems lack ADR rows), and 3 UI subpackages missing from `[tool.setuptools] packages` in `pyproject.toml`.

### Module Inventory & Quality Gates Snapshot

| Subsystem / Layer | PYPOST-684 (2026-06) | Current (2026-12) | Delta | Notes |
| --- | ---: | ---: | ---: | --- |
| Root (`main.py`, `daemon.py`, `__init__.py`, `__main__.py`, `version.py`) | 2 | 5 | +3 | Added `daemon.py`, `__main__.py` |
| `pypost/core/` (non-`qt/`) | 68 *(combined)* | 136 | — | Includes 10 `core/key_sources/` modules |
| `pypost/core/qt/` | — *(not split)* | 22 | — | Total `core/`: **158** (+90 vs 68) |
| `pypost/models/` | 6 | 12 | +6 | Library, WebSocket, MCP client models |
| `pypost/ui/` | 61 | 142 | +81 | `widgets/` 66, `presenters/` 31, `dialogs/` 11, root 17, `delegates/` 5, `styles/` 3, `models/` 3, `workers/` 3, `views/` 2, `theme/` 1 |
| `pypost/agent/` | 0 | 11 | +11 | Lifecycle, attach IPC, UI actions MCP sidecar |
| `pypost/fixtures/` | 1 | 5 | +4 | Test-only fixtures (`utils/` 3 → 0 removed) |
| **Total** | **141** | **333** | **+192 (+136%)** | **+136% growth** |

| Gate / Check | Command | Outcome | Observed Output Summary |
| --- | --- | --- | --- |
| Baseline LOC caps | `td-log run test --task PYPOST-1613 -- make check-baseline-metrics` | **PASS (exit 0)** | All 18 capped files within `FILE_CAPS`; `MainWindow` 462 LOC / class 414 LOC |
| Static typecheck | `td-log run test --task PYPOST-1613 -- make typecheck` | **PASS (exit 0)** | `175` known baseline errors (`core`: 23, `models`: 0, `ui`: 152); `agent/`, `main.py`, `daemon.py` unmonitored |
| Static lint & docs | `td-log run test --task PYPOST-1613 -- make lint` | **PASS (exit 0)** | `flake8` clean; test baseline `408` accepted legacy occurrences; 17 MD files + 19 link files OK |

### Finding Count Summary

| Severity | Count | Finding IDs |
| --- | ---: | --- |
| **P0 — Critical** | 0 | — |
| **P1 — High** | 4 | `F-P1-001`, `F-P1-002`, `F-P1-003`, `F-P1-004` |
| **P2 — Medium** | 6 | `F-P2-001`, `F-P2-002`, `F-P2-003`, `F-P2-004`, `F-P2-005`, `F-P2-006` |
| **P3 — Low** | 3 | `F-P3-001`, `F-P3-002`, `F-P3-003` |
| **Total** | **13** | |

---

## 2. Scope, Out-of-Scope & Methodology

### In Scope

- **Layer boundaries & dependency direction** across `pypost/models/`, `pypost/core/` (split into non-`qt/` and `core/qt/`), `pypost/ui/`, `pypost/agent/`, `pypost/main.py`, `pypost/daemon.py`, and `pypost/fixtures/`.
- **Service & protocol contracts:** `LibraryManagerProtocol`, `ExecuteRequestProtocol`, `HTTPClientProtocol`, `StorageInterface`, `MetricsTrackerProtocol`, `MCPServerRunnerProtocol`, `KeySource`, `WebSocketTransport` / `WebSocketTransportListener`, `UiDriveSession`, plus `main.py:compose_app()` composition-root fidelity.
- **Presentation separation:** MVP boundaries across `ui/presenters/`, `ui/dialogs/`, `ui/widgets/`, `ui/views/`, `ui/delegates/`, `ui/workers/`, `ui/mcp_server_controller.py`, and `ui/main_window.py`.
- **Lifecycle & runtime isolation:** Headless `pypost/daemon.py`, thread/process MCP server lifecycle (`MCPServerRegistry` / `MCPServerManager` / `McpProcessSupervisor` / `mcp_worker_process`), and `pypost/agent/` session/attach isolation.
- **Governance & historical delta:** `doc/adr/README.md` (`ADR-001`–`ADR-010`), `scripts/audit_baseline_metrics.py`, `pyproject.toml` packaging/mypy scopes, and `PYPOST-684` (`L-001`–`L-006`, `D-001`–`D-006`, `PYPOST-692`–`PYPOST-702`) regression verification.

### Out of Scope

- Modifying any production source code under `pypost/`, test suites under `tests/`, or build/CI scripts under `scripts/`.
- Implementing remediation refactors (tracked via Step 7 follow-up Jira Debt issues).
- Runtime performance benchmarking, security penetration testing, or visual/UX evaluation.
- Altering `pyproject.toml`, `Makefile`, or lockfiles.

### Verification Methods Executed

1. **Read-only AST Import Graph & Tarjan SCC Analysis:** Parsed all 333 `.py` files under `pypost/`, classifying edges into `TOP_LEVEL`, `TOP_LEVEL_TRY`, `DEFERRED` (inside functions/methods), and `TYPE_CHECKING`, and computing Tarjan SCCs on both top-level and full runtime graphs.
2. **Subprocess Import & Headless Isolation Smoke Tests:** Executed isolated `.venv/bin/python -c` imports of `pypost.models`, `pypost.core`, `pypost.daemon`, `pypost.main`, `pypost.agent`, and `pypost.core.mcp_worker_process`, plus an exhaustive import sweep of all 136 non-`qt` `pypost/core/` modules with `PySide6` blocked via `sys.meta_path`.
3. **Repository Quality Gates:** Executed `make check-baseline-metrics`, `make typecheck`, and `make lint` via `td-log run test --task PYPOST-1613`.
4. **Manual Seam & Call-Chain Inspection:** Audited protocol signatures, constructors, widget/presenter imports, daemon/MCP/agent lifecycles, and ADR/dev-doc alignment directly in source files.

---

## 3. Layer Boundary & AST Import-Graph Assessment (`AC-2`)

### Cross-Layer Import Matrix (Observed Edges)

Counts represent AST import edges between distinct architectural layers (`pypost.*` internal edges; `→` denotes `source imports target`):

| Source → Target | `models` | `core` | `core_qt` | `ui` | `agent` | `main` | `daemon` | `fixtures` | `root` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `models/` (12) | — | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `core/` non-`qt` (136) | 94 top, 4 def | — | **2 top, 1 def** | 0 | 0 | 0 | 0 | 0 | 1 def |
| `core/qt/` (22) | 13 top | 50 top, 1 def | — | 0 | 0 | 0 | 0 | 0 | 0 |
| `ui/` (142) | 89 top, 1 def, 5 TC | 201 top, 13 def, 2 TC | 23 top, 1 TC | — | 0 | 0 | 0 | 0 | 1 top |
| `agent/` (11) | 1 top | 4 top | 0 | 3 top | — | 1 top | 0 | 0 | 0 |
| `main.py` (1) | 1 top | 7 top, 1 def | 2 top | 1 top | 1 def | — | 0 | 0 | 0 |
| `daemon.py` (1) | 0 | 2 top | 1 top | 0 | 0 | 0 | — | 0 | 0 |
| `fixtures/` (5) | 3 top | 3 top | 0 | 0 | 2 top | 0 | 0 | — | 0 |

*(Legend: `top` = unconditional/try top-level; `def` = deferred inside function/method; `TC` = `if TYPE_CHECKING:`.)*

### Layer-by-Layer Findings

- **`pypost/models/` (PASS for upward isolation; P2 internal cycle):** Zero imports of `core`, `core_qt`, `ui`, `agent`, `main`, `daemon`, `fixtures`, or `PySide6`. However, `pypost/models/models.py:11` and `pypost/models/websocket.py:79` form a top-level mutual import cycle (`F-P2-001`).
- **`pypost/core/` non-`qt/` (P1 Qt/core.qt violations):** Zero imports of `ui`, `agent`, `main`, `daemon`, or `fixtures` — `core → ui` inversion from `PYPOST-684` is completely gone. However, **3 non-`qt` core modules violate the Qt-free `core/` boundary**:
  - `pypost/core/mcp_server_registry.py:14` (`from PySide6.QtCore import QObject, Signal`) and `:26` (`from pypost.core.qt.mcp_server import MCPServerManager`) — top-level (`F-P1-001`).
  - `pypost/core/mcp_server_runner.py:14` (`from pypost.core.qt.mcp_server import MCPServerManager`) — top-level (`F-P1-001`).
  - `pypost/core/websocket_mcp_tools.py:242,244` (deferred `from PySide6.QtCore import QCoreApplication` and `from pypost.core.qt.websocket_probe_runner import WebSocketProbeRunner`) (`F-P1-002`).
  - Exhaustive import test with `PySide6` blocked: 134 of 136 non-`qt` `core/` modules import cleanly without `PySide6`; only `mcp_server_registry` and `mcp_server_runner` raise `ImportError`.
- **`pypost/core/qt/` (PASS):** All 22 modules import `PySide6.QtCore` (plus `PySide6.QtNetwork` and `PySide6.QtWebSockets` in `pypost/core/qt/websocket_transport.py:9-10` as explicit non-widget Qt adapters). Zero imports of `QtWidgets`, `QtGui`, `pypost.ui`, `pypost.agent`, `pypost.main`, `pypost.daemon`, or `pypost.fixtures`.
- **`pypost/ui/` (PASS for outward isolation; internal MVP & SCC issues):** Zero imports of `agent`, `main`, `daemon`, or `fixtures`. One benign top-level import of `pypost.version` (`root`). Internal MVP boundary and cycle findings are detailed in Section 5 (`F-P1-004`, `F-P2-001`, `F-P2-005`).
- **`pypost/agent/` (PASS):** Cleanly depends downward on `main`, `ui`, `core`, and `models`; zero imports of `daemon` or `fixtures`. `main.py:164` performs a single deferred import of `pypost.agent.attach_ipc:AgentUiAttachHost` during interactive startup only (`doc/dev/agent_lifecycle.md` compliant).
- **`pypost/fixtures/` (PASS):** Zero production modules import `pypost.fixtures`.

### Circular Import & Tarjan SCC Analysis

- **Top-level import graph:** **2 SCCs** (no startup crash observed when importing any entry point, but import-order coupling exists):
  1. `pypost.models.models` (`:11`) ↔ `pypost.models.websocket` (`:79`, wrapped in `try/except (ImportError, AttributeError)` with `WebSocketConnection.model_rebuild()` at `models.py:185`).
  2. `pypost.ui.presenters.__init__` (`:3-5`) ↔ `collections_presenter.py:30`, `env_presenter.py:37`, `tabs_presenter.py:54-56` (package `__init__` re-exports concrete presenters while sibling submodules import `from pypost.ui.presenters import ...`).
- **Full runtime import graph (including deferred local imports):** **6 SCCs** (`F-P2-001`):
  1. `models.models` ↔ `models.websocket` (above).
  2. `ui.presenters` 10-module cluster (`__init__`, `collections_presenter`, `env_presenter`, `tabs_presenter`, and `tabs_presenter_{close,draft,hotkeys,lifecycle,request_close,save}` back-importing `RequestTab` at lines `50`, `171`, `215`, `96`, `21`, `29` respectively).
  3. `ui.dialogs.settings_dialog` (`:33`) ↔ `ui.widgets.settings.__init__` (`:12,14`) ↔ `retry_policy_section.py:61` & `server_bind_section.py:104` (section widgets defer-import popup helpers `show_invalid_retryable_status_codes` and `show_invalid_bind_address` back from `settings_dialog.py`).
  4. `core.key_sources.factory` (`:6`) ↔ `core.key_sources.secret_store` (`:183`).
  5. `core.template_service` (`:9`) ↔ `core.environment_variable_resolver` (`:140`).
  6. `core.zombie_thread_registry` (`:11`) ↔ `core.cancellation` (`:331`).

---

## 4. Service & Protocol Contract Assessment (`AC-3`)

### Protocol Adherence Scorecard

| Protocol | Definition | Consumers & Adherence | Findings / Drift |
| --- | --- | --- | --- |
| `LibraryManagerProtocol` | `core/library_manager_protocol.py:11` | `LibraryCollectionImportService` (`:182`), `CollectionsPresenter` (`:71`), `CollectionImportActions` (`:96`) accept protocol. | **Bypassed in wiring (`F-P1-003`):** `MainWindow` omits `library_manager` when constructing `CollectionsPresenter` and `McpServerSettingsController`, causing `CollectionImportActions:534-536` and `McpServerSettingsController:71-73` to construct unshared `LibraryManagerService()` instances. `LibraryPresenter:183-217` couples to concrete `GitLibraryService \| LibraryManagerService` + `LibraryConnectionStore`. `MCPServerRegistry` uses untyped `getattr` (`:822, 1205`). |
| `ExecuteRequestProtocol` | `core/execute_request_protocol.py:12` | `RequestWorker` (`core/qt/worker.py:51-52`), `MCPServerImpl` (`core/mcp_server_impl.py:316`). | **Compliant (`PYPOST-698` holding):** Both honor the protocol. `TabsPresenter:853` still omits `service_factory` so `RequestWorker` constructs `RequestService` internally in GUI runs (documented in `testability.md`). |
| `HTTPClientProtocol` | `core/http_client_protocol.py:12` | `RequestService` (`core/request_service.py:60`). | **Compliant:** Constructor injection honored; default `HTTPClient` fallback preserved for isolated construction. |
| `StorageInterface` | `core/storage_interface.py:17` | `RequestManager`, `EnvPresenter`, `CollectionsAsyncLoader`, `CollectionStorageGateway`/`Worker`, `EnvironmentStorageGateway`/`Worker`, `EncryptionMigrationService`, `SettingsDialog`, `EnvironmentExport`/`Import`, `WebSocketRegistry`, `McpClientRegistry`. | **Compliant:** Only `main.py` and `MainWindow` (fallback) reference concrete `StorageManager`. |
| `MetricsTrackerProtocol` | `core/metrics_protocol.py:11` | `MetricsManager`, `NULL_METRICS`, `OtelMetricsTracker`, most `core/` & `ui/` consumers via `resolve_metrics()`. | **Regressed (`F-P2-003`):** `WebSocketPresenter` (`websocket_presenter.py:75,200,218,369,385,397,414,457,512,514,553`) omits `resolve_metrics()` and checks `if self._metrics is not None and hasattr(...)`. `MCPServerRegistry` (`:115,1708`) also guards `if self._metrics is None:`. |
| `MCPServerRunnerProtocol` | `core/mcp_server_runner.py:32` | `ThreadServerRunner`, `ProcessServerRunner`, `MCPServerRegistry`. | **Partial (`F-P1-001`):** Protocol exists, but `mcp_server_runner.py:14` and `mcp_server_registry.py:26` import concrete `MCPServerManager` (`core/qt/`) at module top level and type `_runners` as `ThreadServerRunner \| ProcessServerRunner` (`:138`) instead of `MCPServerRunnerProtocol`. |
| `KeySource` | `core/key_sources/protocol.py:8` | `KeyProvider`, `EnvironmentKeySource`, `KeyringKeySource`, `SecretStoreKeySource`, `FallbackChainKeySource`. | **Compliant:** Clean protocol boundary. |
| `WebSocketTransport` / `Listener` | `core/websocket_transport_protocol.py:50,83` | `WebSocketSessionController` (`core/qt/websocket_session.py:57-59,98`) uses `Callable[[], WebSocketTransport]`. | **Partial (`F-P2-003`):** `WebSocketProbeRunner` (`core/qt/websocket_probe_runner.py:41,243`) hardcodes concrete `QtWebSocketTransport()` instead of an injected factory. |
| `UiDriveSession` | `agent/ui_drive.py:20` | `AgentUiActionsMcpServer`, `MainWindowUiDrive`, `AttachClientSession`. | **Compliant:** Clean structural protocol decoupling spawn vs attach modes. |

### Composition-Root Fidelity (`main.py:compose_app()` vs `MainWindow.__init__`)

- **Improved since PYPOST-684 (`PYPOST-694`, `PYPOST-695`):** `pypost/main.py:69-136` now constructs and injects `ConfigManager`, `MetricsManager`, `TemplateService`, `AlertManager`, `HistoryManager`, `StorageManager` (with encryption applied), `RequestManager`, and `MCPServerManager` into `MainWindow`, and `MainWindow.__init__:69` pushes the composition-root `TemplateService` to `VariableHoverResolver`.
- **Remaining gaps (`F-P2-002`, `F-P1-003`):**
  - `MainWindow.__init__` still constructs `StateManager` (`:90`), `StyleManager` (`:93`), `McpServerSettingsController` (`:112`), and indirectly `MCPServerRegistry` (`mcp_controller.py:99`).
  - `LibraryManagerService` is **not** constructed in `compose_app()`; as a result, up to three unshared `LibraryManagerService` instances are instantiated lazily across `McpServerSettingsController`, `CollectionImportActions`, and `LibraryPresenter` / `LibraryManagerDialog`.
  - `ui/widgets/mixins.py:23` retains a module-level `_hover_template_service = TemplateService()` fallback (rebuilt on `VariableHoverResolver.set_metrics()`, though overridden at runtime by `MainWindow.__init__:69`).

---

## 5. Presentation Boundary Assessment (`AC-4`)

### Presenters vs Qt Widgets / Dialogs / Views

While `CollectionsPresenter`, `TabsPresenter`, `EnvPresenter`, `McpControlsPresenter`, and `McpClientPresenter` maintain clean orchestration seams (and collection reads in UI consistently go through `RequestManager.get_collections()`, with `StorageManager` appearing in `pypost/ui/` only in `main_window.py`), several presentation boundary violations were confirmed (`F-P1-004`, `F-P2-005`):

1. **Dialogs constructing presenters and embedding core orchestration (`F-P1-004`):**
   - `pypost/ui/dialogs/library_dialogs.py:36,378`: `LibraryManagerDialog` directly imports `LibraryPresenter` and constructs `LibraryPresenter(metrics=metrics)` inside `QDialog.__init__`; `main_window_lifecycle.py:196` launches it without an injected presenter or library service.
   - `pypost/ui/dialogs/mcp_servers_dialog.py` (1,520 LOC; `_McpServerEditor` 1,066 LOC): imports `BuiltinCollectionView`, `CreateWorkspaceCollection`, `CreateEnvironment`, `McpServerStatus`, `collect_mcp_tool_overview`, and (lazily at `:1160`) `LibraryRuntimeResolver`, calling `LibraryRuntimeResolver().prepare_environment(...)` (`:1178`) directly inside a `QDialog`.
   - `pypost/ui/dialogs/settings_dialog.py:15` imports `EncryptionMigrationService` and passes `storage` down into `EncryptionMigrationSection`.
2. **Widgets directly driving core services, `core/qt/` workers, or presenter helpers (`F-P1-004`):**
   - `pypost/ui/widgets/settings/encryption_migration_section.py:11,16,65`: directly instantiates `EncryptionMigrationService(storage)` and `EncryptionMigrationWorker` (`core/qt/`) inside a settings section widget.
   - `pypost/ui/widgets/environments/environment_list_widget.py:21-51`: directly imports `environment_export` (`write_export_file`), `environment_import` (`plan_import`), and `environment_ops` (`clone_environment`), embedding export/import workflows inside a `QListWidget` wrapper.
   - `pypost/ui/widgets/history_panel.py:25-26`: directly imports and invokes `HistoryManager` and `CurlGenerator` without a presenter (`doc/dev/presenter_architecture.md:88` documents a `HistoryPresenter` that does not exist in `pypost/ui/presenters/`).
   - `pypost/ui/widgets/mcp_client/mcp_client_tab.py:26` and `pypost/ui/widgets/websocket/websocket_tab.py:27`: widgets import `pypost.ui.presenters.tab_dirty` (`mcp_client_snapshot_from_tab`, `connection_snapshot_from_tab`) at top level — reverse widget → presenter coupling.
3. **Presenters coupled to concrete widgets & private helpers (`F-P2-005`):**
   - `tabs_presenter.py`, `env_presenter.py`, `collections_presenter.py`, `mcp_controls_presenter.py` import `PySide6.QtWidgets` and concrete `QDialog`/`QWidget` classes rather than view protocols.
   - `pypost/ui/presenters/websocket_presenter.py:31` imports private `_merge_url_and_params` from `pypost.ui.widgets.websocket.connection_editor`.
4. **`QThread` worker placement fragmentation (`F-P2-005`):**
   - `QThread` subclasses live across 4 distinct locations: **8** in `pypost/core/qt/` (`RequestWorker`, `CollectionStorageWorker`, `CollectionImportParseWorker`, `EnvironmentStorageWorker`, `EncryptionMigrationWorker`, `LibraryOperationWorker`, `WebSocketProbeRunner`, `WebSocketStreamExportWorker`), **2** in `pypost/ui/workers/` (`CollectionFetchWorker`, `ManifestDiscoveryWorker` — which execute `core.cancellation` + library fetches), **1** in `pypost/ui/presenters/mcp_client_worker.py` (`McpClientOutboundWorker`), and **3** UI-bound workers in `pypost/ui/widgets/` (`ResponseMaskWorker`, `FoldScanWorker`, `PasteJsonFormatWorker`).

---

## 6. MCP Server, Daemon & Agent Lifecycle Isolation (`AC-5`)

### Headless Daemon (`pypost/daemon.py`)

- **Import & GUI isolation (PASS):** `pypost.daemon` uses `PySide6.QtCore` (`QCoreApplication`, `QTimer`) and `DaemonRuntime` (`core/qt/daemon_runtime.py`) only. Subprocess import check confirms **0** `pypost.ui`, `pypost.agent`, `pypost.main`, `pypost.fixtures`, `PySide6.QtWidgets`, or `PySide6.QtGui` modules loaded; AST transitive closure reaches 109 `pypost.*` modules with 0 UI/agent/main/fixtures hits.
- **Lifecycle & error handling (PASS with minor P2 gap):** `daemon.py:33-76` resolves and validates paths via `daemon_config`, installs `SIGINT`/`SIGTERM` handlers with a 500 ms heartbeat `QTimer`, connects `aboutToQuit` to `runtime.shutdown()`, runs `DaemonRuntime` with strict config/snapshot loading (`daemon_storage.py`), watchdog startup deadline (`startup_timeout_ms=10_000`), idempotent `shutdown()`, and `get_zombie_thread_registry().shutdown(timeout=2.0)`.
- **Gap (`F-P2-002`):** `DaemonRuntime.start()` (`core/qt/daemon_runtime.py:125`) constructs `MCPServerRegistry(...)` without `library_service`, preventing library-sourced MCP server configurations from resolving in headless daemon mode; and `DaemonRuntime.shutdown()` (`:199-200`) calls private `self._registry._process_supervisor.shutdown()`.

### MCP Server Lifecycle (Thread & Process Modes)

- **Control chain:** `McpServerSettingsController` (`ui/mcp_server_controller.py`) → `MCPServerRegistry` (`core/mcp_server_registry.py`) → `MCPServerRunnerProtocol` (`ThreadServerRunner` / `ProcessServerRunner`) → `MCPServerManager` (`core/qt/mcp_server.py`) / `McpProcessSupervisor` (`core/mcp_process_supervisor.py`) → `mcp_worker_process.py` → `MCPServerImpl` / `MCPProxyServerImpl`.
- **Strengths:**
  - `MCPServerImpl` creates an isolated `RequestService` per inbound call (`_create_request_service()` at `mcp_server_impl.py:316`), enforces `McpSecretsPolicy` (`:294,305,313,380`), and stays cleanly separated from `MetricsServer` (`core/metrics_server.py`) and outbound `MCPClientService`.
  - `McpProcessSupervisor` manages spawn IPC, heartbeat, restart policies, RSS soft/hard limits, and `SIGTERM → SIGKILL` escalation; `mcp_worker_process` imports cleanly with `PySide6` blocked.
- **Gaps:**
  - `mcp_server_registry.py` and `mcp_server_runner.py` pull `PySide6.QtCore` and `core.qt.mcp_server` into non-`qt` `core/` (`F-P1-001`).
  - `websocket_mcp_tools.py:242-255` lazily imports `PySide6.QtCore` and `WebSocketProbeRunner` and calls `QCoreApplication.processEvents()`, violating Qt-free child worker isolation if a WebSocket probe tool is invoked in process mode (`F-P1-002`).
  - `MCPServerRegistry.stop_all()` (`mcp_server_registry.py:383-468`) stops individual runners concurrently but does not own `self._process_supervisor.shutdown()` (`F-P2-002`).

### Agent Integration Lifecycle (`pypost/agent/`)

- **Isolation (PASS):** `AgentAppSession` (`agent/lifecycle.py`) reuses `main.py:compose_app()` with isolated temporary `config_dir`/`data_dir` and ephemeral metrics port, pumps events without `app.exec()`, and shuts down cleanly via `MainWindow` teardown. `AgentUiAttachHost` (`agent/attach_ipc.py`) exposes `ui_*` over per-user `AF_UNIX` IPC only during interactive `main()`. `ui_actions_mcp.py` (`pypost-agent-ui-mcp`) is a completely separate stdio/HTTP sidecar never mounted on `MCPServerImpl`. Zero reverse imports from `ui/`, `core/`, or `daemon.py` into `pypost/agent/` exist.

---

## 7. ADR Conformance, SOLID/File-Cap Baselines & `PYPOST-684` Delta (`AC-6`)

### `ADR-001`–`ADR-010` Conformance Scorecard (`doc/adr/README.md`)

| ADR | Decision | Status | Conformance Verdict | Notes |
| --- | --- | --- | --- | --- |
| `ADR-001` | Presenter-based UI decomposition (`MainWindow` split) | Accepted | **Mostly Conforming (caveats)** | `MainWindow` at 462 LOC / class 414 LOC; `HistoryPresenter` documented in `presenter_architecture.md` does not exist; `LibraryPresenter` & `McpServersDialog` show new god-object growth (`F-P1-004`, `F-P2-004`). |
| `ADR-002` | Composition root & DI in `main.py` | Accepted | **Mostly Conforming (caveats)** | `compose_app()` injects 8 managers; `StateManager`, `StyleManager`, `MCPServerRegistry`, and `LibraryManagerService` remain outside `main.py` (`F-P1-003`, `F-P2-002`). |
| `ADR-003` | Async encrypted environment storage | Accepted | **Conforming** | `core/qt/environment_storage_{worker,gateway}.py` cleanly isolated in `core/qt/` using `QCoreApplication` and `StorageInterface`. |
| `ADR-004` | MCP server threading and lifecycle model | Accepted | **Drifted (`core/qt` leak)** | Threading (`MCPServerManager` in `core/qt/mcp_server.py`) holds; newer `MCPServerRegistry` and `MCPServerRunnerProtocol` placed Qt deps back into non-`qt` `core/` (`F-P1-001`), and process mode lacks an ADR entry (`F-P2-006`). |
| `ADR-005` | `MetricsManager` injection & Prometheus facade | Accepted | **Mostly Conforming (regression)** | Three `MetricsTrackerProtocol` implementations held; optional-guard regression in `WebSocketPresenter` and `MCPServerRegistry` (`F-P2-003`). |
| `ADR-006` | Sensitive data masking for history & logs | Accepted | **Conforming** | `SensitiveDataMaskingPolicy`, `SensitiveTextSanitizer`, `McpResponseSanitizer` enforced on `RequestService` and `MCPServerImpl`. |
| `ADR-007` | MCP inbound trust model | Accepted | **Conforming** | `McpSecretsPolicy` enforced across `MCPServerImpl`; loop-back defaults and `bind_address_validation` intact. |
| `ADR-008` | `TemplateService` central substitution | Accepted | **Conforming (minor fallback)** | Single `TemplateService` from `compose_app()`; `MainWindow` injects into `VariableHoverResolver` (`mixins.py:23` retains test fallback). |
| `ADR-009` | Collection tree presenter/actions split | Accepted | **Conforming** | `CollectionsPresenter` delegates to `CollectionTreeActions`, `CollectionImportActions`, `CollectionExportActions`, and `collections_panel`. |
| `ADR-010` | Request execution & HTTP client layering | Accepted | **Conforming** | `RequestWorker` → `RequestService` (`ExecuteRequestProtocol`) → `HTTPClient` (`HTTPClientProtocol`) intact. |

**Post-ADR subsystems missing from `doc/adr/README.md` (`F-P2-006`):**

1. Headless daemon runtime (`pypost/daemon.py`, `core/qt/daemon_runtime.py`, `doc/dev/daemon.md`)
2. Agent in-process lifecycle & UI attach IPC (`pypost/agent/`, `doc/dev/agent_lifecycle.md`, `doc/dev/agent_ui_actions_mcp.md`)
3. Collection Library manager & Git library service (`core/library_*`, `core/git_service.py`, `doc/dev/git_library_service.md`, `doc/dev/library_manager_ui.md`)
4. WebSocket client, stream & MCP probe architecture (`core/websocket_*`, `core/qt/websocket_*`, `doc/dev/websocket_architecture.md`)
5. Process-isolated MCP workers & supervisor (`core/mcp_process_supervisor.py`, `core/mcp_worker_process.py`, `doc/dev/mcp_process_isolation.md`)

### SOLID / File-Cap Baselines & Packaging Coverage

- **Monitored `FILE_CAPS` (`scripts/audit_baseline_metrics.py`):** All 18 capped modules pass `make check-baseline-metrics`, though `collections_presenter.py` is at 535/535 (0 headroom) and `ai-tasks/PYPOST-376/baseline-metrics.md` contains stale counts (`mcp_server_controller.py` listed at 788 vs 482 live; `tabs_presenter.py` 1,055 vs 1,080 live; `collections_presenter.py` 534 vs 535 live).
- **Top Unmonitored LOC Outliers (`F-P2-004`):** 55 modules exceed 250 LOC (`37` unmonitored); **17 unmonitored modules exceed 700 LOC**:
  - `pypost/core/mcp_server_registry.py`: **1,714 LOC** (`MCPServerRegistry`: 1,632 LOC)
  - `pypost/ui/presenters/library_presenter.py`: **1,708 LOC** (`LibraryPresenter`: 1,549 LOC)
  - `pypost/ui/dialogs/mcp_servers_dialog.py`: **1,520 LOC** (`_McpServerEditor`: 1,066 LOC, `McpServersDialog`: 373 LOC)
  - `pypost/core/mcp_process_supervisor.py`: **1,303 LOC** (`McpProcessSupervisor`: 1,202 LOC)
  - `pypost/core/git_service.py`: **1,224 LOC** (`GitLibraryService`: 1,146 LOC)
  - `pypost/ui/widgets/websocket/stream_view.py`: **1,170 LOC** (`WebSocketStreamView`: 559 LOC, `StreamDetailPane`: 263 LOC)
  - `pypost/ui/widgets/library_manager_panel.py`: **920 LOC** (`LibraryListWidget`: 404 LOC, `LibraryDetailWidget`: 261 LOC)
  - `pypost/ui/mcp_persistence_transaction.py`: **857 LOC**
  - `pypost/core/metrics_registry.py`: **851 LOC** (`MetricsRegistry`: 748 LOC)
  - `pypost/ui/widgets/websocket/presets_panel.py`: **832 LOC** (`WebSocketPresetsPanel`: 761 LOC)
  - `pypost/ui/dialogs/import_collection_variables_dialog.py`: **822 LOC** (`ImportCollectionVariablesDialog`: 725 LOC)
  - `pypost/ui/presenters/collection_import_actions.py`: **779 LOC** (`CollectionImportActions`: 699 LOC)
  - `pypost/ui/dialogs/library_dialogs.py`: **767 LOC** (`LibraryManagerDialog`: 411 LOC)
  - `pypost/core/encryption_migration.py`: **752 LOC** (`EncryptionMigrationService`: 590 LOC)
  - `pypost/core/library_collection_import.py`: **738 LOC** (`LibraryCollectionImportService`: 544 LOC)
  - `pypost/core/metrics_otel.py`: **737 LOC** (`OtelMetricsTracker`: 675 LOC)
  - `pypost/ui/widgets/request_editor.py`: **734 LOC** (`RequestWidget`: 422 LOC)
  - Additionally `pypost/core/request_service.py` grew from 95 → **444 LOC** with `cap=None` in `FILE_CAPS`.
- **Packaging & mypy coverage (`F-P3-001`, `F-P3-002`):**
  - `pyproject.toml` `[tool.setuptools] packages` omits `pypost.ui.models`, `pypost.ui.views`, and `pypost.ui.workers` (all 3 have `__init__.py` and are imported at runtime from `ui/dialogs/import_collection_variables_dialog.py` and `ui/dialogs/settings_dialog.py`). `pypost/ui/styles/` and `pypost/ui/theme/` lack `__init__.py` (relying on PEP 420 implicit namespace packages).
  - `mypy` (`pyproject.toml:76`, `scripts/check_mypy_baseline.py:26`) covers `pypost/core`, `pypost/models`, `pypost/ui` only (175 baselined errors), excluding `pypost/agent/`, `pypost/main.py`, and `pypost/daemon.py`.

### `PYPOST-684` Delta Verification

| PYPOST-684 Item | Prior Follow-up | Status Today | Verification Evidence |
| --- | --- | --- | --- |
| `L-004` / `D-001`: `StyleManager` core → ui | `PYPOST-692` | **Remediated & Holding** | `pypost/core/style_manager.py` deleted; moved to `pypost/ui/styles/style_manager.py`; zero `core → ui` edges. |
| `L-001` / `D-004`: Qt in `core/` | `PYPOST-693` | **Partially Resolved / Regressed** | 22 Qt glue modules isolated in `core/qt/`, but `mcp_server_registry.py`, `mcp_server_runner.py`, and `websocket_mcp_tools.py` re-introduced `PySide6.QtCore`/`core.qt` imports in non-`qt` `core/`. |
| `S-HIST-003` / `MainWindow` DI | `PYPOST-694`, `PYPOST-695` | **Remediated & Holding** | `compose_app()` in `pypost/main.py` now constructs and injects `HistoryManager`, `StorageManager`, `RequestManager`, `MCPServerManager`. |
| `L-003`: `request_sync.is_tab_dirty` in core | `PYPOST-696` | **Remediated & Holding** | `pypost/core/request_sync.py` removed; split into `core/request_persisted_fields.py` and `ui/presenters/tab_dirty.py`. |
| `S-TMPL-003`: Dual `TemplateService` hover | `PYPOST-697` | **Partially Resolved** | `MainWindow.__init__:69` wires composition-root instance via `VariableHoverResolver.set_template_service()`; `ui/widgets/mixins.py:23` retains module-level fallback. |
| `S-HTTP-003`: `RequestWorker` injection | `PYPOST-698` | **Remediated & Holding** | `RequestWorker` (`core/qt/worker.py:51-52`) accepts `service` and `service_factory` (`ExecuteRequestProtocol`). |
| `L-006`: Unused `utils/` package | `PYPOST-699` | **Remediated & Holding** | `pypost/utils/` removed completely. |
| `S-TMPL-004`: `template_service.py` LOC cap | `PYPOST-700` | **Holding** | 264 LOC vs 265 cap (helpers split to `template_service_render.py`). |
| `S-HIST-004`: MCP inbound no history | `PYPOST-701` | **Accepted / Unchanged** | `MCPServerImpl._create_request_service()` intentionally omits `history_manager`. |
| `R-P3-004`: `main.py` duplicate `PyPostStyle` | `PYPOST-702` | **Remediated & Holding** | `main.py` delegates styling to `MainWindow.apply_settings()` → `StyleManager`. |
| `L-005`: `fixtures/` isolated | — | **Holding** | Zero production imports of `pypost.fixtures`. |
| `D-002` / `D-003` / `D-005`: `models/`, `TYPE_CHECKING`, smoke | — | **Holding (new `models` SCC)** | `models/` has zero upward imports; internal `models.py ↔ websocket.py` cycle added. |
| `D-006`: Protocol seams | — | **Partially Resolved** | New `LibraryManagerProtocol` and `MetricsTrackerProtocol` have wiring/guard bypasses (`F-P1-003`, `F-P2-003`). |

---

## 8. Consolidated Findings & Prioritized Recommendations (`AC-7`, `AC-8`)

### Findings Index

| ID | Severity | Title | Primary Location(s) | Rule / ADR | Follow-up Jira |
| --- | --- | --- | --- | --- | --- |
| `F-P1-001` | **P1** | `PySide6.QtCore` and `core.qt` bleed into non-Qt `core/` MCP registry & runner | `pypost/core/mcp_server_registry.py:14,26`, `pypost/core/mcp_server_runner.py:14` | `testability.md`, `PYPOST-693`, `ADR-004` | *Pending Step 7* |
| `F-P1-002` | **P1** | Deferred `PySide6.QtCore` / `core.qt` dependency in `websocket_mcp_tools.py` | `pypost/core/websocket_mcp_tools.py:242-255` | `testability.md`, `mcp_process_isolation.md` | *Pending Step 7* |
| `F-P1-003` | **P1** | `LibraryManagerProtocol` bypassed via concrete coupling & duplicate instantiation | `pypost/ui/main_window.py:105-125`, `pypost/ui/mcp_server_controller.py:70-73`, `pypost/ui/presenters/collection_import_actions.py:534-536`, `pypost/ui/presenters/library_presenter.py:183-217`, `pypost/core/mcp_server_registry.py:822,1197` | `ADR-002`, `LibraryManagerProtocol` | *Pending Step 7* |
| `F-P1-004` | **P1** | Presentation boundary erosion: dialogs/widgets construct presenters or embed business orchestration | `pypost/ui/dialogs/library_dialogs.py:36,378`, `pypost/ui/dialogs/mcp_servers_dialog.py:31-36,1160-1184`, `pypost/ui/widgets/settings/encryption_migration_section.py:11,16,65`, `pypost/ui/widgets/environments/environment_list_widget.py:21-51`, `pypost/ui/widgets/history_panel.py:25-26`, `pypost/ui/widgets/mcp_client/mcp_client_tab.py:26`, `pypost/ui/widgets/websocket/websocket_tab.py:27` | `ADR-001`, `presenter_architecture.md` | *Pending Step 7* |
| `F-P2-001` | **P2** | Top-level & runtime circular import cycles (2 top-level, 6 runtime SCCs) | `pypost/models/{models,websocket}.py`, `pypost/ui/presenters/__init__.py` cluster, `pypost/ui/dialogs/settings_dialog.py` ↔ `ui/widgets/settings/`, `core/key_sources/`, `template_service`, `cancellation` | Layer DAG / import hygiene | *Pending Step 7* |
| `F-P2-002` | **P2** | Partial composition-root leaks & private `_process_supervisor` reach-through | `pypost/ui/main_window.py:90,93,112`, `pypost/core/qt/daemon_runtime.py:125,199-200`, `pypost/core/mcp_server_registry.py:383-468`, `pypost/ui/widgets/mixins.py:23` | `ADR-002`, `testability.md`, `daemon.md` | *Pending Step 7* |
| `F-P2-003` | **P2** | `MetricsTrackerProtocol` optional-guard regressions & concrete `QtWebSocketTransport` coupling | `pypost/ui/presenters/websocket_presenter.py:75,200-553`, `pypost/core/mcp_server_registry.py:115,1708`, `pypost/core/qt/websocket_probe_runner.py:41,243` | `ADR-005`, `testability.md`, `PYPOST-799` | *Pending Step 7* |
| `F-P2-004` | **P2** | Unmonitored god-object / LOC growth outside `FILE_CAPS` & stale snapshot | `scripts/audit_baseline_metrics.py`, `ai-tasks/PYPOST-376/baseline-metrics.md`, 17 unmonitored files >700 LOC (`mcp_server_registry.py` 1,714, `library_presenter.py` 1,708, `mcp_servers_dialog.py` 1,520, etc.) | `solid_audit.md`, `ADR-001` | *Pending Step 7* |
| `F-P2-005` | **P2** | UI `QThread` worker placement fragmentation & presenter-to-widget coupling | `pypost/ui/workers/`, `pypost/ui/presenters/mcp_client_worker.py`, `pypost/ui/presenters/websocket_presenter.py:31` | `presenter_architecture.md`, `testability.md` | *Pending Step 7* |
| `F-P2-006` | **P2** | ADR index & `doc/dev/` drift (`HistoryPresenter` ghost, 5 unindexed subsystems) | `doc/adr/README.md`, `doc/dev/architecture.md`, `doc/dev/presenter_architecture.md:25,88`, `doc/dev/testability.md` | `doc/adr/README.md` governance | *Pending Step 7* |
| `F-P3-001` | **P3** | `pyproject.toml` omits 3 UI subpackages; 2 UI dirs lack `__init__.py` | `pyproject.toml:53-60`, `pypost/ui/{models,views,workers}/`, `pypost/ui/{styles,theme}/` | Packaging hygiene | *Pending Step 7* |
| `F-P3-002` | **P3** | `mypy` typecheck gate excludes `pypost/agent/`, `main.py`, and `daemon.py` | `pyproject.toml:76`, `scripts/check_mypy_baseline.py:26` | `static_type_checking.md` | *Pending Step 7* |
| `F-P3-003` | **P3** | Inbound MCP execution omits `HistoryManager` (accepted asymmetry) | `pypost/core/mcp_server_impl.py:316-322` | `mcp_integration.md`, `PYPOST-701` | Accepted / Track (`PYPOST-701`) |

---

### Detailed Finding Cards

#### `F-P1-001` — `PySide6.QtCore` and `core.qt` bleed into non-Qt `core/` MCP registry & runner

- **Severity:** **P1 — High**
- **Location:** `pypost/core/mcp_server_registry.py:14,26,83` (`QObject`, `Signal`, `MCPServerManager`); `pypost/core/mcp_server_runner.py:14,59` (`MCPServerManager`)
- **Rule / ADR:** `doc/dev/testability.md#qt-integration-layer` (`PYPOST-693`), `ADR-004`
- **Impact:** Breaks the Qt-free `pypost/core/` invariant; these are the only 2 of 136 non-`qt` core modules that raise `ImportError` when `PySide6` is absent, blocking pure-Python reuse and lightweight unit testing of MCP registry logic without a Qt runtime.
- **High-Level Remediation Direction:** Extract Qt signal emission and `ThreadServerRunner` / `MCPServerManager` binding into `pypost/core/qt/`, keeping `MCPServerRegistry` and `MCPServerRunnerProtocol` / `ProcessServerRunner` pure Python with callback hooks or observer protocols.

#### `F-P1-002` — Deferred `PySide6.QtCore` / `core.qt` dependency in `websocket_mcp_tools.py`

- **Severity:** **P1 — High**
- **Location:** `pypost/core/websocket_mcp_tools.py:33-34,242-255` (`QCoreApplication.processEvents()`, `WebSocketProbeRunner`)
- **Rule / ADR:** `doc/dev/testability.md#qt-integration-layer`, `pypost/core/mcp_worker_process.py:3`
- **Impact:** Although deferred to avoid import-time failure, invoking a WebSocket probe MCP tool at runtime pulls `PySide6.QtCore`, `QtNetwork`, `QtWebSockets`, and `QThread` into an ostensibly Qt-free core module and into `mcp_worker_process` child processes that run without a `QCoreApplication` event loop.
- **High-Level Remediation Direction:** Introduce a Qt-free WebSocket probe implementation (or inject a probe-runner protocol from the host runtime) so `websocket_mcp_tools.py` never imports `PySide6` or pumps `QCoreApplication`.

#### `F-P1-003` — `LibraryManagerProtocol` bypassed via concrete coupling & duplicate instantiation

- **Severity:** **P1 — High**
- **Location:** `pypost/ui/main_window.py:105-125`; `pypost/ui/mcp_server_controller.py:70-73`; `pypost/ui/presenters/collection_import_actions.py:534-536`; `pypost/ui/presenters/library_presenter.py:25-27,183-217`; `pypost/core/mcp_server_registry.py:822,1197-1205`; `pypost/ui/main_window_lifecycle.py:196`
- **Rule / ADR:** `ADR-002`, `LibraryManagerProtocol` (`pypost/core/library_manager_protocol.py`)
- **Impact:** Up to three unshared `LibraryManagerService` instances are constructed lazily across UI controllers/presenters/dialogs, risking divergent cached diagnostics/overlay state, preventing single-seam mocking at `MainWindow`, and leaving `MCPServerRegistry` relying on untyped `getattr` calls.
- **High-Level Remediation Direction:** Instantiate one `LibraryManagerService` in `main.py:compose_app()`, inject it through `MainWindow` into `CollectionsPresenter`, `McpServerSettingsController`, and `LibraryManagerDialog`, and define explicit protocol methods for `resolve_path` and library operations used by `LibraryPresenter` / `MCPServerRegistry`.

#### `F-P1-004` — Presentation boundary erosion across UI dialogs and widgets

- **Severity:** **P1 — High**
- **Location:** `pypost/ui/dialogs/library_dialogs.py:36,378`; `pypost/ui/dialogs/mcp_servers_dialog.py:31-36,1160-1184`; `pypost/ui/dialogs/settings_dialog.py:15`; `pypost/ui/widgets/settings/encryption_migration_section.py:11,16,65`; `pypost/ui/widgets/environments/environment_list_widget.py:21-51`; `pypost/ui/widgets/history_panel.py:25-26`; `pypost/ui/widgets/mcp_client/mcp_client_tab.py:26`; `pypost/ui/widgets/websocket/websocket_tab.py:27`
- **Rule / ADR:** `ADR-001`, `doc/dev/presenter_architecture.md`
- **Impact:** Business workflows (environment import/export file I/O, library variable runtime resolution, encryption migration workers, history replay/cURL generation) execute directly inside `QWidget`/`QDialog` classes instead of presenters, inflating dialog LOC (up to 1,520 LOC) and forcing heavy Qt widget harnesses for business-logic tests.
- **High-Level Remediation Direction:** Inject `LibraryPresenter` into `LibraryManagerDialog` from `MainWindow`; extract presenter/coordinator objects for `McpServersDialog`, `EncryptionMigrationSection`, `EnvironmentListWidget` import/export, and `HistoryPanel`; move tab snapshot helpers out of `ui/presenters/tab_dirty.py` or invert via view interfaces.

#### `F-P2-001` — Top-level and runtime circular import cycles

- **Severity:** **P2 — Medium**
- **Location:** `pypost/models/{models,websocket}.py`; `pypost/ui/presenters/__init__.py` + `tabs_presenter*` cluster; `pypost/ui/dialogs/settings_dialog.py` ↔ `ui/widgets/settings/{__init__,retry_policy_section,server_bind_section}.py`; `core/key_sources/{factory,secret_store}.py`; `core/{template_service,environment_variable_resolver}.py`; `core/{cancellation,zombie_thread_registry}.py`
- **Rule / ADR:** Acyclic package/module graph
- **Impact:** Creates import-order fragility (`models.websocket` requires `try/except ImportError` + post-hoc `model_rebuild()`), masks coupling behind local imports, and causes 10 presenter modules to form a single SCC.
- **High-Level Remediation Direction:** Move `McpToolParam` to a shared leaf model (`pypost/models/mcp_tool.py` or similar) to break the `models` top-level cycle; remove eager concrete re-exports or cross-submodule imports in `ui/presenters/__init__.py`; extract settings validation warning helpers out of `settings_dialog.py`; invert or split shared utilities in the three `core/` lazy-import pairs.

#### `F-P2-002` — Partial composition-root leaks & private `_process_supervisor` reach-through

- **Severity:** **P2 — Medium**
- **Location:** `pypost/ui/main_window.py:90,93,112`; `pypost/core/qt/daemon_runtime.py:125,199-200`; `pypost/core/mcp_server_registry.py:383-468`; `pypost/ui/widgets/mixins.py:23`
- **Rule / ADR:** `ADR-002`, `doc/dev/testability.md`, `doc/dev/daemon.md`
- **Impact:** `DaemonRuntime` cannot run library-sourced MCP server configurations because it omits `library_service` when creating `MCPServerRegistry`, and its shutdown reaches into private `self._registry._process_supervisor.shutdown()` because `MCPServerRegistry.stop_all()` does not invoke supervisor shutdown for desktop `main.py`. `MainWindow` still builds `StateManager`, `StyleManager`, and `McpServerSettingsController` internally.
- **High-Level Remediation Direction:** Have `MCPServerRegistry.stop_all()` own `_process_supervisor.shutdown()`; pass `library_service` (when configured) in `DaemonRuntime`; consider elevating `StateManager`/`MCPServerRegistry` construction to `compose_app()`.

#### `F-P2-003` — `MetricsTrackerProtocol` optional-guard regressions & concrete `QtWebSocketTransport` coupling

- **Severity:** **P2 — Medium**
- **Location:** `pypost/ui/presenters/websocket_presenter.py:75,200,218,369,385,397,414,457,512,514,553`; `pypost/core/mcp_server_registry.py:115,1708`; `pypost/core/qt/websocket_probe_runner.py:41,243`
- **Rule / ADR:** `ADR-005`, `doc/dev/testability.md` (`PYPOST-799`), `WebSocketTransport` protocol
- **Impact:** Re-introduces `if self._metrics is not None and hasattr(...)` branching eliminated across the codebase in `PYPOST-799`, weakening protocol guarantees; `WebSocketProbeRunner` hardcodes `QtWebSocketTransport()` instead of taking an injectable transport factory.
- **High-Level Remediation Direction:** Normalize `metrics` with `resolve_metrics(metrics)` in `WebSocketPresenter` and `MCPServerRegistry` and remove `is not None` / `hasattr` guards; inject a `Callable[[], WebSocketTransport]` factory in `WebSocketProbeRunner`.

#### `F-P2-004` — Unmonitored god-object / LOC growth outside `FILE_CAPS` & stale baseline snapshot

- **Severity:** **P2 — Medium**
- **Location:** `scripts/audit_baseline_metrics.py`, `ai-tasks/PYPOST-376/baseline-metrics.md`, plus 17 unmonitored modules >700 LOC (notably `mcp_server_registry.py` 1,714, `library_presenter.py` 1,708, `mcp_servers_dialog.py` 1,520, `mcp_process_supervisor.py` 1,303, `git_service.py` 1,224, `stream_view.py` 1,170) and uncapped `request_service.py` (444 LOC)
- **Rule / ADR:** `doc/dev/solid_audit.md`, `ADR-001`
- **Impact:** While the 18 legacy files stay under `FILE_CAPS`, new subsystems have accumulated multi-responsibility >1,200 LOC classes completely invisible to CI cap enforcement, and `baseline-metrics.md` drifts from live LOC counts.
- **High-Level Remediation Direction:** Split top >1,000 LOC modules along cohesion boundaries (registry persistence/reconfig vs runner lifecycle, library presenter git ops vs projection, editor sections out of `mcp_servers_dialog.py`), add new core/UI/agent modules to `FILE_CAPS`, and refresh `baseline-metrics.md`.

#### `F-P2-005` — UI `QThread` worker placement fragmentation & presenter-to-widget coupling

- **Severity:** **P2 — Medium**
- **Location:** `pypost/ui/workers/{collection_fetch_worker,manifest_discovery_worker}.py`, `pypost/ui/presenters/mcp_client_worker.py`, `pypost/ui/presenters/websocket_presenter.py:31`
- **Rule / ADR:** `doc/dev/presenter_architecture.md`, `doc/dev/testability.md`
- **Impact:** `QThread` workers bridging `core` services (`CollectionFetchWorker`, `ManifestDiscoveryWorker`, `McpClientOutboundWorker`) live across `ui/workers/` and `ui/presenters/` rather than `core/qt/` (where 8 sibling `QThread` workers live), while presenters import concrete widget modules and private helpers (`_merge_url_and_params`).
- **High-Level Remediation Direction:** Establish and enforce a single placement rule (`core/qt/` for core-service async workers vs `ui/` for pure view-rendering workers like folding/highlighting), expose `_merge_url_and_params` in a shared non-widget helper, and introduce view protocols where presenters currently instantiate dialogs directly.

#### `F-P2-006` — ADR index (`doc/adr/README.md`) & `doc/dev/` architectural drift

- **Severity:** **P2 — Medium**
- **Location:** `doc/adr/README.md`, `doc/dev/architecture.md:9`, `doc/dev/presenter_architecture.md:25,88`, `doc/dev/testability.md:49,336-352`
- **Rule / ADR:** `doc/adr/README.md#how-to-add-a-decision`
- **Impact:** Five major post-PYPOST-684 subsystems (`daemon.py`, `agent/`, `library_manager*`, `websocket_*`, `McpProcessSupervisor`) have no ADR entries; `architecture.md` still reports 141 modules; `presenter_architecture.md` documents a non-existent `HistoryPresenter`; `testability.md` omits `MainWindow(mcp_registry=...)` in its table.
- **High-Level Remediation Direction:** Add `ADR-011`–`ADR-015` rows to `doc/adr/README.md`, synchronize `doc/dev/architecture.md`, `presenter_architecture.md`, `testability.md`, and `architecture_audit.md`.

#### `F-P3-001` — `pyproject.toml` omits 3 UI subpackages; 2 UI dirs lack `__init__.py`

- **Severity:** **P3 — Low**
- **Location:** `pyproject.toml:53-60`; `pypost/ui/{models,views,workers}/`; `pypost/ui/{styles,theme}/`
- **Rule / ADR:** Package distribution & `check-package-data` completeness
- **Impact:** Built wheels using explicit `[tool.setuptools] packages` omit `pypost.ui.models`, `pypost.ui.views`, and `pypost.ui.workers`, which are imported by `ImportCollectionVariablesDialog` and `SettingsDialog`; `ui/styles/` and `ui/theme/` rely on implicit PEP 420 namespace packages.
- **High-Level Remediation Direction:** Add `pypost.ui.models`, `pypost.ui.views`, `pypost.ui.workers`, `pypost.ui.styles`, and `pypost.ui.theme` to `pyproject.toml` (with `__init__.py` in `styles/` and `theme/`) or switch to package discovery and extend `check-package-data` to verify wheel importability.

#### `F-P3-002` — `mypy` typecheck gate excludes `pypost/agent/`, `pypost/main.py`, and `pypost/daemon.py`

- **Severity:** **P3 — Low**
- **Location:** `pyproject.toml:76`; `scripts/check_mypy_baseline.py:26`
- **Rule / ADR:** `doc/dev/static_type_checking.md`
- **Impact:** Entry points (`main.py`, `daemon.py`) and all 11 `pypost/agent/` modules bypass static type verification in `make typecheck`.
- **High-Level Remediation Direction:** Extend `MYPY_PATHS` and `pyproject.toml` `[tool.mypy] files` to cover `pypost/agent`, `pypost/main.py`, and `pypost/daemon.py`.

#### `F-P3-003` — Inbound MCP execution omits `HistoryManager` (accepted documented asymmetry)

- **Severity:** **P3 — Low (Accepted / Documented)**
- **Location:** `pypost/core/mcp_server_impl.py:316-322`
- **Rule / ADR:** `doc/dev/mcp_integration.md`, `PYPOST-701`
- **Impact:** Inbound MCP tool calls do not append to GUI execution history; intentionally documented behavior retained for traceability.
- **High-Level Remediation Direction:** Keep as accepted design choice (`PYPOST-701`); revisit only if headless/MCP audit logging parity is requested.
