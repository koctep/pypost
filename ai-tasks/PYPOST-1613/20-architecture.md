# PYPOST-1613: Architecture and Package Boundaries Audit Methodology

## Research

### Evolution Since PYPOST-684

The prior boundary audit ([PYPOST-684](../PYPOST-684/30-audit-report.md), 2026-06-12) inspected **141** Python modules (`core/` 68, `ui/` 61, `models/` 6, root/fixtures 6) and produced 11 follow-up remediation items (`PYPOST-692`–`PYPOST-702`). Since then, core structural remediations landed—including `core/qt/` extraction (`PYPOST-693`), `StyleManager` relocation to `ui/styles/` (`PYPOST-692`), `HistoryManager` and manager injection at `main.py` (`PYPOST-694`, `PYPOST-695`), `request_sync` cleanup (`PYPOST-696`), and `utils/` removal (`PYPOST-699`)—while the codebase more than doubled in scope.

A live inventory of `pypost/` (excluding `__pycache__`) shows **333** Python modules across expanded subsystems:

| Package / Entry Point | PYPOST-684 (2026-06) | Current Tree | Key Additions / Changes |
| --- | ---: | ---: | --- |
| Root (`main.py`, `daemon.py`, `__init__.py`, `__main__.py`, `version.py`) | 2 | 5 | Added `daemon.py`, `__main__.py`, shared `compose_app()` in `main.py` |
| `pypost/core/` (incl. `core/qt/` 22, `core/key_sources/` 10) | 68 | 158 | `core/qt/` integration split, `MCPServerRegistry` / process supervisor / worker IPC, library & git services, WebSocket engine, daemon config/storage |
| `pypost/models/` | 6 | 12 | Library, WebSocket, MCP client, collection/environment extensions |
| `pypost/ui/` (`widgets/` 66, `presenters/` 31, `dialogs/` 11, root 17, `delegates/` 5, `styles/` 3, `models/` 3, `workers/` 3, `views/` 2, `theme/` 1) | 61 | 142 | `McpServerSettingsController`, `McpControlsPresenter`, `McpClientPresenter`, `LibraryPresenter`, `WebSocketPresenter`, `ui/workers/`, `ui/models/`, `ui/views/` |
| `pypost/agent/` | 0 | 11 | `AgentAppSession`, `AgentUiAttachHost`, `ui_actions_mcp` sidecar, `ui_drive`, `ui_snapshot`, `ui_wait`, `seed_loader`, `tree_index` |
| `pypost/fixtures/` | 1 | 5 | Expanded MCP/integration test fixtures |
| **Total** | **141** | **333** | **+192 modules (+136%)** |

### Authoritative Baselines

All audit checks evaluate observed code against these repository baselines:

- **ADR Index:** [doc/adr/README.md](../../doc/adr/README.md) (`ADR-001` through `ADR-010`)
- **Layering & Boundary Docs:** [architecture.md](../../doc/dev/architecture.md), [architecture_audit.md](../../doc/dev/architecture_audit.md), [testability.md](../../doc/dev/testability.md)
- **Subsystem Contracts:** [presenter_architecture.md](../../doc/dev/presenter_architecture.md), [daemon.md](../../doc/dev/daemon.md), [agent_lifecycle.md](../../doc/dev/agent_lifecycle.md), [mcp_integration.md](../../doc/dev/mcp_integration.md), [collection_import.md](../../doc/dev/collection_import.md), [git_library_service.md](../../doc/dev/git_library_service.md), [websocket_architecture.md](../../doc/dev/websocket_architecture.md)
- **Maintainability & Regression Gates:** [solid_audit.md](../../doc/dev/solid_audit.md), [scripts/audit_baseline_metrics.py](../../scripts/audit_baseline_metrics.py), [ai-tasks/PYPOST-376/baseline-metrics.md](../PYPOST-376/baseline-metrics.md), [scripts/check_mypy_baseline.py](../../scripts/check_mypy_baseline.py), [mypy-baseline.json](../../mypy-baseline.json)

## Implementation Plan

Because PYPOST-1613 is a read-only architecture and boundary audit, execution proceeds directly through structured analysis and reporting without changing production or test files:

