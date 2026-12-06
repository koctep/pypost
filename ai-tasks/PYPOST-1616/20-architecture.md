# PYPOST-1616: Audit — code quality and maintainability

## Research

### Audit scope and authoritative baselines

`PYPOST-1616` executes a **strictly read-only, evidence-based audit** of PyPost's code quality,
static analysis posture, complexity, duplication, dead code, exception-handling consistency, and
production concurrency / Qt signal-slot lifecycle hygiene. Per
[10-requirements.md](10-requirements.md) (`AC-8`, Out of Scope), no production source files,
automated tests, helper scripts, build files, or CI workflows are modified during this audit.

All measurements and convention checks are anchored against verified repository baselines:

| Reference | Role in `PYPOST-1616` |
| --- | --- |
| [doc/dev/maintainability_audit.md](../../doc/dev/maintainability_audit.md) | Published `PYPOST-687` summary and authoritative 3-pattern error-handling policy (Log-only, Log + dialog, narrow Silent pass) |
| [ai-tasks/PYPOST-687/20-architecture.md](../PYPOST-687/20-architecture.md) | Precedent code-quality audit methodology and prioritization baseline |
| [ai-tasks/PYPOST-687/30-audit-report.md](../PYPOST-687/30-audit-report.md) | Historical metrics snapshot (`141` modules, `~16,425` LOC, `4` flake8 failures, `3` cap violations, `29` `except Exception`, `12` functions `>= 80` LOC) |
| [ai-tasks/PYPOST-687/60-tech-debt.md](../PYPOST-687/60-tech-debt.md) | Prior `13` recommendations (`R-P1-001`–`R-P3-004` / `PYPOST-728`–`PYPOST-740`) for six-state delta reconciliation |
| [doc/dev/solid_audit.md](../../doc/dev/solid_audit.md) | SOLID cap policy, `FILE_CAPS` refresh governance, and dialog inventory audit history |
| [ai-tasks/PYPOST-376/baseline-metrics.md](../PYPOST-376/baseline-metrics.md) | Committed SOLID baseline LOC snapshot validated by `tests/test_solid_audit_baseline.py` |
| [doc/dev/static_type_checking.md](../../doc/dev/static_type_checking.md) | `mypy` baseline architecture, postponed annotations rule, and typed Qt signal / `QThread.finished()` contracts (note: text cites `180` vs live `175` errors) |
| [doc/dev/presenter_teardown.md](../../doc/dev/presenter_teardown.md) | Uniform bounded, idempotent `teardown(timeout_ms=...)` contract, `TeardownResult`, admission fencing, and `TD-1256-04` caveat |
| [doc/dev/zombie_thread_registry.md](../../doc/dev/zombie_thread_registry.md) | `ZombieThreadRegistry` / `adaptive_thread_join` timeout tracking and bounded exit-shutdown hooks |
| [doc/dev/environment_mcp_signals.md](../../doc/dev/environment_mcp_signals.md) | Domain Qt signal contracts and centralized routing via `main_window_signals.py` |
| [doc/dev/presenter_architecture.md](../../doc/dev/presenter_architecture.md) | Presenter/view responsibilities and delegation conventions |
| [doc/dev/logging.md](../../doc/dev/logging.md) | Structured logging and event-naming conventions for error paths |

### Cross-audit coordination boundaries (`PYPOST-1612`)

To prevent overlapping findings or duplicate Jira follow-up tickets across sibling audits in epic
`PYPOST-1612`, `PYPOST-1616` respects explicit ownership boundaries verified in completed sibling
debt logs:

