# Test Coverage & Test Quality Audit Report (`PYPOST-1615`)

**Task:** `PYPOST-1615` — Audit: test coverage and test quality (under epic `PYPOST-1612`)
**Date:** 2026-12-06
**Methodology:** Top-Down Step 4 read-only audit across all 7 phases of [20-architecture.md](20-architecture.md)
**Prior Baseline:** `PYPOST-686` ([ai-tasks/PYPOST-686/30-audit-report.md](../PYPOST-686/30-audit-report.md), summarized in [doc/dev/test_audit.md](../../doc/dev/test_audit.md))
**Host Runtime:** `Linux 6.8.0-117-generic #117-Ubuntu SMP PREEMPT_DYNAMIC aarch64 GNU/Linux`, `Python 3.13.5` (`.venv/bin/python`), `nproc = 6` (`default_worker_count() = 8`), `QT_QPA_PLATFORM=offscreen`

---

## 1. Executive Summary

PyPost's test estate expanded roughly **3.8x** since `PYPOST-686` (from **135** test modules / **1,423** fast-suite tests to **514** test modules / **5,560** collected items; **4,416** test functions by AST scan), reaching **86% overall line coverage** (**31,581** covered of **36,531** statements across **333** `pypost/` modules, with **0** modules at **0%**) and **100%** `@pytest.mark.timeout` compliance (**514/514** modules, **0** `method="thread"` overrides). Several high-severity gaps from `PYPOST-686` were genuinely fixed—notably `test_mcp_server_manager.py`, `pypost/main.py` (**94%**), `pypost/core/qt/mcp_server.py` (**38% -> 90%**), `pypost/core/script_executor.py` (**40% -> 100%**), `pypost/core/metrics_server.py` (**50% -> 93%**), MCP dialogs (**99–100%**), `drain_pending_tasks`, and `caplog` adoption (**10 -> 122** files plus **20** `assertLogs` files).

However, **clean-baseline quality gates do not pass today**: `make test` exits **2** (**493 passed, 13 failed, 7 skipped** in **326.11s**), `make test-cov` exits **2** (**491 passed, 15 failed, 7 skipped** in **429.88s**), `make check-package-data` and `make test-slow` exit **2** on a wheel packaging omission, `make test-gui-batch` exits **2** (3 failed batches including `SIGABRT`), and an explicit `@slow` run (`tests/ -m slow`) exits **2** (**34 passed, 3 failed, 1 skipped** in **486.19s**). Only `make test-agent-e2e` (**136/136 passed** in **361.62s**), `make lint`, `make typecheck`, `make verify-ai-tasks`, `make check-baseline-metrics`, and `make check-mcp-fixtures` exited **0**. Meanwhile, **22** `pypost/` modules sit below the **70%** threshold (partly true untested logic in newer subsystems like MCP client registry, agent UI HTTP sidecar, and Library UI, and partly a coverage instrumentation blind spot on `QThread.run()`), and **local-vs-CI gate parity has broken** in multiple places—including a CI job (`make-install-smoke`) targeting a removed file (`tests/test_makefile.py`).

### Key Metrics & `PYPOST-686` Delta Snapshot

| Metric | `PYPOST-686` Baseline | `PYPOST-1615` Current | Delta / Direction |
| --- | --- | --- | --- |
| Test modules (`test_*.py`) | 135 | 514 (513 top-level + 1 nested) | +379 (+281%) |
| Collected items (fast + slow) | 1,423 (fast) | 5,560 total (5,522 fast / 38 slow) | ~3.9x total items |
| Line coverage (all `pypost/`) | ~88% | 86% (31,581 / 36,531 stmts; 333 modules) | -2 pts (still well above 70% gate) |
| Modules at `0%` coverage | 1 (`pypost/main.py`) | 0 | Resolved |
| Modules `< 70%` coverage | 6+ named | 22 (15 genuine + 7 QThread-run bias) | Expanded with new features |
| Timeout marker compliance | 100% | 100% (514 / 514; 0 `method="thread"`) | Maintained |
| `make test` runtime | ~90s | 326.11s (8 workers; 2,597.00s CPU) | +3.6x wall-clock despite 8x speedup |
| Clean-baseline fast-suite result | 15 failures (sequential) | 13 fail (`make test`) / 15 fail (`make test-cov`) | Persistent / New mix |
| `caplog` adoption | 10 files | 122 `caplog` + 20 `assertLogs` files | Major improvement |
| Findings summary | 3 P1, 5 P2, 4 P3 | 2 P0, 5 P1, 4 P2, 2 P3 (13 total) | Higher gate/crash risk |

### Scope & Explicit Non-Goals (`AC-1`, `AC-8`)

- **In Scope:** Static AST and hygiene scans across `tests/` and `pypost/`, runtime execution exclusively through `make` targets wrapped with `td-log`, isolated triage of baseline failures, critical-path coverage analysis across 6 subsystems, local Make vs `.github/workflows/test.yml` parity, and `PYPOST-686` (`PYPOST-716`–`727`) delta reconciliation.
- **Explicit Non-Goals (Out of Scope):** No edits to `pypost/`, `tests/`, `scripts/`, `doc/`, or `.github/` (verified empty `git diff`), no remediation patches or new tests in `PYPOST-1615` (deferred to follow-up Jira Debt issues in Step 7), no live Jira smoke execution, and no security penetration testing or runtime performance benchmarking beyond interpreting existing Make/CI gates.

---

## 2. Prioritized Findings Summary & Detailed Findings (`AC-6`)

| ID | Severity | Title | Capability Area | `PYPOST-686` Delta |
| --- | --- | --- | --- | --- |
| `F-P0-01` | **P0** | Broken CI `make-install-smoke` target and wheel packaging omission (`pypost.ui.models`/`views`/`workers`) | CI & Packaging Gates | New / Regressed |
| `F-P0-02` | **P0** | Deterministic native Qt crashes & Shiboken UAF in fast GUI tests (`test_tabs_presenter_response_display`, `test_env_dialog`, `test_response_search_flow_integration`) + GUI batch failures | UI Teardown & GUI Determinism | Persistent class / New files |
| `F-P1-01` | **P1** | High-risk coverage gaps (`<70%`) in MCP client registry, Agent HTTP server, Library presenter/dialogs, Git service, supervisor failure handler, and orphan workers | Critical-Path Coverage | New / Regressed |
| `F-P1-02` | **P1** | Local-vs-CI test discovery, guardrail, lint, and `qapp` style-restoration parity gaps + `CTracer` conflict under `make test-cov` | Build & CI Quality Gates | Partially Resolved / Regressed |
| `F-P1-03` | **P1** | Port-allocation TOCTOU and parallel CPU contention failures in MCP process stress and autorestart tests | MCP Integration & Test Hygiene | New |
| `F-P1-04` | **P1** | Six clean-baseline regression-guard and latency-contract failures from stale artifacts, outdated wording assertions, lock drift, and mismatched budgets | Baseline Regression Guards | Persistent / New |
| `F-P1-05` | **P1** | Coverage instrumentation blind spot omits `QThread.run()` execution across 7 worker modules | Coverage Tooling | New |
| `F-P2-01` | **P2** | Incomplete `dispose_qt_root` adoption (25 top-level widget tests lack teardown) and 15 files still using legacy `free_port` helpers | Teardown & Isolation Hygiene | New |
| `F-P2-02` | **P2** | Coverage-overhead sensitivity causes `--cov`-only failures (`test_lint_pytestmark_e402.py`, `test_environment_save_selective_reencrypt_benchmark.py`) | Parallel Coverage Gate | New |
| `F-P2-03` | **P2** | Secondary UI delegates, MCP headers table, and storage/WebSocket transport modules below 70% | Secondary UI & Transport Coverage | New |
| `F-P2-04` | **P2** | Elevated ERROR log allowlist (`195 + 5`) and 408 frozen lint suppressions in `test-lint-baseline.json` | Observability & Lint Debt | Persistent |
| `F-P3-01` | **P3** | Suite runtime bloat from 119 `*_repro.py`, 46 `test_pypost_*`, and 19 doc-lock modules (4 redundant slow Makefile smoke suites) | Test Maintainability & Speed | Regressed (1.5x -> 3.8x scale) |
| `F-P3-02` | **P3** | Residual `time.sleep` (86 hits / 39 files), `QTest.qWait` (9 hits / 5 files), `unittest.TestCase` style (107 files), and 6 skipped modules | Test Pattern Consistency | Partially Resolved |