1. **Step 2 (this document):** Lock audit scope, AST/import-graph rules, contract/lifecycle checklists, ADR/SOLID verification plan, `P0`–`P3` severity rubric, and `30-audit-report.md` structure.
2. **Step 3 (Failing Repro):** `N/A — no behavioral change (audit/analysis only)`.
3. **Step 4 (Audit Execution):** Execute Phases 1–6 (automated read-only AST/import-graph extraction, SCC cycle scan, baseline/typecheck gate runs via `make`, manual seam tracing across protocols/presenters/MCP/daemon/agent, and `PYPOST-684` delta verification) and produce `ai-tasks/PYPOST-1613/30-audit-report.md`.
4. **Step 5 (Cleanup Verification):** Verify markdown formatting, link validity, and `git status` cleanliness (zero production/test diffs) in `ai-tasks/PYPOST-1613/40-code-cleanup.md`.
5. **Step 6 (Observability):** Record audit applicability assessment in `ai-tasks/PYPOST-1613/50-observability.md` (no runtime telemetry changes in scope).
6. **Step 7 (Tech Debt & Jira Follow-ups):** Distill actionable `P0`–`P3` findings into `ai-tasks/PYPOST-1613/60-tech-debt.md` and create linked Jira follow-up tickets (`AC-8`).
7. **Step 8 (Dev Docs):** Update `doc/dev/architecture_audit.md` (or record `N/A` in `00-roadmap.md` if doc updates are deferred to follow-up tickets).

**Mandatory — Failing Repro (next Step 3):** `N/A — no behavioral change (audit/analysis only)`. No production source code, runtime behavior, or automated test suite is modified in PYPOST-1613; all remediation changes will be tracked in follow-up Jira tickets that supply their own Step 3 failing repros.

## Architecture

### Intended Layer Model and Dependency Rules

```mermaid
flowchart TB
    MAIN["pypost/main.py<br/>(Desktop Composition Root)"]
    DAEMON["pypost/daemon.py<br/>(Headless Composition Root)"]
    AGENT["pypost/agent/<br/>(In-Process Harness, IPC, UI Sidecar)"]
    UI["pypost/ui/<br/>(MainWindow, Presenters, Widgets, Dialogs, Workers)"]
    CORE_QT["pypost/core/qt/<br/>(QCoreApplication/QThread/Signal Glue)"]
    CORE["pypost/core/<br/>(Qt-Free Domain Services, Protocols, Key Sources)"]
    MODELS["pypost/models/<br/>(Schemas & Data Models Only)"]
    FIXT["pypost/fixtures/<br/>(Test-Only Fixtures)"]

    MAIN --> UI
    MAIN --> CORE_QT
    MAIN --> CORE
    MAIN --> MODELS
    MAIN -. lazy attach IPC .-> AGENT

    DAEMON --> CORE_QT
    DAEMON --> CORE
    DAEMON --> MODELS

    AGENT --> MAIN
    AGENT --> UI
    AGENT --> CORE_QT
    AGENT --> CORE
    AGENT --> MODELS

    UI --> CORE_QT
    UI --> CORE
    UI --> MODELS

    CORE_QT --> CORE
    CORE_QT --> MODELS

    CORE --> MODELS
```

#### Allowed Dependency Matrix

