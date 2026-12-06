# PYPOST-1615: Audit — test coverage and test quality

## Research

### Audit scope and prior baselines

`PYPOST-1615` conducts a **read-only, evidence-based audit** of PyPost's automated unit, GUI
(PySide6/Qt), integration, and end-to-end test suites, plus Make and CI quality gates. No
production code, test code, helper modules, scripts, or CI workflows are modified during the
audit (see [10-requirements.md](10-requirements.md)).

Historical baselines and governing references verified directly in the repository:

| Reference | Role in `PYPOST-1615` |
| --- | --- |
| [doc/dev/test_audit.md](../../doc/dev/test_audit.md) | Published summary of `PYPOST-686` baseline metrics and top risks |
| [ai-tasks/PYPOST-686/20-architecture.md](../PYPOST-686/20-architecture.md) | Precedent audit methodology and prioritization structure |
| [ai-tasks/PYPOST-686/30-audit-report.md](../PYPOST-686/30-audit-report.md) | Detailed `PYPOST-686` measurements (135 test modules, 1,423 fast items, ~88% coverage, 15 local failures) |
| [ai-tasks/PYPOST-686/60-tech-debt.md](../PYPOST-686/60-tech-debt.md) | Prior 12 follow-up recommendations (`PYPOST-716`–`PYPOST-727`) for delta reconciliation |
| [doc/dev/testability.md](../../doc/dev/testability.md) | Composition-root DI seams (`RequestService`, `HTTPClient`, `MainWindow`, protocols, `pypost/core/qt/`) |
| [doc/dev/testing.md](../../doc/dev/testing.md) | Developer test commands, parallel runner usage, timeout/port/guardrail conventions, local vs CI parity |
| [doc/dev/gui_testing.md](../../doc/dev/gui_testing.md) | Offscreen Qt patterns, shared `qapp` alignment, bounded GUI batching |
| [doc/dev/export_ui_qt_dispose.md](../../doc/dev/export_ui_qt_dispose.md) | Top-level Qt root disposal conventions (`dispose_qt_root`) |
| [doc/dev/parallel_test_runner.md](../../doc/dev/parallel_test_runner.md) | Architecture and CLI/coverage behavior of `scripts/run_parallel_tests.py` |
| [doc/dev/test_log_guardrails.md](../../doc/dev/test_log_guardrails.md) | `caplog` vs `tests/expected_log_allowlist.yaml` enforcement rules |

### Verified repository test and tooling inventory

Direct inspection of the current checkout shows substantial growth and structural evolution since
`PYPOST-686`:

1. **Test suite footprint (`tests/`):**
   - **514 `test_*.py` modules** (513 top-level `tests/test_*.py` plus 1 nested module
     `tests/integration/test_git_cancel_process_tree.py`; 554 `.py` files total under `tests/`).
   - **119 `*_repro.py` modules** and **46 `test_pypost_*.py` modules**, making regression-repro
     proliferation and overlap a first-class maintainability axis.
   - **Root configuration and plugins:** [tests/conftest.py](../../tests/conftest.py) enforces
     `@pytest.mark.timeout` at setup (`pytest_runtest_setup`), registers `tests._pytest_plugins.duration_report`
     and `tests._pytest_plugins.agent_e2e`, provides `qapp` (deferred PySide6 import),
     `_reset_key_source_caches`, `mcp_collection_live_server`, `ws_test_server`,
     `wss_test_server`, `wss_test_server_expired`, `wss_test_server_hostname_mismatch`, and
     rewrites exit code 5 via `pytest_sessionfinish` when `empty_tests_policy` is `"warn"`.
   - **Shared helpers (`tests/helpers/` — 32 `.py` files) and root support modules (5 files):**
     includes [tests/helpers/qt_widget_dispose.py](../../tests/helpers/qt_widget_dispose.py)
     (`dispose_qt_root`, `dispose_collections_export_fixture`),
     [tests/helpers/qt_root_audit_plugin.py](../../tests/helpers/qt_root_audit_plugin.py)
     (child-session surviving top-level Qt root detector used by
     `tests/test_pypost_1441_failing_repro.py` and `tests/test_pypost_1442_failing_repro.py`),
     `tests/helpers/qt_activation.py`, `tests/helpers/qt_wait.py`,
     `tests/helpers/mcp_live_server.py`, `tests/helpers/mcp_stdio_harness.py`,
     `tests/helpers/port_allocation.py`, `tests/helpers/protocol_guards.py`,
     `tests/helpers/collection_integration_harness.py`, `tests/helpers/in_memory_virtual_fs.py`,
     `tests/helpers/raw_tcp_client.py`, `tests/helpers/shared_venv_manager.py`, plus root
     `tests/makefile_contract_helpers.py`, `tests/makefile_test_helpers.py`,
     `tests/tls_test_certs.py`, `tests/websocket_echo_server.py`, and
     `tests/expected_log_allowlist.yaml` (`baseline_error_count: 195`, `error_margin: 5`).