| Sibling Audit | Owned Scope & Existing Follow-Up Tickets | `PYPOST-1616` Coordination Rule |
| --- | --- | --- |
| [PYPOST-1613](../PYPOST-1613/60-tech-debt.md) (Architecture & package boundaries) | Package dependency direction, `core/` Qt decoupling ([PYPOST-1621](https://pypost.atlassian.net/browse/PYPOST-1621)), composition-root `LibraryManagerService` / `DaemonRuntime` wiring ([PYPOST-1622](https://pypost.atlassian.net/browse/PYPOST-1622)), UI MVP presenter extraction & `QThread` worker placement ([PYPOST-1623](https://pypost.atlassian.net/browse/PYPOST-1623)), circular imports ([PYPOST-1624](https://pypost.atlassian.net/browse/PYPOST-1624)), `resolve_metrics()` & `WebSocketTransport` DI ([PYPOST-1625](https://pypost.atlassian.net/browse/PYPOST-1625)), >1,000 LOC module decomposition + `FILE_CAPS` & `mypy` path expansion for `agent/`/`main.py`/`daemon.py` ([PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626)) | Do **not** re-audit package import graphs or re-ticket `PYPOST-1621`–`PYPOST-1626`. Cross-reference `PYPOST-1626` where `FILE_CAPS` gaps or `agent/`/`main.py`/`daemon.py` typing coverage intersect; focus `PYPOST-1616` on intra-module complexity, `mypy` baseline burn-down (`175` errors), duplication, dead code, error handling, and production concurrency / Qt lifecycle quality. |
| [PYPOST-1615](../PYPOST-1615/60-tech-debt.md) (Test coverage & test quality) | CI/local test parity & `lint-tests`/`typecheck` CI wiring ([PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635)), native Qt crashes in GUI tests ([PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)), `<70%` critical-path & UI coverage ([PYPOST-1637](https://pypost.atlassian.net/browse/PYPOST-1637), [PYPOST-1638](https://pypost.atlassian.net/browse/PYPOST-1638), [PYPOST-1643](https://pypost.atlassian.net/browse/PYPOST-1643)), parallel MCP stress/contention & `--cov` timing ([PYPOST-1639](https://pypost.atlassian.net/browse/PYPOST-1639), [PYPOST-1640](https://pypost.atlassian.net/browse/PYPOST-1640)), `QThread.run()` coverage tracing ([PYPOST-1641](https://pypost.atlassian.net/browse/PYPOST-1641)), test-side `dispose_qt_root` & port migration ([PYPOST-1642](https://pypost.atlassian.net/browse/PYPOST-1642)), test-suite bloat ([PYPOST-1644](https://pypost.atlassian.net/browse/PYPOST-1644)), `test-lint-baseline.json` suppression burn-down & `ERROR` log allowlist ([PYPOST-1645](https://pypost.atlassian.net/browse/PYPOST-1645)) | Do **not** re-audit test coverage, test determinism, or re-ticket `PYPOST-1635`–`PYPOST-1645`. Cross-reference `PYPOST-1635` and `PYPOST-1645` for CI gate parity and test-lint burn-down; keep `PYPOST-1616` concurrency and Qt signal/slot lifecycle analysis strictly on **production** `pypost/` code. |

### Verified repository scale and static-analysis inventory

Direct read-only inspection of the current checkout verifies the exact codebase footprint and
tooling configuration:

#### 1. `pypost/` package footprint (`333` Python modules, `70,191` physical LOC)

| Package / Layer | `PYPOST-687` Modules | Current Modules | Current LOC | Subpackage Breakdown |
| --- | ---: | ---: | ---: | --- |
| Root (`pypost/*.py`) | 2 | 5 | 291 | `__init__.py`, `__main__.py`, `daemon.py`, `main.py`, `version.py` |
| `pypost/core/` | 68 | 158 | 31,324 | `core/` (`126`), `core/qt/` (`22`), `core/key_sources/` (`10`) |
| `pypost/models/` | 6 | 12 | 1,419 | Data models, errors, WebSocket, MCP client, library schemas |
| `pypost/ui/` | 61 | 142 | 33,525 | `widgets/` (`66`: root `21`, `fold/` `10`, `settings/` `10`, `websocket/` `8`, `mcp_client/` `7`, `validate/` `7`, `environments/` `3`), `presenters/` (`31`), root (`17`), `dialogs/` (`11`), `delegates/` (`5`), `styles/` (`3`), `models/` (`3`), `workers/` (`3`), `views/` (`2`), `theme/` (`1`) |
| `pypost/agent/` | 0 | 11 | 3,015 | `__init__.py`, `attach_ipc.py`, `e2e_dump_errors.py`, `lifecycle.py`, `seed_loader.py`, `tree_index.py`, `ui_actions.py`, `ui_actions_mcp.py`, `ui_drive.py`, `ui_snapshot.py`, `ui_wait.py` |
| `pypost/fixtures/` | 4 | 5 | 617 | Test-support fixtures (excluded from `mypy` via `[[tool.mypy.overrides]]`) |
| **Total** | **141** | **333** | **70,191** | **+192 modules (+136%); +~53.8k LOC (+327% vs ~16,425)** |

*(Note: `PYPOST-687` reported `141` total modules with `68` core, `61` ui, `6` models, and `6`
remaining root/fixtures/init modules; exact package breakdown above is directly measured on the
current tree.)*

#### 2. Static analysis, typing, test-lint, and size-cap tooling inventory

| Artifact / Script | Verified Configuration & Current Snapshot |
| --- | --- |
| [.flake8](../../.flake8) | `max-line-length = 100`, `extend-select = T201` (forbids raw `print()`) |
| [pyproject.toml](../../pyproject.toml) | `[tool.mypy]`: `python_version = "3.11"`, `files = ["pypost/core", "pypost/models", "pypost/ui"]`, `namespace_packages = true`, `explicit_package_bases = true`, `mypy_path = "."`, `warn_return_any = true`, `warn_unused_configs = true`, `check_untyped_defs = true`, `no_implicit_optional = true`, `show_error_codes = true`, `disallow_untyped_defs = false`, `ignore_missing_imports = false`; `[[tool.mypy.overrides]]` sets `ignore_errors = true` for `pypost.fixtures.*` |
| [mypy-baseline.json](../../mypy-baseline.json) | `version: 2`, `scope: ["pypost/core", "pypost/models", "pypost/ui"]`, **`error_count: 175`** across `35` distinct files (`pypost/core/`: `23`, `pypost/models/`: `0`, `pypost/ui/`: `152`). Top error codes: `attr-defined` (`106`), `misc` (`25`), `arg-type` (`11`), `no-any-return` (`11`), `assignment` (`9`), `override` (`6`), `var-annotated` (`4`), `return-value` (`2`), `method-assign` (`1`). Highest-density files: `pypost/ui/widgets/mixins.py` (`36`), `pypost/ui/collection_item_dialogs.py` (`26`), `pypost/ui/dialogs/hotkeys_dialog.py` (`12`), `pypost/ui/presenters/tabs_presenter_worker.py` (`10`), `pypost/ui/widgets/request_editor.py` (`10`) |
| [scripts/check_mypy_baseline.py](../../scripts/check_mypy_baseline.py) | Authoritative `MYPY_PATHS = ("pypost/core", "pypost/models", "pypost/ui")`, `BASELINE_VERSION = 2`, `MYPY_TIMEOUT_SECONDS = 60`, `Counter`-based multiset diff by `(path, code, message)`, fail-closed exit handling; invoked by `make typecheck` and [tests/test_mypy_baseline_live.py](../../tests/test_mypy_baseline_live.py). Excludes `pypost/agent/` (`11` modules), `pypost/main.py`, `pypost/daemon.py`, and remaining root `pypost/*.py` modules |
| [scripts/check_test_lint_baseline.py](../../scripts/check_test_lint_baseline.py) + [test-lint-baseline.json](../../test-lint-baseline.json) | `version: 1`, `374` entries totaling **`408` frozen legacy flake8 occurrences** across `104` files under `tests/` (`E302: 163`, `E304: 48`, `E501: 47`, `F811: 46`, `F401: 44`, `E305: 25`, `W391: 12`, `E203: 5`, `W293: 5`, `F841: 3`, `E741: 3`, `E303: 3`, `E127: 2`, `F541: 1`, `E128: 1`). Enforced locally via `make lint-tests` (dependency of `make lint`); omitted from `.github/workflows/test.yml` `Run lint` step (cross-referenced to `PYPOST-1635` / `PYPOST-1645`) |
| [scripts/audit_baseline_metrics.py](../../scripts/audit_baseline_metrics.py) | `FILE_CAPS` covers **`18` modules** plus `MAIN_WINDOW_CLASS_CAP = 426`; `AUDIT_ERA_LOC` covers `9` historical modules (`pypost/core/request_service.py` at `444` LOC is in `AUDIT_ERA_LOC` but not `FILE_CAPS`). Validated by `make check-baseline-metrics` and [tests/test_solid_audit_baseline.py](../../tests/test_solid_audit_baseline.py). Six unmonitored post-`PYPOST-687` modules exceed `1,000` LOC (`mcp_server_registry.py` `1,714`, `library_presenter.py` `1,708`, `mcp_servers_dialog.py` `1,520`, `mcp_process_supervisor.py` `1,303`, `git_service.py` `1,224`, `stream_view.py` `1,170`) |
| [Makefile](../../Makefile) | Authoritative Make-only verification targets: `lint` (`lint-tests` + `flake8 --jobs=1 pypost/` + `lint_user_docs.py` + `check_user_docs_links.py`), `typecheck`, `check-baseline-metrics`, `verify-ai-tasks`, `check` |

#### 3. Concurrency, teardown, and legacy-shim targets verified in `pypost/`

- **Cancellation & zombie tracking:** [pypost/core/cancellation.py](../../pypost/core/cancellation.py)
  (`CancellationState`, `OperationCancelledError`, `CancellationToken`, `CancellationTokenSource`,
  `AdaptiveJoinPolicy`, `SupportsWaitOrJoin`, `adaptive_thread_join`,
  `call_with_cancellation_token`) and
  [pypost/core/zombie_thread_registry.py](../../pypost/core/zombie_thread_registry.py)
  (`ZombieThreadRegistry`, `ZombieWorkerSnapshot`, `ZombieShutdownReport`,
  `get_zombie_thread_registry`).
- **Uniform teardown:** [pypost/core/lifecycle.py](../../pypost/core/lifecycle.py)
  (`TeardownResult`, `EnvironmentUpdateRecord`, `EnvironmentUpdateLedger`),
  [pypost/ui/main_window_lifecycle.py](../../pypost/ui/main_window_lifecycle.py),
  [pypost/ui/main_window_signals.py](../../pypost/ui/main_window_signals.py),
  [pypost/core/history_manager.py](../../pypost/core/history_manager.py),
  [pypost/core/qt/environment_storage_gateway.py](../../pypost/core/qt/environment_storage_gateway.py),
  and [pypost/core/qt/daemon_runtime.py](../../pypost/core/qt/daemon_runtime.py).
- **Verified `QThread` worker inventory (`14` subclasses across `pypost/`):**
  - `pypost/core/qt/` (`8`): `CollectionImportParseWorker`, `CollectionStorageWorker`,
    `EncryptionMigrationWorker`, `EnvironmentStorageWorker`, `LibraryOperationWorker`,
    `WebSocketProbeRunner`, `WebSocketStreamExportWorker`, `RequestWorker`.
  - `pypost/ui/widgets/` (`3`): `FoldScanWorker`, `PasteJsonFormatWorker`, `ResponseMaskWorker`.
  - `pypost/ui/workers/` (`2`): `CollectionFetchWorker`, `ManifestDiscoveryWorker`.
  - `pypost/ui/presenters/` (`1`): `McpClientOutboundWorker`.
- **Verified legacy compatibility shims & fold-scanner helpers:**
  - `_LegacyVariableAutocompleteLineEdit` (`L168`) and `_LegacyVariableAutocompleteDelegate`
    (`L318`) in
    [pypost/ui/widgets/mcp_server_headers_table.py](../../pypost/ui/widgets/mcp_server_headers_table.py)
    (`579` LOC).
  - [pypost/ui/widgets/fold/scan_utils.py](../../pypost/ui/widgets/fold/scan_utils.py) (`36` LOC,
    extracted under `PYPOST-732`) alongside `json_structure_scanner.py`,
    `xml_structure_scanner.py`, `yaml_structure_scanner.py`, and `structure_scanner.py`.

### Maintainability audit topology

```mermaid
flowchart TB
    subgraph inputs ["Repository Inputs (Read-Only)"]
        SRC["pypost/ (333 modules, 70,191 LOC)"]
        CFG[".flake8, pyproject.toml, Makefile, test.yml"]
        BASE["mypy-baseline.json (175), test-lint-baseline.json (408), FILE_CAPS (18)"]
        HIST["PYPOST-687 Baseline + Sibling Debt (PYPOST-1613, PYPOST-1615)"]
    end

    subgraph gates ["Make-Only Quality Gates"]
        ML["make lint"]
        MT["make typecheck"]
        MB["make check-baseline-metrics"]
        MV["make verify-ai-tasks"]
    end

    subgraph scans ["Read-Only AST & Pattern Analyzers"]
        AST_C["Complexity, Size & Nesting AST Scan"]
        AST_D["Structural Clone, Dead Code & Shim Scan"]
        AST_E["Exception-Handling Policy AST Scan"]
        AST_Q["Concurrency, Cancellation & Qt Lifecycle Audit"]
    end

    subgraph outputs ["Audit Deliverables"]
        REP["ai-tasks/PYPOST-1616/30-audit-report.md"]
        DEBT["ai-tasks/PYPOST-1616/60-tech-debt.md + Jira Issues"]
        DOCS["Step 8: doc/dev/maintainability_audit.md"]
    end

    CFG --> gates
    BASE --> gates
    SRC --> gates
    SRC --> scans
    gates --> REP
    scans --> REP
    HIST --> REP
    REP --> DEBT
    REP --> DOCS
```

---

## Implementation Plan

### Phase-to-requirement traceability matrix

| Audit Phase | Requirements & ACs Covered | Primary Mechanism (Read-Only) | Evidence Produced |
| --- | --- | --- | --- |
| Phase 1: Static Analysis, `mypy` Taxonomy & Unmonitored Typing Scope | `FR-1`, `FR-2`, `AC-2`, `AC-8` | `td-log run test --task PYPOST-1616 -- make ...` gates + JSON/AST inspection of `mypy-baseline.json`, `test-lint-baseline.json`, `pypost/agent/`, `pypost/main.py`, `pypost/daemon.py` | Gate statuses, `175`-error breakdown by layer/code/file, unmonitored typing inventory, test-lint governance summary |
| Phase 2: Module/Function Size, Complexity, Nesting & `FILE_CAPS` Coverage | `FR-3`, `AC-3`, `AC-8` | `make check-baseline-metrics` + read-only Python `ast` scan across all `333` modules | Module LOC ranking, `FILE_CAPS` headroom & blind-spot table, functions `>= 50`/`>= 80` LOC, McCabe complexity & nesting hotspots |
| Phase 3: Duplication, Dead/Unreachable Code & Legacy Compatibility Shims | `FR-4`, `AC-3`, `AC-8` | Normalized AST clone scan + cross-repo reference & reachability scan across `pypost/`, `tests/`, `scripts/` | Structural duplicate clusters, dead/unreachable symbols, `# noqa` / `# type: ignore` audit, legacy shim inventory |
| Phase 4: Exception-Handling Consistency Audit | `FR-5`, `AC-4`, `AC-8` | AST `Try`/`ExceptHandler` scan across `pypost/` checked against `doc/dev/maintainability_audit.md` Patterns 1–3 | Bare `except`, broad `except Exception`, silent `pass`, logger usage, and `QMessageBox` vs `collection_item_dialogs.py` matrix |
| Phase 5: Thread-Safety, Cooperative Cancellation & Qt Lifecycle Hygiene | `FR-6`, `AC-5`, `AC-8` | AST + targeted manual review of all `14` `QThread` subclasses, threaded services, `QTimer`, `Signal`, and teardown owners | Lock/snapshot discipline, `CancellationToken` / `ZombieThreadRegistry` / `TeardownResult` adoption, Qt signal/timer/disconnect findings |
| Phase 6: `PYPOST-687` Baseline Delta Reconciliation | `FR-7`, `AC-6`, `AC-8` | Quantitative comparison + 6-state reconciliation of `R-P1-001`–`R-P3-004` (`PYPOST-728`–`PYPOST-740`) | Growth/drift table and per-item closure status (`Resolved`..`Retired / Superseded`) |
| Phase 7: Prioritized Findings, Cross-Audit Deduplication & Deliverables | `FR-8`, `AC-1`, `AC-7`, `AC-8` | Apply `P0`–`P3` rubric, cross-check `PYPOST-1621`–`1626` and `PYPOST-1635`–`1645`, verify clean `git diff --stat` | `30-audit-report.md` (Step 4), `40-code-cleanup.md` (Step 5), `50-observability.md` (Step 6), `60-tech-debt.md` + Jira tickets (Step 7), `doc/dev/maintainability_audit.md` (Step 8) |

### Detailed inspection phases

#### Phase 1 — Static Analysis Gates, `mypy` Baseline Taxonomy & Unmonitored Typing Scope

1. **Execute repository static-analysis gates strictly through `Make` + `td-log`:**
   - `td-log run test --task PYPOST-1616 -- make lint`
   - `td-log run test --task PYPOST-1616 -- make typecheck`
   - `td-log run test --task PYPOST-1616 -- make check-baseline-metrics`
   - `td-log run test --task PYPOST-1616 -- make verify-ai-tasks`
2. **Analyze `mypy-baseline.json` (`175` known errors):**
   - Group all `175` entries by layer (`pypost/core/`: `23`, `pypost/models/`: `0`, `pypost/ui/`:
     `152`), by error code (`attr-defined`, `misc`, `arg-type`, `no-any-return`, `assignment`,
     `override`, `var-annotated`, `return-value`, `method-assign`), and by module concentration
     (`35` affected files).
   - Separate genuine application typing bugs / nullable-guard gaps from PySide6 stub quirks or
     dynamic attribute patterns to identify high-leverage burn-down batches.
   - Measure `from __future__ import annotations` coverage, function parameter/return annotation
     density, and `# type: ignore` usage (bare vs code-specific) across all `333` modules.
   - Note governance drift between live baseline (`175`) and
     [doc/dev/static_type_checking.md](../../doc/dev/static_type_checking.md) (`180`) plus CI gate
     placement (`tests/test_mypy_baseline_live.py` runs inside `pytest`, whereas `make typecheck`
     is not a standalone CI step — cross-referenced to `PYPOST-1635`).
3. **Inventory typing debt in unmonitored layers:**
   - Read-only AST annotation-coverage inspection of `pypost/agent/` (`11` modules, `3,015` LOC),
     `pypost/main.py`, and `pypost/daemon.py` — quantifying untyped functions, `Any` usage, and
     readiness for inclusion in `MYPY_PATHS` (cross-referencing `PYPOST-1626` for the `MYPY_PATHS`
     config expansion so tickets never duplicate).
4. **Assess `test-lint-baseline.json` governance posture:**
   - Summarize rule distribution (`374` entries / `408` occurrences across `104` test files) and
     verify strict enforcement of `scripts/check_test_lint_baseline.py` via `make lint` vs CI gap
     (cross-referencing `PYPOST-1635` and `PYPOST-1645` without duplicating their tickets).

#### Phase 2 — Module/Function Size, Cyclomatic Complexity, Nesting Depth & `FILE_CAPS` Coverage

Run a read-only Python `ast` metrics pass across all `333` `.py` modules under `pypost/`:

1. **Module size & `FILE_CAPS` coverage:**
   - Rank top modules by physical LOC and non-empty LOC across every layer (`core/`, `ui/`,
     `models/`, `agent/`, root).
   - Reconcile all `18` `FILE_CAPS` entries plus `MAIN_WINDOW_CLASS_CAP` (`426`) in
     [scripts/audit_baseline_metrics.py](../../scripts/audit_baseline_metrics.py), reporting
     remaining headroom (`< 10%` warning) and documenting the uncapped `AUDIT_ERA_LOC` entry
     (`pypost/core/request_service.py`, `444` LOC) plus unmonitored modules exceeding `500` LOC and
     `1,000` LOC (cross-referencing `PYPOST-1626` and `PYPOST-1554`/`PYPOST-1475`).
2. **Function/method length hotspots:**
   - Report total functions/methods `>= 50` LOC and `>= 80` LOC (matching `PYPOST-687` cutoffs for
     direct apples-to-apples delta comparison) plus top `20` longest functions.
3. **Cyclomatic complexity & nesting depth:**
   - Compute deterministic AST McCabe cyclomatic complexity (`CC`) and maximum control-flow nesting
     depth (`ND`) per function/method (exact formulas defined in `Architecture` below).
   - Flag functions with `CC >= 10` (elevated), `CC >= 15` (high-risk hotspot), `ND >= 4`
     (elevated), `ND >= 5` (hotspot), or `>= 7` parameters (excluding `self`/`cls`).
4. **Class cohesion proxies:**
   - Identify oversized classes (`>= 400` LOC or `>= 25` methods) outside `MainWindow` to surface
     intra-module god classes alongside function hotspots.

#### Phase 3 — Code Duplication, Dead/Unreachable/Unused Code & Legacy Compatibility Shims

1. **Structural / AST clone detection:**
   - Normalize function/method AST bodies (`>= 15` LOC) by stripping docstrings and canonicalizing
     local identifier names and literals, then detect exact structural clones (SHA-256 hash
     collisions) and near-clones (shingled AST node-sequence Jaccard similarity `>= 0.75`).
   - Perform targeted cross-subsystem duplication reviews on high-value areas:
     - Fold scanners (`pypost/ui/widgets/fold/{json,xml,yaml}_structure_scanner.py` relative to
       `scan_utils.py`).
     - Multi-protocol save/close flows (`request_save_orchestrator.py`,
       `websocket_save_orchestrator.py`, `mcp_client_save_orchestrator.py`, `tabs_presenter_*`).
     - Dialog/message boilerplate (`collection_item_dialogs.py`, `core/environment_messages.py`,
       scattered `QMessageBox` calls).
     - Worker lifecycle / polling / IPC retry patterns across `pypost/core/qt/`, `pypost/core/`,
       and `pypost/ui/workers/`.
2. **Dead, unreachable, and unused code inventory:**
   - AST scan for unreachable statements following `return`, `raise`, `break`, or `continue`.
   - Cross-repository reference scan (`pypost/`, `tests/`, `scripts/`, `pyproject.toml`) for
     unreferenced top-level functions, classes, private helpers, and modules — manually filtering
     out Qt signal/slot overrides, `QObject`/Pydantic hooks, `pyproject.toml` entry points, and
     `__all__` public re-exports to eliminate false positives.
   - Audit `# noqa` suppressions across `pypost/` to distinguish justified re-exports or CLI
     diagnostics from stale or masked code smells.
3. **Legacy compatibility shims & obsolete paths:**
   - Inspect `_LegacyVariableAutocompleteLineEdit` and `_LegacyVariableAutocompleteDelegate` in
     [pypost/ui/widgets/mcp_server_headers_table.py](../../pypost/ui/widgets/mcp_server_headers_table.py)
     (`L168`, `L318`), plus search `pypost/` for `_Legacy*`, `legacy`, `deprecated`, `compat`, and
     `TODO`/`FIXME`/`HACK` markers to identify dormant shims carrying unnecessary maintenance drag.

#### Phase 4 — Exception-Handling Consistency Audit

Run a read-only AST `Try` / `ExceptHandler` inventory across all `333` `pypost/` modules and
evaluate conformance with the three documented patterns in
[doc/dev/maintainability_audit.md](../../doc/dev/maintainability_audit.md):

1. **Exception-breadth distribution:**
   - Count bare `except:` (expected `0`), `except BaseException`, `except Exception`, and typed
     `except <SpecificError>` handlers by package (`models/`, `core/`, `core/qt/`, `ui/`, `agent/`,
     root) and identify highest-density modules.
2. **Handler-action classification:**
   - Classify every `except Exception` and `except BaseException` block into:
     - **Silent swallow** (`pass`, `continue`, `return None` / literal default without logging or
       re-raising) — flag as high risk unless strictly justified optional probe/cleanup.
     - **Log-only** (`logger.exception`, `logger.error`, `logger.warning`, `logger.debug`) — verify
       whether `logger.exception` vs `logger.error` preserves traceback on unexpected broad catches.
     - **Re-raise / translate** (converts to typed domain error such as `ExecutionError`,
       `EnvironmentEncryptionError`, or emits worker failure signal).
     - **UI notification** (calls `collection_item_dialogs.py` / `environment_messages.py` helper vs
       direct `QMessageBox` call).
3. **Layer-policy conformance checks:**
   - Verify `pypost/models/` raises typed errors without logging or Qt dialogs.
   - Verify `pypost/core/` never triggers Qt dialogs and does not silently swallow persistence,
     encryption, or user-mutation failures.
   - Compare `PYPOST-687` baseline (`29` `except Exception`, `0` bare `except:`) against current
     density per `1,000` LOC to distinguish organic scale growth from convention drift.

#### Phase 5 — Thread-Safety, Cooperative Cancellation & Qt Signal/Slot Lifecycle Hygiene

Inspect production concurrency and Qt lifecycle code across `pypost/core/`, `pypost/core/qt/`,
`pypost/ui/`, `pypost/agent/`, `pypost/main.py`, and `pypost/daemon.py`:

1. **Shared mutable state & thread-safety:**
   - Inventory all `threading.Thread`, `threading.Lock`, `threading.RLock`, `threading.Event`,
     `threading.Timer`, `concurrent.futures`, and `multiprocessing` / `subprocess` sites in
     `pypost/`.
   - Review lock discipline in high-concurrency components (`MCPServerRegistry`,
     `McpProcessSupervisor`, `HistoryManager`, `ZombieThreadRegistry`, `EnvironmentStorageGateway`,
     WebSocket stream/session components, `AgentUiHttpServer`): check for I/O or signal emission
     held inside locks (deadlock risk), inconsistent lock acquisition across read/write paths, and
     unsynchronized mutable state shared across thread boundaries vs immutable snapshots (such as
     `StreamExportSnapshot` and deep-copied env records).
2. **Cooperative cancellation, bounded teardown & zombie-worker tracking:**
   - Audit every one of the `14` `QThread` subclasses and all background `threading.Thread` workers
     for:
     - Adoption of `CancellationToken` / `isInterruptionRequested()` checkpoints and transport/process
       abort hooks.
     - Bounded teardown joins via `adaptive_thread_join` (`pypost/core/cancellation.py`) with
       `ZombieThreadRegistry` handoff (`pypost/core/zombie_thread_registry.py`) vs raw unbounded
       `.wait()` / `.join()` calls on GUI or shutdown paths.
     - Conformance of teardown owners (`MainWindow`, `TabsPresenter`, `HistoryPanel`,
       `HistoryManager`, `CollectionsPresenter`, `EnvPresenter`, `EnvironmentStorageGateway`,
       `DaemonRuntime`) with `TeardownResult` (`pypost/core/lifecycle.py`) and
       [doc/dev/presenter_teardown.md](../../doc/dev/presenter_teardown.md), including verifying
       open caveats such as `TD-1256-04` (`HistoryPanel._apply_filter()` / `_on_selection_changed()`).
     - Verification of `get_zombie_thread_registry().shutdown(timeout=2.0)` wiring in exit paths.
3. **Qt signal/slot, `QTimer`, and disposal hygiene:**
   - AST-scan all `Signal(...)` declarations across `pypost/` against
     [doc/dev/static_type_checking.md](../../doc/dev/static_type_checking.md):
     - Detect any shadowing of native `QThread.finished()` or `QObject.destroyed()`.
     - Check whether worker cleanup (`deleteLater()`) connects to native `QThread.finished()` rather
       than custom success/error signals.
     - Audit `Signal(object)` usages for receiver-side runtime validation vs unnecessary broad typing
       where a concrete payload class applies.
   - Audit all `QTimer` instances and `QTimer.singleShot(...)` calls across `pypost/`: verify parent
     ownership, explicit `stop()` during teardown/close, and guard checks preventing late callbacks
     against deleted widgets or torn-down presenters.
   - Audit `.connect(...)` / `.disconnect(...)` patterns across presenters, widgets, and dialogs for
     dangling lambda/closure connections to long-lived emitters (e.g., `QApplication`,
     `RequestManager`, `MCPServerRegistry`, `HistoryManager`, `EnvPresenter`) after short-lived
     tab/dialog disposal.

#### Phase 6 — `PYPOST-687` Baseline Delta Reconciliation

1. **Quantitative scale & quality delta:** Compare `PYPOST-687` (`2026-06-12`) against current
   measurements for module count, LOC, `make lint` status, `mypy` baseline (`N/A` -> `175`),
   `test-lint-baseline.json` (`N/A` -> `408`), SOLID cap violations, functions `>= 50` and `>= 80`
   LOC, `except Exception` total & per-kLOC density, and bare `except:` count.
2. **Per-recommendation reconciliation:** Classify every one of the `13` `PYPOST-687` follow-ups
   (`R-P1-001`–`R-P3-004` / `PYPOST-728`–`PYPOST-740`) using the six-state delta rubric defined in
   `Architecture`, verifying directly in the current codebase whether historical fixes held or
   regressed.

#### Phase 7 — Findings Synthesis, Cross-Audit Deduplication & Deliverable Assembly

1. Classify every confirmed maintainability gap under the `P0`–`P3` severity rubric with exact file
   paths, line numbers, symbols, measured metrics, capability area, `PYPOST-687` delta status,
   cross-audit notes (`PYPOST-1613` / `PYPOST-1615`), and high-level remediation direction.
2. Assemble `ai-tasks/PYPOST-1616/30-audit-report.md` in Step 4; verify markdown hygiene and zero
   code/test/script/CI diffs (`git diff --stat pypost/ tests/ scripts/ doc/` empty) in Step 5
   (`40-code-cleanup.md`); document audit observability applicability in Step 6
   (`50-observability.md`); consolidate unticketed follow-up Jira Debt issues in Step 7
   (`60-tech-debt.md`); and refresh [doc/dev/maintainability_audit.md](../../doc/dev/maintainability_audit.md)
   in Step 8.

### Mandatory — Failing Repro (next Step 3)

**Step 3: N/A — no behavioral change (audit/analysis only).**

Per [10-requirements.md](10-requirements.md) (`AC-8`, Out of Scope), `PYPOST-1616` is strictly a
read-only code quality and maintainability audit that modifies zero production code, test suites,
helper scripts, build files, or CI workflows. Writing a failing automated red test in Step 3 would
violate the strict non-intrusiveness boundary (`git diff --stat pypost/ tests/ scripts/ doc/` must
remain empty through Steps 1–7). Every actionable finding produced by Phases 1–7 will be tracked as
a follow-up Jira Debt issue in Step 7, where each implementation ticket supplies its own Step 3 red
repro before changing code.

---

## Architecture

### Audit execution pipeline

```mermaid
flowchart LR
    P1["Phase 1<br/>Static Gates & mypy"] --> P2["Phase 2<br/>Size, Complexity & Caps"]
    P2 --> P3["Phase 3<br/>Duplication, Dead Code & Shims"]
    P3 --> P4["Phase 4<br/>Exception Consistency"]
    P4 --> P5["Phase 5<br/>Concurrency & Qt Lifecycle"]
    P5 --> P6["Phase 6<br/>PYPOST-687 Delta"]
    P6 --> P7["Phase 7<br/>Findings & Deliverables"]
    P7 --> RPT["30-audit-report.md"]
    RPT --> TD["60-tech-debt.md"]
    RPT --> DOC["doc/dev/maintainability_audit.md"]
```

### Audit modules and interfaces

| Module | Phase | Responsibility | Inputs | Outputs |
| --- | --- | --- | --- | --- |
| Static Gate & Typing Analyzer | Phase 1 | Execute `Make` gates (`lint`, `typecheck`, `check-baseline-metrics`, `verify-ai-tasks`), dissect `175` `mypy` errors, assess unmonitored `agent/`/`main.py`/`daemon.py` typing and `test-lint-baseline.json` governance | `Makefile`, `.flake8`, `pyproject.toml`, `mypy-baseline.json`, `test-lint-baseline.json`, `pypost/` | Gate output log, `mypy` taxonomy tables, unmonitored typing inventory |
| Complexity & Size-Cap Analyzer | Phase 2 | Measure module LOC, `FILE_CAPS` headroom/blind spots, function LOC, McCabe `CC`, nesting depth `ND`, parameter counts, and class size | `pypost/**/*.py`, `scripts/audit_baseline_metrics.py`, `ai-tasks/PYPOST-376/baseline-metrics.md` | Ranked hotspot tables and `FILE_CAPS` coverage report |
| Clone, Dead-Code & Shim Detector | Phase 3 | Detect normalized AST structural clones, unreachable statements, unreferenced symbols, `# noqa` drift, and `_Legacy*` compatibility shims | `pypost/**/*.py`, `tests/**/*.py`, `scripts/**/*.py`, `pyproject.toml` | Deduplicated clone clusters, dead-code & legacy-shim inventory |
| Exception-Policy Auditor | Phase 4 | Classify all `try`/`except` blocks by breadth, logging style, and UI messaging against `doc/dev/maintainability_audit.md` Patterns 1–3 | `pypost/**/*.py`, `doc/dev/maintainability_audit.md`, `pypost/ui/collection_item_dialogs.py` | Exception-breadth matrix, silent-swallow & inconsistent-dialog findings |
| Concurrency & Qt Lifecycle Auditor | Phase 5 | Evaluate shared-state locking, `CancellationToken` / `ZombieThreadRegistry` / `TeardownResult` adoption, and Qt `Signal`/`QThread`/`QTimer`/disconnect hygiene | `pypost/core/`, `pypost/core/qt/`, `pypost/ui/`, `pypost/agent/`, `pypost/main.py`, `pypost/daemon.py`, `doc/dev/presenter_teardown.md`, `doc/dev/zombie_thread_registry.md` | Worker/owner compliance matrix and concurrency/Qt hazard findings |
| `PYPOST-687` Delta Reconciler | Phase 6 | Measure growth/drift since `2026-06-12` and assign 6-state status to `R-P1-001`–`R-P3-004` (`PYPOST-728`–`PYPOST-740`) | `ai-tasks/PYPOST-687/*`, `doc/dev/maintainability_audit.md`, Phases 1–5 evidence | Quantitative delta table & 13-item closure scorecard |
| Synthesis & Deduplication Engine | Phase 7 | Apply `P0`–`P3` rubric, cross-check `PYPOST-1613` & `PYPOST-1615` follow-ups, enforce clean git tree, and assemble deliverables | Phases 1–6 outputs, `ai-tasks/PYPOST-1613/60-tech-debt.md`, `ai-tasks/PYPOST-1615/60-tech-debt.md` | `30-audit-report.md`, `40-code-cleanup.md`, `50-observability.md`, `60-tech-debt.md`, Step 8 dev docs |

### Deterministic AST metric definitions

To guarantee reproducible numbers across runs without external linters beyond the repo venv:

- **Physical LOC / Non-empty LOC:** `len(text.splitlines())` and count of lines where
  `line.strip() != ""` (matching `count_file_lines()` in `scripts/audit_baseline_metrics.py`).
- **Function / Method LOC:** `(node.end_lineno - node.lineno + 1)` on every `ast.FunctionDef` and
  `ast.AsyncFunctionDef` (matching `PYPOST-687` AST methodology). Thresholds: `>= 50` LOC elevated,
  `>= 80` LOC hotspot.
- **McCabe Cyclomatic Complexity (`CC`):** Base `1` per function/method (excluding nested inner
  `def`/`class` bodies so parent functions are not double-counted), adding:
  - `+1` for each `ast.If`, `ast.For`, `ast.AsyncFor`, `ast.While`, `ast.ExceptHandler`,
    `ast.IfExp`, `ast.Assert`, and each `if` filter clause in list/set/dict/generator
    comprehensions;
  - `+(len(node.values) - 1)` for each `ast.BoolOp` (`and` / `or`);
  - `+1` for each non-wildcard `ast.match_case` arm.
  - Thresholds: `CC >= 10` elevated, `CC >= 15` high-risk hotspot.
- **Maximum Control-Flow Nesting Depth (`ND`):** Maximum nesting depth within a function body
  across `If`, `For`, `AsyncFor`, `While`, `Try`, `TryStar`, `With`, `AsyncWith`, and `Match`
  (treating `elif` chains as flat sibling depth rather than incrementing depth per `elif`).
  Thresholds: `ND >= 4` elevated, `ND >= 5` hotspot.
- **Structural Clone Normalization:** For functions/methods `>= 15` LOC, strip leading docstring
  `ast.Expr(Constant(str))`, canonicalize local variable/argument names and literal constants to
  type-tagged placeholders, and compare exact AST structure hashes plus 5-node AST token-shingle
  Jaccard similarity (`>= 0.75`).

### Severity rubric (`P0`–`P3`)

All audit findings are classified on a four-level severity scale aligned with
[10-requirements.md](10-requirements.md) (`AC-7`) and sibling audits under `PYPOST-1612`:

| Severity | Criteria | Concrete Maintainability / Reliability Examples | Remediation Expectation |
| --- | --- | --- | --- |
| **P0 — Critical** | Active production crash, deadlock, use-after-free, silent data loss/corruption, or broken mandatory quality gate on clean checkout (`make lint`, `make typecheck`, `make check-baseline-metrics`) | Unbounded GUI-thread join causing deadlock on exit; native `QThread.finished()` shadowed breaking worker cleanup; active `make lint` or `make typecheck` failure | Immediate blocker / hotfix Debt ticket |
| **P1 — High** | High-impact concurrency/lifecycle hazard (missing teardown fencing, unsynchronized shared state across threads, unstopped `QTimer` / dangling slot callback on disposed widget), silent broad `except Exception: pass` on persistence/user-mutation paths, or severe complexity/typing concentration creating high regression risk | Worker ignoring cancellation & bypassing `ZombieThreadRegistry`; broad `except Exception` silently swallowing write/encryption failure; extreme complexity hotspot (`CC >= 20` / `>= 150` LOC) in critical runtime path | High-priority follow-up Debt ticket |
| **P2 — Medium** | Concentrated `mypy` baseline debt clusters (`attr-defined` / `arg-type` / `no-any-return`), unmonitored typing/cap blind spots not already closed by sibling tickets, meaningful cross-module duplication requiring multi-site bug fixes, pervasive broad `except Exception` losing traceback fidelity, or inconsistent user-dialog messaging | High-density `mypy` error cluster (`mixins.py`, `collection_item_dialogs.py`); duplicated scanner/orchestrator/worker logic; `logger.error` without traceback in broad catch; unguarded `Signal(object)` payload | Scheduled tech-debt ticket |
| **P3 — Low** | Localized dead/unreachable code, dormant legacy compatibility shims (`_LegacyVariableAutocomplete*`), stale `# noqa` / doc-count drift (`180` vs `175` in `static_type_checking.md`), minor naming/style nits, or low-risk helper cleanup | Unused private helper or legacy shim with no active production callers; minor stale doc metric | Low-priority hygiene Debt ticket or accepted note |

### Six-state `PYPOST-687` delta rubric

Every prior `PYPOST-687` recommendation (`R-P1-001`–`R-P3-004` / `PYPOST-728`–`PYPOST-740`) and
tracked baseline metric is assigned exactly one state:

| State | Definition | Verification Rule |
| --- | --- | --- |
| **Resolved** | Prior maintainability defect was remediated and verified holding in the current tree | Confirmed directly via `Make` gate pass and current AST/source inspection |
| **Partially Resolved** | Core issue or initial target was addressed, but residual instances, new sibling files, or partial enforcement remain | Original file improved (e.g., `scan_utils.py` extracted), yet residual duplication or partial scope remains |
| **Persistent** | Same maintainability risk remains materially unchanged since `PYPOST-687` | Directly observed in current static analysis or source inspection |
| **Regressed** | Previously compliant or remediated area degraded relative to `PYPOST-687` | Metric worsened materially (e.g., higher complexity/broad-catch density or broken convention) |
| **New** | Maintainability concern in subsystems or guardrails introduced after `PYPOST-687` | Affects post-`PYPOST-687` capabilities (multi-server MCP, supervisor, library/git, WebSocket, daemon, agent, `mypy`/`test-lint` baselines) |
| **Retired / Superseded** | Original target module, cap, or assumption was intentionally replaced or removed | Verified absent or superseded in current repo architecture |

### Target `30-audit-report.md` structure (Step 4)

Step 4 will produce `ai-tasks/PYPOST-1616/30-audit-report.md` structured to satisfy `AC-1`–`AC-8`
as a self-contained document readable without a local checkout:

1. **Header & Executive Summary (`AC-1`):** Audit date, exact scale (`333` modules, `70,191` LOC),
   `Make` gate outcomes, top maintainability risks, and overall health verdict.
2. **Scope, Non-Goals, Cross-Audit Boundaries & Methodology (`AC-1`, `AC-8`):** Verified paths,
   exclusions, coordination map (`PYPOST-1613`, `PYPOST-1615`), and exact `Make`/AST commands run.
3. **Static Analysis, `mypy` Baseline & Test-Lint Governance (`AC-2`):** `make lint`,
   `make typecheck`, `175`-error `mypy-baseline.json` taxonomy & burn-down clusters, unmonitored
   `agent/`/`main.py`/`daemon.py` typing inventory, annotations/`# type: ignore` metrics, and
   `test-lint-baseline.json` posture.
4. **Module/Function Size, Complexity, Nesting & `FILE_CAPS` Posture (`AC-3`):** `FILE_CAPS`
   compliance/headroom, unmonitored growth inventory, longest functions, McCabe `CC` & nesting `ND`
   hotspots, and class-size outliers.
5. **Code Duplication, Dead Code & Legacy Compatibility Shims (`AC-3`):** Structural clone clusters,
   unreachable/unreferenced symbols, `# noqa` hygiene, and `_Legacy*` shim assessment.
6. **Exception-Handling Consistency Assessment (`AC-4`):** Layer-by-layer breadth table, silent
   swallows, `logger.exception` vs `logger.error` fidelity, and Pattern 1/2/3 compliance.
7. **Concurrency, Cooperative Cancellation & Qt Signal/Slot Lifecycle Hygiene (`AC-5`):**
   Shared-state locking, `14`-worker `QThread` & `CancellationToken` / `ZombieThreadRegistry` /
   `TeardownResult` matrix, `Signal(object)` / `QThread.finished()` / `QTimer` / disconnect audit.
8. **`PYPOST-687` Baseline Delta Comparison (`AC-6`):** Quantitative growth/drift table and
   six-state reconciliation of all `13` prior recommendations (`PYPOST-728`–`PYPOST-740`).
9. **Consolidated Prioritized Findings & Follow-Up Map (`AC-7`, `AC-8`):** Unified `P0`–`P3`
   summary table plus structured finding cards (`ID`, `Severity`, `Capability Area`, `Location`,
   `Impact`, `PYPOST-687 Delta`, `Cross-Audit Notes`, `High-Level Remediation Direction`).

### Non-intrusiveness and audit integrity controls

- **Make-only + `td-log` execution:** Every repository gate runs exclusively via
  `td-log run test --task PYPOST-1616 -- make <target>`; raw `pytest`, `flake8`, `mypy`, or `pip`
  invocations are forbidden.
- **Working-tree preservation:** Steps 1–7 write solely under `ai-tasks/PYPOST-1616/` (and Step 8
  updates `doc/dev/maintainability_audit.md`). At every step gate,
  `git diff --stat pypost/ tests/ scripts/ doc/` must be empty.
- **Evidence hygiene:** Every file path, line count, error count, complexity value, and symbol name
  must come from live tool/AST output on the current checkout, with zero extrapolated estimates.

---

## Q&A

| Question | Answer |
| --- | --- |
| Why is Step 3 marked `N/A — no behavioral change (audit/analysis only)`? | `PYPOST-1616` is strictly read-only analysis (`AC-8`); modifying `pypost/` or `tests/` to add a red repro would violate audit non-intrusiveness. Follow-up Jira Debt tickets created in Step 7 will each provide their own Step 3 failing repros. |
| Why does `doc/dev/static_type_checking.md` say `180` known `mypy` errors while this plan cites `175`? | Direct inspection of `mypy-baseline.json` confirms `error_count: 175` (`23` core, `0` models, `152` ui) in the live checkout; `doc/dev/static_type_checking.md` drifted after subsequent baseline ratchets and will be captured as a minor governance finding in Phase 1. |
| How does `PYPOST-1616` avoid duplicating `PYPOST-1626` (`FILE_CAPS` & `mypy` paths) and `PYPOST-1645` (`test-lint-baseline.json`)? | Phase 1 and Phase 2 measure the full current posture for completeness (`AC-2`, `AC-3`), explicitly cross-reference `PYPOST-1626` (decomposing >1,000 LOC modules, expanding `FILE_CAPS` and `MYPY_PATHS`) and `PYPOST-1635`/`PYPOST-1645` (CI gate wiring and test-lint burn-down), and create new Debt tickets only for net-new unticketed gaps (such as `mypy` baseline error burn-down batches, intra-module complexity/duplication/dead-code/shim cleanup, exception-handling drift, and production concurrency/Qt lifecycle hazards). |
| Why is Phase 5 limited to production `pypost/` concurrency and Qt lifecycle hygiene? | Test-side Qt widget disposal (`dispose_qt_root`), GUI test crashes, and `QThread.run()` coverage tracing are already audited and ticketed under `PYPOST-1615` (`PYPOST-1636`, `PYPOST-1641`, `PYPOST-1642`). Phase 5 focuses strictly on production application thread-safety, `CancellationToken` / `ZombieThreadRegistry` / `TeardownResult` adherence, and Qt `Signal`/`QTimer`/disconnect hygiene. |
| Are all 7 audit phases strictly read-only? | Yes. All `Make` targets (`lint`, `typecheck`, `check-baseline-metrics`, `verify-ai-tasks`) and in-memory Python `ast` analyzers read the repository without modifying any tracked source, test, script, or CI files. |