| Source Layer | Allowed Internal Imports | Allowed Framework / Boundary | Forbidden Imports (Violation) |
| --- | --- | --- | --- |
| `pypost/models/` | `pypost.models` | stdlib, `pydantic`, `typing` | `pypost.core`, `pypost.ui`, `pypost.agent`, `pypost.main`, `pypost.daemon`, `pypost.fixtures`, `PySide6` |
| `pypost/core/` (excl. `core/qt/`) | `pypost.core` (Qt-free), `pypost.models` | stdlib, HTTP/MCP/crypto/YAML/Jinja2 libs | `pypost.ui`, `pypost.agent`, `pypost.main`, `pypost.daemon`, `pypost.fixtures`, `PySide6.QtWidgets`, `PySide6.QtGui`, direct `PySide6.QtCore` (must isolate in `core/qt/`), runtime `pypost.core.qt` in pure-domain modules |
| `pypost/core/qt/` | `pypost.core.qt`, `pypost.core`, `pypost.models` | `PySide6.QtCore` (and explicit non-widget Qt modules if justified) | `pypost.ui`, `pypost.agent`, `pypost.main`, `pypost.daemon`, `pypost.fixtures`, `PySide6.QtWidgets`, `PySide6.QtGui` |
| `pypost/ui/` | `pypost.ui`, `pypost.core`, `pypost.core.qt`, `pypost.models` | `PySide6.*` (`QtWidgets`, `QtGui`, `QtCore`) | `pypost.agent`, `pypost.main`, `pypost.daemon`, `pypost.fixtures` |
| `pypost/agent/` | `pypost.agent`, `pypost.main`, `pypost.ui`, `pypost.core`, `pypost.models` | `PySide6.*`, `mcp`, `uvicorn`, `starlette` | `pypost.daemon`, `pypost.fixtures` (in non-test agent paths) |
| `pypost/main.py` | `pypost.ui`, `pypost.core`, `pypost.core.qt`, `pypost.models`, lazy `pypost.agent.attach_ipc` | `PySide6.QtWidgets.QApplication` | `pypost.daemon`, `pypost.fixtures` |
| `pypost/daemon.py` | `pypost.core`, `pypost.core.qt`, `pypost.models` | `PySide6.QtCore.QCoreApplication` | `pypost.ui`, `pypost.agent`, `pypost.main`, `pypost.fixtures`, `PySide6.QtWidgets`, `PySide6.QtGui` |
| `pypost/fixtures/` | `pypost.fixtures`, `pypost.models`, `pypost.core` | test helpers only | Never imported by any production module outside `pypost/fixtures/` |

### Concrete Audit Methodology (6 Phases)

```mermaid
flowchart LR
    P1["Phase 1<br/>AST Import Graph"] --> P2["Phase 2<br/>Cycle & Isolation Checks"]
    P2 --> P3["Phase 3<br/>Protocol & Seam Audit"]
    P3 --> P4["Phase 4<br/>UI Presenter/Widget Audit"]
    P4 --> P5["Phase 5<br/>MCP & Daemon Isolation"]
    P5 --> P6["Phase 6<br/>ADR, SOLID & PYPOST-684 Delta"]
    P6 --> RPT["30-audit-report.md"]
```

#### Phase 1 — AST Import-Graph & Layer-Boundary Scan

Run a read-only Python `ast` analyzer (in-memory via `python3 -c` / scratch script outside git-tracked files, never modifying `pypost/` or `tests/`) across all 333 `.py` files under `pypost/`:

1. **Import classification per edge `(source_module, target_module)`:**
   - **Unconditional top-level** (`ast.Import` / `ast.ImportFrom` at module scope or unconditional `if` blocks)
   - **`TYPE_CHECKING`-guarded** (inside `if TYPE_CHECKING:` or `if typing.TYPE_CHECKING:`)
   - **Deferred / local** (inside `def`, `async def`, `class` methods, or `try/except`)
2. **Boundary violation queries:**
   - Flag every `models/` → `{core, ui, agent, main, daemon, fixtures, PySide6}` edge.
   - Flag every `core/` (non-`qt/`) → `{ui, agent, main, daemon, fixtures}` edge.
   - Flag every `core/` (non-`qt/`) → `PySide6.*` or `pypost.core.qt.*` edge (distinguishing `QtWidgets`/`QtGui` leaks from `QtCore` bleed outside `core/qt/`).
   - Flag every `core/qt/` → `{ui, agent, PySide6.QtWidgets, PySide6.QtGui}` edge.
   - Flag every `ui/` → `{agent, main, daemon, fixtures}` edge.
   - Flag every production import of `pypost.fixtures`.
3. **Transitive closure check for headless safety:**
   - Compute transitive imports reachable from `pypost.daemon` and each `pypost/core/` module to verify whether any runtime path pulls in `PySide6.QtWidgets`, `PySide6.QtGui`, or `pypost.ui`.

#### Phase 2 — Circular Imports & Runtime Subgraph Verification

1. **Tarjan SCC (Strongly Connected Components) analysis** on:
   - Unconditional module-level import graph (cycles of length ≥ 2 indicate import-order fragility).
   - Full runtime import graph including function-local imports (to catalog cycle-breaking lazy imports and distinguish justified entry-point lazy wiring such as `main.py` → `agent.attach_ipc` from structural cycle smells).
