# Test Coverage and Quality Audit

This document summarizes the PyPost test coverage and test quality audits: the current
**PYPOST-1615** re-audit (2026-12-06) and the prior **PYPOST-686** baseline (2026-06-12).
It complements [testing.md](testing.md) (pytest commands, markers, and local-vs-CI troubleshooting),
[parallel_test_runner.md](parallel_test_runner.md) (parallel orchestration),
[gui_testing.md](gui_testing.md) (Qt offscreen testing patterns),
[export_ui_qt_dispose.md](export_ui_qt_dispose.md) (`dispose_qt_root` teardown contract),
[gui_batch_segfault.md](gui_batch_segfault.md) (bounded GUI batch runner),
[test_log_guardrails.md](test_log_guardrails.md) (ERROR log allowlist and CI checks), and
[testability.md](testability.md) (injection seams and worker extraction).

## Audit Reports

- **Current audit (PYPOST-1615):**
  [ai-tasks/PYPOST-1615/30-audit-report.md](../../ai-tasks/PYPOST-1615/30-audit-report.md)
  | **Follow-up debt:**
  [ai-tasks/PYPOST-1615/60-tech-debt.md](../../ai-tasks/PYPOST-1615/60-tech-debt.md)
- **Historical baseline (PYPOST-686):**
  [ai-tasks/PYPOST-686/30-audit-report.md](../../ai-tasks/PYPOST-686/30-audit-report.md)
  | **Follow-up debt:**
  [ai-tasks/PYPOST-686/60-tech-debt.md](../../ai-tasks/PYPOST-686/60-tech-debt.md)

**Current Date:** 2026-12-06 | **Scope:** 514 test modules (`5,560` collected items), 333 `pypost/`
modules (`36,531` statements), Make test/lint/type/packaging gates, `.github/workflows/test.yml`
parity, and `PYPOST-686` (`PYPOST-716`–`727`) delta reconciliation.

## Executive Summary (PYPOST-1615)

PyPost's test estate expanded roughly **3.8x** since `PYPOST-686` (from **135** test modules /
**1,423** fast tests to **514** test modules / **5,560** collected items; **4,416** AST test
functions), reaching **86% overall line coverage** (**31,581** covered / **4,950** missed of
**36,531** statements across **333** `pypost/` modules, with **0** modules at **0%**) and **100%**
`@pytest.mark.timeout(...)` compliance (**514 / 514** modules, **0** `method="thread"` overrides).
Most `PYPOST-686` coverage and reliability gaps were resolved—including `test_mcp_server_manager.py`,
`pypost/main.py` (**94%**), `pypost/core/qt/mcp_server.py` (**38% → 90%**),
`pypost/core/script_executor.py` (**40% → 100%**), `pypost/core/metrics_server.py` (**50% → 93%**),
MCP/save dialogs (**99–100%**), `drain_pending_tasks`, and `caplog` adoption (**10 → 122** files
plus **20** `assertLogs` files).

However, **clean-baseline Make gates do not currently pass**: `make test` exits **2** (**493
passed / 13 failed / 7 skipped** in **326.11s**), `make test-cov` exits **2** (**491 passed / 15
failed / 7 skipped** in **429.88s**), `make check-package-data` and `make test-slow` exit **2** on a
wheel packaging omission, `make test-gui-batch` exits **2** (`3` failed batches of `56`), and an
explicit `@slow` run (`tests/ -m slow`) exits **2** (**34 passed / 3 failed / 1 skipped** in
**486.19s**). Meanwhile, `make test-agent-e2e` (**136 / 136 passed** in **361.62s**), `make lint`,
`make typecheck`, `make verify-ai-tasks`, `make check-baseline-metrics`, and
`make check-mcp-fixtures` all exit **0**.

### Metrics Snapshot & `PYPOST-686` → `PYPOST-1615` Scale Delta