2. **Configuration, Make targets, and scripts:**
   - [pyproject.toml](../../pyproject.toml) replaces the `PYPOST-686`-era `pytest.ini` via
     `[tool.pytest.ini_options]` (`pythonpath = "."`, `addopts = ["-v", "--tb=short", "--strict-markers", "-m", "not slow"]`,
     markers `timeout`, `slow`, `live_jira`, `agent_e2e`, `log_cli = true`, `log_cli_level = "WARNING"`),
     `[tool.coverage.run]` (`source = ["pypost"]`), `[tool.coverage.report]` (`fail_under = 70`),
     and `[tool.mypy]`.
   - [Makefile](../../Makefile) defines test and verification targets: `test`, `test-cov`,
     `test-slow`, `test-gui-batch`, `test-agent-e2e`, `test-mcp-collection-e2e`,
     `test-jira-mcp-live`, `check-package-data`, `check-jira-mcp-path-freshness`,
     `check-gitlab-mcp-path-freshness`, `check-github-mcp-path-freshness`, `lint`,
     `lint-tests`, `lint-tests-prune`, `typecheck`, `verify-ai-tasks`, `check`,
     `check-baseline-metrics`, `check-mcp-fixtures`, and `check-lock-all`.
   - Supporting scripts under `scripts/`:
     [scripts/run_parallel_tests.py](../../scripts/run_parallel_tests.py) (`TestDiscovery`,
     `SubprocessTestExecutor`, `CoverageManager`, `JsonReporter`, `default_worker_count`),
     [scripts/repro_gui_batch_segfault.py](../../scripts/repro_gui_batch_segfault.py) (used by
     `make test-gui-batch` with `GUI_BATCH_SIZE ?= 4`),
     [scripts/check_test_lint_baseline.py](../../scripts/check_test_lint_baseline.py) (enforcing
     `test-lint-baseline.json`, currently 374 entries / 408 occurrences against `.flake8`),
     [scripts/verify_test_log_guardrails.py](../../scripts/verify_test_log_guardrails.py) +
     `scripts/parse_test_log_inventory.py`,
     [scripts/audit_test_durations.py](../../scripts/audit_test_durations.py) +
     `scripts/parse_timeout_audit.py` (80% warn / 95% fail budget),
     [scripts/audit_baseline_metrics.py](../../scripts/audit_baseline_metrics.py) (backing
     `tests/test_solid_audit_baseline.py`), `scripts/check_package_data.py`, and
     [scripts/verify_ai_task_artifacts.py](../../scripts/verify_ai_task_artifacts.py).

3. **CI workflow ([.github/workflows/test.yml](../../.github/workflows/test.yml)):**
   - `test` job (Ubuntu matrix Python `3.11` and `3.13`, `.github/actions/install-qt-egl-runtime/action.yml`,
     `QT_QPA_PLATFORM: offscreen`): runs `flake8`, doc lint/links, direct single-process
     `python -m pytest tests/ -v --tb=short --cov=pypost -m "not slow" ... --log-file=pytest.log`,
     `make test-gui-batch`, `verify_test_log_guardrails.py`, `audit_test_durations.py`, and JUnit/coverage
     threshold checks.
   - Additional jobs: `make-install-smoke` (targets `tests/test_makefile.py -m slow`, whereas the
     current tree contains `tests/test_makefile_slow_smoke.py` and no `tests/test_makefile.py` —
     a concrete parity check for Phase 6), `agent-e2e` (`make test-agent-e2e`),
     `windows-process-stop` (`windows-latest` running `tests/test_mcp_process_stress_10x.py` and
     `tests/test_mcp_process_isolation_repro.py`), `jira-mcp-live-smoke`, `security-audit`,
     `check-license-inventory`, `check-lock`, `check-lock-dev`, `check-lock-otel`.