2. **Import smoke tests (read-only subprocesses):**
   - Verify clean import of entry points (`pypost.daemon`, `pypost.main`, `pypost.agent`, `pypost.core`, `pypost.models`) and assert `sys.modules` after importing `pypost.daemon` contains zero `PySide6.QtWidgets`, `PySide6.QtGui`, or `pypost.ui.*` entries.

#### Phase 3 — Service & Protocol Contract Adherence

Inspect protocol definitions and all call sites / constructor signatures across `pypost/`:

1. **Target protocols to audit:**
   - `LibraryManagerProtocol` (`pypost/core/library_manager_protocol.py`): check `LibraryManagerService`, `LibraryCollectionImportService`, `CollectionsPresenter`, `collection_import_actions`, `LibraryPresenter`, `library_manager_panel`, and `MainWindow` wiring. Verify whether consumers accept the protocol or couple directly to concrete `LibraryManagerService` / `LibraryConnectionStore` / `GitService`.
   - `ExecuteRequestProtocol` (`pypost/core/execute_request_protocol.py`) & `HTTPClientProtocol` (`pypost/core/http_client_protocol.py`): check `RequestService`, `RequestWorker`, `MCPServerImpl`, and injection seams vs direct instantiation.
   - `StorageInterface` (`pypost/core/storage_interface.py`): check `StorageManager`, `DaemonStorage`, `RequestManager`, `EnvPresenter`, and gateways.
   - `MetricsTrackerProtocol` (`pypost/core/metrics_protocol.py`): check `MetricsManager`, `resolve_metrics()`, `NULL_METRICS`, and adherence to the no-optional-guard contract.
   - `MCPServerRunnerProtocol` (`pypost/core/mcp_server_runner.py`): check `MCPServerRegistry`, `ThreadServerRunner`, `ProcessServerRunner`, and `MCPServerManager`.
   - `KeySource` (`pypost/core/key_sources/protocol.py`), `WebSocketTransport` / `WebSocketTransportListener` (`pypost/core/websocket_transport_protocol.py`), and `UiDriveSession` (`pypost/agent/ui_drive.py`).
2. **Composition-root fidelity:**
   - Diff `compose_app()` (`pypost/main.py`) and `MainWindow.__init__` against `doc/dev/testability.md` to detect services constructed inside `MainWindow` or presenters instead of the composition root, or duplicated singletons (e.g., `TemplateService`, `ConfigManager`, `LibraryManagerService`).

#### Phase 4 — Presentation Boundary Separation (Presenters vs Qt Widgets/Dialogs)

Audit `pypost/ui/` (142 modules) for MVP boundary conformance:

1. **Widgets & Dialogs (`ui/widgets/`, `ui/dialogs/`, `ui/views/`, `ui/delegates/`):**
   - AST scan for imports of `pypost.core` stateful managers/services (`StorageManager`, `RequestManager`, `RequestService`, `HTTPClient`, `HistoryManager`, `ConfigManager`, `StateManager`, `MCPServerRegistry`, `LibraryManagerService`, `GitService`) or `pypost.ui.presenters`.
   - Identify business rules, persistence calls, or network/MCP orchestration embedded in `QWidget` / `QDialog` subclasses instead of delegated via signals/callbacks to presenters.
2. **Presenters & Controllers (`ui/presenters/`, `ui/mcp_server_controller.py`, `ui/main_window.py`):**
   - Check whether presenters depend on concrete widget/dialog classes vs narrow view contracts or Qt signals.
   - Verify `MainWindow` remains a UI hub (`MainWindowSignals`, layout, presenter wiring) rather than absorbing business logic.
   - Evaluate `pypost/ui/workers/` (`collection_fetch_worker.py`, `manifest_discovery_worker.py`) placement relative to `pypost/core/qt/` workers and `ui/presenters/mcp_client_worker.py`.
3. **Collection & State Rules:**
   - Verify collection reads in UI go through `RequestManager.get_collections()` rather than direct `StorageManager` reads (`doc/dev/collection_loading.md`).
   - Verify UI session state goes through `StateManager` vs settings dialog writes through `ConfigManager` (`doc/dev/state_manager.md`).

#### Phase 5 — MCP Server, Headless Daemon & Agent Lifecycle Isolation