| Metric | `PYPOST-686` (2026-06-12) | `PYPOST-1615` (2026-12-06) | Delta / Direction |
| --- | --- | --- | --- |
| Test modules (`test_*.py`) | 135 | **514** (513 top-level + 1 nested) | +379 (+281%) |
| Collected items | 1,423 (fast) | **5,560** total (5,522 fast / 38 slow) | ~3.9x total items |
| Overall line coverage (`pypost/`) | ~88% | **86%** (31,581 / 36,531 stmts; 333 modules) | -2 pts (above 70% gate) |
| Modules at `0%` coverage | 1 (`pypost/main.py`) | **0** | Resolved |
| Modules `< 70%` coverage | 6+ named | **22** (15 genuine + 7 `QThread.run()` blind spots) | Expanded with new features |
| Timeout marker compliance | 100% | **100%** (514 / 514; 0 `method="thread"`) | Maintained |
| `make test` runtime | ~90s | **326.11s** (8 workers; 2,597.00s CPU) | +3.6x wall-clock despite 8x speedup |
| Clean-baseline fast-suite result | 15 failures (sequential) | **493 passed / 13 failed / 7 skipped** (`make test`); **491 passed / 15 failed / 7 skipped** (`make test-cov`) | Persistent / New mix |
| `caplog` adoption | 10 files | **122** `caplog` + **20** `assertLogs` files | Major improvement |
| Prioritized findings | 3 P1, 5 P2, 4 P3 (12) | **2 P0, 5 P1, 4 P2, 2 P3** (13 total) | Higher gate & crash risk |

### Make Gate Execution Summary (`PYPOST-1615`)

| Make / Pytest Target | Exit | Observed Result | Duration |
| --- | ---: | --- | ---: |
| `make lint` | 0 | `lint-tests` OK (`408` accepted occurrences), `flake8 pypost/` clean, docs & links OK | — |
| `make verify-ai-tasks` | 0 | `556` completed tasks verified (`2` grandfathered legacy gaps) | — |
| `make typecheck` | 0 | `mypy` baseline OK (`175` known errors in `core`, `models`, `ui`) | — |
| `make check-baseline-metrics` | 0 | Current `pypost/` LOC caps pass | — |
| `make check-mcp-fixtures` | 0 | Committed MCP fixtures up to date | — |
| `make test-agent-e2e` | 0 | **136 passed**, `5,424` deselected (`-m "agent_e2e and not slow"`) | 361.62s |
| `make test` | 2 | **493 passed / 13 failed / 7 skipped** (`513` top-level files; 8 workers) | 326.11s |
| `make test-cov` | 2 | **491 passed / 15 failed / 7 skipped** (`513` files; **86%** cover >= 70%) | 429.88s |
| `make check-package-data` | 2 | Wheel missing `pypost/ui/{models,views,workers}/__init__.py` | — |
| `make test-slow` | 2 | Aborted in `check-package-data` prerequisite before `-m slow` pytest | — |
| Explicit `@slow` (`tests/ -m slow`) | 2 | **34 passed / 3 failed / 1 skipped** (exercises `tests/integration/`) | 486.19s |
| `make test-gui-batch` | 2 | `223` GUI modules / `56` batches; **3 failed** (Batches 3, 44, and 51 `SIGABRT`) | 245.51s |

## Verified Positive Controls

1. **Universal timeout discipline:** **514 / 514 (100%)** test modules enforce
   `@pytest.mark.timeout(...)` (`0` uses of `method="thread"`), enforced at setup in
   `tests/conftest.py`.
2. **Bounded synchronization primitives:** **0** unbounded `threading.Event.wait()` or
   `threading.Barrier.wait()` calls across `tests/`.
3. **QApplication singleton hygiene:** **0** rogue direct `QApplication()` instantiations across
   test modules (`test_suite_qapp_alignment.py` clean).
4. **Zero `0%`-coverage production modules:** All `333` `pypost/` modules have non-zero line
   coverage, with strong assertion depth across request execution (`request_manager.py` **100%**,
   `script_executor.py` **100%**, `request_service.py` **97%**, `http_client.py` **96%**), MCP
   protocol/proxy (`mcp_server_impl.py` **100%**, `mcp_proxy_server_impl.py` **98%**), headless
   daemon (`daemon.py` **98%**), and masking policies (`sensitive_data_masking_policy.py` **100%**).
5. **Clean Agent E2E and static checks:** `make test-agent-e2e` passes **136 / 136**, and
   `make lint`, `make typecheck`, `make verify-ai-tasks`, `make check-baseline-metrics`, and
   `make check-mcp-fixtures` exit **0**.

## Key Findings & Tracked Follow-ups (PYPOST-1615)