4. **Critical-path `pypost/` subsystems (333 `.py` files total):**
   - **Request execution:** `pypost/core/request_service.py` (`RequestService`, `ExecutionResult`),
     `pypost/core/http_client.py` (`HTTPClient`, `HTTPRequestResult`),
     `pypost/core/http_client_protocol.py` (`HTTPClientProtocol`),
     `pypost/core/execute_request_protocol.py` (`ExecuteRequestProtocol`),
     `pypost/core/http_sse.py`, `pypost/core/http_transport_abort.py`,
     `pypost/core/http_response_body_reader.py`, `pypost/core/script_executor.py`,
     `pypost/core/template_service.py` (`TemplateService`), `pypost/core/qt/worker.py` (`RequestWorker`).
   - **Collections and libraries:** `pypost/core/request_manager.py` (`RequestManager`),
     `pypost/core/storage.py` (`StorageManager`), `pypost/core/storage_interface.py` (`StorageInterface`),
     `pypost/core/collection_import.py`, `pypost/core/collection_import_apply.py`,
     `pypost/core/collection_export.py`, `pypost/core/collection_item_dispatch.py`,
     `pypost/core/collection_item_strategies.py`, `pypost/core/library_manager_service.py`
     (`LibraryManagerService`), `pypost/core/library_manager_protocol.py`,
     `pypost/core/git_service.py` (`GitLibraryService`), `pypost/core/library_manifest.py`,
     `pypost/core/library_connection_store.py`, `pypost/core/local_overlay_manager.py`,
     `pypost/core/predefined_library.py`, `pypost/core/qt/collection_storage_worker.py`,
     `pypost/core/qt/collection_import_parse_worker.py`, `pypost/core/qt/library_operation_worker.py`.
   - **MCP servers, proxy, client, worker, and process supervisor:**
     `pypost/core/mcp_server_impl.py` (`MCPServerImpl`), `pypost/core/mcp_proxy_server_impl.py`
     (`MCPProxyServerImpl`), `pypost/core/mcp_proxy_error_classifier.py`,
     `pypost/core/mcp_proxy_headers.py`, `pypost/core/mcp_server_registry.py`,
     `pypost/core/mcp_server_runner.py`, `pypost/core/mcp_process_supervisor.py`
     (`McpProcessSupervisor`), `pypost/core/mcp_worker_process.py`, `pypost/core/mcp_worker_ipc.py`,
     `pypost/core/mcp_client_service.py` (`MCPClientService`), `pypost/core/mcp_client_registry.py`,
     `pypost/core/mcp_secrets_policy.py`, `pypost/core/mcp_response_sanitizer.py`,
     `pypost/core/qt/mcp_server.py` (`MCPServerManager`), `pypost/ui/mcp_server_controller.py`.
   - **Cancellation and worker lifecycle:** `pypost/core/cancellation.py` (`CancellationTokenSource`,
     `CancellationToken`, `CancellationState`, `OperationCancelledError`),
     `pypost/core/zombie_thread_registry.py` (`ZombieThreadRegistry`, `ZombieWorkerSnapshot`,
     `ZombieShutdownReport`), `pypost/core/lifecycle.py`, `pypost/core/qt/worker.py`,
     `pypost/core/qt/encryption_migration_worker.py`, `pypost/core/qt/environment_storage_worker.py`,
     `pypost/core/qt/collection_storage_worker.py`, `pypost/core/qt/library_operation_worker.py`,
     `pypost/ui/workers/collection_fetch_worker.py`, `pypost/ui/workers/manifest_discovery_worker.py`,
     `pypost/ui/presenters/mcp_client_worker.py`.
   - **UI presenters, dialogs, and teardown:** `pypost/ui/main_window.py` (`MainWindow`),
     `pypost/ui/main_window_lifecycle.py`, `pypost/ui/main_window_signals.py` (`wire_presenter_signals`),
     `pypost/ui/presenters/tabs_presenter.py` (`TabsPresenter`, `RequestTab`),
     `pypost/ui/presenters/tabs_presenter_lifecycle.py`, `pypost/ui/presenters/tabs_presenter_close.py`,
     `pypost/ui/presenters/collections_presenter.py`, `pypost/ui/presenters/collections_presenter_lifecycle.py`,
     `pypost/ui/presenters/env_presenter.py` (`EnvPresenter`), `pypost/ui/presenters/env_presenter_lifecycle.py`,
     `pypost/ui/presenters/library_presenter.py` (`LibraryPresenter`),
     `pypost/ui/presenters/mcp_controls_presenter.py` (`McpControlsPresenter`),
     `pypost/ui/presenters/mcp_client_presenter.py` (`McpClientPresenter`),
     `pypost/ui/presenters/websocket_presenter.py`, and `pypost/ui/dialogs/` (`library_dialogs.py`
     with `LibraryManagerDialog`, `mcp_activity_dialog.py`, `mcp_servers_dialog.py`,
     `mcp_tools_overview_dialog.py`, `save_dialog.py`, `settings_dialog.py`, `env_dialog.py`,
     `about_dialog.py`, `hotkeys_dialog.py`, `import_collection_variables_dialog.py`).
   - **Headless daemon and agent UI attach:** `pypost/daemon.py`, `pypost/core/daemon_config.py`,
     `pypost/core/daemon_storage.py`, `pypost/core/qt/daemon_runtime.py` (`DaemonRuntime`),
     `pypost/agent/ui_actions_mcp.py`, `pypost/agent/attach_ipc.py` (`AttachClientSession`,
     `AttachUnboundError`), `pypost/agent/lifecycle.py` (`AgentAppSession`),
     `pypost/agent/ui_drive.py` (`UiDriveSession`), `pypost/agent/ui_actions.py`,
     `pypost/agent/ui_wait.py`, `pypost/agent/seed_loader.py`.