1. **MCP Server Lifecycle:**
   - Trace `McpServerSettingsController` (`ui/mcp_server_controller.py`) → `MCPServerRegistry` (`core/mcp_server_registry.py`) → `MCPServerRunnerProtocol` (`ThreadServerRunner` / `ProcessServerRunner`) → `MCPServerManager` (`core/qt/mcp_server.py`) / `McpProcessSupervisor` (`core/mcp_process_supervisor.py`) → `MCPServerImpl` / `MCPProxyServerImpl`.
   - Verify start/stop idempotency, thread/process shutdown ownership (`zombie_thread_registry`), per-call `RequestService` isolation, secrets/trust policy enforcement (`McpSecretsPolicy`), and separation from `MetricsServer`.
2. **Headless Daemon Lifecycle (`pypost/daemon.py`):**
   - Trace `daemon.py:main` → `daemon_config` → `daemon_storage` → `core/qt/daemon_runtime.py:DaemonRuntime`.
   - Verify strict config/snapshot loading, signal handling (`SIGINT`/`SIGTERM`), watchdog deadline, idempotent teardown, and complete isolation from `pypost/main.py`, `pypost/ui/`, `pypost/agent/`, and `QtWidgets`.
3. **Agent Integration Lifecycle (`pypost/agent/`):**
   - Trace `AgentAppSession` (`agent/lifecycle.py`), `AgentUiAttachHost` (`agent/attach_ipc.py`), and `ui_actions_mcp.py` sidecar.
   - Confirm shared `compose_app()` usage, clean separation from product `MCPServerImpl`, and zero reverse imports from `pypost/ui/` or `pypost/core/` into `pypost/agent/`.

#### Phase 6 — ADR Conformance, SOLID/File-Cap Baselines & `PYPOST-684` Delta

1. **ADR Conformance (`doc/adr/README.md`):**
   - Evaluate code structure against all 10 accepted ADRs (`ADR-001`–`ADR-010`) and note major post-ADR subsystems (`daemon.py`, `agent/`, `library_manager*`, `websocket_*`, `ProcessServerRunner`) that lack ADR entries.
2. **SOLID, File-Cap & Static Gates (via `make` targets):**
   - Run `make check-baseline-metrics`, `make typecheck`, and `make lint` (wrapped with `td-log run test --task PYPOST-1613 -- make ...` when `td-log` is available).
   - Measure LOC and class spans across unmonitored high-growth modules (`pypost/ui/dialogs/`, `pypost/ui/presenters/`, `pypost/core/`, `pypost/agent/`) to detect unguarded god-object growth outside `FILE_CAPS`.
   - Note `[tool.setuptools] packages` coverage in `pyproject.toml` vs actual Python subpackages under `pypost/` as a package-boundary check.
3. **`PYPOST-684` Delta Verification:**
   - Re-verify all PYPOST-684 findings (`L-001`–`L-006`, `D-001`–`D-006`) and ticketed remediations (`PYPOST-692`–`PYPOST-702`) to classify each as **Remediated & Holding**, **Regressed**, **Partially Resolved**, or **Still Open**, and separate historical items from net-new findings.

### Severity Rubric (`P0` / `P1` / `P2` / `P3`)

| Severity | Criteria | Concrete Examples | Remediation Expectation |
| --- | --- | --- | --- |
| **P0 — Critical** | Breaks runtime mode isolation (e.g., headless `daemon.py` fails without a display due to `QtWidgets`/`ui` import), introduces an active startup circular-import failure, or causes unguarded lifecycle leaks/deadlocks across MCP/daemon shutdown. | `daemon.py` transitively importing `QtWidgets`; unconditional import cycle failing `from pypost.daemon import main`. | Immediate blocker / hotfix ticket before release. |
| **P1 — High** | Direct layer-direction inversion (`models/` → `core/`/`ui/`, `core/` → `ui/`, `ui/` → `agent/`), PySide6 widget/GUI bleed into `core/`, `QtCore` bleed outside `core/qt/` breaking Qt-free domain boundaries, bypassed critical service/protocol contracts, or severe presenter-widget coupling mixing business/persistence orchestration into dialogs/widgets. | Non-`qt/` `core/` module importing `PySide6`; widget directly invoking `StorageManager` or `GitService`; concrete bypass of `LibraryManagerProtocol`. | High-priority follow-up Debt ticket in next sprint. |
| **P2 — Medium** | Partial composition-root leaks (services self-instantiated inside `MainWindow`/workers), cycle-masking lazy imports in hot paths, unmonitored file-cap/SOLID god-object growth, secondary UI worker placement inconsistencies, or material ADR/doc drift. | `ui/workers/` duplicating `core/qt/` worker pattern; unmonitored >500 LOC dialog/presenter; stale ADR index missing `daemon.py`/`agent/`. | Scheduled tech-debt ticket. |
| **P3 — Low** | Minor boundary hygiene issues, unused/orphan helper modules, packaging metadata omissions for thin subpackages, or non-structural doc sync gaps. | Unused helper module; missing subpackage in `pyproject.toml`; minor stale tree comment in `doc/dev/`. | Track as low-priority debt or document as accepted. |