All **13** findings (`2 P0`, `5 P1`, `4 P2`, `2 P3`) from
[30-audit-report.md](../../ai-tasks/PYPOST-1615/30-audit-report.md) are mapped in
[60-tech-debt.md](../../ai-tasks/PYPOST-1615/60-tech-debt.md) across **11** consolidated new Jira
`Debt` issues (`PYPOST-1635`–`PYPOST-1645`), **6** reused open Jira tickets (`PYPOST-1474`,
`PYPOST-1475`, `PYPOST-1553`, `PYPOST-1554`, `PYPOST-1566`, `PYPOST-1567`), and cross-reference
`PYPOST-1617`:

| ID | Severity | Finding Summary | Primary Location(s) | Follow-up Jira |
| --- | --- | --- | --- | --- |
| `F-P0-01` | **P0** | Broken CI `make-install-smoke` (`tests/test_makefile.py` removed) & wheel omits `pypost.ui.{models,views,workers}` | `.github/workflows/test.yml`, `pyproject.toml`, `Makefile` | [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474) (wheel) + [PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635) (`TD-1`, CI) |
| `F-P0-02` | **P0** | Deterministic native Qt crashes (`SIGABRT`/`SIGBUS`/`SIGSEGV`), Shiboken UAF (`test_response_search_flow_integration`), 3 GUI batch failures, `@slow` 240s batch timeout | `test_tabs_presenter_response_display.py`, `test_env_dialog.py`, `test_response_search_flow_integration.py`, `test_gui_batch_segfault_repro.py` | [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) (`TD-2`) |
| `F-P1-01` | **P1** | Genuine `<70%` critical-path coverage gaps (MCP client registry, `AgentUiHttpServer`, `GitLibraryService`, Library presenter/dialogs, `tabs_presenter_save`, `collection_item_dialogs`, supervisor restart failures, 2 orphan workers) | `mcp_client_registry.py`, `ui_actions_mcp.py`, `git_service.py`, `library_presenter.py`, `library_dialogs.py`, `collection_item_dialogs.py`, `tabs_presenter_save.py`, `mcp_process_supervisor.py`, `library_operation_worker.py`, `mcp_client_worker.py` | [PYPOST-1637](https://pypost.atlassian.net/browse/PYPOST-1637) (`TD-3`, core/agent/workers) + [PYPOST-1638](https://pypost.atlassian.net/browse/PYPOST-1638) (`TD-4`, UI) |
| `F-P1-02` | **P1** | Local-vs-CI discovery (`glob` vs `rglob`, skipping `tests/integration/`), guardrail/lint asymmetry, `CTracer` conflict in `test_run_parallel_tests.py`, dropped `qapp` style restore, stale `fail_under = 70` | `scripts/run_parallel_tests.py`, `scripts/parse_timeout_audit.py`, `Makefile`, `.github/workflows/test.yml`, `tests/conftest.py`, `pyproject.toml`, `test_run_parallel_tests.py` | [PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635) (`TD-1`), coord. [PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617) |
| `F-P1-03` | **P1** | Port-bind ordering bug in `test_mcp_process_autorestart_repro.py:939-943`, loop `.release()` TOCTOU windows, and 8-worker/`--cov` MCP process contention | `test_mcp_process_autorestart_repro.py`, `test_mcp_process_stress_10x.py`, `test_mcp_multiserver_stress_10x.py`, `test_mcp_process_resource_limits_repro.py`, `test_mcp_process_isolation_repro.py` | [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553) (autorestart) + [PYPOST-1639](https://pypost.atlassian.net/browse/PYPOST-1639) (`TD-5`) |
| `F-P1-04` | **P1** | Six clean-baseline regression-guard, lock-drift, and `@slow` latency-budget failures | `test_hidden_fields_syntax_validation_repro.py`, `test_solid_audit_baseline.py`, `test_pypost_1077_verification_artifacts.py`, `test_pypost_1287_failing_repro.py`, `test_lockfile_verification.py`, `test_collection_import_teardown_latency.py` | [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566), [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554), [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475), [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567) + [PYPOST-1640](https://pypost.atlassian.net/browse/PYPOST-1640) (`TD-6`) |
| `F-P1-05` | **P1** | `QThread.run()` coverage instrumentation blind spot across 7 worker modules | `pyproject.toml`, 7 `QThread` worker modules under `pypost/` | [PYPOST-1641](https://pypost.atlassian.net/browse/PYPOST-1641) (`TD-7`) |
| `F-P2-01` | **P2** | Incomplete `dispose_qt_root` adoption (25 un-disposed top-level widget test files) & 15 files using legacy `free_port` helpers | `tests/helpers/qt_widget_dispose.py`, `tests/helpers/port_allocation.py`, `tests/` | [PYPOST-1642](https://pypost.atlassian.net/browse/PYPOST-1642) (`TD-8`) |
| `F-P2-02` | **P2** | `--cov` tracing overhead triggers coverage-only failures in `test_lint_pytestmark_e402.py` and `test_environment_save_selective_reencrypt_benchmark.py` | `test_lint_pytestmark_e402.py`, `test_environment_save_selective_reencrypt_benchmark.py` | [PYPOST-1640](https://pypost.atlassian.net/browse/PYPOST-1640) (`TD-6`) |
| `F-P2-03` | **P2** | Secondary UI delegates, MCP headers table, persisted fields, and storage/WebSocket transport `<70%` | `environment_name_delegate.py`, `conflict_strategy_delegate.py`, `mcp_client_persisted_fields.py`, `mcp_server_headers_table.py`, `collection_storage_worker.py`, `websocket_transport.py` | [PYPOST-1643](https://pypost.atlassian.net/browse/PYPOST-1643) (`TD-9`) |
| `F-P2-04` | **P2** | High ERROR log allowlist (`195 + 5`) and `408` frozen lint suppressions (`374` entries / `104` files) in `test-lint-baseline.json` | `tests/expected_log_allowlist.yaml`, `test-lint-baseline.json` | [PYPOST-1645](https://pypost.atlassian.net/browse/PYPOST-1645) (`TD-10`), coord. [PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617) |
| `F-P3-01` | **P3** | Suite runtime bloat: `119` `*_repro.py`, `46` `test_pypost_*`, `19` doc-lock modules, and `4` redundant Makefile venv smoke suites (`54.6s–72.6s` each) | `tests/test_makefile_*.py`, `tests/*_repro.py`, `tests/test_pypost_*.py` | [PYPOST-1644](https://pypost.atlassian.net/browse/PYPOST-1644) (`TD-11`) |
| `F-P3-02` | **P3** | Residual `time.sleep` (`86` hits / `39` files), `QTest.qWait` (`9` hits / `5` files), `107` `unittest.TestCase` modules, and `6` skipped modules | `tests/helpers/qt_wait.py`, `tests/` | [PYPOST-1644](https://pypost.atlassian.net/browse/PYPOST-1644) (`TD-11`) |

### Consolidated Follow-up Debt Tickets (`PYPOST-1635`–`PYPOST-1645`), Reused Open Keys & Cross-References

- **New consolidated Debt issues ([60-tech-debt.md](../../ai-tasks/PYPOST-1615/60-tech-debt.md)):**
  - **[PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635) (`TD-1`, Highest):** Repair CI
    `make-install-smoke` & add CI `check-package-data`, switch parallel discovery & timeout audit
    to recursive `rglob`, align local Make vs CI guardrails (`lint-tests`, `typecheck`, log and
    duration audits), fix `CTracer` conflict in `test_run_parallel_tests.py`, restore `qapp`
    style/palette save-restore, and ratchet `fail_under` above `70%` (`F-P0-01` CI subset, `F-P1-02`).
  - **[PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) (`TD-2`, Highest):** Eliminate
    native Qt crashes (`test_tabs_presenter_response_display.py`, `test_env_dialog.py`), Shiboken
    UAF (`test_response_search_flow_integration.py`), GUI batch failures (Batches 3/44/51), and the
    `@slow` `240s` GUI batch timeout (`F-P0-02`).
  - **[PYPOST-1637](https://pypost.atlassian.net/browse/PYPOST-1637) (`TD-3`, High):** Raise core,
    agent HTTP sidecar, Git, supervisor failure-path, and orphan worker coverage to `>= 70%`
    (`F-P1-01` core/agent/worker subset).
  - **[PYPOST-1638](https://pypost.atlassian.net/browse/PYPOST-1638) (`TD-4`, High):** Raise
    Library presenter/dialogs, `collection_item_dialogs.py`, and `tabs_presenter_save.py` coverage
    to `>= 70%` (`F-P1-01` UI subset).
  - **[PYPOST-1639](https://pypost.atlassian.net/browse/PYPOST-1639) (`TD-5`, High):** Eliminate
    loop-level `.release()` port TOCTOU windows and stabilize MCP process stress/isolation tests
    under 8-worker and `--cov` load (`F-P1-03` parallel stress/contention subset).
  - **[PYPOST-1640](https://pypost.atlassian.net/browse/PYPOST-1640) (`TD-6`, High):** Align
    `@slow` teardown latency budget (`test_collection_import_teardown_latency.py`), isolate
    `uv pip compile` in `test_lockfile_verification.py` behind `@slow`, and harden `--cov`-sensitive
    timing/benchmark tests (`F-P1-04` unticketed subset, `F-P2-02`).
  - **[PYPOST-1641](https://pypost.atlassian.net/browse/PYPOST-1641) (`TD-7`, High):** Resolve the
    `QThread.run()` coverage measurement blind spot across 7 worker modules (`F-P1-05`).
  - **[PYPOST-1642](https://pypost.atlassian.net/browse/PYPOST-1642) (`TD-8`, Medium):** Adopt
    `dispose_qt_root` across the `25` un-disposed top-level Qt test modules and migrate the `15`
    legacy `free_port` test files to held-socket helpers (`F-P2-01`).
  - **[PYPOST-1643](https://pypost.atlassian.net/browse/PYPOST-1643) (`TD-9`, Medium):** Raise
    secondary UI delegates, `McpServerHeadersTable`, `mcp_client_persisted_fields.py`,
    `CollectionStorageWorker`, and `QtWebSocketTransport` coverage to `>= 70%` (`F-P2-03`).
  - **[PYPOST-1645](https://pypost.atlassian.net/browse/PYPOST-1645) (`TD-10`, Medium):** Ratchet
    `baseline_error_count` (`195`, `error_margin: 5`) downward in `tests/expected_log_allowlist.yaml`
    and burn down high-signal flake8 suppressions (`F811`, `F401`, `F841`) in
    `test-lint-baseline.json` (`F-P2-04`).
  - **[PYPOST-1644](https://pypost.atlassian.net/browse/PYPOST-1644) (`TD-11`, Low):** Share a
    cached temp venv across the 4 slow Makefile smoke suites, consolidate `*_repro.py` /
    `test_pypost_*.py` / brittle doc-lock sprawl, migrate residual `time.sleep` / `QTest.qWait`
    loops onto `wait_until`, document the `6` skipped modules, and incrementally modernize
    `unittest.TestCase` suites (`F-P3-01`, `F-P3-02`).
- **Reused open Jira keys (already tracking pre-existing baseline failures):**
  [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474) (`pyproject.toml` wheel packages),
  [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475) (`PYPOST-374` dialog audit LOC
  drift), [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553) (`test_mcp_process_autorestart_repro.py:939-943`
  port-release ordering), [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554)
  (`test_solid_audit_baseline.py` snapshot drift),
  [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566) (`test_hidden_fields_syntax_validation_repro.py`
  tooltip wording), and [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567)
  (`requirements-dev.txt` lock drift).
- **Cross-referenced Code Audit story:**
  [PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617) (`Audit: observability and logging`)
  — coordinates with `PYPOST-1635` (`TD-1`) and `PYPOST-1645` (`TD-10`) on test log-guardrail
  wiring and `ERROR` vs `WARNING` log-severity hygiene.

## Timeout Compliance

Every collected test must declare `@pytest.mark.timeout(...)` or module `pytestmark` (never
`method="thread"`). Missing markers fail at setup via `tests/conftest.py`.

- **Current compliance (`PYPOST-1615`):** **514 / 514 (100%)** modules (**509** module-level
  `pytestmark`, **5** per-function; **0** `method="thread"` overrides).
- **Observed timeout tiers:** `10s` (54), `15s` (3), `20s` (1), `30s` (232), `60s` (169),
  `90s` (2), `120s` (43), `150s` (2), `180s` (1), `240s` (2).

## Coverage Gaps (below 70%)

Under `make test-cov`, **22** of **333** `pypost/` modules sit below `70%` (**0** at `0%`). They
split cleanly into **15** genuine coverage gaps and **7** `QThread.run()` coverage-instrumentation
blind spots (`F-P1-05` / [PYPOST-1641](https://pypost.atlassian.net/browse/PYPOST-1641)):

### Genuine Coverage Gaps (15 Modules)

| Module | Coverage | Miss / Stmt | Category & Tracking |
| --- | ---: | ---: | --- |
| `pypost/ui/delegates/environment_name_delegate.py` | 36% | 23 / 36 | Secondary UI delegate (`F-P2-03` / `PYPOST-1643`) |
| `pypost/ui/delegates/conflict_strategy_delegate.py` | 37% | 27 / 43 | Secondary UI delegate (`F-P2-03` / `PYPOST-1643`) |
| `pypost/ui/collection_item_dialogs.py` | 43% | 172 / 302 | Critical UI dialog flows (`F-P1-01` / `PYPOST-1638`) |
| `pypost/core/mcp_client_registry.py` | 51% | 42 / 86 | Delete/rename & rollback paths (`F-P1-01` / `PYPOST-1637`) |
| `pypost/core/mcp_client_persisted_fields.py` | 57% | 9 / 21 | Secondary persistence helper (`F-P2-03` / `PYPOST-1643`) |
| `pypost/ui/widgets/mcp_server_headers_table.py` | 58% | 140 / 335 | Secondary UI widget (`F-P2-03` / `PYPOST-1643`) |
| `pypost/agent/ui_actions_mcp.py` | 59% | 117 / 288 | `AgentUiHttpServer` L333–460 (`F-P1-01` / `PYPOST-1637`) |
| `pypost/core/qt/collection_storage_worker.py` | 60% | 8 / 20 | Thin storage worker (`F-P2-03` / `PYPOST-1643`) |
| `pypost/core/git_service.py` | 61% | 157 / 402 | Mutation/error paths + `@slow` split (`F-P1-01` / `PYPOST-1637`) |
| `pypost/ui/presenters/library_presenter.py` | 65% | 313 / 885 | Library sync/conflict workflows (`F-P1-01` / `PYPOST-1638`) |
| `pypost/ui/dialogs/library_dialogs.py` | 65% | 168 / 484 | Library dialog workflows (`F-P1-01` / `PYPOST-1638`) |
| `pypost/core/qt/websocket_transport.py` | 66% | 48 / 142 | Transport error/state transitions (`F-P2-03` / `PYPOST-1643`) |
| `pypost/ui/presenters/tabs_presenter_save.py` | 66% | 44 / 130 | Save/rename modal & error flows (`F-P1-01` / `PYPOST-1638`) |
| `pypost/core/qt/library_operation_worker.py` | 66% | 13 / 38 | Zero direct test refs (`F-P1-01` / `PYPOST-1637`) |
| `pypost/ui/presenters/mcp_client_worker.py` | 67% | 11 / 33 | Zero direct test refs (`F-P1-01` / `PYPOST-1637`) |

*(Note: `pypost/core/mcp_process_supervisor.py` reports **80%** overall, but
`_handle_restart_failure` has `58/62` lines missed and `_attempt_restart` has `42/155` missed —
tracked alongside `F-P1-01` in [PYPOST-1637](https://pypost.atlassian.net/browse/PYPOST-1637) and
[PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553).)*

### `QThread.run()` Coverage Instrumentation Blind Spots (7 Modules — `F-P1-05`)

`pyproject.toml` configures `[tool.coverage.run]` with only `source = ["pypost"]` (no thread /
`QThread` concurrency hook), so `QThread.run()` bodies report `0%` executed lines during
`make test-cov` even when exercised via Qt workers (tracked in
[PYPOST-1641](https://pypost.atlassian.net/browse/PYPOST-1641)):

| Module | Reported Cover | Miss / Stmt | Unrecorded `run()` Lines |
| --- | ---: | ---: | --- |
| `pypost/core/qt/websocket_probe_runner.py` | 24% | 97 / 127 | L45–181, 209–290 |
| `pypost/ui/workers/manifest_discovery_worker.py` | 43% | 28 / 49 | L46–113 |
| `pypost/core/qt/collection_import_parse_worker.py` | 46% | 26 / 48 | L53–99 |
| `pypost/ui/workers/collection_fetch_worker.py` | 61% | 15 / 38 | L51–98 |
| `pypost/ui/widgets/fold/fold_worker.py` | 61% | 26 / 66 | L68–134 |
| `pypost/ui/widgets/response_mask_worker.py` | 66% | 23 / 67 | L52, 78–139 |
| `pypost/core/qt/websocket_stream_export_worker.py` | 66% | 11 / 32 | L48–84 |

## CI Guardrails & Local vs CI

### Local vs CI

Local runs execute via `make` targets (`scripts/run_parallel_tests.py`, 8 subprocess workers),
whereas GitHub Actions (`.github/workflows/test.yml`, 10 jobs) executes single-process
`pytest tests/` across Python **3.11** and **3.13** on Ubuntu plus dedicated `agent-e2e`,
`windows-process-stop`, `make-install-smoke`, `security-audit`, `check-license-inventory`, and
`check-lock*` jobs.

| Dimension | Local `Makefile` | GitHub Actions (`test.yml`) | Known Parity Gap (`PYPOST-1615`) |
| --- | --- | --- | --- |
| Test discovery | Non-recursive `glob("test_*.py")` (**513** files) | Recursive `pytest tests/` (**514** files) | Local skips `tests/integration/test_git_cancel_process_tree.py` (`PYPOST-1635`) |
| Execution model | 8 isolated worker subprocesses (`WORKER_TIMEOUT=120`) | Single-process `pytest` (`QT_QPA_PLATFORM=offscreen`) | `qapp` lacks style/palette restore in single-process CI; parallel TOCTOU/contention hits local workers (`PYPOST-1635`, `PYPOST-1639`) |
| Log & duration guardrails | Not wired into `Makefile` | Runs `verify_test_log_guardrails.py` & `audit_test_durations.py` | No local Make target mirrors CI log/duration checks (`PYPOST-1635`, coord. `PYPOST-1617`) |
| Test lint & typing | `make lint` runs `lint-tests` (`408` legacy occurrences); `make typecheck` & `make check-baseline-metrics` exist | Runs `flake8 --jobs=1 pypost/` + doc lint only | CI omits `lint-tests`, `typecheck`, `check-baseline-metrics`, `verify-ai-tasks` (`PYPOST-1635`) |
| Wheel & slow smoke | `make check-package-data` & `make test-slow` (currently failing) | `make-install-smoke` targets removed `tests/test_makefile.py` | CI job broken & wheel check absent in CI (`PYPOST-1474`, `PYPOST-1635`) |

- Use `make install` then `make test` (or `make check`) for fast local regression checks.
- Always dispose top-level Qt widgets via `dispose_qt_root` (`tests/helpers/qt_widget_dispose.py`),
  wait with bounded `wait_until` (`tests/helpers/qt_wait.py`), and allocate ports via held-socket
  helpers (`tests/helpers/port_allocation.py`) without early `.release()` calls in loops.
- Platform-specific macOS/Python version troubleshooting vs Ubuntu CI: see
  [testing.md § Local vs CI test parity troubleshooting](testing.md#local-vs-ci-test-parity-troubleshooting-pypost-723).

## Delta from `PYPOST-686` (2026-06-12) to `PYPOST-1615` (2026-12-06)

Every prior follow-up from `PYPOST-686` (`PYPOST-716`–`727`) and baseline test infrastructure is
reconciled below:

| Ticket / Baseline Item | `PYPOST-686` Summary | `PYPOST-1615` Status | Observed Evidence |
| --- | --- | --- | --- |
| `PYPOST-716` | `test_mcp_server_manager.py` segfault on port-busy startup | **Resolved** | Passes in both `make test` and `make test-cov` (note: Qt teardown crash class surfaced in newer GUI tests under `F-P0-02` / `PYPOST-1636`). |
| `PYPOST-717` | `test_solid_audit_baseline.py` LOC caps exceeded | **Partially Resolved** | `make check-baseline-metrics` LOC caps pass, but `test_solid_audit_baseline.py` fails on drifted `ai-tasks/PYPOST-376/baseline-metrics.md` (`PYPOST-1554`). |
| `PYPOST-718` | `test_makefile.py` Python interpreter mismatch | **Resolved** | Split into `tests/test_makefile_*.py`; passing except wheel-blocked `test_makefile_install_seed_contract.py` (`PYPOST-1474`; CI path regression in `PYPOST-1635`). |
| `PYPOST-719` | `pypost/core/qt/mcp_server.py` at `38%` | **Resolved** | Now **90%** (`20/203` missed). |
| `PYPOST-720` | `script_executor.py` `40%`, `metrics_server.py` `50%` | **Resolved** | `script_executor.py` **100%** (`0/48`); `metrics_server.py` **93%** (`18/273`). |
| `PYPOST-721` | MCP/save dialogs at `17–18%` | **Resolved** | `mcp_activity_dialog.py` **99%**, `mcp_tools_overview_dialog.py` **100%**, `save_dialog.py` **100%**, `mcp_servers_dialog.py` **89%** (newer `library_dialogs.py` at **65%** is `New` under `PYPOST-1638`). |
| `PYPOST-722` | `test_style_manager_theme.py` order sensitivity | **Partially Resolved** | Passes under parallel subprocess isolation, but `tests/conftest.py` `qapp` fixture no longer saves/restores global style/palette (`PYPOST-1635`). |
| `PYPOST-723` | Local-vs-CI parity documentation (`testing.md`) | **Partially Resolved** | Documented in `doc/dev/testing.md`, but CI `make-install-smoke` and local-vs-CI gate parity drifted (`PYPOST-1635`). |
| `PYPOST-724` | Worker & encryption gaps (`encryption_migration_worker` `63%`) | **Resolved** | `encryption_migration_worker.py` **94%**, `encryption_migration.py` **93%**, `environment_secrets_codec.py` **90%**, `paste_json_worker.py` **100%**, `sensitive_data_masking_policy.py` **100%**, `history_manager.py` **90%**, `qt/state_manager.py` **98%**. |
| `PYPOST-725` | Low `caplog` adoption (`10` files) | **Resolved** | Grew to **122** `caplog` + **20** `assertLogs` files (`expected_log_allowlist.yaml` ceiling `195 + 5` tracked in `PYPOST-1645`). |
| `PYPOST-726` | Unawaited coroutine cleanup (`drain_pending_tasks`) | **Resolved** | `drain_pending_tasks` active in suite teardown. |
| `PYPOST-727` | Migrate unittest server tests to pytest & shared wait helpers | **Partially Resolved** | `wait_until` adopted in **24** files, while **107** `unittest.TestCase` modules, **86** `time.sleep`, and **9** `QTest.qWait` calls remain (`PYPOST-1644`). |
| `pytest.ini` (Baseline infra) | Standalone `pytest.ini` configuration | **Retired / Superseded** | Consolidated into `[tool.pytest.ini_options]` in `pyproject.toml`. |

## Historical Baseline Context (`PYPOST-686`, 2026-06-12)

The initial `PYPOST-686` audit established PyPost's first suite-health benchmark (**135** modules,
**1,423** fast tests, **~88%** coverage, `70%` CI floor, **~90s** runtime, **100%** timeout
compliance) and tracked **12** prioritized remediation items (`3 P1`, `5 P2`, `4 P3`) in
[ai-tasks/PYPOST-686/60-tech-debt.md](../../ai-tasks/PYPOST-686/60-tech-debt.md) (executed as
`PYPOST-716`–`727`). Key baseline risks—including the macOS port-busy segfault in
`tests/test_mcp_server_manager.py`
([PYPOST-429](../../ai-tasks/PYPOST-429/investigation-report.md)), `0%` coverage on `pypost/main.py`,
`17–50%` coverage on MCP/metrics/script/dialog modules, and low `caplog` adoption—were closed before
the `PYPOST-1615` re-audit.

## Related Audits

Sibling Code Audit summaries — hub:
[documentation_audit.md § Code Audit Hub](documentation_audit.md#code-audit-hub).

- [Architecture and Package Boundary Audit (PYPOST-684 / PYPOST-1613)](architecture_audit.md)
- [Security and Secrets Handling Audit (PYPOST-685 / PYPOST-1614)](security_audit.md)
- [Code Quality and Maintainability Audit (PYPOST-687)](maintainability_audit.md)
- [Observability and Logging Audit (PYPOST-688)](observability_audit.md)
- [Performance and Scalability Audit (PYPOST-689)](performance_audit.md)
- [Documentation and ADR Alignment Audit (PYPOST-690)](documentation_audit.md)
- [Dependencies and Supply Chain Audit (PYPOST-691)](dependencies_audit.md)