### Audit architecture overview

```mermaid
flowchart TB
    subgraph inputs [Repository Inputs Read-Only]
        TESTS[tests/ 514 test modules and helpers]
        SRC[pypost/ 333 production modules]
        CFG[pyproject.toml Makefile test.yml]
        HIST[PYPOST-686 baseline and PYPOST-716..727]
    end

    subgraph phases [Audit Execution Pipeline]
        P1[Phase 1: Config and CI Inventory]
        P2[Phase 2: Static AST and Hygiene Scans]
        P3[Phase 3: Make-Only Runtime Execution]
        P4[Phase 4: Critical-Path Coverage Mapping]
        P5[Phase 5: PYPOST-686 Delta Reconciliation]
        P6[Phase 6: Quality-Gate and CI-Parity Check]
    end

    subgraph outputs [Audit Deliverables]
        REP[Audit Report and Triage Findings]
        DEBT[60-tech-debt.md and Jira Follow-ups]
        DOCS[Step 8 doc/dev/test_audit.md]
    end

    CFG --> P1
    TESTS --> P2
    SRC --> P2
    P1 --> P3
    P2 --> P4
    P3 --> P4
    HIST --> P5
    P3 --> P5
    P4 --> P5
    P1 --> P6
    P3 --> P6
    P4 --> REP
    P5 --> REP
    P6 --> REP
    REP --> DEBT
    REP --> DOCS
```

---

## Implementation Plan

### Phase-to-requirement traceability matrix

| Audit Phase | Requirements & ACs Covered | Primary Mechanism (Read-Only) | Evidence Produced |
| --- | --- | --- | --- |
| Phase 1: Baseline & Scope Lock | AC-1, AC-4, AC-8 | Inspect `pyproject.toml`, `Makefile`, `.github/workflows/test.yml`, `tests/conftest.py` | Verified config inventory & parity baseline |
| Phase 2: Static AST & Grep Scans | AC-2, AC-3, AC-8 | Read-only Python `ast`/regex scans across `tests/` and `pypost/` | Taxonomy, timeout tiers, bounded waits, Qt disposal, `caplog` & `repro` duplication |
| Phase 3: Make-Only Runtime Execution | AC-2, AC-3, AC-4, AC-8 | `td-log run test --task PYPOST-1615 -- make ...` targets | Pass/fail counts, coverage XML/term, duration & log outputs, baseline failure triage |
| Phase 4: Critical-Path Coverage Mapping | AC-2, AC-6 | Cross-reference `coverage` per-module report with 6 critical subsystems | Line-coverage table, `<70%` & `0%` gap list, untested error/teardown seams |
| Phase 5: `PYPOST-686` Delta Comparison | AC-5 | Six-state comparison against `PYPOST-686` and `PYPOST-716`–`727` | Scale/coverage/failure delta table and per-ticket closure status |
| Phase 6: Quality-Gate & CI-Parity Audit | AC-4, AC-6 | Diff local Make/parallel-runner behavior vs `.github/workflows/test.yml` | Parity matrix (`test_makefile.py`, discovery glob, `log_cli`, guardrails) |
| Phase 7: Findings, Rubric & Closeout | AC-1, AC-6, AC-7, AC-8 | Synthesize `P0`–`P3` findings, verify `git diff --stat`, create Jira Debt issues | Audit report, `60-tech-debt.md`, Step 8 `doc/dev/test_audit.md` |