### Detailed Findings

#### `F-P0-01` [P0]: Broken CI `make-install-smoke` job and broken wheel packaging gate (`make check-package-data` / `make test-slow`)

- **Capability area:** CI & Packaging Verification Gates (`pyproject.toml`, `Makefile`, `.github/workflows/test.yml`).
- **Evidence:**
  1. [.github/workflows/test.yml](../../.github/workflows/test.yml#L284) (`make-install-smoke` job) invokes `python -m pytest tests/test_makefile.py -m slow -v --tb=short`, but `tests/test_makefile.py` no longer exists (it was decomposed into `tests/test_makefile_*.py`, with the slow install smoke test in `tests/test_makefile_slow_smoke.py`).
  2. [pyproject.toml](../../pyproject.toml#L52-L60) explicitly enumerates `[tool.setuptools].packages`, omitting three existing `pypost/ui/` subpackages (`pypost.ui.models`, `pypost.ui.views`, `pypost.ui.workers`).
  3. Consequently, `make check-package-data` fails with exit `2`: `check-package-data: wheel missing required members: pypost/ui/models/__init__.py, pypost/ui/views/__init__.py, pypost/ui/workers/__init__.py`, which immediately aborts `make test-slow` (prereq on `Makefile:183`) and fails `tests/test_bundled_examples_packaging.py`, `tests/test_makefile_install_seed_contract.py`, and `tests/test_package_data_wheel.py::test_make_verifies_real_wheel`.
- **Verification / Business impact:** Releases built from `pyproject.toml` omit `pypost.ui.models`, `pypost.ui.views`, and `pypost.ui.workers`, `make test-slow` cannot even start, and CI's `make-install-smoke` job is broken against a missing test file.
- **`PYPOST-686` delta:** **New / Regressed** (`PYPOST-718` improved `test_makefile.py`, after which split refactoring broke the CI path and new `pypost.ui.*` subpackages outpaced `pyproject.toml`).
- **Remediation direction:** Update `.github/workflows/test.yml` `make-install-smoke` to target `tests/test_makefile_slow_smoke.py` (or `make test-slow`), add the missing `pypost.ui.*` packages (or switch to `find` discovery) in `pyproject.toml`, and include `check-package-data` in CI.

#### `F-P0-02` [P0]: Deterministic native Qt crashes & Shiboken use-after-free in fast GUI tests and GUI batch runner

- **Capability area:** UI Teardown & PySide6/Qt GUI Test Determinism.
- **Evidence:**
  1. [tests/test_tabs_presenter_response_display.py](../../tests/test_tabs_presenter_response_display.py#L31-L108) deterministically crashes at line 105 (`QTest.qWait(presenter._chunk_flush_ms + 50)` inside `test_error_discards_pending_chunk_flush`) with `Fatal Python error: Bus error` (exit `135` isolated, `-7` in `make test-cov`, `-6` `SIGABRT` in `make test` and Batch 51 of `make test-gui-batch`). Fixture `presenter_with_tab` yields/returns raw `(presenter, tab)` across 4 tests without `presenter.teardown()` or `dispose_qt_root`.
  2. [tests/test_env_dialog.py](../../tests/test_env_dialog.py#L18-L70) passes all **51** test assertions in `0.18s` and then crashes during Qt/Python process shutdown (`exit_code=-11` `SIGSEGV` in `make test`, `EXIT=2` isolated) because all 51 `EnvironmentDialog` instances only call `dlg.close()` without `dispose_qt_root` / `deleteLater()` + `processEvents()`.
  3. `tests/test_response_search_flow_integration.py` fails all **4** tests in `make test`, `make test-cov`, and Batch 44 of `make test-gui-batch` with `RuntimeError: libshiboken: Internal C++ object (...) already deleted.` because helper `_make_tab_with_response()` returns `tab` (`RequestTab`) without retaining `presenter`; after `PYPOST-1442` fixed `TabsPresenter` GC retention, `presenter` and its `QTabWidget` are destroyed immediately when the helper returns.
  4. `make test-gui-batch` (`223` modules, `56` batches) exits **2** with **3** failing batches (Batches 3, 44, and 51) in `245.51s`, and `@slow` `tests/test_gui_batch_segfault_repro.py::test_large_batch_gui_execution_uses_bounded_processes` times out at its **240s** `pytest-timeout` ceiling because sequential execution exceeds `240s`.
- **Verification / Business impact:** Standard `make test`, `make test-cov`, `make test-gui-batch`, and `@slow` verification fail deterministically on clean checkouts due to leaked/prematurely collected Qt objects and unbounded batch runtime.
- **`PYPOST-686` delta:** **Persistent (pattern) / New (specific modules)** (`PYPOST-716` resolved `test_mcp_server_manager.py`, but identical Qt teardown gaps surfaced in newer/refactored GUI modules).
- **Remediation direction:** Fix fixture lifetimes (`presenter_with_tab` cleanup/`dispose_qt_root`, retain `presenter` in `_make_tab_with_response`, dispose `EnvironmentDialog` in `test_env_dialog.py`), inspect Batch 3 interaction, and parallelize or raise the timeout budget / shrink scope of `test_large_batch_gui_execution_uses_bounded_processes`.

#### `F-P1-01` [P1]: Genuine high-risk coverage gaps (`<70%`) across MCP, Agent HTTP sidecar, Git, Library UI, and orphan workers

- **Capability area:** Critical-Path Functional & Error-Path Coverage.
- **Evidence (from `make test-cov`):**
  - `pypost/core/mcp_client_registry.py` (**51%**, 42/86 missed): `delete_mcp_client` (20/21 lines missed) and `rename_mcp_client` (24/25 lines missed) and error/rollback branches untested.
  - `pypost/agent/ui_actions_mcp.py` (**59%**, 117/288 missed): `AgentUiHttpServer` lines **333–460** have near-zero direct coverage despite `agent_e2e` passing via stdio/in-process paths.
  - `pypost/core/git_service.py` (**61%**, 157/402 missed): commit/push/branch error paths lack fast-suite tests, and process-tree termination tests (`tests/integration/test_git_cancel_process_tree.py`) are marked `@slow` and hidden from `run_parallel_tests.py`.
  - `pypost/ui/presenters/library_presenter.py` (**65%**, 313/885 missed), `pypost/ui/dialogs/library_dialogs.py` (**65%**, 168/484 missed), `pypost/ui/collection_item_dialogs.py` (**43%**, 172/302 missed): broad UI workflow, sync/conflict, and error-handling gaps.
  - `pypost/ui/presenters/tabs_presenter_save.py` (**66%**, 44/130 missed): save/rename/error modal flows under-tested.
  - `pypost/core/mcp_process_supervisor.py` (**80%**, 130/662 missed): `_handle_restart_failure` (**58/62** lines missed) and `_attempt_restart` (**42/155** lines missed) go unexecuted largely because `test_initial_start_failure_does_not_trigger_auto_restart` fails at port bind setup (`F-P1-03`).
  - Zero-direct-test workers: `pypost/core/qt/library_operation_worker.py` (**66%**, `0` test file refs) and `pypost/ui/presenters/mcp_client_worker.py` (**67%**, `0` test file refs).
- **Verification / Business impact:** High-complexity stateful mutations (MCP client rename/delete, Library sync UI, Git mutations, HTTP agent server, supervisor restart failure recovery) can regress without test detection.
- **`PYPOST-686` delta:** **New / Regressed** (post-`PYPOST-686` capabilities expanded faster than unit/presenter/error-path tests).
- **Remediation direction:** Add targeted unit/integration tests for `mcp_client_registry` delete/rename, `AgentUiHttpServer`, `git_service` non-network operations, `library_presenter`/`library_dialogs` key flows, `tabs_presenter_save`, and the two untested worker wrappers.

#### `F-P1-02` [P1]: Local-vs-CI discovery, guardrail, lint, coverage-floor, and `qapp` style-restoration parity gaps

- **Capability area:** Build & CI Quality Gates (`scripts/run_parallel_tests.py`, `Makefile`, `.github/workflows/test.yml`, `tests/conftest.py`, `pyproject.toml`).
- **Evidence:**
  1. **Discovery divergence:** `scripts/run_parallel_tests.py` (`TestDiscovery.discover`) and `scripts/parse_timeout_audit.py` use non-recursive `glob("test_*.py")` (**513** files), silently skipping nested `tests/integration/test_git_cancel_process_tree.py` (whereas CI `pytest tests/` recurses across **514** modules).
  2. **Gate asymmetry:** CI `test` runs `verify_test_log_guardrails.py` and `audit_test_durations.py` (neither wired into `make check`), while local `make` enforces `lint-tests` (`check_test_lint_baseline.py`), `typecheck`, `check-baseline-metrics`, `verify-ai-tasks`, and `check-package-data`—none of which run in `.github/workflows/test.yml`.
  3. **In-worker `CTracer` failure:** `tests/test_run_parallel_tests.py` passes `make test` (`22.92s`) but crashes with pytest `INTERNALERROR` CTracer collector conflict inside `make test-cov` because it invokes nested `CoverageManager`/pytest inside a `--cov` worker.
  4. **Dropped `qapp` style guard (`PYPOST-722` regression):** [tests/conftest.py](../../tests/conftest.py#L29-L36) `qapp` fixture yields `QApplication` without saving/restoring global style/palette/stylesheet, masking cross-test theme mutation in local subprocess isolation while leaving single-process CI (`pytest tests/`) exposed.
  5. **Stale coverage floor:** `pyproject.toml:116` leaves `fail_under = 70` despite **86%** actual coverage (allowing up to **16 percentage points** of silent regression).
- **Verification / Business impact:** A developer running `make check` sees different tests and different guardrails than CI, can skip nested integration suites silently, hits false `--cov` failures on `test_run_parallel_tests.py`, and lacks regression protection on global Qt style or coverage drift.
- **`PYPOST-686` delta:** **Partially Resolved / Regressed** (`PYPOST-722` and `PYPOST-723` closed the initial issues, but single-process style protection disappeared and CI/Make gate divergence grew).
- **Remediation direction:** Make `run_parallel_tests.py` and `parse_timeout_audit.py` discover tests recursively (`rglob`), align Make and CI guardrails (`lint-tests`, `typecheck`, log/duration audits), fix `CTracer` interference in `test_run_parallel_tests.py`, restore `qapp` style/palette save-restore in `conftest.py`, and ratchet `fail_under`.

#### `F-P1-03` [P1]: Port-allocation TOCTOU and parallel CPU contention failures in MCP process tests

- **Capability area:** MCP Multi-Server / Process-Mode Reliability & Port Hygiene.
- **Evidence:**
  1. `tests/test_mcp_process_autorestart_repro.py::test_initial_start_failure_does_not_trigger_auto_restart` fails **deterministically even isolated** (`1 failed, 6 passed in 7.30s`) at line **939** (`blocker.bind(("127.0.0.1", occupied_port))` -> `OSError: [Errno 98] Address already in use`) because `ports.release()` is on line **943** after `blocker.bind`, while `reserve_ephemeral_ports` holds an exclusive (`reuse_addr=False`) socket.
  2. `tests/test_mcp_process_stress_10x.py` (lines 259, 322, 405) and `tests/test_mcp_multiserver_stress_10x.py` (line 197) call `.release()` inside `for` loops, re-opening TOCTOU port-collision windows across 8 parallel workers (`test_mcp_process_stress_10x.py` failed in `test-cov` at `112.24s` yet passed isolated in `29.02s`; `test_mcp_multiserver_stress_10x.py` failed `verify_all_rebound(timeout=2.0)` in `make test` yet passed isolated in `4.25s`).
  3. `tests/test_mcp_process_resource_limits_repro.py::test_default_policy_unlimited_allows_spawns_without_rejection` timed out at `30.01s` under 8-worker contention in `make test`, yet passed isolated in `1.22s` (`7 passed in 7.07s`); similarly `tests/test_mcp_process_isolation_repro.py` failed in `make test-cov` (`61.97s`) yet passed isolated in `12.19s`.
- **Verification / Business impact:** Process-spawning MCP tests flake across `make test` and `make test-cov` or permanently block supervisor failure-path verification.
- **`PYPOST-686` delta:** **New** (introduced with process-mode MCP supervisor and stress tests post-`PYPOST-686`).
- **Remediation direction:** Fix release ordering in `test_mcp_process_autorestart_repro.py:939-943`, pass held sockets or extend socket-handoff helpers without early `.release()` in loops, and schedule heavy process-spawning stress tests in serial/isolated lanes or widen readiness budgets under `--cov`.

#### `F-P1-04` [P1]: Six baseline regression-guard and latency-contract failures on clean checkout

- **Capability area:** Baseline Guardrail & Specification-Lock Maintenance.
- **Evidence (all reproducible deterministically on clean HEAD):**
  1. `tests/test_hidden_fields_syntax_validation_repro.py` (**2** failures): asserts outdated tooltip substring `"not supported"` instead of `"not a supported field name"` emitted by `pypost/core/field_selector_syntax.py`.
  2. `tests/test_solid_audit_baseline.py::test_markdown_snapshot_matches_current_metrics`: fails because `ai-tasks/PYPOST-376/baseline-metrics.md` has drifted from current file LOC (while `make check-baseline-metrics` caps pass).
  3. `tests/test_pypost_1077_verification_artifacts.py` and `tests/test_pypost_1287_failing_repro.py`: fail because `ai-tasks/PYPOST-374/30-dialogs-audit-report.md` lists stale dialog LOC (`import_collection_variables_dialog.py`: 1300 vs 822; `library_dialogs.py`: 703 vs 767; `mcp_servers_dialog.py`: 1450 vs 1520; total `4232 != 3888`).
  4. `tests/test_lockfile_verification.py`: fails because `requirements-dev.txt` has drifted from `requirements-dev.in` and executes slow/networked `uv pip compile` during the fast suite without `@pytest.mark.slow`.
  5. `tests/test_collection_import_teardown_latency.py::test_active_library_operation_latency` (`@slow`): fails `assert all(clean)` (`0/20` samples) because `_LIBRARY_OP_S = 0.2` (200ms blocking sleep) outlives the `100ms` worker-wait budget in `DEFAULT_COLLECTION_IMPORT_LIFECYCLE_POLICY` (`wait_ms=100 elapsed_ms=104`).
- **Verification / Business impact:** Permanent red noise in `make test` and `@slow` trains contributors to ignore failing runs and conflates doc/snapshot drift with runtime regressions.
- **`PYPOST-686` delta:** **Persistent (SOLID baseline) / New (5 drifted guards)**.
- **Remediation direction:** Refresh or retire snapshot-LOC assertions tied to historical `ai-tasks/` audit docs, update `test_hidden_fields_syntax_validation_repro.py` expected message contract, re-lock `requirements-dev.txt` (and move `uv pip compile` verification behind `@slow` or `check-lock-dev`), and align `test_active_library_operation_latency` op duration vs cancellation budget.

#### `F-P1-05` [P1]: Coverage measurement blind spot on `QThread.run()` across 7 worker modules

- **Capability area:** Coverage Measurement Accuracy (`pyproject.toml`, `pypost/**/workers`).
- **Evidence:** [pyproject.toml](../../pyproject.toml#L112-L114) configures `[tool.coverage.run]` with only `source = ["pypost"]` (no thread/`qthread` concurrency hook). Consequently, `run()` bodies executed inside `QThread` show **0%** execution lines in `make test-cov`:
  - `pypost/core/qt/websocket_probe_runner.py` (**24%**, 97/127 missed; L45–181, 209–290)
  - `pypost/ui/workers/manifest_discovery_worker.py` (**43%**, 28/49 missed; L46–113)
  - `pypost/core/qt/collection_import_parse_worker.py` (**46%**, 26/48 missed; L53–99)
  - `pypost/ui/workers/collection_fetch_worker.py` (**61%**, 15/38 missed; L51–98)
  - `pypost/ui/widgets/fold/fold_worker.py` (**61%**, 26/66 missed; L68–134)
  - `pypost/ui/widgets/response_mask_worker.py` (**66%**, 23/67 missed; L52, 78–139)
  - `pypost/core/qt/websocket_stream_export_worker.py` (**66%**, 11/32 missed; L48–84)
- **Verification / Business impact:** True worker test gaps (like untested `library_operation_worker.py` and `mcp_client_worker.py`) are visually indistinguishable from `QThread.run()` instrumentation blind spots.
- **`PYPOST-686` delta:** **New** (7 worker classes added or split since `PYPOST-686`).
- **Remediation direction:** Evaluate `coverage` thread/QThread concurrency configuration (or invoke worker core logic via pure-Python helpers callable directly in unit tests per `doc/dev/testability.md`).

#### `F-P2-01` [P2]: Incomplete `dispose_qt_root` adoption and legacy `free_port` helpers

- **Capability area:** Teardown & Isolation Hygiene (`tests/helpers/qt_widget_dispose.py`, `tests/helpers/port_allocation.py`).
- **Evidence:** Across **240** Qt-touching test files, only **20** use `dispose_qt_root` or dedicated helper fixtures, **101** rely solely on `.close()` / `.deleteLater()`, and **25** top-level widget/dialog test modules (`tests/test_hotkeys.py`, `tests/test_mcp_controls_presenter.py`, etc.) call neither. Across TCP tests, **15** files still use legacy `free_port()`/`allocate_tcp_port()` instead of held-socket `allocate_bound_tcp_socket` / `reserve_ephemeral_ports` (`11` files).
- **Verification / Business impact:** Accumulating top-level widgets and TOCTOU-prone port lookups increase segfault/collision risk when execution order or batching changes.
- **`PYPOST-686` delta:** **New** (`dispose_qt_root` and held-socket port helpers were introduced after `PYPOST-686`, with incomplete migration).
- **Remediation direction:** Roll out a `pytest` teardown fixture or linter check for top-level Qt widgets and migrate the remaining 15 legacy port allocations.

#### `F-P2-02` [P2]: Coverage-overhead sensitivity causes `--cov`-only failures

- **Capability area:** Parallel Coverage Reliability (`make test-cov`).
- **Evidence:** `tests/test_lint_pytestmark_e402.py` passed `make test` (**15.36s**) but exceeded its `20s` subprocess timeout in `make test-cov` (**23.52s**); `tests/test_environment_save_selective_reencrypt_benchmark.py` passed `make test` but failed its `>= 2.0x` wall-clock speedup ratio under `--cov` tracing overhead (`5.85s`).
- **Verification / Business impact:** Tight timing assertions fail intermittently when `coverage.py` instrumentation and 8-worker CPU load combine.
- **`PYPOST-686` delta:** **New**.
- **Remediation direction:** Widen subprocess budgets under `--cov` / mark `test_environment_save_selective_reencrypt_benchmark.py` for serial/deterministic measurement or assert work-unit counts (e.g., crypto invocations) instead of wall-clock ratio.

#### `F-P2-03` [P2]: Secondary UI delegates, MCP headers table, and storage/WebSocket transport modules below 70%

- **Capability area:** Secondary UI & Transport Coverage.
- **Evidence (`make test-cov`):** `pypost/ui/delegates/environment_name_delegate.py` (**36%**, 23/36 missed), `pypost/ui/delegates/conflict_strategy_delegate.py` (**37%**, 27/43 missed), `pypost/core/mcp_client_persisted_fields.py` (**57%**, 9/21 missed), `pypost/ui/widgets/mcp_server_headers_table.py` (**58%**, 140/335 missed), `pypost/core/qt/collection_storage_worker.py` (**60%**, 8/20 missed), and `pypost/core/qt/websocket_transport.py` (**66%**, 48/142 missed).
- **Verification / Business impact:** Editor delegates and interactive header/secret editing regressions can slip past headless presenter tests.
- **`PYPOST-686` delta:** **New**.
- **Remediation direction:** Add lightweight model/delegate interaction tests and WebSocket transport error/state-transition unit tests.

#### `F-P2-04` [P2]: High ERROR log allowlist (`195 + 5`) and 408 frozen lint suppressions (`test-lint-baseline.json`)

- **Capability area:** Observability & Test Code Quality (`tests/expected_log_allowlist.yaml`, `test-lint-baseline.json`).
- **Evidence:** `tests/expected_log_allowlist.yaml` grandfathers `baseline_error_count: 195` (`error_margin: 5`, allowing 200 ERROR logs); `test-lint-baseline.json` freezes **374** entries / **408** flake8 suppressions across **104** files (led by `E302: 163`, `E304: 48`, `E501: 47`, `F811: 46`, `F401: 44`, `E305: 25`). Note: `PYPOST-725` dramatically improved `caplog` adoption (**10 -> 122** files + **20** `assertLogs`), yet the raw allowlist baseline remained high.
- **Verification / Business impact:** Up to 5 new unguarded ERROR logs can slip in without tripping `verify_test_log_guardrails.py`, and frozen `F811`/`F401` suppressions hide dead imports/shadowed fixtures.
- **`PYPOST-686` delta:** **Persistent**.
- **Remediation direction:** Ratchet `baseline_error_count` down incrementally as `caplog`-asserted ERRORs are tagged, and burn down high-signal lint codes (`F401`, `F811`, `F841`) in `test-lint-baseline.json`.

#### `F-P3-01` [P3]: Suite bloat from `*_repro.py` (`119` files), `test_pypost_*` (`46` files), and doc-lock tests (`19` files)

- **Capability area:** Suite Architecture & Execution Latency.
- **Evidence:** `tests/` contains **119** `*_repro.py` modules (**788** tests), **46** `test_pypost_*.py` modules (**188** tests; 37 overlapping), and **19** doc-snapshot test modules (including 9 `test_agent_e2e_*_doc.py`). Top slow fast-suite files are dominated by 4 separate Makefile venv/pip smoke suites (**54.6s–72.6s** each in `make test` / `make test-cov`: `test_makefile_target_filtering.py`, `test_makefile_target_install_test.py`, `test_makefile_stamp_test_idempotency.py`, `test_makefile_stamp_otel_idempotency.py`).
- **Verification / Business impact:** `make test` wall-clock rose **~90s -> 326.11s** despite 8 parallel workers (`2,597s` cumulative CPU), slowing local feedback.
- **`PYPOST-686` delta:** **Regressed** (test volume grew faster than consolidation).
- **Remediation direction:** Fold stabilized `*_repro.py` cases into domain test modules, consolidate redundant Makefile stamp/venv smoke tests onto a shared cached temp venv, and prune brittle doc-string locks.

#### `F-P3-02` [P3]: Residual `time.sleep`/`QTest.qWait`, `unittest.TestCase` style, and 6 skipped modules

- **Capability area:** Test Style & Determinism Hygiene.
- **Evidence:** Static AST scan found **86** `time.sleep` hits across **39** files, **9** `QTest.qWait` hits across **5** files, **107** `unittest.TestCase` test modules vs **407** pytest function modules, and **6** files using skip markers/calls (`tests/integration/test_git_cancel_process_tree.py` (2), `tests/test_collection_import_decode.py`, `tests/test_jira_mcp_live_smoke.py` (2), `tests/test_lockfile_verification.py`, `tests/test_mcp_standalone_wire_ipv6.py`, `tests/test_server_bind_errno.py` (3)). Positive: `0` unbounded `Event.wait()`/`Barrier.wait()` calls.
- **Verification / Business impact:** Minor maintenance friction and timing sensitivity in remaining `time.sleep`/`qWait` calls.
- **`PYPOST-686` delta:** **Partially Resolved** (`wait_until` adopted in 24 files; `Barrier.wait()` bounded).
- **Remediation direction:** Migrate remaining polling loops onto `tests/helpers/qt_wait.py` (`wait_until`, re-exported from `pypost/agent/ui_wait.py`) and track skips explicitly.

---

## 3. Suite Inventory & Static Hygiene Scan (Phases 1–2)

| Inventory / Static Check Metric | Observed Value | Breakdown / Notes |
| --- | --- | --- |
| Production Python files (`pypost/`) | **333** `.py` files (**312** non-`__init__.py`) | **32** modules have 0 string/import matches in `tests/` (note: still 0 modules at 0% runtime coverage via transitive calls) |
| Test Python files (`tests/`) | **554** `.py` files total | **514** `test_*.py` test modules (**513** top-level + **1** nested `tests/integration/test_git_cancel_process_tree.py`); **32** files under `tests/helpers/` |
| Test functions (AST scan) | **4,416** `test_` functions; **5,560** collected items | **407** pytest-style modules, **107** `unittest.TestCase` modules |
| Domain distribution (by test file) | `GUI/Qt: 210` \| `Unit: 194` \| `E2E: 45` \| `Meta/Guardrail: 38` \| `Integration: 27` | Total = **514** test modules |
| Naming & doc-lock footprint | **119** `*_repro.py` (788 tests); **46** `test_pypost_*` (188 tests); **19** doc tests | **37** overlap `test_pypost_*_repro.py`; **9** `test_agent_e2e_*_doc.py` |
| Marker inventory | `@slow`: **13** files (38 collected items); `@agent_e2e`: **24** files (136 fast items); `@live_jira`: **1** file | `test_jira_mcp_live_smoke.py` carries `live_jira` |
| `@pytest.mark.timeout` compliance | **514 / 514 (100%)**; **0** `method="thread"` | **509** module `pytestmark`, **5** per-function; Tiers: `{10:54, 15:3, 20:1, 30:232, 60:169, 90:2, 120:43, 150:2, 180:1, 240:2}` |
| Waits & sync primitives | `time.sleep`: **86** hits (**39** files); `QTest.qWait`: **9** hits (**5** files); `wait_until`: **24** files | **0** unbounded `Event.wait()` or `Barrier.wait()` calls |
| TCP port allocation | Held-socket helpers: **11** files; Legacy `free_port`/`allocate_tcp_port`: **15** files | `allocate_bound_tcp_socket` / `reserve_ephemeral_ports` |
| Qt teardown hygiene | **240** Qt-touching files; **0** direct `QApplication()` calls | **20** use `dispose_qt_root`/helper fixtures; **101** call `.close()`/`.deleteLater()`; **25** instantiate top-level widgets/dialogs without dispose/close |
| Observability (`caplog` / allowlist) | `caplog`: **122** files; `assertLogs`: **20** files | `tests/expected_log_allowlist.yaml`: `baseline_error_count: 195`, `error_margin: 5` |
| Test lint baseline (`test-lint-baseline.json`) | **374** entries / **408** occurrences across **104** files | `E302: 163`, `E304: 48`, `E501: 47`, `F811: 46`, `F401: 44`, `E305: 25`, `W391: 12`, `E203: 5`, `W293: 5`, others: 13 |

---

## 4. Make Test Targets & Clean-Baseline Failure Triage (Phase 3)

| Make / Pytest Command (via `td-log`) | Exit | Result Summary | Duration |
| --- | ---: | --- | ---: |
| `make lint` | 0 | `lint-tests` OK (408 accepted legacy occurrences), `flake8 pypost/` clean, 17 doc files + 19 link files OK | — |
| `make verify-ai-tasks` | 0 | `556` completed tasks verified (`2` grandfathered legacy gaps) | — |
| `make typecheck` | 0 | `mypy` baseline OK (`175` known errors in `pypost/core`, `pypost/models`, `pypost/ui`) | — |
| `make check-baseline-metrics` | 0 | Current `pypost/` LOC caps pass | — |
| `make check-mcp-fixtures` | 0 | Committed MCP test fixtures up to date | — |
| `make test` (`run_parallel_tests.py`, 8 workers) | 2 | **493 passed, 13 failed, 7 skipped** (`513` top-level files; `2,597.00s` CPU, 8.0x speedup) | **326.11s** |
| `make test-cov` (`run_parallel_tests.py --cov`, 8w) | 2 | **491 passed, 15 failed, 7 skipped** (`513` files; `3,426.28s` CPU; **86%** cover >= 70%) | **429.88s** |
| `make check-package-data` | 2 | Wheel missing `pypost/ui/models/__init__.py`, `views/__init__.py`, `workers/__init__.py` | — |
| `make test-slow` | 2 | Aborted in `check-package-data` prerequisite before executing `-m slow` pytest | — |
| `make test-agent-e2e PYTEST_ARGS="tests/ -m slow -q"` | 2 | **34 passed, 3 failed, 1 skipped** (`5,522` deselected; exercises `tests/integration/`) | **486.19s** |
| `make test-gui-batch` (`--mode=bounded --batch-size=4`) | 2 | `223` GUI modules / `56` batches; **3 failed** (Batch 3 `exit=1`, Batch 44 `exit=1`, Batch 51 `exit=-6`) | **245.51s** |
| `make test-agent-e2e` (`-m "agent_e2e and not slow"`) | 0 | **136 passed, 5,424 deselected, 2 warnings** | **361.62s** |

### Pre-Existing Baseline Failure Triage Matrix (`make test`, `make test-cov`, `@slow`)

| Test Module | `test` | `test-cov` | Isolated / `@slow` | Root-Cause Classification |
| --- | --- | --- | --- | --- |
| `tests/test_tabs_presenter_response_display.py` | FAIL (`-6`) | FAIL (`-7`) | FAIL (`Bus error`, exit 135) | **Deterministic crash (`F-P0-02`):** `presenter_with_tab` leaks 4 `TabsPresenter` instances; crashes at line 105 `QTest.qWait(...)` |
| `tests/test_env_dialog.py` | FAIL (`-11`) | PASS | `51 passed` -> `EXIT=2` | **Deterministic Qt exit crash (`F-P0-02`):** 51 `EnvironmentDialog`s only `.close()`, SIGSEGV at shutdown |
| `tests/test_response_search_flow_integration.py` | FAIL (4/4) | FAIL (4/4) | Batch 44 FAIL | **Deterministic Shiboken UAF (`F-P0-02`):** `_make_tab_with_response()` drops `presenter` reference |
| `tests/test_bundled_examples_packaging.py` | FAIL | FAIL | — | **Wheel packaging bug (`F-P0-01`):** `pyproject.toml` omits `pypost.ui.{models,views,workers}` |
| `tests/test_makefile_install_seed_contract.py` | FAIL | FAIL | — | **Wheel packaging bug (`F-P0-01`):** same missing `pypost.ui.*` subpackages |
| `tests/test_hidden_fields_syntax_validation_repro.py` | FAIL (2/6) | FAIL (2/6) | — | **Regression-guard drift (`F-P1-04`):** asserts `"not supported"` vs `"not a supported field name"` |
| `tests/test_solid_audit_baseline.py` | FAIL | FAIL | — | **Regression-guard drift (`F-P1-04`):** stale `ai-tasks/PYPOST-376/baseline-metrics.md` |
| `tests/test_pypost_1077_verification_artifacts.py` | FAIL | FAIL | — | **Regression-guard drift (`F-P1-04`):** stale LOC in `ai-tasks/PYPOST-374/30-dialogs-audit-report.md` |
| `tests/test_pypost_1287_failing_repro.py` | FAIL | FAIL | — | **Regression-guard drift (`F-P1-04`):** same stale `PYPOST-374` dialog LOC table (`4232 != 3888`) |
| `tests/test_lockfile_verification.py` | FAIL | FAIL | — | **Lock drift (`F-P1-04`):** `requirements-dev.txt` stale; runs un-slowed `uv pip compile` |
| `tests/test_mcp_process_autorestart_repro.py` | FAIL | FAIL | FAIL (1/7, `Errno 98`) | **Test port-order bug (`F-P1-03`):** `blocker.bind()` at line 939 runs before `ports.release()` at line 943 |
| `tests/test_mcp_multiserver_stress_10x.py` | FAIL | PASS | PASS (`4.25s`) | **Parallel TOCTOU (`F-P1-03`):** `.release()` inside loop fails `verify_all_rebound` under contention |
| `tests/test_mcp_process_resource_limits_repro.py` | FAIL (`30s`) | PASS | PASS (`7.07s`) | **Parallel CPU contention (`F-P1-03`):** `test_default_policy_unlimited...` times out at 30s vs 1.22s isolated |
| `tests/test_mcp_process_stress_10x.py` | PASS (`49s`) | FAIL (`112s`) | PASS (`29.02s`) | **Parallel `--cov` + TOCTOU (`F-P1-03`):** `.release()` inside loops; slow/contended under `--cov` |
| `tests/test_mcp_process_isolation_repro.py` | PASS | FAIL (`62s`) | PASS (`12.19s`) | **Parallel `--cov` contention (`F-P1-03`):** fails under 8-worker `--cov` load |
| `tests/test_lint_pytestmark_e402.py` | PASS (`15.4s`) | FAIL (`23.5s`) | — | **`--cov` overhead (`F-P2-02`):** subprocess exceeds hardcoded 20s timeout only under `--cov` |
| `tests/test_environment_save_selective_reencrypt_benchmark.py` | PASS | FAIL | — | **`--cov` overhead (`F-P2-02`):** speedup ratio `< 2.0x` under coverage tracing contention |
| `tests/test_run_parallel_tests.py` | PASS (`22.9s`) | FAIL | — | **`CTracer` conflict (`F-P1-02`):** nested pytest/`CoverageManager` breaks inside `--cov` worker |
| `tests/test_package_data_wheel.py` (`@slow`) | N/A | N/A | FAIL (`-m slow`) | **Wheel packaging bug (`F-P0-01`):** invokes `make check-package-data` |
| `tests/test_gui_batch_segfault_repro.py` (`@slow`) | N/A | N/A | FAIL (`240.03s` timeout) | **Timeout ceiling (`F-P0-02`):** sequential batch run needs ~245s > `240s` `pytestmark` |
| `tests/test_collection_import_teardown_latency.py` (`@slow`) | N/A | N/A | FAIL (`-m slow`) | **Mismatched budget (`F-P1-04`):** `0.2s` blocking sleep vs `100ms` policy wait budget (`0/20` clean) |

---

## 5. Coverage & Critical-Path Depth Review (Phase 4)

Overall coverage from `make test-cov`: **36,531** statements, **4,950** missed, **86%** across **333** modules (`pypost`: 95.5%, `pypost/models`: 96.7%, `pypost/fixtures`: 97.3%, `pypost/core`: 88.2%, `pypost/ui`: 84.8%, `pypost/agent`: 80.7%).

### Critical-Path Subsystem Matrix

| Subsystem | Key Modules & Measured Line Coverage | Assessment & Notable Uncovered Paths |
| --- | --- | --- |
| **1. Request Execution** | `request_manager.py` **100%** \| `script_executor.py` **100%** \| `request_service.py` **97%** \| `http_client.py` **96%** \| `qt/worker.py` **95%** \| `template_service.py` **94%** \| `http_sse.py` **92%** \| `http_response_body_reader.py` **90%** \| `http_transport_abort.py` **76%** | Strongest subsystem overall. Minor gap in `http_transport_abort.py` (`30/126` missed edge/abort paths). |
| **2. Collections & Libraries** | `collection_import.py` **99%** \| `storage.py` **92%** \| `collection_export.py` **90%** \| `library_collection_import.py` **88%** \| `local_overlay_manager.py` **77%** \| `predefined_library.py` **77%** \| `library_manager_service.py` **71%** \| `git_service.py` **61%** \| `collection_import_parse_worker.py` **46%** | Core collection CRUD/export/import is solid; `git_service.py` (`157/402` missed) and `library_manager_service.py` (`inspect` L215–277) under-tested in fast suite; `test_git_cancel_process_tree.py` lives only in `@slow` + `tests/integration/`. |
| **3. MCP Servers, Proxy, Client & Supervisor** | `mcp_server_impl.py` **100%** \| `mcp_proxy_server_impl.py` **98%** \| `mcp_proxy_error_classifier.py` **97%** \| `mcp_server_controller.py` **96%** \| `mcp_proxy_headers.py` **94%** \| `mcp_worker_ipc.py` **91%** \| `qt/mcp_server.py` **90%** \| `mcp_server_registry.py` **85%** \| `mcp_client_service.py` **83%** \| `mcp_server_runner.py` **81%** \| `mcp_process_supervisor.py` **80%** \| `mcp_worker_process.py` **76%** \| `mcp_client_registry.py` **51%** | Protocol/proxy layers well tested; gaps in `mcp_client_registry.py` (`delete_mcp_client` / `rename_mcp_client`), `mcp_process_supervisor.py` (`_handle_restart_failure` 58/62 missed), and `mcp_server_registry.py` (`130/882` missed rollback/reconcile/remove paths). |
| **4. Cancellation & Worker Lifecycle** | `environment_storage_worker.py` **100%** \| `qt/lifecycle.py` **95%** \| `encryption_migration_worker.py` **94%** \| `zombie_thread_registry.py` **93%** \| `cancellation.py` **85%** \| `mcp_client_worker.py` **67%** \| `library_operation_worker.py` **66%** \| `response_mask_worker.py` **66%** \| `websocket_stream_export_worker.py` **66%** \| `fold_worker.py` **61%** \| `collection_fetch_worker.py` **61%** \| `collection_storage_worker.py` **60%** \| `manifest_discovery_worker.py` **43%** \| `websocket_probe_runner.py` **24%** | Cancellation primitives are strong; however `library_operation_worker.py` and `mcp_client_worker.py` have `0` direct test refs, and 7 workers suffer `QThread.run()` coverage blindness (`F-P1-05`). |
| **5. UI Presenters, Dialogs & Teardown** | `main_window_signals.py` **100%** \| `save_dialog.py` **100%** \| `mcp_tools_overview_dialog.py` **100%** \| `mcp_activity_dialog.py` **99%** \| `settings_dialog.py` **99%** \| `main.py` **94%** \| `mcp_controls_presenter.py` **93%** \| `metrics_server.py` **93%** \| `main_window.py` **92%** \| `env_presenter.py` **90%** \| `mcp_servers_dialog.py` **89%** \| `main_window_lifecycle.py` **88%** \| `websocket_presenter.py` **87%** \| `collections_presenter.py` **85%** \| `mcp_client_presenter.py` **85%** \| `tabs_presenter.py` **84%** \| `tabs_presenter_save.py` **66%** \| `library_presenter.py` **65%** \| `library_dialogs.py` **65%** \| `collection_item_dialogs.py` **43%** | Prior `PYPOST-686` UI gaps (`mcp_activity_dialog`, `mcp_tools_overview_dialog`, `save_dialog`, `main.py`, `metrics_server.py`) are 93–100%. Newer Library presenter/dialogs, `tabs_presenter_save`, `collection_item_dialogs`, and two delegates (`36–37%`) trail; Qt fixture leaks trigger `F-P0-02`. |
| **6. Headless Daemon & Agent UI Attach** | `daemon.py` **98%** \| `qt/daemon_runtime.py` **94%** \| `daemon_config.py` **92%** \| `ui_actions.py` **92%** \| `daemon_storage.py` **91%** \| `agent/lifecycle.py` **89%** \| `ui_wait.py` **89%** \| `attach_ipc.py` **81%** \| `ui_drive.py` **81%** \| `seed_loader.py` **80%** \| `ui_actions_mcp.py` **59%** | `make test-agent-e2e` (`136/136`) and daemon core are healthy, leaving `AgentUiHttpServer` (`ui_actions_mcp.py` L333–460) as the sole major blind spot. |

### Complete List of `pypost/` Modules Below 70% (`make test-cov`, `0` modules at `0%`)

| Module | Cover | Miss/Stmt | Root Category |
| --- | ---: | ---: | --- |
| `pypost/core/qt/websocket_probe_runner.py` | 24% | 97 / 127 | `QThread.run()` coverage blind spot (`F-P1-05`) + low direct branch hits |
| `pypost/ui/delegates/environment_name_delegate.py` | 36% | 23 / 36 | Genuine untested UI delegate (`F-P2-03`) |
| `pypost/ui/delegates/conflict_strategy_delegate.py` | 37% | 27 / 43 | Genuine untested UI delegate (`F-P2-03`) |
| `pypost/ui/collection_item_dialogs.py` | 43% | 172 / 302 | Genuine dialog coverage gap (`F-P1-01`) |
| `pypost/ui/workers/manifest_discovery_worker.py` | 43% | 28 / 49 | `QThread.run()` coverage blind spot (`F-P1-05`) |
| `pypost/core/qt/collection_import_parse_worker.py` | 46% | 26 / 48 | `QThread.run()` coverage blind spot (`F-P1-05`) |
| `pypost/core/mcp_client_registry.py` | 51% | 42 / 86 | Genuine untested delete/rename paths (`F-P1-01`) |
| `pypost/core/mcp_client_persisted_fields.py` | 57% | 9 / 21 | Secondary config/persistence gap (`F-P2-03`) |
| `pypost/ui/widgets/mcp_server_headers_table.py` | 58% | 140 / 335 | Secondary UI widget coverage gap (`F-P2-03`) |
| `pypost/agent/ui_actions_mcp.py` | 59% | 117 / 288 | Genuine untested `AgentUiHttpServer` L333–460 (`F-P1-01`) |
| `pypost/core/qt/collection_storage_worker.py` | 60% | 8 / 20 | Thin worker / secondary storage gap (`F-P2-03`) |
| `pypost/core/git_service.py` | 61% | 157 / 402 | Genuine untested mutations + `@slow` exclusion (`F-P1-01`) |
| `pypost/ui/widgets/fold/fold_worker.py` | 61% | 26 / 66 | `QThread.run()` coverage blind spot (`F-P1-05`) |
| `pypost/ui/workers/collection_fetch_worker.py` | 61% | 15 / 38 | `QThread.run()` coverage blind spot (`F-P1-05`) |
| `pypost/ui/presenters/library_presenter.py` | 65% | 313 / 885 | Genuine untested presenter workflows (`F-P1-01`) |
| `pypost/ui/dialogs/library_dialogs.py` | 65% | 168 / 484 | Genuine untested dialog workflows (`F-P1-01`) |
| `pypost/core/qt/websocket_transport.py` | 66% | 48 / 142 | Secondary transport/error coverage gap (`F-P2-03`) |
| `pypost/ui/presenters/tabs_presenter_save.py` | 66% | 44 / 130 | Genuine untested save flows (`F-P1-01`) |
| `pypost/ui/widgets/response_mask_worker.py` | 66% | 23 / 67 | `QThread.run()` coverage blind spot (`F-P1-05`) |
| `pypost/core/qt/library_operation_worker.py` | 66% | 13 / 38 | Untested worker (`0` direct test refs, `F-P1-01`) |
| `pypost/core/qt/websocket_stream_export_worker.py` | 66% | 11 / 32 | `QThread.run()` coverage blind spot (`F-P1-05`) |
| `pypost/ui/presenters/mcp_client_worker.py` | 67% | 11 / 33 | Untested worker (`0` direct test refs, `F-P1-01`) |

---

## 6. Local Make vs GitHub Actions CI Parity (Phase 6)

| Dimension | Local `Makefile` (`make check` / targets) | GitHub Actions (`.github/workflows/test.yml`, 10 jobs) | Parity Gap |
| --- | --- | --- | --- |
| Fast test discovery | `scripts/run_parallel_tests.py`: non-recursive `glob("test_*.py")` (**513** files) | Single-process `pytest tests/` recursive (**514** files) | Misses `tests/integration/test_git_cancel_process_tree.py` locally (`F-P1-02`) |
| Fast test execution | 8 isolated worker subprocesses (`WORKER_TIMEOUT=120`) | Single-process Python `3.11` & `3.13` (`QT_QPA_PLATFORM=offscreen`) | Shared `QApplication` style leaks in CI without `qapp` restore (`F-P1-02`); parallel TOCTOU/load flakes locally (`F-P1-03`) |
| Test lint baseline | `make lint` runs `lint-tests` (`408` accepted occurrences) | `test` job runs `flake8 --jobs=1 pypost/` + doc lint only | CI never enforces `check_test_lint_baseline.py` (`F-P1-02`) |
| Static typing & SOLID | `make typecheck` & `make check-baseline-metrics` exist (outside `make check`) | Not run in `test.yml` | Neither `make check` nor CI runs `typecheck` or `check-baseline-metrics` |
| AI task artifacts | `make check` includes `make verify-ai-tasks` | Not run in `test.yml` | Local-only guardrail |
| Log & duration guardrails | Not in `Makefile` (`parse_timeout_audit` also flat glob) | `test` runs `verify_test_log_guardrails.py` & `audit_test_durations.py` (with `log_cli=false` override) | No local Make target enforces log/duration CI gates (`F-P1-02`) |
| Wheel & slow install smoke | `make check-package-data` & `make test-slow` (currently failing exit 2) | `make-install-smoke` runs `pytest tests/test_makefile.py -m slow` | **CI job broken** on missing `tests/test_makefile.py`; wheel check absent in CI (`F-P0-01`) |
| Agent E2E & Windows stress | `make test-agent-e2e` (Linux); no Windows stress target locally | Dedicated `agent-e2e` + `windows-process-stop` (`windows-latest`), plus `security-audit`, `check-license-inventory`, `check-lock*` | Good CI breadth, but local lacks lock-diff fast isolation |

---

## 7. `PYPOST-686` & `PYPOST-716`–`727` Delta Reconciliation Matrix (Phase 5)

| Ticket / Prior Risk | `PYPOST-686` Summary | `PYPOST-1615` Status | Observed Evidence |
| --- | --- | --- | --- |
| `PYPOST-716` | `test_mcp_server_manager.py` segfault on port-busy startup | **Resolved** | `test_mcp_server_manager.py` passes in both `make test` and `make test-cov`. |
| `PYPOST-717` | `test_solid_audit_baseline.py` LOC caps exceeded | **Partially Resolved** | `make check-baseline-metrics` LOC caps pass, while `test_solid_audit_baseline.py` regressed/drifted against `ai-tasks/PYPOST-376/baseline-metrics.md`. |
| `PYPOST-718` | `test_makefile.py` Python interpreter mismatch | **Resolved** | Split into `test_makefile_*.py`; all pass except wheel-blocked `test_makefile_install_seed_contract.py` (`F-P0-01`). |
| `PYPOST-719` | `pypost/core/qt/mcp_server.py` at `38%` | **Resolved** | Now **90%** (`20/203` missed). |
| `PYPOST-720` | `script_executor.py` `40%`, `metrics_server.py` `50%` | **Resolved** | `script_executor.py` **100%** (`0/48`); `metrics_server.py` **93%** (`18/273`). |
| `PYPOST-721` | MCP/save dialogs at `17–18%` | **Resolved** | `mcp_activity_dialog.py` **99%**, `mcp_tools_overview_dialog.py` **100%**, `save_dialog.py` **100%**, `mcp_servers_dialog.py` **89%** (newer `library_dialogs.py` at **65%** is `New`). |
| `PYPOST-722` | `test_style_manager_theme.py` order sensitivity | **Partially Resolved** | Passes under parallel subprocess isolation, but `tests/conftest.py` `qapp` fixture no longer saves/restores `QApplication` style/palette (`F-P1-02`). |
| `PYPOST-723` | Local-vs-CI parity documentation (`testing.md`) | **Partially Resolved** | Documented in `doc/dev/testing.md`, yet CI `make-install-smoke` (`F-P0-01`) and local-vs-CI parity drifted (`F-P1-02`). |
| `PYPOST-724` | Worker & encryption gaps (`encryption_migration_worker` `63%`) | **Resolved** | `encryption_migration_worker.py` **94%**, `encryption_migration.py` **93%**, `environment_secrets_codec.py` **90%**, `paste_json_worker.py` **100%**, `sensitive_data_masking_policy.py` **100%**, `history_manager.py` **90%**, `qt/state_manager.py` **98%**. |
| `PYPOST-725` | Low `caplog` adoption (`10` files) | **Resolved** | Grew to **122** `caplog` + **20** `assertLogs` files (`expected_log_allowlist.yaml` still sits at `195 + 5`, tracked as `F-P2-04`). |
| `PYPOST-726` | Unawaited coroutine cleanup (`drain_pending_tasks`) | **Resolved** | `drain_pending_tasks` active in suite teardown. |
| `PYPOST-727` | Migrate unittest server tests to pytest & shared wait helpers | **Partially Resolved** | `wait_until` adopted in **24** files, but **107** `unittest.TestCase` modules remain alongside **86** `time.sleep` (`39` files) and **9** `QTest.qWait` (`5` files) calls (`F-P3-02`). |
| `pytest.ini` (Baseline infra) | Standalone `pytest.ini` config | **Retired / Superseded** | Consolidated into `[tool.pytest.ini_options]` in `pyproject.toml`. |

---

## 8. Verified Positive Controls

The following areas were verified healthy during this audit and must not be conflated with the open defects above:

1. **Universal timeout discipline:** **514 / 514 (100%)** test modules enforce `@pytest.mark.timeout(...)` (`0` uses of `method="thread"`), backed by active enforcement at collection/setup (`tests/conftest.py`).
2. **Synchronization primitive safety:** **0** unbounded `threading.Event.wait()` or `threading.Barrier.wait()` calls anywhere in `tests/` (all `Barrier.wait()` calls in concurrency stress tests use bounded timeouts).
3. **QApplication singleton discipline:** **0** rogue direct `QApplication()` instantiations across test modules (`test_suite_qapp_alignment.py` clean).
4. **Elimination of `0%`-coverage modules:** **0** of `333` `pypost/` modules remain at `0%` line coverage, and core HTTP execution (`request_manager.py` **100%**, `script_executor.py` **100%**, `request_service.py` **97%**, `http_client.py` **96%**), MCP protocol/proxy (`mcp_server_impl.py` **100%**, `mcp_proxy_server_impl.py` **98%**), headless daemon (`daemon.py` **98%**), and security codecs/masking (`sensitive_data_masking_policy.py` **100%**) show high assertion depth.
5. **Clean Agent E2E & static-check targets:** `make test-agent-e2e` passed **136 / 136**, and `make lint`, `make typecheck`, `make verify-ai-tasks`, `make check-baseline-metrics`, and `make check-mcp-fixtures` all exited **0** on the unmodified tree.

---

## 9. Acceptance Criteria Verification (`AC-1`–`AC-8`)

| AC ID | Criterion Summary | Status at Step 4 | Evidence / Notes |
| --- | --- | --- | --- |
| `AC-1` | Audit artifacts under `ai-tasks/PYPOST-1615/` with executive summary, scope/non-goals, prioritized findings | **Met** | This report ([30-audit-report.md](30-audit-report.md)) covers Sections 1–2 and 9. |
| `AC-2` | Unit, GUI, and integration coverage + 6 critical-path subsystems evaluated | **Met** | Sections 4–5 report exact `make test-cov` metrics across all 333 modules and all 6 subsystems. |
| `AC-3` | Reliability, `@pytest.mark.timeout`, `dispose_qt_root`, and baseline failure triage evaluated | **Met** | Sections 3–4 document 100% timeout compliance, Qt disposal gaps, and 21 triaged failures. |
| `AC-4` | `make test`, `make test-cov`, `make test-slow`, parallel runner, and CI parity evaluated | **Met** | Sections 4 and 6 evaluate all Make targets, runner discovery, and `.github/workflows/test.yml`. |
| `AC-5` | Delta vs `PYPOST-686` (`doc/dev/test_audit.md`) & `PYPOST-716`–`727` documented | **Met** | Sections 1 and 7 provide quantitative deltas and the 6-state reconciliation matrix. |
| `AC-6` | Every finding specifies severity, capability area, impact, and remediation direction | **Met** | Section 2 covers `F-P0-01`..`F-P3-02` with full attribution. |
| `AC-7` | Follow-up Jira Debt issues created and linked from audit artifacts | **Partial — Steps 7–8 pending** | Remediation candidates captured in Section 2; formal `60-tech-debt.md` and Jira creation execute in Step 7. |
| `AC-8` | Production code, test suites, build scripts, and CI workflows remain unmodified | **Partial — Steps 7–8 pending** | Verified empty `git diff --stat pypost/ tests/ scripts/ doc/ .github/` at Step 4 close; final confirmation runs at Step 8 / closeout (`doc/dev/test_audit.md` updates in Step 8). |