### Target `30-audit-report.md` Structure

Step 4 will produce `ai-tasks/PYPOST-1613/30-audit-report.md` structured to satisfy `AC-1` through `AC-8` without requiring a local checkout:

1. **Header & Executive Summary (`AC-1`):** Date, exact module counts, key metrics/gate results, high-level health verdict, and top-priority risks.
2. **Scope, Out-of-Scope & Methodology (`AC-1`):** Explicit reviewed paths, exclusions, and commands/tools run.
3. **Layer Boundary & AST Import-Graph Assessment (`AC-2`):** Package-to-package import matrix, `models/` / `core/` / `core/qt/` / `ui/` / `agent/` / `main.py` / `daemon.py` / `fixtures/` findings, circular import / lazy-import analysis.
4. **Service & Protocol Contract Assessment (`AC-3`):** `LibraryManagerProtocol` and sibling protocols (`ExecuteRequestProtocol`, `HTTPClientProtocol`, `StorageInterface`, `MetricsTrackerProtocol`, `MCPServerRunnerProtocol`), plus composition-root fidelity.
5. **Presentation Boundary Assessment (`AC-4`):** Presenters vs Qt widgets/dialogs/workers separation, `MainWindow` & `McpServerSettingsController` boundaries.
6. **MCP Server, Daemon & Agent Lifecycle Isolation (`AC-5`):** Headless `daemon.py` import/runtime isolation, MCP thread/process runner lifecycle, and `agent/` boundary separation.
7. **ADR Conformance, SOLID/File-Cap Baselines & `PYPOST-684` Delta (`AC-6`):** `ADR-001`–`ADR-010` scorecard, `make check-baseline-metrics` / `typecheck` / `lint` results, unmonitored LOC outliers, and `PYPOST-684` regression check.
8. **Consolidated Findings & Prioritized Recommendations (`AC-7`, `AC-8`):** Unified table + detailed finding cards (`ID`, `Severity`, `Location`, `Rule/ADR`, `Impact`, `High-Level Remediation Direction`, and placeholder/links for follow-up Jira tickets created in Step 7).

## Q&A

| Question | Answer |
| --- | --- |
| Why is Step 3 marked `N/A — no behavioral change (audit/analysis only)`? | PYPOST-1613 is strictly read-only analysis; no production code or test behavior changes, so there is no red test to turn green. |
| How are `pypost/core/` and `pypost/core/qt/` distinguished during the audit? | Per `PYPOST-693` and `doc/dev/testability.md`, `pypost/core/qt/` is the explicit `PySide6.QtCore` integration boundary (`QThread`, `Signal`, `QTimer`), whereas non-`qt/` `pypost/core/` modules must remain Qt-free (and neither may import `QtWidgets`, `QtGui`, or `pypost.ui`). |
| Will audit scripts modify the repository? | No. AST and import-graph scans run read-only in memory or temporary stdout; `make` quality gates (`check-baseline-metrics`, `typecheck`, `lint`) run read-only without editing tracked files. |
| How does PYPOST-1613 avoid duplicating PYPOST-684? | Phase 6 explicitly maps every PYPOST-684 finding (`L-*`, `D-*`, `PYPOST-692`–`702`) to verify fixes held and focuses new analysis on post-684 expansions (`agent/`, `daemon.py`, `core/qt/`, `LibraryManagerProtocol`, `MCPServerRegistry`, `doc/adr/`). |
| Where are follow-up Jira tickets recorded? | Actionable findings from `30-audit-report.md` are distilled into `60-tech-debt.md` in Step 7 and linked to newly created Jira Debt issues (`AC-8`). |