### Detailed inspection phases

#### Phase 1: Baseline & Scope Lock

1. Confirm unmodified working tree (`git status` / `git diff --stat pypost/ tests/ scripts/ .github/`).
2. Capture host environment facts (`python3 --version`, `.venv/bin/python --version`, OS/platform,
   `QT_QPA_PLATFORM`, CPU count / `default_worker_count()`).
3. Lock configuration values from [pyproject.toml](../../pyproject.toml), [Makefile](../../Makefile),
   [.github/workflows/test.yml](../../.github/workflows/test.yml), and
   [tests/expected_log_allowlist.yaml](../../tests/expected_log_allowlist.yaml).

#### Phase 2: Static AST & Hygiene Scans of `tests/`

Run read-only Python `ast` and pattern scans across all 514 `test_*.py` files (never editing
files):

1. **Suite taxonomy & style balance:** Classify every `test_*.py` module by imports, fixtures, and
   markers into Unit (non-Qt, mocked I/O), GUI/Qt (`PySide6`, `qapp`, `qt_*` helpers),
   Integration (live sockets, uvicorn, subprocesses, `live_mcp_server`, `mcp_stdio_harness`),
   E2E (`*e2e*.py`, `agent_e2e` marker), Slow (`@pytest.mark.slow`), and Meta/Guardrail. Quantify
   `unittest.TestCase` vs pytest-function tests, plus `tests/*_repro.py` (119) and
   `tests/test_pypost_*.py` (46) overlap or fragmentation.
2. **Timeout marker & `conftest.py` compliance:** AST-scan every `test_*.py` for module-level
   `pytestmark = pytest.mark.timeout(...)`, class decorators, and per-function overrides; verify
   100% alignment with `pytest_runtest_setup` in [tests/conftest.py](../../tests/conftest.py) and
   tabulate timeout tier distribution (`10s`, `30s`, `60s`, `120s`, `180s`, other) and any
   `method="thread"` usage in GUI files (forbidden per `do-testing`).
3. **Bounded-wait & port-allocation hygiene:** Scan `tests/` for `threading.Event.wait(...)`
   without `timeout=`, `time.sleep(...)`, `QTest.qWait(...)` vs `wait_until(...)` (`tests/helpers/qt_wait.py`),
   `while` polling loops without deadlines, and legacy `free_port()` / `allocate_tcp_port()` usage
   vs held-socket `allocate_bound_tcp_socket()` / `reserve_ephemeral_ports()` (`tests/helpers/port_allocation.py`).
4. **Qt disposal & `qapp` alignment:** Scan GUI tests for unparented top-level widgets
   (`QDialog`, `QWidget`, `QMainWindow`, `QTabWidget`) and check adoption of
   `dispose_qt_root` / `dispose_collections_export_fixture`
   ([tests/helpers/qt_widget_dispose.py](../../tests/helpers/qt_widget_dispose.py)) and
   `tests/helpers/qt_root_audit_plugin.py`, plus `qapp` fixture usage vs local `QApplication` creation.
5. **Observability & test-lint debt:** Inventory `caplog` and `assertLogs` adoption relative to
   `tests/expected_log_allowlist.yaml` (`baseline_error_count: 195`, `error_margin: 5`), and
   summarize `test-lint-baseline.json` (374 entries / 408 suppressed occurrences) by rule code and
   file concentration.

#### Phase 3: Make-Only Runtime Execution & Failure Triage

All test, coverage, lint, typecheck, and verification commands **must** execute exclusively via
`Make` targets wrapped in `td-log`:

- `td-log run test --task PYPOST-1615 -- make test`
- `td-log run test --task PYPOST-1615 -- make test-cov`
- `td-log run test --task PYPOST-1615 -- make test-slow`
- `td-log run test --task PYPOST-1615 -- make test-gui-batch`
- `td-log run test --task PYPOST-1615 -- make test-agent-e2e`
- `td-log run test --task PYPOST-1615 -- make lint`
- `td-log run test --task PYPOST-1615 -- make typecheck`
- `td-log run test --task PYPOST-1615 -- make check-baseline-metrics`
- `td-log run test --task PYPOST-1615 -- make verify-ai-tasks`

For any failing, timed-out, or aborted worker/test in `make test` or `make test-cov`, triage via
bounded `PYTEST_ARGS` isolation (`td-log run test --task PYPOST-1615 -- make test PYTEST_ARGS="tests/<module>.py -v"`)
to separate: (a) true regression guards, (b) environment/platform coupling, (c) parallel runner
timeout/resource contention, and (d) order-dependent shared state. Clean up any transient local
coverage artifacts (`.coverage*`, `coverage.xml`) if created outside git-ignored paths so the
working tree stays clean.

#### Phase 4: Critical-Path Coverage & Depth Mapping

Using the per-module line coverage output from `make test-cov` (and `CoverageManager` combined
report) together with Phase 2 test mapping:

1. Build a coverage & assertion-depth table across all six critical-path subsystems:
   - Request execution (`RequestService`, `HTTPClient`, `http_sse`, `http_transport_abort`, `script_executor`, `TemplateService`, `RequestWorker`)
   - Collections and libraries (`RequestManager`, `StorageManager`, `collection_import*`, `collection_export`, `LibraryManagerService`, `GitLibraryService`, `local_overlay_manager`, `predefined_library`)
   - MCP servers, proxy, client, worker, and process supervisor (`MCPServerImpl`, `MCPProxyServerImpl`, `mcp_server_registry`, `McpProcessSupervisor`, `mcp_worker_process`, `mcp_worker_ipc`, `MCPClientService`, `MCPServerManager`, `mcp_server_controller`)
   - Cancellation and worker lifecycle (`CancellationTokenSource` / `CancellationToken`, `ZombieThreadRegistry`, `RequestWorker`, `encryption_migration_worker`, `environment_storage_worker`, `collection_storage_worker`, `library_operation_worker`, `ui/workers/*`)
   - UI presenters, dialogs, and teardown (`MainWindow`, `TabsPresenter`, `CollectionsPresenter`, `EnvPresenter`, `LibraryPresenter`, `McpControlsPresenter`, `McpClientPresenter`, `pypost/ui/dialogs/*`, `dispose_qt_root` coverage)
   - Headless daemon and agent UI attach (`pypost/daemon.py`, `DaemonRuntime`, `daemon_config`, `daemon_storage`, `pypost/agent/ui_actions_mcp.py`, `AttachClientSession`, `AgentAppSession`, `UiDriveSession`)
2. List every `pypost/` module below the **70%** CI threshold and at **0%** coverage, distinguishing
   expected entry points or thin wrappers from high-risk untested logic and error/teardown paths.

#### Phase 5: `PYPOST-686` & `PYPOST-716`–`727` Delta Comparison

Apply the six-state delta model (defined in `Architecture`) to compare current measurements against
`PYPOST-686` (`doc/dev/test_audit.md` and `ai-tasks/PYPOST-686/30-audit-report.md`) and reconcile
every follow-up ticket `PYPOST-716` through `PYPOST-727`.

#### Phase 6: Quality-Gate & CI-Parity Audit

Inspect local vs CI parity across:

1. **Test discovery parity:** `TestDiscovery.discover()` in
   [scripts/run_parallel_tests.py](../../scripts/run_parallel_tests.py) (which globs top-level
   `tests/test_*.py` when no explicit target is passed) vs `.github/workflows/test.yml` (`pytest tests/`
   which recurses into subdirectories such as `tests/integration/test_git_cancel_process_tree.py`).
2. **Execution & timeout parity:** Parallel subprocess worker isolation (`WORKERS`, `WORKER_TIMEOUT=120`)
   vs CI single-process `pytest tests/ -m "not slow"`, plus `make test-gui-batch` (`GUI_BATCH_SIZE ?= 4`
   via `scripts/repro_gui_batch_segfault.py`).
3. **CI target & guardrail parity:** Verify whether CI job commands match current repository files
   (notably `make-install-smoke` invoking `tests/test_makefile.py` vs `tests/test_makefile_slow_smoke.py`),
   check whether `verify_test_log_guardrails.py` and `audit_test_durations.py` have local Make
   parity, and inspect `log_cli = true` vs CI `log_cli=false` and `test-lint-baseline.json`
   enforcement (`make lint` runs `lint-tests`, whereas CI's `Run lint` step runs raw `flake8 pypost/`
   and doc checks without `check_test_lint_baseline.py`).

#### Phase 7: Findings Synthesis & Audit Deliverables

Assemble prioritized findings (`P0`–`P3`) with capability area, verification/business impact,
`PYPOST-686` delta status, and high-level remediation direction; verify clean git diff on code/tests/scripts/CI;
and record actionable follow-up Jira Debt issues in `60-tech-debt.md` and Step 8 docs in `doc/dev/test_audit.md`.

### Mandatory — Failing Repro (next Step 3)

**Step 3: N/A — no behavioral change (audit/analysis only).**

Per [10-requirements.md](10-requirements.md) (`AC-8`, Out of Scope), `PYPOST-1615` makes zero
modifications to production logic, test suites, build scripts, or CI workflows. Writing a failing
red test in Step 3 would violate the strict read-only audit boundary (`git diff --stat pypost/ tests/ scripts/ .github/`
must remain empty). Any test gaps, parity bugs, or baseline failures discovered during the audit
will be documented as findings and tracked via follow-up Jira Debt tickets in Step 7.

---

## Architecture

### Audit system modules and interfaces

| Module | Responsibility | Inputs | Outputs |
| --- | --- | --- | --- |
| Scope & Config Inventory | Establish unmodified checkout baseline, host runtime facts, and test/CI configuration | `pyproject.toml`, `Makefile`, `.github/workflows/test.yml`, `tests/conftest.py` | Environment header & configuration parity table |
| Static AST & Hygiene Scanner | Inspect `tests/` & `pypost/` without side effects for taxonomy, timeouts, waits, Qt disposal, `caplog`, and lint debt | `tests/**/*.py`, `pypost/**/*.py`, `tests/expected_log_allowlist.yaml`, `test-lint-baseline.json` | Static compliance & hygiene metrics |
| Make-Only Runtime Runner | Execute standard quality gates via `td-log` + `make` and isolate any baseline failures | `Makefile` targets (`test`, `test-cov`, `test-slow`, `test-gui-batch`, `test-agent-e2e`, `lint`, `typecheck`, `verify-ai-tasks`) | Runtime pass/fail counts, timings, coverage data, failure triage |
| Critical-Path Coverage Mapper | Map line coverage and test depth across all 6 critical `pypost/` subsystems | `make test-cov` module report + Phase 2 AST test-target mapping | Subsystem coverage matrix & `<70%` / `0%` gap list |
| `PYPOST-686` Delta Engine | Measure drift, growth, and remediation closure since `PYPOST-686` | `doc/dev/test_audit.md`, `ai-tasks/PYPOST-686/*`, `ai-tasks/PYPOST-716`–`727`, Phase 2–4 results | Quantitative delta table & 6-state ticket reconciliation |
| Quality-Gate & CI-Parity Analyzer | Compare local Make/parallel runner enforcement against `.github/workflows/test.yml` | `scripts/run_parallel_tests.py`, `Makefile`, `.github/workflows/test.yml`, guardrail scripts | Parity gap matrix (discovery, lint, guardrails, targets) |

### Severity rubric (`P0`–`P3`)

All audit findings are classified using a four-tier severity rubric aligned with `10-requirements.md` (`AC-6`) and `PYPOST-686`:

| Severity | Criteria | Examples |
| --- | --- | --- |
| **P0 — Critical / Blocker** | Active release or merge-gate breakdown: silent test omission on critical paths, broken CI job definition, or deterministic native crash/segfault aborting standard `make test` / `make test-cov` | Broken CI test path targeting nonexistent file; unhandled segfault aborting suite |
| **P1 — High** | Merge-gate fragility, persistent baseline failures on clean checkout, `0%` / severely under-tested critical path (`request_service`, MCP supervisor/server, cancellation, Qt teardown), or major local-vs-CI parity gap | Critical runtime module `<50%` coverage; test module skipped by parallel runner discovery; unguarded widget/thread leaks |
| **P2 — Medium** | Meaningful coverage gap on secondary modules/dialogs (`<70%`), non-fatal flaky or order-sensitive tests, incomplete `dispose_qt_root` / `caplog` adoption, or guardrail bypass | Dialogs `<40%` coverage; `test-lint-baseline.json` concentration; local/CI guardrail divergence |
| **P3 — Low** | Minor maintainability/style debt, `*_repro.py` test proliferation/duplication, documentation drift, or nice-to-have edge-case expansion | Duplicate test harnesses across `test_pypost_*_repro.py`; `unittest.TestCase` migration opportunities |

### Six-state `PYPOST-686` delta methodology

Every prior finding from `PYPOST-686` (`doc/dev/test_audit.md` and `ai-tasks/PYPOST-686/60-tech-debt.md`)
and its follow-up ticket (`PYPOST-716`–`PYPOST-727`) is assigned exactly one status:

| State | Definition | Verification Rule |
| --- | --- | --- |
| **Resolved** | Prior risk eliminated and verified green in current Make/static checks | Direct test pass + static/runtime verification confirms fix holds |
| **Partially Resolved** | Core failure/gap addressed, but partial coverage, edge cases, or sibling gaps remain | Original repro passes, yet adjacent module/branch remains `<70%` or unguarded |
| **Persistent** | Same risk or baseline failure still exists largely unchanged since `PYPOST-686` | Observed directly in current static scan or `make test` / `make test-cov` output |
| **Regressed** | Previously healthy or remediated area degraded below `PYPOST-686` baseline | Coverage dropped, new baseline failures appeared, or guard weakened |
| **New** | Risk in subsystems or test infrastructure introduced after `PYPOST-686` | Affects post-`PYPOST-686` areas (e.g., process supervisor, daemon, agent UI, parallel runner, `dispose_qt_root`) |
| **Retired / Superseded** | Original target file, mechanism, or assumption no longer exists due to architectural replacement | Verified absent or replaced in current tree (e.g., `pytest.ini` → `pyproject.toml`) |

### Non-intrusiveness and audit integrity controls

- **Make-only + `td-log` rule:** Every test/lint/typecheck/verification execution runs through
  `td-log run test --task PYPOST-1615 -- make <target>`; raw `pytest`, `flake8`, `mypy`, or `pip`
  commands are never invoked directly.
- **Working-tree preservation:** Audit phases 1–7 write only under `ai-tasks/PYPOST-1615/` (and
  Step 8 updates `doc/dev/test_audit.md`). Verification confirms `git diff --stat pypost/ tests/ scripts/ .github/`
  is empty at every milestone.
- **Evidence hygiene:** Every reported count, coverage percentage, file path, symbol name, and
  failure observation must come directly from observed tool output or read files during the audit
  execution turn; any platform-specific differences (local Linux vs macOS vs Windows CI jobs) are
  explicitly labeled.

---

## Q&A

| Question | Answer |
| --- | --- |
| Why does `PYPOST-1615` require a Step 2 architecture document when no code is changed? | Defining the exact static scans, Make execution targets, six-subsystem coverage map, severity rubric (`P0`–`P3`), and six-state `PYPOST-686` delta methodology upfront keeps the Step 4 audit reproducible and verifiable against `AC-1`–`AC-8`. |
| Why is Step 3 marked `N/A — no behavioral change`? | `10-requirements.md` (`AC-8`, Out of Scope) prohibits modifying production code, tests, scripts, or CI workflows during the audit. Remediation tests belong in follow-up Jira Debt issues created in Step 7. |
| Why did `PYPOST-686` reference `pytest.ini` and `tests/test_makefile.py` while this plan references `pyproject.toml` and `tests/test_makefile_slow_smoke.py`? | Direct repo inspection confirmed `pytest.ini` was consolidated into `[tool.pytest.ini_options]` in `pyproject.toml`, and `tests/test_makefile.py` was split into targeted `tests/test_makefile_*.py` modules including `tests/test_makefile_slow_smoke.py` (while `.github/workflows/test.yml` still references `tests/test_makefile.py`, flagged for Phase 6 parity verification). |
| How does this audit avoid duplicating sibling audits under `PYPOST-1612`? | It restricts scope strictly to test coverage, determinism, teardown hygiene (`dispose_qt_root`, timeouts, `caplog`), Make/CI test gates, and `PYPOST-686` delta; application security penetration testing, performance benchmarking, and architecture boundaries are left to sibling audits. |
