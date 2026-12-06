# PYPOST-1616: Code Quality and Maintainability Audit Report

- **Task:** `PYPOST-1616` — Audit: code quality and maintainability (Epic `PYPOST-1612`)
- **Audit Date:** 2026-12-06
- **Scope:** Strictly read-only audit of `pypost/` (`333` Python modules, `70,191` physical LOC / `61,061` non-empty LOC), static-analysis configurations (`.flake8`, `pyproject.toml`, `mypy-baseline.json`, `test-lint-baseline.json`, `scripts/audit_baseline_metrics.py`, `Makefile`, `.github/workflows/test.yml`), and production concurrency / Qt signal-slot lifecycles.
- **Baseline:** `PYPOST-687` (`2026-06-12`: `141` modules, `~16,425` LOC, `13` recommendations `R-P1-001`–`R-P3-004` / `PYPOST-728`–`PYPOST-740`) and [doc/dev/maintainability_audit.md](../../doc/dev/maintainability_audit.md).
- **Non-Intrusiveness Guarantee (`AC-8`):** Zero edits to `pypost/`, `tests/`, `scripts/`, `doc/`, or `.github/` throughout Steps 1–7.

---

## 1. Executive Summary

Since `PYPOST-687` (`2026-06-12`), PyPost grew by **+192 Python modules (+136%, `141 -> 333`)** and **+53,766 physical LOC (+327%, `~16,425 -> 70,191`)** while delivering multi-server MCP process supervision, Git-backed library management, WebSocket streaming/presets, headless daemon mode, and an agent-UI automation stack.

**Overall Health Verdict: MODERATE-HIGH RISK — Strong Baseline Guardrails, Growing Intra-Module Complexity & Production Concurrency/Lifecycle Drift.**

Mandatory local quality gates are **green (`4 / 4` passing)** — `make lint`, `make typecheck`, `make check-baseline-metrics`, and `make verify-ai-tasks` all exit `0`. The codebase maintains **0 bare `except:`**, **0 unreachable code blocks**, **0 native `QThread.finished()`/`QObject.destroyed()` signal shadows**, **0 bare unbounded `.wait()`/`.join()` calls**, **96.1% `from __future__ import annotations`** adoption (`320 / 333`), **94.3% full function annotation density** (`3,432 / 3,640`), and **0 `mypy` errors in `pypost/models/`**.

However, seven-phase inspection surfaced **12 concrete maintainability and reliability findings (`0 P0`, `4 P1`, `5 P2`, `3 P3`)**:

| Severity | Count | Key Themes |
| --- | ---: | --- |
| **P0 — Critical** | **0** | All 4 Make static gates pass; 0 bare `except:`, 0 shadowed `QThread.finished()`, 0 unbounded 0-arg joins, 0 unreachable blocks. |
| **P1 — High** | **4** | Unsafe `QThread` wrapper disposal & dialog-close races (`F-P1-001`); blocking process kills, sync I/O & Qt signal emissions held inside locks (`F-P1-002`); extreme intra-function complexity (`CC` up to `79`, `ND` up to `10`, `340` LOC) (`F-P1-003`); low `adaptive_thread_join` (`4` sites) / `CancellationToken` (`3 / 14` `QThread`s) adoption + open `HistoryPanel` `TD-1256-04` (`F-P1-004`). |
| **P2 — Medium** | **5** | Concentrated `175`-error `mypy-baseline.json` debt & `6` masked `return None` ignores in `tabs_presenter.py` (`F-P2-001`); exhausted `FILE_CAPS` headroom (`15 / 18` capped files `< 10%`, `3` at `0%`) & `29` uncapped `>= 500` LOC modules (`F-P2-002`); triplicated save orchestrators & duplicated close/shortcut/fold code (`F-P2-003`); broad `except Exception` surge (`29 -> 204`, `1.77 -> 2.91/kLOC`), `22` traceback-dropping `logger.error` catches, silent `LibraryOperationWorker`, and `24` direct `QMessageBox` calls in `library_dialogs.py` (`F-P2-004`); broad `Signal(object)` surface (`55 / 161` = `34.2%`) & sparse `.disconnect()` discipline (`F-P2-005`). |
| **P3 — Low** | **3** | `197` dead LOC of dormant `_LegacyVariableAutocomplete*` shims in `mcp_server_headers_table.py` + `11` unreferenced helper symbols (`F-P3-001`); static-analysis doc/convention drift (`180` vs `175` in `static_type_checking.md`, `2` scoped core files missing `__future__.annotations`, CI parity cross-ref) (`F-P3-002`); ambiguous `mixins.py` naming & unlogged `LibraryConnectionStore.load` fallback (`F-P3-003`). |
| **Total** | **12** | **0 P0, 4 P1, 5 P2, 3 P3** (deduplicated against `PYPOST-1613` and `PYPOST-1615`). |

### Live Make Quality Gate Snapshot

| Gate Command (via `td-log run test --task PYPOST-1616`) | Exit Code | Verified Output |
| --- | ---: | --- |
| `make lint` | `0` | `Test lint OK (408 accepted legacy occurrences).` / `flake8 --jobs=1 pypost/` clean (`0` errors) / `Markdown lint OK (17 files checked).` / `Relative link check OK (19 files checked).` |
| `make typecheck` | `0` | `mypy baseline OK (175 known errors in pypost/core, pypost/models, pypost/ui)` |
| `make check-baseline-metrics` | `0` | `audit_baseline_metrics.py --check` passed (`0` cap violations across `18` `FILE_CAPS` + `MainWindow` class cap) |
| `make verify-ai-tasks` | `0` | `ai-tasks artifacts baseline OK (557 completed tasks; 2 grandfathered legacy gaps)` |

---

## 2. Scope, Non-Goals, Cross-Audit Boundaries & Methodology

### 2.1 Audited Codebase Footprint (`333` Modules, `70,191` Physical LOC)

| Package / Layer | `PYPOST-687` Modules | Current Modules | Physical LOC | Non-Empty LOC | `mypy` Scoped? |
| --- | ---: | ---: | ---: | ---: | --- |
| Root (`pypost/*.py`) | 2 | 5 | 291 | 239 | No |
| `pypost/core/` (incl. `core/qt/` `22`, `core/key_sources/` `10`) | 68 | 158 | 31,324 | 27,192 | Yes |
| `pypost/models/` | 6 | 12 | 1,419 | 1,145 | Yes |
| `pypost/ui/` | 61 | 142 | 33,525 | 29,301 | Yes |
| `pypost/agent/` | 0 | 11 | 3,015 | 2,663 | No |
| `pypost/fixtures/` | 4 | 5 | 617 | 521 | Excluded (`ignore_errors = true`) |
| **Total** | **141** | **333** | **70,191** | **61,061** | **312 / 333 (`93.7%`)** |

### 2.2 Explicit Non-Goals (Out of Scope)

Per [10-requirements.md](10-requirements.md) and [20-architecture.md](20-architecture.md), `PYPOST-1616` explicitly excludes:

1. **No production, test, script, build, or CI modifications** — remediation is deferred exclusively to follow-up Jira Debt issues in Step 7 (developer documentation is refreshed strictly in Step 8).
2. **No package import-graph, dependency-inversion, protocol-boundary, or ADR re-audit** — owned by sibling audit `PYPOST-1613`.
3. **No automated test coverage, test flakiness, timeout-marker, or GUI test-harness crash re-audit** — owned by sibling audit `PYPOST-1615`.
4. **No security/secrets, runtime observability, performance benchmarking, documentation-wide, or dependency supply-chain deep dives** — owned by sibling audits `PYPOST-1614`, `PYPOST-1617`, `PYPOST-1618`, `PYPOST-1619`, and `PYPOST-1620` under epic `PYPOST-1612`.
5. **No low-level refactor patches or implementation code** — findings provide ticket-ready scope and direction only.

### 2.3 Cross-Audit Boundary Map (`PYPOST-1613`, `PYPOST-1615`)

| Overlapping Concern | Sibling Owner & Existing Ticket(s) | `PYPOST-1616` Non-Overlapping Scope |
| --- | --- | --- |
| `>1,000` LOC module splits, `FILE_CAPS` expansion & `MYPY_PATHS` config expansion (`agent/`, `main.py`, `daemon.py`) | `PYPOST-1613` → [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626) (plus snapshot drift `PYPOST-1554`, `PYPOST-1475`) | Quantifies full posture (`AC-2`/`AC-3`), focuses new findings on burning down the `175` frozen `mypy` errors, tight `FILE_CAPS` headroom (`0%` files), and intra-function `CC`/`ND` hotspots (`variable_resolver.py`, `mcp_worker_process.py`). |
| `core/` Qt decoupling, `LibraryManagerProtocol`, UI MVP extraction, circular imports, `resolve_metrics()` | `PYPOST-1613` → `PYPOST-1621`–`PYPOST-1625` | Cross-referenced only; zero package-graph or MVP-placement tickets duplicated. |
| CI parity (`lint-tests`, standalone `make typecheck`), `test-lint-baseline.json` (`408`) burn-down, GUI test crashes & `QThread` coverage tracing | `PYPOST-1615` → [PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635), [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636), [PYPOST-1641](https://pypost.atlassian.net/browse/PYPOST-1641), [PYPOST-1645](https://pypost.atlassian.net/browse/PYPOST-1645) | Evaluates `test-lint-baseline.json` from static-analysis governance standpoint without duplicating `PYPOST-1645`/`PYPOST-1635`; restricts Phase 5 concurrency & Qt lifecycle audit strictly to **production** `pypost/` code. |

### 2.4 Methodology

All repository quality gates ran strictly through `td-log run test --task PYPOST-1616 -- make <target>` (`lint`, `typecheck`, `check-baseline-metrics`, `verify-ai-tasks`; zero raw `pytest`, `flake8`, `mypy`, or `pip` invocations). Quantitative metrics across all `333` `pypost/` modules (`3,640` functions/methods, `469` classes, `490` exception handlers, `161` Qt signals, `14` `QThread` subclasses, `165` lock blocks) were produced by deterministic read-only Python `ast` analyzers implementing the exact formulas in [20-architecture.md](20-architecture.md), followed by direct source-file verification of every cited line number, symbol, lock scope, and handler body.

---

## 3. Phase 1 — Static Analysis Gates, `mypy` Baseline Taxonomy & Test-Lint Governance

### 3.1 Application Lint (`flake8`) & CI Governance

- **Application lint (`pypost/`):** `.flake8` enforces `max-line-length = 100` and `extend-select = T201` (forbidding raw `print()`). `make lint` runs `flake8 --jobs=1 pypost/` cleanly with **`0` violations** across all `333` modules (fully remediating `PYPOST-687`'s `4` failures).
- **CI vs local parity gap:** Local `make lint` executes `lint-tests` (`scripts/check_test_lint_baseline.py`), `flake8 --jobs=1 pypost/`, `lint_user_docs.py`, and `check_user_docs_links.py`. In `.github/workflows/test.yml` (`L132–L136`), the `Run lint` step invokes `flake8`, `lint_user_docs.py`, and `check_user_docs_links.py` directly, **omitting `lint-tests`**, and `make typecheck` is not a standalone CI step (relying instead on `tests/test_mypy_baseline_live.py` inside `pytest`). Already tracked under `PYPOST-1635` (no duplicate ticket needed).

### 3.2 `mypy-baseline.json` Taxonomy (`175` Known Errors Across `35` Files)

`mypy-baseline.json` (`version: 2`, multiset Counter-keyed on `(path, code, message)` with fail-closed validation and a `60s` subprocess timeout in `scripts/check_mypy_baseline.py`) has ratcheted downward from `218` (`July 2026`) → `217` → `189` → `180` → **`175`** live errors.

#### Breakdown by Layer and Error Code

| Error Code | `pypost/core/` | `pypost/models/` | `pypost/ui/` | Total | Share | Primary Root Cause |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `attr-defined` | 2 | 0 | 104 | **106** | 60.6% | PySide6 unscoped enums (`QMessageBox.Yes`, `Qt.AlignCenter`, `QHeaderView.Stretch`), generic mixin `TWidget` attributes in `mixins.py` |
| `misc` | 4 | 0 | 21 | **25** | 14.3% | Mixin erased `self` annotations (`tabs_presenter_worker.py` `10`, `mixins.py` `10`); conditional `cryptography` fallback types (`environment_secrets_codec.py` `4`) |
| `arg-type` | 7 | 0 | 4 | **11** | 6.3% | `Mapping` vs `dict` in `sensitive_data_masking_policy.py` (`4`), `str` vs `AnyUrl` in `metrics_server.py` (`2`), `str \| None` in `template_service_render.py` (`1`), Qt widget narrowing (`4`) |
| `no-any-return` | 2 | 0 | 9 | **11** | 6.3% | Returning `Any` from `bool`/`str`/`Environment` helpers (`collection_item_dialogs.py` `4`, `script_executor.py` `1`, `template_service_render.py` `1`) |
| `assignment` | 1 | 0 | 8 | **9** | 5.1% | Incompatible variable reuse (`mcp_client_service.py`: `CallToolResult` assigned to `ListToolsResult`) and non-Optional `= None` defaults in UI dialogs/editors |
| `override` | 0 | 0 | 6 | **6** | 3.4% | `QStyledItemDelegate.createEditor` parameter/return signature mismatches (`collection_item_rename_delegate.py` `4`, `environment_name_delegate.py` `2`) |
| `var-annotated` | 4 | 0 | 0 | **4** | 2.3% | Unannotated empty list/dict locals (`request_service.py` `2`, `script_executor.py` `1`, `storage.py` `1`) |
| `return-value` | 2 | 0 | 0 | **2** | 1.1% | `script_executor.py` returning `dict[str, str] \| None` for `dict[str, str]`; `list[Literal[...]]` invariance in `encryption_config.py` |
| `method-assign` | 1 | 0 | 0 | **1** | 0.6% | Monkey-patching `uvicorn.Server.install_signal_handlers` in `core/qt/mcp_server.py` |
| **Total** | **23** | **0** | **152** | **175** | **100.0%** | **35 distinct files (`10` core, `0` models, `25` ui)** |

#### Highest-Concentration Files (Top 10 Account for `121 / 175` = `69.1%`)

| Rank | Module | Errors | Code Distribution | Recommended Burn-Down Batch |
| ---: | --- | ---: | --- | --- |
| 1 | `pypost/ui/widgets/mixins.py` | 36 | `attr-defined: 25`, `misc: 10`, `no-any-return: 1` | Batch 3 (Mixin `Protocol` self-typing) |
| 2 | `pypost/ui/collection_item_dialogs.py` | 26 | `attr-defined: 22`, `no-any-return: 4` | Batch 2 (PySide6 scoped enums + return narrowing) |
| 3 | `pypost/ui/dialogs/hotkeys_dialog.py` | 12 | `attr-defined: 11`, `arg-type: 1` | Batch 2 (PySide6 scoped enums) |
| 4 | `pypost/ui/presenters/tabs_presenter_worker.py` | 10 | `misc: 10` | Batch 3 (Mixin `Protocol` self-typing) |
| 5 | `pypost/ui/widgets/request_editor.py` | 10 | `attr-defined: 9`, `assignment: 1` | Batch 2 (PySide6 scoped enums + Optional param) |
| 6 | `pypost/ui/widgets/history_panel.py` | 7 | `attr-defined: 7` | Batch 2 (PySide6 scoped enums) |
| 7 | `pypost/ui/delegates/collection_item_rename_delegate.py` | 5 | `override: 4`, `attr-defined: 1` | Batch 4 (Delegate overrides) |
| 8 | `pypost/ui/presenters/tabs_presenter.py` | 5 | `attr-defined: 3`, `arg-type: 2` | Batch 4 (UI arg/attr fixes) |
| 9 | `pypost/ui/widgets/json_highlighter.py` | 5 | `attr-defined: 4`, `assignment: 1` | Batch 2/4 (PySide6 enums + regex assignment) |
| 10 | `pypost/ui/widgets/response_view.py` | 5 | `attr-defined: 4`, `assignment: 1` | Batch 2/4 (PySide6 enums + assignment) |

*(Remaining `54` errors are distributed across `25` files with `1–4` errors each, including all `10` `pypost/core/` files totaling `23` errors: `environment_secrets_codec.py` `4`, `sensitive_data_masking_policy.py` `4`, `script_executor.py` `3`, `template_service_render.py` `3`, `metrics_server.py` `2`, `core/qt/mcp_server.py` `2`, `request_service.py` `2`, `encryption_config.py` `1`, `mcp_client_service.py` `1`, `storage.py` `1`.)*

**Burn-Down Readiness:** Four focused batches can eliminate the bulk of the `175` baseline with low behavioral risk:

1. **Batch 1 — All `pypost/core/` (`23` errors across `10` files):** Retires genuine return-type/assignment bugs (`script_executor.py`, `mcp_client_service.py`, `template_service_render.py`, `sensitive_data_masking_policy.py`), bringing `pypost/core/` to **`0`** alongside `pypost/models/`.
2. **Batch 2 — PySide6 scoped enum migration (`~67` UI `attr-defined` errors):** Mechanical migration from legacy PyQt5/unscoped enums (`QMessageBox.Yes`, `Qt.AlignCenter`, `QHeaderView.Stretch`, `Qt.Checked`) to PySide6 enums (`QMessageBox.StandardButton.Yes`, `Qt.AlignmentFlag.AlignCenter`, etc.).
3. **Batch 3 — Mixin `Protocol` self-typing (`46` errors = `26.3%` in `2` files):** Replace `VariableHoverMixin[TWidget]` (`36` errors) and `TabsPresenterWorkerHandlers` (`10` errors) erased-self annotations with `TYPE_CHECKING` host `Protocol`s.
4. **Batch 4 — Remaining UI overrides, optional defaults & `no-any-return` (`~39` errors):** Fix `createEditor` delegate overrides (`6`), non-Optional `= None` defaults, and explicit `bool(...)` casts.

### 3.3 Postponed Annotations, Function Annotation Density & `# type: ignore` Audit

| Layer | Modules | `from __future__ import annotations` | Functions | Fully Typed (`params` + `return`) | `Any` Annotations | `# type: ignore` (Bare / Coded) |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `pypost/core/` | 158 | 156 / 158 (98.7%) | 1,616 | 1,549 (95.9%) | 234 | 0 / 14 |
| `pypost/models/` | 12 | 11 / 12 (91.7%) | 61 | 60 (98.4%) | 19 | 0 / 0 |
| `pypost/ui/` | 142 | 139 / 142 (97.9%) | 1,794 | 1,656 (92.3%) | 93 | 0 / 13 |
| `pypost/agent/` | 11 | 9 / 11 (81.8%) | 136 | 135 (99.3%) | 25 | 0 / 0 |
| `pypost/fixtures/` | 5 | 4 / 5 (80.0%) | 26 | 26 (100.0%) | 3 | 0 / 0 |
| Root (`pypost/*.py`) | 5 | 1 / 5 (20.0%) | 7 | 6 (85.7%) | 0 | 0 / 0 |
| **Total** | **333** | **320 / 333 (96.1%)** | **3,640** | **3,432 (94.3%)** | **374** | **0 / 27** |

Notable observations:

- **Zero bare `# type: ignore`:** All `27` `# type: ignore` comments specify explicit error codes (`14` in `core/`, `13` in `ui/`).
- **Masked non-Optional return contracts in `tabs_presenter.py`:** Six `# type: ignore[return-value]` comments (`pypost/ui/presenters/tabs_presenter.py:261,282,287,299,304,315`) suppress `return None` inside `open_websocket_tab`, `open_websocket_isolated_tab`, `add_blank_websocket_tab`, `open_mcp_client_isolated_tab`, `add_blank_mcp_client_tab`, and `open_mcp_client_tab` when `self._teardown_started` is `True`, hiding an actual `WebSocketTab | None` / `McpClientTab | None` return contract from callers (`F-P2-001`).
- **Postponed-annotations convention drift:** Two non-`__init__` modules inside the `mypy`-scoped `pypost/core/` directory omit `from __future__ import annotations` — `pypost/core/collection_creation.py` and `pypost/core/environment_creation.py` — violating `doc/dev/static_type_checking.md` (`L199–L217`), alongside `pypost/main.py` and `pypost/agent/e2e_dump_errors.py` (`F-P3-002`).
- **Stale `static_type_checking.md` baseline count:** `doc/dev/static_type_checking.md` (`L21,25,421`) cites `180` known errors instead of the live `175` and states CI runs `make check` (`L416`) (`F-P3-002`).

### 3.4 Unmonitored Typing Scope (`pypost/agent/`, `pypost/main.py`, `pypost/daemon.py`)

AST inspection of the `16` modules outside `MYPY_PATHS` (`11` in `pypost/agent/` + `5` root modules, `3,306` total LOC) confirms **high onboarding readiness** (cross-referenced to `PYPOST-1626` for `MYPY_PATHS` config expansion):

- `pypost/agent/` (`3,015` LOC): **`135 / 136` functions (`99.3%`)** are fully annotated, `0` `# type: ignore`, only `25` `Any` references, and only `1` untyped function (`ui_actions_mcp.py`, `1` missing param/return annotation).
- `pypost/main.py` (`202` LOC): `4 / 4` functions fully annotated, `0` `Any`, `0` `# type: ignore` (missing `from __future__ import annotations`).
- `pypost/daemon.py` (`80` LOC): `2 / 3` functions fully annotated (`1` untyped parameter), `0` `Any`, `0` `# type: ignore`, already includes `from __future__ import annotations`.

### 3.5 `test-lint-baseline.json` Governance Posture

`test-lint-baseline.json` (`version: 1`) freezes **`374` entries totaling `408` legacy flake8 occurrences across `104` test files**:

- **Formatting / style (`314` = `77.0%`):** `E302` (`163`), `E304` (`48`), `E501` (`47`), `E305` (`25`), `W391` (`12`), `E203` (`5`), `W293` (`5`), `E303` (`3`), `E741` (`3`), `E127` (`2`), `E128` (`1`).
- **High-signal semantic debt (`94` = `23.0%`):** `F811` (`46` redefined names/fixtures), `F401` (`44` unused imports), `F841` (`3` unused locals), `F541` (`1` f-string without placeholders). *(Total: `314 + 94 = 408`.)*
- **Governance note:** `make lint` strictly enforces `check_test_lint_baseline.py` locally (with `make lint-tests-prune` available), but CI omits `lint-tests` (tracked in `PYPOST-1635`) and high-signal `F811`/`F401`/`F841` burn-down is already ticketed in `PYPOST-1645`. No duplicate ticket is created by `PYPOST-1616`.

---

## 4. Phase 2 — Module/Function Size, Cyclomatic Complexity, Nesting Depth & `FILE_CAPS` Posture

### 4.1 `FILE_CAPS` Compliance & Tight-Headroom Warning (`scripts/audit_baseline_metrics.py`)

`make check-baseline-metrics` passes with `0` violations across all `18` `FILE_CAPS` entries plus `MAIN_WINDOW_CLASS_CAP = 426`. However, **`15 / 18` capped modules (plus `MainWindow` class) have `< 10%` remaining headroom**, and **`3` modules sit at `0` lines remaining (`0.0%`)**:

| Module | Live LOC | Cap | Remaining | Headroom | Status |
| --- | ---: | ---: | ---: | ---: | --- |
| `pypost/core/collection_item_dispatch.py` | 83 | 83 | 0 | 0.0% | **0% — breach on next line** |
| `pypost/core/qt/worker.py` | 180 | 180 | 0 | 0.0% | **0% — breach on next line** |
| `pypost/ui/presenters/collections_presenter.py` | 535 | 535 | 0 | 0.0% | **0% — breach on next line** |
| `pypost/core/template_service.py` | 264 | 265 | 1 | 0.4% | `< 10%` critical |
| `pypost/core/mcp_server_impl.py` | 403 | 407 | 4 | 1.0% | `< 10%` critical |
| `pypost/core/websocket_registry.py` | 129 | 131 | 2 | 1.5% | `< 10%` critical |
| `pypost/ui/main_window.py` (`MainWindow` class) | 462 (`414`) | 477 (`426`) | 15 (`12`) | 3.1% (`2.8%`) | `< 10%` warning |
| `pypost/ui/presenters/env_presenter.py` | 468 | 482 | 14 | 2.9% | `< 10%` warning |
| `pypost/ui/widgets/mixins.py` | 396 | 411 | 15 | 3.6% | `< 10%` warning |
| `pypost/core/storage.py` | 364 | 380 | 16 | 4.2% | `< 10%` warning |
| `pypost/core/http_client.py` | 399 | 418 | 19 | 4.5% | `< 10%` warning |
| `pypost/core/request_manager.py` | 250 | 264 | 14 | 5.3% | `< 10%` warning |
| `pypost/ui/presenters/mcp_controls_presenter.py` | 384 | 407 | 23 | 5.7% | `< 10%` warning |
| `pypost/ui/presenters/tabs_presenter.py` | 1,080 | 1,165 | 85 | 7.3% | `< 10%` warning |
| `pypost/core/qt/metrics_tracking.py` | 166 | 180 | 14 | 7.8% | `< 10%` warning |
| `pypost/core/qt/metrics.py` | 63 | 70 | 7 | 10.0% | Healthy |
| `pypost/core/qt/metrics_websocket.py` | 40 | 45 | 5 | 11.1% | Healthy |
| `pypost/ui/mcp_server_controller.py` | 482 | 795 | 313 | 39.4% | Healthy (post-split) |
| `pypost/core/request_service.py` *(in `AUDIT_ERA_LOC` only)* | 444 | *None* | — | — | **Uncapped (`PYPOST-1626`)** |

**Unmonitored module growth (`F-P2-002`, cross-ref `PYPOST-1626`):**

- **`31` modules** are `>= 500` LOC, of which **`29` (`93.5%`) are uncapped** (`FILE_CAPS` covers only `tabs_presenter.py` `1,080` and `collections_presenter.py` `535`).
- **`6` uncapped modules exceed `1,000` LOC** (`mcp_server_registry.py` `1,714`, `library_presenter.py` `1,708`, `mcp_servers_dialog.py` `1,520`, `mcp_process_supervisor.py` `1,303`, `git_service.py` `1,224`, `stream_view.py` `1,170` — decomposition & cap registration tracked in `PYPOST-1626`), while **`23` additional uncapped modules sit in `500–999` LOC** (led by `library_manager_panel.py` `920`, `mcp_persistence_transaction.py` `857`, `metrics_registry.py` `851`, `presets_panel.py` `832`, `import_collection_variables_dialog.py` `822`, `collection_import_actions.py` `779`, `library_dialogs.py` `767`, `encryption_migration.py` `752`, `library_collection_import.py` `738`, `metrics_otel.py` `737`, `request_editor.py` `734`).

### 4.2 Function Length, Cyclomatic Complexity (`CC`), Nesting Depth (`ND`) & Parameter Hotspots

Across all **`3,640`** `ast.FunctionDef`/`AsyncFunctionDef` nodes in `pypost/`:

| Metric Cutoff | Count | Share of `3,640` | `PYPOST-687` Baseline | Delta |
| --- | ---: | ---: | ---: | --- |
| Function length `>= 50` LOC | **198** | 5.4% | 29 | **+169 (+583%)** |
| Function length `>= 80` LOC | **84** | 2.3% | 12 | **+72 (+600%)** |
| Function length `>= 150` LOC | **12** | 0.3% | 2 | **+10 (+500%)** |
| McCabe `CC >= 10` (elevated) | **185** | 5.1% | *Not measured* | New |
| McCabe `CC >= 15` (high-risk) | **77** | 2.1% | *Not measured* | New |
| McCabe `CC >= 20` (severe) | **32** | 0.9% | *Not measured* | New |
| Max control-flow nesting `ND >= 4` | **74** | 2.0% | *Not measured* | New |
| Max control-flow nesting `ND >= 5` | **16** | 0.4% | *Not measured* | New |
| Parameters `>= 7` (excl. `self`/`cls`) | **52** | 1.4% | *Not measured* | New |
| Parameters `>= 10` (excl. `self`/`cls`) | **13** | 0.4% | *Not measured* | New |

#### Top 15 Complexity & Length Hotspots (Ranked by McCabe `CC`)

| Rank | `CC` | LOC | `ND` | Params | Location | Symbol |
| ---: | ---: | ---: | ---: | ---: | --- | --- |
| 1 | **79** | 267 | **5** | 5 | `pypost/core/variable_resolver.py:43` | `LibraryVariableResolver.resolve` |
| 2 | **65** | **340** | **10** | 0 | `pypost/core/mcp_process_supervisor.py:743` | `McpProcessSupervisor._monitor_loop` |
| 3 | **45** | 209 | **5** | 1 | `pypost/core/mcp_worker_process.py:149` | `worker_main` |
| 4 | **43** | 229 | 4 | **16** | `pypost/ui/dialogs/mcp_servers_dialog.py:458` | `_McpServerEditor.__init__` |
| 5 | **40** | 169 | 4 | 2 | `pypost/core/mcp_server_registry.py:720` | `MCPServerRegistry.reconcile_references` |
| 6 | **32** | 135 | 1 | 3 | `pypost/core/library_runtime_resolver.py:78` | `LibraryRuntimeResolver._resolve` |
| 7 | **30** | 92 | 4 | 2 | `pypost/ui/widgets/fold/xml_structure_scanner.py:18` | `_scan_regions` |
| 8 | **28** | 93 | 3 | 0 | `pypost/ui/dialogs/mcp_servers_dialog.py:1223` | `_McpServerEditor._on_configure_variables_clicked` |
| 9 | **27** | 121 | 3 | 0 | `pypost/ui/presenters/websocket_presenter.py:180` | `WebSocketPresenter.handle_connect` |
| 10 | **27** | 116 | **5** | 2 | `pypost/ui/widgets/fold/json_structure_scanner.py:68` | `_scan_regions` |
| 11 | **26** | 156 | 3 | 1 | `pypost/core/mcp_process_supervisor.py:1084` | `McpProcessSupervisor._attempt_restart` |
| 12 | **26** | 110 | 3 | 2 | `pypost/ui/presenters/tabs_presenter_lifecycle.py:85` | `teardown` |
| 13 | **26** | 78 | 3 | 0 | `pypost/ui/dialogs/mcp_servers_dialog.py:1371` | `_McpServerEditor._accept_if_complete` |
| 14 | **25** | 121 | 2 | 1 | `pypost/ui/presenters/collection_tree_actions.py:88` | `CollectionTreeActions.show_context_menu` |
| 15 | **25** | 79 | 2 | 2 | `pypost/ui/dialogs/mcp_servers_dialog.py:1039` | `_McpServerEditor._populate_library_environment` |

*(Additional notable length/nesting/parameter outliers: `OtelMetricsTracker._init_instruments` at `pypost/core/metrics_otel.py:118` [`275` LOC, `CC=1` declarative registration], `ImportCollectionVariablesDialog.__init__` [`212` LOC, `CC=7`], `QtWebSocketTransport._on_ssl_errors` at `pypost/core/qt/websocket_transport.py:88` [`ND=6`, `CC=19`, `63` LOC], `CollectionTreeActions.__init__` [`19` params], `McpServersDialog.__init__` [`18` params], `CollectionImportActions.__init__` [`16` params], `McpProcessSupervisor.spawn_worker` [`14` params], `build_stream_entry` [`13` params, `CC=24`].)*

### 4.3 Class Cohesion Proxies

Out of `469` total classes in `pypost/`, **`36` classes** exceed `400` LOC or `25` methods. Excluding `MetricsTrackerProtocol`/`NullMetrics`/`MetricsTrackingMixin` (intentionally flat metric interfaces) and `MainWindow` (`414` LOC / `22` methods), the largest intra-module god classes are:

- `MCPServerRegistry` (`pypost/core/mcp_server_registry.py:83`): `1,632` LOC, `61` methods
- `LibraryPresenter` (`pypost/ui/presenters/library_presenter.py:160`): `1,549` LOC, `80` methods
- `McpProcessSupervisor` (`pypost/core/mcp_process_supervisor.py:102`): `1,202` LOC, `25` methods
- `GitLibraryService` (`pypost/core/git_service.py:79`): `1,146` LOC, `26` methods
- `_McpServerEditor` (`pypost/ui/dialogs/mcp_servers_dialog.py:455`): `1,066` LOC, `39` methods
- `TabsPresenter` (`pypost/ui/presenters/tabs_presenter.py:139`): `942` LOC, `82` methods *(highest method count in `pypost/` despite `11` collaborator modules totaling `1,616` LOC)*

---

## 5. Phase 3 — Code Duplication, Dead/Unreachable Code, `# noqa` & Legacy Shims

### 5.1 Normalized AST Structural Clone & Duplication Analysis

Scanning all **`1,097`** functions/methods `>= 15` LOC (docstring-stripped, canonicalized identifiers/literals, exact SHA-256 hash + 5-node AST token-shingle Jaccard `>= 0.75` for `>= 25` LOC functions) surfaced **`4` exact structural clone groups** and **`9` cross-file near-clone pairs (`Jaccard 0.92–1.00`)**:

| Cluster | Similarity | Locations | Impact & Observation |
| --- | --- | --- | --- |
| **Triplicated Save Orchestrators** | `J = 0.92–1.00` (+ exact 2-way `_confirm_stale_overwrite`) | `pypost/ui/request_save_orchestrator.py` (`226` LOC), `pypost/ui/websocket_save_orchestrator.py` (`216` LOC), `pypost/ui/mcp_client_save_orchestrator.py` (`223` LOC) — **`665` combined LOC** | Despite sharing generic `SaveResult[T]` and `StaleCheckContext[T]` (`PYPOST-1241`), `_save_overwrite`, `save_as_*`, `_save_new`, and `_confirm_stale_overwrite` were copy-pasted across all 3 protocol orchestrators (`F-P2-003`). |
| **Duplicated Tab Close & Rename Helpers** | Exact (`88` AST nodes) | `pypost/ui/presenters/tabs_presenter_ws_close.py:29` (`rename_websocket_tabs`, `103` LOC file) ↔ `pypost/ui/presenters/tabs_presenter_mcp_close.py:27` (`rename_mcp_client_tabs`, `92` LOC file) | Parallel tab-rename and deleted-profile close-prompt routines parameterized only by tab class and prompt function (`F-P2-003`). |
| **Triplicated Save-Shortcut Setup** | Exact (`81` AST nodes, 3x `19` LOC) | `pypost/ui/widgets/mcp_client/mcp_client_tab.py:138`, `pypost/ui/widgets/request_editor.py:453`, `pypost/ui/widgets/websocket/websocket_tab.py:160` | Identical Ctrl+S / Ctrl+Shift+S `QShortcut` wiring copied verbatim across all 3 protocol tab editors (`F-P2-003`). |
| **Residual Fold-Scanner Loops** | Structural pattern (non-identical grammars) | `pypost/ui/widgets/fold/json_structure_scanner.py:68` (`116` LOC, `CC=27`), `xml_structure_scanner.py:18` (`92` LOC, `CC=30`), `yaml_structure_scanner.py:52` (`22` LOC) | `scan_utils.py` (`36` LOC, `PYPOST-732`) deduplicated line-offset/region helpers across all 3 scanners, but JSON and XML `_scan_regions` retain dense, parallel loop/stack state machines (`F-P2-003`). |
| **Agent `ui_fill` Facade Forwarding** | Exact (`23` AST nodes) | `pypost/agent/lifecycle.py:314` ↔ `pypost/agent/ui_drive.py:71` | Intentional thin session-to-driver facade delegation (acceptable; not flagged). |

### 5.2 Dead, Unreachable & Unreferenced Code Inventory

- **Unreachable statements after `return`/`raise`/`break`/`continue`:** **`0`** across all `333` modules (positive control).
- **Orphan / unimported modules:** **`0`** modules whose stem is unreferenced outside itself (positive control).
- **Dormant legacy compatibility shims (`197` dead LOC — `F-P3-001`):**
  - `pypost/ui/widgets/mcp_server_headers_table.py:168–315`: `_LegacyVariableAutocompleteLineEdit` (**`148` LOC**, **`0` callers** across `pypost/`, `tests/`, `scripts/`).
  - `pypost/ui/widgets/mcp_server_headers_table.py:318–366`: `_LegacyVariableAutocompleteDelegate` (**`49` LOC**, **`0` callers** across `pypost/`, `tests/`, `scripts/`).
  - Together, these two unused legacy classes constitute **`197 / 579` LOC (`34.0%`)** of `mcp_server_headers_table.py` (directly depressing its `58%` coverage reported in `PYPOST-1615`).
- **Verified unreferenced helper symbols (`11` symbols across `11` modules — `F-P3-001`):** After manually filtering out `4` Pydantic `@field_validator`/`@model_validator` hooks (`CollectionVariable._validate_help_text`, `LibraryConnectionRecord._remap_legacy_or_alias_fields`, `LibraryConnectionRecord._stable_id_must_not_be_empty`, `RetryPolicy._remap_aliases`) and `2` typing `Protocol` interfaces (`MCPServerRunnerProtocol`, `VariableNameProvider`), **`11`** genuinely unreferenced definitions remain:
  - Top-level (`5`): `SeedInjectionSummary` (`pypost/agent/seed_loader.py:33`), `_count_nodes` (`pypost/agent/ui_snapshot.py:94`), `format_collection_import_progress` (`pypost/core/collection_messages.py:86`), `reset_session_slots` (`pypost/core/websocket_session_policy.py:252`), `is_mcp_client_draft_dirty` (`pypost/ui/presenters/tab_dirty.py:117`).
  - Private methods (`6`): `FunctionExpressionResolver._extract_single_argument` (`pypost/core/function_expression_resolver.py:325`), `EnvKeySource._key_from_material` (`pypost/core/key_sources/env.py:64`), `MCPServerRegistry._detect_address_family` (`pypost/core/mcp_server_registry.py:1400`), `TemplateService._is_failed_to_int_expression` (`pypost/core/template_service.py:139`), `_McpServerEditor._parse_headers` (`pypost/ui/dialogs/mcp_servers_dialog.py:1337`), `SettingsDialog._encryption_settings_from_form` (`pypost/ui/dialogs/settings_dialog.py:206`).
- **Deprecated schema fields (intentional):** `LibraryManifest.variables` and `LibraryManifest.presets` (`pypost/models/library_manifest.py:85–91`, `pypost/core/library_manifest.py:94–111`) emit structured deprecation warnings for backward compatibility (verified intentional; not flagged).

### 5.3 `# noqa` Suppression Audit

Only **`13` `# noqa`** comments exist across all `333` `pypost/` modules (`0` bare `# noqa`):

- `4` `# noqa: F401` in `pypost/ui/dialogs/settings_dialog.py:16,29,43,49` — documented public/test compatibility re-exports.
- `9` `# noqa: BLE001` (`pypost/agent/ui_wait.py:97`, `pypost/core/bundled_resources.py:37,65,82`, `pypost/core/library_collection_import.py:211,272,371`, `pypost/core/predefined_library.py:79`, `pypost/core/storage.py:307`) — each has an inline rationale justifying an intentional broad catch, though `flake8` does not execute ruff's `BLE001` rule (`F-P3-002`).

---

## 6. Phase 4 — Exception-Handling Consistency Audit

Evaluated all **`490`** `except` handlers across `pypost/` against the 3 documented patterns and layer rules in [doc/dev/maintainability_audit.md](../../doc/dev/maintainability_audit.md).

### 6.1 Exception Breadth by Layer

| Package | Bare `except:` | `BaseException` | `except Exception` | Specific Typed | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| `pypost/models/` | 0 | 0 | 0 | 1 | 1 |
| `pypost/core/` (non-qt, non-key_sources) | 0 | 1 | 97 | 159 | 257 |
| `pypost/core/key_sources/` | 0 | 0 | 2 | 9 | 11 |
| `pypost/core/qt/` | 0 | 0 | 18 | 7 | 25 |
| `pypost/ui/` | 0 | 0 | 77 | 72 | 149 |
| `pypost/agent/` | 0 | 3 | 9 | 30 | 42 |
| `pypost/fixtures/` | 0 | 0 | 1 | 2 | 3 |
| Root (`pypost/*.py`) | 0 | 0 | 0 | 2 | 2 |
| **Total** | **0** | **4** | **204** | **282** | **490** |

**Density delta vs `PYPOST-687`:** Bare `except:` remains **`0`** (positive control). However, `except Exception` surged from **`29` (`1.77 / kLOC`)** to **`204` (`2.91 / kLOC`, +64% density)**, plus `4` `except BaseException` (`208` broad catches total). While `PYPOST-733` successfully cleaned the original persistence hotspots (`storage.py`: `7 -> 1`, `request_manager.py`: `9 -> 0`, `alert_manager.py`: `4 -> 0`), post-`PYPOST-687` subsystems reintroduced heavy broad-catch concentration: `mcp_process_supervisor.py` (`20`), `library_presenter.py` (`17`), `mcp_persistence_transaction.py` (`13`), `mcp_server_registry.py` (`12`), `http_transport_abort.py` (`7`), `agent/lifecycle.py` (`6`), and `mcp_worker_process.py` (`6`).

### 6.2 Handler-Action Classification (`208` Broad Handlers)

| Action Category | Count | Share | Policy Alignment Assessment |
| --- | ---: | ---: | --- |
| Log `warning`/`debug` (Pattern 1) | 48 | 23.1% | Mostly compliant graceful degradation / optional probes. |
| Re-raise / translate to typed error | 40 | 19.2% | Compliant domain error translation (`ExecutionError`, `McpPersistenceError`, etc.). |
| `logger.exception` (full traceback) | 22 | 10.6% | Compliant with `maintainability_audit.md` last-resort policy. |
| `logger.error(..., exc_info=True)` | 13 | 6.3% | Compliant traceback preservation (12 in workers/registry/history, 1 in dialog). |
| **`logger.error` WITHOUT `exc_info=True`** | **22** | **10.6%** | **Traceback loss on unexpected broad catches** (`config_manager.py` L43,53,100; `history_manager.py` L302; `library_manager_service.py` L400; `mcp_process_supervisor.py` L1130,1171; `mcp_server_registry.py` L656; `mcp_worker_process.py` L280; `daemon_runtime.py` L156,201,207; `request_service.py` L327; `websocket_sequence_runner.py` L227,255; `collection_tree_actions.py` L288,337; `collections_presenter_creation.py` L47; `tabs_presenter.py` L1078; `fold_worker.py` L101; `composer.py` L350; `presets_panel.py` L522) (`F-P2-004`). |
| Silent `pass` / return default | 34 | 16.3% | Majority are safe teardown/probe/rollback guards (`__del__`, `terminate`/`kill` cleanup, `mcp_server_controller.py:442` before raising `McpPersistenceError`), but several use broad `Exception` where narrow typed catches (`OSError`, `ValueError`, `RuntimeError`) are required by Pattern 3 (`library_presenter.py:531,1465`, `mcp_process_supervisor.py` x7, `websocket_transport.py:124,131`). |
| State/diagnostic fallback (no log) | 24 | 11.5% | Mostly structured per-row diagnostics (`library_collection_import.py`, `mcp_persistence_transaction.py`, `http_sse.py`), plus `library_connection_store.py:48` (unlogged diagnostic list — `F-P3-003`). |
| Dialog without logging | 4 | 1.9% | UI error dialogs without `logger.error`/`logger.exception` (`F-P2-004`). |
| **Emit worker failure signal with NO logging** | **1** | **0.5%** | **`pypost/core/qt/library_operation_worker.py:61–65`** catches `Exception` and emits `operation_failed` without logging — directly violating the `core/qt/` layer rule (`F-P2-004`). |

*(Sum verification: `48 + 40 + 22 + 13 + 22 + 34 + 24 + 4 + 1 = 208` exact!)*

### 6.3 Layer Policy & User-Dialog Centralization (`QMessageBox`)

- **`pypost/models/`:** **`0`** `except Exception`, **`0`** logging, **`0`** Qt dialogs — 100% compliant.
- **`pypost/core/`:** **`0`** Qt dialogs — 100% compliant.
- **UI `QMessageBox` centralization (`80` total direct call sites across `4` files):**
  - `pypost/ui/collection_item_dialogs.py`: `53` (canonical helper hub — compliant).
  - **`pypost/ui/dialogs/library_dialogs.py`: `24` direct `QMessageBox` calls (`30.0%` of all sites)** — bypasses `collection_item_dialogs.py` centralization (`F-P2-004`).
  - `pypost/ui/dialogs/mcp_servers_dialog.py`: `2` direct calls; `pypost/ui/widgets/environments/environment_variables_widget.py`: `1` direct call.

---

## 7. Phase 5 — Production Thread-Safety, Cooperative Cancellation & Qt Lifecycle Hygiene

### 7.1 Shared Mutable State & Lock Discipline (`165` `with *lock*:` Blocks in `23` Files)

While `ZombieThreadRegistry` (`12` lock blocks) exemplifies clean snapshot-then-act locking (copying entries under `self._lock`, then joining and logging outside the lock), three high-concurrency components violate lock discipline (`F-P1-002`):

1. **`McpProcessSupervisor._monitor_loop()` (`pypost/core/mcp_process_supervisor.py:752,928–935,961–968`):** Holds `self._lock` while executing `proc_to_kill.terminate()`, `proc_to_kill.join(timeout=0.2)`, `proc_to_kill.kill()`, and `proc_to_kill.join(timeout=0.2)` — blocking up to **`400ms` per OOM or heartbeat-timed-out worker** while holding the supervisor's global state lock (in contrast to `readers_to_stop` at `L937`, which is properly deferred outside the lock).
2. **`MCPServerRegistry` (`pypost/core/mcp_server_registry.py:1278–1287,1319–1355,1423–1487`):** Holds `self._reconfiguration_lock` (`RLock`) across synchronous server stop/start (`pending.previous_manager.stop_server()`, `previous.stop()`, `candidate.start(spec)`) AND Qt `self.reconfiguration_finished.emit(...)` calls — stalling concurrent operations and creating cross-thread lock-ordering deadlock risk if a slot re-enters registry state from another thread.
3. **`EnvPresenter` & `EnvironmentStorageGateway` (`pypost/ui/presenters/env_presenter.py:237–284,314–342`; `env_presenter_lifecycle.py:95–133`; `environment_storage_gateway.py:269–282`):** `EnvPresenter` performs synchronous storage I/O (`load_environments`/`save_environments`) and emits `environments_loaded`, `environment_updated`, and `environment_update_disposition` inside `with self._lifecycle_lock:`, while `EnvironmentStorageGateway._on_worker_finished()` holds `self._lifecycle_lock` across `finished.wait(100)`.

### 7.2 `14`-Worker `QThread` Compliance Matrix (Cancellation, Joins, `ZombieThreadRegistry` & Disposal)

| # | `QThread` Subclass | Cancellation Mechanism | Caller(s) | Join / Timeout Strategy | `ZombieThreadRegistry`? | `deleteLater()` & Lifecycle Verdict |
| ---: | --- | --- | --- | --- | --- | --- |
| 1 | `LibraryOperationWorker` (`core/qt/library_operation_worker.py:19`) | `CancellationToken` + `isInterruptionRequested` | `library_presenter.py`, `collection_import_actions.py`, `mcp_library_source_picker.py` | `adaptive_thread_join` in `library_presenter`; raw `wait(join_ms)` in `collection_import_actions`; **none** in `mcp_library_source_picker` | Partial (1 of 3 callers) | **Hazard (`F-P1-001`):** `LibraryMcpSourcePicker._cancel_worker()` (`L116–119`) never connects `deleteLater` and drops `self._worker = None` while running. |
| 2 | `CollectionFetchWorker` (`ui/workers/collection_fetch_worker.py:18`) | `CancellationToken` + `isInterruptionRequested` | `import_collection_variables_dialog.py` | `adaptive_thread_join` (`L350`) | **Yes** | Compliant (`adaptive_thread_join` + CTS). |
| 3 | `ManifestDiscoveryWorker` (`ui/workers/manifest_discovery_worker.py:18`) | `CancellationToken` + `isInterruptionRequested` | `import_collection_variables_dialog.py` | `adaptive_thread_join` (`L350`) | **Yes** | Compliant (`adaptive_thread_join` + CTS). |
| 4 | `CollectionImportParseWorker` (`core/qt/collection_import_parse_worker.py:38`) | `isInterruptionRequested` | `collection_import_actions.py` | Raw `worker.wait(join_ms)` (`L236,670`) | No (`F-P1-004`) | Disconnects + `deleteLater`, but bypasses `ZombieThreadRegistry` on timeout. |
| 5 | `RequestWorker` (`core/qt/worker.py:23`) | `threading.Event` (`_stop_event`) + HTTP transport abort | `tabs_presenter.py` | Bounded polling `worker.wait(min(remaining_ms, 10))` (`tabs_presenter_lifecycle.py:242`) | No (`F-P1-004`) | `worker.finished.connect(worker.deleteLater)` (`L889`), but bypasses `ZombieThreadRegistry` on timeout. |
| 6 | `FoldScanWorker` (`ui/widgets/fold/fold_worker.py:21`) | `isInterruptionRequested` | `fold_controller.py` | Raw `wait(500)` (`L288`), `__del__` `wait(1000)` (`L132`) | No (`F-P1-004`) | `worker.finished.connect(worker.deleteLater)` (`L216`), no zombie handoff. |
| 7 | `ResponseMaskWorker` (`ui/widgets/response_mask_worker.py:19`) | `isInterruptionRequested` | `response_view.py` | `__del__` `wait(1000)` (`L139`) | No (`F-P1-004`) | `worker.finished.connect(worker.deleteLater)` (`L437`), no zombie handoff. |
| 8 | `CollectionStorageWorker` (`core/qt/collection_storage_worker.py:12`) | **None** | `collection_storage_gateway.py` | Raw `finished.wait(100)` (`L59`) | No (`F-P1-004`) | `deleteLater` on `finished`, logs timeout warning without zombie handoff. |
| 9 | `EnvironmentStorageWorker` (`core/qt/environment_storage_worker.py:14`) | **None** | `environment_storage_gateway.py` | Raw `wait(10)` (`L91`), `finished.wait(100)` (`L275`) | No (`F-P1-004`) | `deleteLater` on `finished`, logs timeout warning without zombie handoff. |
| 10 | `WebSocketStreamExportWorker` (`core/qt/websocket_stream_export_worker.py:23`) | **None** | `stream_view.py` | Non-blocking `wait(0)` + orphan holder (`L109–124,1063`) | No (custom orphan holder) | Safe disposal via `abandon_export_for_shutdown`, but non-cancellable mid-export. |
| 11 | `WebSocketProbeRunner` (`core/qt/websocket_probe_runner.py:184`) | **None** (deadline timer) | `websocket_mcp_tools.py` | `runner.wait(1000)` + `processEvents()` (`L263`) | No (`F-P1-004`) | Bounded by deadline timer; Qt event-loop coupling tracked in `PYPOST-1621`. |
| 12 | `EncryptionMigrationWorker` (`core/qt/encryption_migration_worker.py:18`) | **None** | `encryption_migration_section.py` | Raw `finished.wait(100)` (`L223`); **none on dialog close** | No (`F-P1-004`) | **Hazard (`F-P1-001`):** `SettingsDialog.cleanup()` (`L254–260`) leaves running worker + closure lambda connected against closed dialog. |
| 13 | `McpClientOutboundWorker` (`ui/presenters/mcp_client_worker.py:19`) | **None** | `mcp_client_presenter.py` | **None** (`_drop_worker` `L624–637`) | No (`F-P1-001`, `F-P1-004`) | **Hazard (`F-P1-001`):** Drops `self._worker = None` while `isRunning()` with no strong ref, cancellation, or join (risks `QThread: Destroyed while thread is still running`). |
| 14 | `PasteJsonFormatWorker` (`ui/widgets/paste_json_worker.py:14`) | **None** (`requestInterruption()` ignored!) | `code_editor.py` | **None** (`L345–369`) | No (`F-P1-001`, `F-P1-004`) | **Hazard (`F-P1-001`):** `CodeEditor` calls `requestInterruption()` that `run()` never checks, overwrites `self._paste_json_worker` without retaining old thread, and has no close/teardown hook. |

**Background `threading.Thread` & `ZombieThreadRegistry` posture:**

- **Positive controls:** `0` bare 0-argument `.wait()`/`.join()` calls in `pypost/`; `get_zombie_thread_registry().shutdown(timeout=2.0)` is wired cleanly into desktop exit (`pypost/main.py:196`), daemon exit (`pypost/daemon.py:70`), and `atexit` (`zombie_thread_registry.py:330`).
- **Adoption gap (`F-P1-004`):** Only **`4`** call sites across `pypost/` invoke `adaptive_thread_join` (`core/qt/mcp_server.py:217`, `zombie_thread_registry.py:229`, `import_collection_variables_dialog.py:350`, `library_presenter.py:1054`). All remaining `threading.Thread` workers (`HistoryManager` load/save threads, `McpProcessSupervisor` monitor/reader threads, `MetricsServer`, `AgentUiHttpServer`, `AttachIpc`) and `11` of `14` `QThread` callers use raw bounded `.join()`/`.wait()` without handing timed-out threads to `ZombieThreadRegistry`.

### 7.3 Uniform `TeardownResult` Compliance & `TD-1256-04` Verification

All `7` documented lifecycle owners (`MainWindow`, `TabsPresenter`, `HistoryPanel`, `HistoryManager`, `CollectionsPresenter`, `EnvPresenter`, `EnvironmentStorageGateway`) implement idempotent `teardown(timeout_ms=...) -> TeardownResult` with correlated `lifecycle_teardown_started` / `lifecycle_teardown_completed` logs and `MainWindow` budget-sharing (`tabs -> history_panel -> history_manager -> collections -> env`).

- **Confirmed open caveat (`TD-1256-04`, `F-P1-004`):** `HistoryPanel._apply_filter()` (`pypost/ui/widgets/history_panel.py:194–211`) and `HistoryPanel._on_selection_changed()` (`L213–227`) still lack `if self._teardown_started: return` guards, whereas `refresh()`, `_on_load_into_editor()`, `_on_clear_history()`, `_on_context_menu()`, and `_copy_as_curl()` all enforce the fence.

### 7.4 Qt `Signal`, `QTimer` & `.disconnect()` Lifecycle Hygiene

- **Native signal shadowing:** **`0`** signals named `finished` or `destroyed` across all `161` `Signal(...)` declarations (`14 / 14` `QThread` subclasses clean — positive control).
- **`Signal(object)` breadth (`F-P2-005`):** **`55 / 161` (`34.2%`)** of all Qt signals declare untyped `object` payloads. Many carry a single concrete runtime model class (`RequestData`, `WebSocketConnection`, `McpClientConnection`, `MigrationReport`, `Environment`, `ExecutionError`) — e.g. `CollectionsPresenter.open_*_in_tab` (`6` signals), `WebSocketPresenter.connection_saved`, `EncryptionMigrationWorker.succeeded`, `LibraryPresenter` (`8` signals) — weakening the concrete-payload contract in `doc/dev/static_type_checking.md`.
- **`QTimer` & `QTimer.singleShot` hygiene (`16` `QTimer()` + `6` `QTimer.singleShot()`):**
  - `13 / 16` `QTimer()` instances are properly parented (`QTimer(self)` or `QTimer(editor)`); the `3` unparented instances (`websocket_probe_runner.py:252`, `daemon.py:60`, `stream_view.py:1094`) are function-local timers bounded by explicit `try/finally: timer.stop()` or process-main scope (verified safe).
  - **`ValidationController` (`pypost/ui/widgets/validate/validation_controller.py:37`):** `self._validate_timer = QTimer(editor)` has **`0` `.stop()` calls** anywhere in the module (relies purely on `editor` destruction; lacks explicit teardown stop — `F-P1-004`).
  - **`MainWindow` (`pypost/ui/main_window.py:462`):** `QTimer.singleShot(0, lambda: self.apply_settings(self.settings))` omits the `self` receiver context argument (contrast with `stream_view.py:1071`, which properly uses `QTimer.singleShot(..., self, lambda: ...)` so Qt cancels the callback if `self` is destroyed first — `F-P1-004`).
- **Sparse `.disconnect()` discipline (`F-P2-005`):** Only **`19`** Qt signal `.disconnect()` calls exist across **`6`** files (`collection_import_actions.py`, `stream_view.py`, `main_window.py`, `mcp_client_presenter.py`, `tabs_presenter_ws_export_teardown.py`, `collection_variables_table_view.py`), leaving most short-lived dialogs and tab presenters dependent on implicit Qt C++ `QObject` destruction rather than explicit teardown disconnection.

---

## 8. Phase 6 — `PYPOST-687` Baseline Delta Reconciliation

### 8.1 Quantitative Scale & Quality Delta (`2026-06-12` vs `2026-12-06`)

| Metric | `PYPOST-687` (`2026-06-12`) | `PYPOST-1616` (`2026-12-06`) | Delta | 6-State Rubric |
| --- | ---: | ---: | --- | --- |
| `pypost/` Python modules | 141 | 333 | +192 (+136%) | *Scale context* |
| `pypost/` physical LOC | ~16,425 | 70,191 | +53,766 (+327%) | *Scale context* |
| `make lint` (`pypost/` flake8) | FAIL (4 errors) | **PASS (0 errors)** | -4 errors | **Resolved** |
| `make check-baseline-metrics` | FAIL (3 violations) | **PASS (0 violations)** | -3 violations (`15/18` `<10%` headroom) | **Resolved** |
| `mypy` baseline (`make typecheck`) | Not configured | **PASS (`175` frozen errors, `0` models)** | Ratcheted `218 -> 175` | **New** |
| `test-lint-baseline.json` | Not configured | **`408` frozen occurrences (`104` files)** | Local gate only | **New** |
| `from __future__ import annotations` | 23 / 141 (16.3%) | **320 / 333 (96.1%)** | +79.8 pp (`2` core files left) | **Partially Resolved** |
| Functions `>= 50` LOC / `>= 80` LOC | 29 / 12 | **198 / 84** | +169 / +72 (rate per kLOC: `0.73 -> 1.20` for `>= 80`) | **Regressed** |
| Bare `except:` | 0 | **0** | Unchanged | **Resolved** |
| `except Exception` total (per kLOC) | 29 (`1.77 / kLOC`) | **204 (`2.91 / kLOC`)** | +175 (**+64% density**) | **Regressed** |
| `QThread` cancellation / Qt lifecycle | Not audited | **`3/14` CTS, `4` adaptive joins, `0` shadows** | New pillar | **New** |

### 8.2 Per-Recommendation Reconciliation (`R-P1-001`–`R-P3-004` / `PYPOST-728`–`PYPOST-740`)

Each of the `13` `PYPOST-687` recommendations is assigned **exactly one** state from the six-state rubric (`Resolved`, `Partially Resolved`, `Persistent`, `Regressed`, `New`, `Retired / Superseded`):

| `PYPOST-687` ID | Jira | Prior Recommendation | Current Verified Evidence | Delta State |
| --- | --- | --- | --- | --- |
| `R-P1-001` | `PYPOST-728` | Resolve SOLID cap violations (`main_window`, `template_service`) | `make check-baseline-metrics` exits `0`; `mcp_server_controller.py` extracted; caps refreshed (`main_window` `462/477`, `MainWindow` `414/426`, `template_service` `264/265`). | **Resolved** |
| `R-P1-002` | `PYPOST-729` | Fix 4 flake8 violations so `make lint` passes | `make lint` exits `0` with `0` `flake8` errors across all `333` `pypost/` modules. | **Resolved** |
| `R-P2-001` | `PYPOST-730` | Decompose `encryption_migration._rewrite_environments` (`225` LOC) | Split into `_rewrite_early_skip` (`52`), `_rewrite_inventory_failure` (`36`), `_rewrite_decrypt_failure` (`27`), `_rewrite_dry_run` (`37`), `_rewrite_save` (`41`), and `_rewrite_environments` (`81` LOC). | **Resolved** |
| `R-P2-002` | `PYPOST-731` | Split or cap `tabs_presenter.py` (`715` LOC) | `11` `tabs_presenter_*.py` collaborator modules extracted (`1,616` LOC), yet `tabs_presenter.py` itself grew to `1,080` LOC (cap raised `785 -> 1,165`, `7.3%` headroom; `82` methods). | **Partially Resolved** |
| `R-P2-003` | `PYPOST-732` | Extract shared utilities from JSON/XML/YAML fold scanners | `scan_utils.py` (`36` LOC) extracted and used by all 3 scanners (`yaml` now `76` LOC), yet `json_structure_scanner._scan_regions` (`116` LOC, `CC=27`) and `xml_structure_scanner._scan_regions` (`92` LOC, `CC=30`) remain dense. | **Partially Resolved** |
| `R-P2-004` | `PYPOST-733` | Narrow `except Exception` in persistence layers + `logger.exception` | Original targets cleaned (`storage.py` `7->1`, `request_manager.py` `9->0`, `alert_manager.py` `4->0`), yet post-`PYPOST-687` modules expanded `except Exception` to `204` (`2.91/kLOC`) with `22` traceback-dropping `logger.error` catches. | **Partially Resolved** |
| `R-P2-005` | `PYPOST-734` | Add mypy/pyright to dev toolchain | `make typecheck`, `mypy-baseline.json` v2 (`218 -> 175`), and `tests/test_mypy_baseline_live.py` live ratchet exist, yet `175` errors remain frozen, `agent/`/`main.py`/`daemon.py` are unmonitored, and `make typecheck` is not a standalone CI step. | **Partially Resolved** |
| `R-P2-006` | `PYPOST-735` | Add `metrics.py` and `mixins.py` to `FILE_CAPS` | `metrics.py` split & capped (`metrics.py` `63/70`, `metrics_tracking.py` `166/180`, `metrics_websocket.py` `40/45`); `mixins.py` capped (`396/411`). | **Resolved** |
| `R-P2-007` | `PYPOST-736` | Run `make lint` in CI | `.github/workflows/test.yml` (`L132–L136`) runs `flake8 pypost/` and doc linters, yet omits `lint-tests` instead of invoking `make lint` (cross-ref `PYPOST-1635`). | **Partially Resolved** |
| `R-P3-001` | `PYPOST-737` | Remove dead `error_prefix` / unused `MigrationReport` import | Both confirmed absent from `encryption_migration.py` and `core/qt/encryption_migration_worker.py`. | **Resolved** |
| `R-P3-002` | `PYPOST-738` | Expand `from __future__ import annotations` | Expanded `16.3% -> 96.1%` (`320 / 333`); `2` non-`__init__` scoped `core/` modules (`collection_creation.py`, `environment_creation.py`) plus `main.py` and `agent/e2e_dump_errors.py` still omit it. | **Partially Resolved** |
| `R-P3-003` | `PYPOST-739` | Document error-handling convention in dev docs | Patterns 1–3 and layer rules documented in `doc/dev/maintainability_audit.md` (`L80–L193`). | **Resolved** |
| `R-P3-004` | `PYPOST-740` | Rename or relocate `request_sync.py` | Renamed to `pypost/core/request_persisted_fields.py`; `request_sync.py` verified absent. | **Resolved** |

**Reconciliation Scorecard (`13` total):** **7 Resolved**, **6 Partially Resolved**, **0 Persistent**, **0 Regressed**, **0 Retired / Superseded**.

---

## 9. Phase 7 — Consolidated Prioritized Findings, Positive Controls & Acceptance Traceability

### 9.1 Verified Positive Controls

1. **Green mandatory static gates:** `make lint`, `make typecheck`, `make check-baseline-metrics`, and `make verify-ai-tasks` all pass with exit code `0`.
2. **Zero critical anti-patterns:** `0` bare `except:`, `0` unreachable statements, `0` orphan modules, `0` bare `# type: ignore`, `0` bare `# noqa`, `0` native `QThread.finished()`/`QObject.destroyed()` signal shadows, and `0` bare 0-arg `.wait()`/`.join()` calls in `pypost/`.
3. **Zero `mypy` errors in `pypost/models/`** and strong fail-closed multiset ratchet (`mypy-baseline.json` v2 ratcheted `218 -> 175`, guarded by `tests/test_mypy_baseline_live.py`).
4. **High type-annotation & future-import adoption:** `96.1%` (`320 / 333`) `from __future__ import annotations` and `94.3%` (`3,432 / 3,640`) full function annotation density, including `99.3%` in unmonitored `pypost/agent/`.
5. **Robust concurrency foundations where adopted:** `ZombieThreadRegistry` snapshot-then-act locking + exit hooks in `main.py`, `daemon.py`, and `atexit`; uniform `TeardownResult` composition across `7` lifecycle owners; `StreamExportSnapshot` immutable cross-thread handoff and `WebSocketStreamView` context-bound `QTimer.singleShot` + orphan-holder disposal.

### 9.2 Consolidated Prioritized Findings Summary (`12` Findings: `0 P0`, `4 P1`, `5 P2`, `3 P3`)

| ID | Severity | Phase | Capability Area | `PYPOST-687` Delta | Cross-Audit Note |
| --- | --- | --- | --- | --- | --- |
| `F-P1-001` | **P1 — High** | Phase 5 | `QThread` disposal & dialog-close lifecycles | New | Production code only (distinct from `PYPOST-1636` test crashes) |
| `F-P1-002` | **P1 — High** | Phase 5 | Lock discipline (process kills, sync I/O, Qt emits under locks) | New | Coordinates with `PYPOST-1621` (`MCPServerRegistry` Qt decoupling) |
| `F-P1-003` | **P1 — High** | Phase 2 | Extreme intra-function complexity (`CC >= 40`, `ND >= 5`, `>= 200` LOC) | Regressed | Complements `PYPOST-1626` (includes `variable_resolver.py`, `mcp_worker_process.py`) |
| `F-P1-004` | **P1 — High** | Phase 5 | Cooperative cancellation, `ZombieThreadRegistry` & `HistoryPanel` `TD-1256-04` | New | Production lifecycle only (distinct from `PYPOST-1641`/`PYPOST-1642`) |
| `F-P2-001` | **P2 — Medium** | Phase 1 | `175`-error `mypy-baseline.json` debt & `6` `tabs_presenter.py` `return None` ignores | Partially Resolved | Complements `PYPOST-1626` (`MYPY_PATHS` expansion) & `PYPOST-1635` (CI gate) |
| `F-P2-002` | **P2 — Medium** | Phase 2 | Exhausted `FILE_CAPS` headroom (`3` at `0%`) & `29` uncapped `>= 500` LOC modules | Partially Resolved | Complements `PYPOST-1626`, `PYPOST-1554`, `PYPOST-1475` |
| `F-P2-003` | **P2 — Medium** | Phase 3 | Structural duplication (save orchestrators, close/rename, shortcuts, fold loops) | Partially Resolved | Intra-UI maintainability; no overlap with `PYPOST-1613`/`PYPOST-1615` |
| `F-P2-004` | **P2 — Medium** | Phase 4 | Broad `except Exception` surge (`204`), `22` traceback-dropping `logger.error`, silent worker & `24` direct `QMessageBox` | Regressed | Coordinates with `PYPOST-1617` (observability) & `PYPOST-1623` (dialog MVP) |
| `F-P2-005` | **P2 — Medium** | Phase 5 | Untyped `Signal(object)` breadth (`55 / 161`) & sparse `.disconnect()` discipline | New | Production Qt contracts; no overlap with `PYPOST-1615` |
| `F-P3-001` | **P3 — Low** | Phase 3 | `197` dead LOC legacy shims (`mcp_server_headers_table.py`) & `11` unused helpers | New | Coordinates with `PYPOST-1643` (`mcp_server_headers_table.py` coverage) |
| `F-P3-002` | **P3 — Low** | Phase 1 | Static-analysis doc/convention drift (`180` vs `175`, `2` core `__future__`, `# noqa: BLE001`) | Partially Resolved | Cross-refs `PYPOST-1635` & `PYPOST-1645` (`test-lint-baseline.json`) |
| `F-P3-003` | **P3 — Low** | Phases 2–4 | Legacy `mixins.py` naming & unlogged `LibraryConnectionStore.load` fallback | Persistent | Coordinates with `F-P2-001` (`mixins.py` typing) |

### 9.3 Detailed Finding Cards

#### `F-P1-001` — Unsafe `QThread` Wrapper Disposal & Dialog-Close Races (`McpClientPresenter`, `CodeEditor`, `LibraryMcpSourcePicker`, `EncryptionMigrationSection`)

- **Severity:** P1 — High
- **Capability Area:** Production UI/worker lifecycle & concurrency (`FR-6`, `AC-5`)
- **Locations:** `pypost/ui/presenters/mcp_client_presenter.py:624–637`, `pypost/ui/widgets/code_editor.py:344–369` + `pypost/ui/widgets/paste_json_worker.py:35–57`, `pypost/ui/mcp_library_source_picker.py:55–91,116–119`, `pypost/ui/dialogs/settings_dialog.py:247–261` + `pypost/ui/widgets/settings/encryption_migration_section.py:181–231`
- **Impact:** Dropping Python references to running `QThread` wrappers (`McpClientOutboundWorker`, `PasteJsonFormatWorker`, `LibraryOperationWorker` in `LibraryMcpSourcePicker`) without joining or retaining them risks fatal `QThread: Destroyed while thread is still running` aborts; closing `SettingsDialog` mid-migration leaves `EncryptionMigrationWorker` connected via closure lambda to a closed/destroying dialog.
- **`PYPOST-687` Delta:** New
- **Cross-Audit Notes:** Production runtime lifecycle defect — distinct from test-harness widget disposal in `PYPOST-1636`/`PYPOST-1642` and worker placement in `PYPOST-1623`.
- **High-Level Remediation Direction:** Add `isInterruptionRequested()`/`CancellationToken` checks to `PasteJsonFormatWorker` and `McpClientOutboundWorker`; retain running `QThread` instances until `finished` or hand off via `adaptive_thread_join(..., track_on_timeout=True)` to `ZombieThreadRegistry`; connect `worker.finished.connect(worker.deleteLater)` in `LibraryMcpSourcePicker`; add close/cleanup fencing and disconnect for `EncryptionMigrationSection.migration_worker` in `SettingsDialog.cleanup()`.

#### `F-P1-002` — Blocking Process Teardown, Sync I/O & Qt Signal Emissions Held Inside Locks

- **Severity:** P1 — High
- **Capability Area:** Production thread-safety & lock discipline (`FR-6`, `AC-5`)
- **Locations:** `pypost/core/mcp_process_supervisor.py:752,928–935,961–968`, `pypost/core/mcp_server_registry.py:1278–1287,1319–1355,1423–1487`, `pypost/ui/presenters/env_presenter.py:237–284,314–342`, `pypost/ui/presenters/env_presenter_lifecycle.py:95–133`, `pypost/core/qt/environment_storage_gateway.py:269–282`
- **Impact:** Holding `McpProcessSupervisor._lock` across up to `400ms` of `terminate()`/`join()`/`kill()` stalls supervisor health checks and controls; holding `MCPServerRegistry._reconfiguration_lock` across synchronous server stop/start and `reconfiguration_finished.emit(...)` and holding `EnvPresenter._lifecycle_lock` across sync storage I/O and Qt signal emits creates lock-ordering deadlock and UI-responsiveness hazards.
- **`PYPOST-687` Delta:** New
- **Cross-Audit Notes:** Coordinates with `PYPOST-1621` (decoupling `MCPServerRegistry` from Qt signals).
- **High-Level Remediation Direction:** Apply `ZombieThreadRegistry`'s snapshot-then-act pattern: mutate state and collect processes/events/callbacks under the lock, release the lock, then execute process kills/joins, storage I/O, and Qt signal emissions outside the critical section.

#### `F-P1-003` — Extreme Intra-Function Complexity & Nesting Concentration (`CC >= 40`, `ND >= 5`, `LOC >= 200`)

- **Severity:** P1 — High
- **Capability Area:** Core & UI intra-module maintainability (`FR-3`, `AC-3`)
- **Locations:** `pypost/core/variable_resolver.py:43` (`LibraryVariableResolver.resolve`: `CC=79`, `267` LOC, `ND=5`), `pypost/core/mcp_process_supervisor.py:743` (`_monitor_loop`: `340` LOC, `CC=65`, `ND=10`), `pypost/core/mcp_worker_process.py:149` (`worker_main`: `209` LOC, `CC=45`, `ND=5`), `pypost/ui/dialogs/mcp_servers_dialog.py:458` (`_McpServerEditor.__init__`: `229` LOC, `CC=43`, `16` params), `pypost/core/mcp_server_registry.py:720` (`reconcile_references`: `169` LOC, `CC=40`), plus `pypost/core/qt/websocket_transport.py:88` (`_on_ssl_errors`: `ND=6`, `CC=19`)
- **Impact:** Concentrates critical variable resolution, worker supervision, IPC event loops, and multi-server configuration in monolithic control-flow blocks with very high branch/nesting counts (`84` functions `>= 80` LOC vs `12` in `PYPOST-687`; `32` functions `CC >= 20`), increasing regression and code-review risk.
- **`PYPOST-687` Delta:** Regressed (`>= 80` LOC rate rose from `0.73` to `1.20` per kLOC)
- **Cross-Audit Notes:** Complements `PYPOST-1626` (which splits `>1,000` LOC files); specifically covers intra-function control-flow refactoring in modules outside `PYPOST-1626` (`variable_resolver.py`, `mcp_worker_process.py`, `websocket_transport.py`).
- **High-Level Remediation Direction:** Extract single-responsibility phase helpers (e.g., separate OOM check, heartbeat watchdog, restart scheduling, and exit reaping out of `_monitor_loop`; split source-layer resolution helpers in `LibraryVariableResolver.resolve` and dispatch handlers in `worker_main`) targeting `CC < 15` and `ND <= 3`.

#### `F-P1-004` — Incomplete Cooperative Cancellation & `ZombieThreadRegistry` Adoption + Open `HistoryPanel` Teardown Gap (`TD-1256-04`)

- **Severity:** P1 — High
- **Capability Area:** Cooperative cancellation, bounded teardown & timer hygiene (`FR-6`, `AC-5`)
- **Locations:** `pypost/core/history_manager.py:383–386`, `pypost/core/qt/environment_storage_gateway.py:275`, `pypost/core/qt/collection_storage_gateway.py:59`, `pypost/ui/presenters/collection_import_actions.py:236,273`, `pypost/ui/presenters/tabs_presenter_lifecycle.py:242`, `pypost/ui/widgets/fold/fold_controller.py:288`, `pypost/core/metrics_server.py:414`, `pypost/ui/widgets/history_panel.py:194–227`, `pypost/ui/main_window.py:462`, `pypost/ui/widgets/validate/validation_controller.py:37`
- **Impact:** Only `4` call sites use `adaptive_thread_join` and `3 / 14` `QThread`s adopt `CancellationToken`, so timed-out threads across history, storage gateways, request tabs, import actions, and metrics bypass `ZombieThreadRegistry` exit reaping; `HistoryPanel._apply_filter()` and `_on_selection_changed()` remain unfenced after teardown (`TD-1256-04`); `MainWindow`'s unguarded `QTimer.singleShot(0, lambda: ...)` and `ValidationController._validate_timer` lack disposal guards.
- **`PYPOST-687` Delta:** New
- **Cross-Audit Notes:** Production concurrency/teardown scope; distinct from `PYPOST-1641` (`QThread` coverage tracing) and `PYPOST-1642` (test widget disposal).
- **High-Level Remediation Direction:** Route timed-out teardown joins through `adaptive_thread_join(..., track_on_timeout=True)` (or register lingering threads explicitly in `ZombieThreadRegistry`); add `if self._teardown_started: return` guards to `HistoryPanel._apply_filter()` and `_on_selection_changed()` (closing `TD-1256-04`); bind `self` context to `MainWindow`'s `QTimer.singleShot` and add explicit `stop()` cleanup to `ValidationController`.

#### `F-P2-001` — Concentrated `mypy-baseline.json` Debt (`175` Errors) & Masked Non-Optional Return Types in `tabs_presenter.py`

- **Severity:** P2 — Medium
- **Capability Area:** Static typing & type safety (`FR-2`, `AC-2`)
- **Locations:** `mypy-baseline.json` (`175` errors across `35` files: `pypost/core/` `23`, `pypost/ui/` `152`), `pypost/ui/presenters/tabs_presenter.py:261,282,287,299,304,315`
- **Impact:** Frozen baseline conceals real type defects in `core/` (`script_executor.py`, `mcp_client_service.py`, `template_service_render.py`, `sensitive_data_masking_policy.py`) and `152` UI diagnostics concentrated in PySide6 unscoped enums and two mixin classes (`mixins.py` `36`, `tabs_presenter_worker.py` `10`); `6` `# type: ignore[return-value]` comments in `tabs_presenter.py` hide nullable `None` returns during teardown.
- **`PYPOST-687` Delta:** Partially Resolved (`R-P2-005` established the ratchet; `175` errors remain)
- **Cross-Audit Notes:** Complements `PYPOST-1626` (`MYPY_PATHS` onboarding of `agent/`/`main.py`/`daemon.py`) and `PYPOST-1635` (CI gate parity).
- **High-Level Remediation Direction:** Execute 4 incremental burn-down batches ratcheting `mypy-baseline.json` toward `0` (`core/` `23` -> PySide6 scoped enums `~67` -> mixin `Protocol` self-typing `46` -> delegate overrides & remaining UI `~39`), and update the `6` `tabs_presenter.py` tab-opening signatures to explicit `| None` return types.

#### `F-P2-002` — Exhausted `FILE_CAPS` Headroom (`15 / 18` `< 10%`, `3` at `0%`) & Mid-Tier Uncapped Module Growth

- **Severity:** P2 — Medium
- **Capability Area:** Maintainability size-cap governance (`FR-3`, `AC-3`)
- **Locations:** `scripts/audit_baseline_metrics.py:29–108` (`collection_item_dispatch.py` `83/83`, `core/qt/worker.py` `180/180`, `collections_presenter.py` `535/535`, `template_service.py` `264/265`, `mcp_server_impl.py` `403/407`, `websocket_registry.py` `129/131`), plus `23` uncapped `500–999` LOC modules and `13` `>= 10`-parameter constructors/functions
- **Impact:** Zero-headroom caps trigger friction on single-line bug fixes, while `29 / 31` modules `>= 500` LOC evolve outside cap governance and constructor parameter lists (`16–19` params in `CollectionTreeActions`, `McpServersDialog`, `_McpServerEditor`, `CollectionImportActions`) complicate testing and wiring.
- **`PYPOST-687` Delta:** Partially Resolved (`R-P1-001`/`R-P2-006` resolved prior breaches, but headroom depleted and new modules grew uncapped)
- **Cross-Audit Notes:** Complements `PYPOST-1626` (`>1,000` LOC splits & `FILE_CAPS` expansion), `PYPOST-1554` (baseline snapshot refresh), and `PYPOST-1475` (dialog LOC inventory).
- **High-Level Remediation Direction:** Extract or recalibrate the `6` capped modules at `<= 1.5%` headroom alongside `PYPOST-1626`, add high-churn `500–999` LOC modules (`library_manager_panel.py`, `mcp_persistence_transaction.py`, `encryption_migration.py`, `collection_import_actions.py`, `request_editor.py`) to `FILE_CAPS`, and introduce parameter/dependency dataclasses for `>= 10`-parameter constructors.

#### `F-P2-003` — High-Similarity Structural Duplication (Save Orchestrators, Tab Close/Rename, Shortcuts & Fold Scanners)

- **Severity:** P2 — Medium
- **Capability Area:** Code reuse & change-surface reduction (`FR-4`, `AC-3`)
- **Locations:** `pypost/ui/request_save_orchestrator.py`, `pypost/ui/websocket_save_orchestrator.py`, `pypost/ui/mcp_client_save_orchestrator.py`; `pypost/ui/presenters/tabs_presenter_ws_close.py` ↔ `tabs_presenter_mcp_close.py`; `pypost/ui/widgets/{request_editor.py:453,websocket/websocket_tab.py:160,mcp_client/mcp_client_tab.py:138}`; `pypost/ui/widgets/fold/{json,xml}_structure_scanner.py`
- **Impact:** Bug fixes to overwrite prompts, stale-check confirmation, deleted-profile tab close/rename, or save shortcuts must be replicated across `2–3` near-identical modules (`Jaccard 0.92–1.00`), risking behavioral drift between HTTP, WebSocket, and MCP Client tabs.
- **`PYPOST-687` Delta:** Partially Resolved (`R-P2-003` extracted `scan_utils.py`, while new multi-protocol orchestrators/close helpers introduced larger clones)
- **Cross-Audit Notes:** Pure intra-UI maintainability deduplication; no overlap with `PYPOST-1613`/`PYPOST-1615`.
- **High-Level Remediation Direction:** Consolidate the 3 protocol save orchestrators onto a parameterized generic `ProtocolSaveOrchestrator[T]` (reusing `SaveResult[T]` / `StaleCheckContext[T]`), unify `tabs_presenter_{ws,mcp}_close.py` behind a shared protocol tab-close/rename helper, extract a shared save-shortcut helper, and simplify JSON/XML `_scan_regions` loops.

#### `F-P2-004` — Broad `except Exception` Surge (`204`), Traceback Loss (`22` `logger.error`), Silent Worker Failure & `QMessageBox` Bypass

- **Severity:** P2 — Medium
- **Capability Area:** Error-handling consistency & diagnostics (`FR-5`, `AC-4`)
- **Locations:** Codebase-wide (`204` `except Exception`, led by `mcp_process_supervisor.py` `20`, `library_presenter.py` `17`, `mcp_persistence_transaction.py` `13`, `mcp_server_registry.py` `12`); `22` `logger.error` without `exc_info=True` (`config_manager.py`, `history_manager.py`, `library_manager_service.py`, `daemon_runtime.py`, `request_service.py`, etc.); `pypost/core/qt/library_operation_worker.py:61–65`; `pypost/ui/dialogs/library_dialogs.py` (`24` direct `QMessageBox` calls)
- **Impact:** Broad-catch density rose `+64%` since `PYPOST-687` (`1.77 -> 2.91 / kLOC`), `22` broad catches discard stack traces on unexpected errors, `LibraryOperationWorker` silently skips worker-side logging on unexpected exceptions, and `24` direct `QMessageBox` calls in `library_dialogs.py` fragment user-facing error copy and test seams.
- **`PYPOST-687` Delta:** Regressed (codebase-wide density & `QMessageBox` bypass grew despite `R-P2-004` cleaning original files)
- **Cross-Audit Notes:** Coordinates with `PYPOST-1617` (observability/log severity) and `PYPOST-1623` (`library_dialogs.py` MVP refactor).
- **High-Level Remediation Direction:** Narrow broad catches to explicit exception types (`OSError`, `ValueError`, `RuntimeError`, `TimeoutError`) in supervisor/library/transaction modules; switch the `22` broad `logger.error` handlers to `logger.exception` (or add `exc_info=True`); add `logger.exception` in `LibraryOperationWorker.run()`; migrate `library_dialogs.py` `QMessageBox` call sites into centralized dialog helpers.

#### `F-P2-005` — Broad `Signal(object)` Surface (`55 / 161`) & Sparse Cross-Component `.disconnect()` Discipline

- **Severity:** P2 — Medium
- **Capability Area:** Qt signal payload contracts & connection hygiene (`FR-6`, `AC-5`)
- **Locations:** `55` `Signal(... object ...)` declarations across `pypost/core/qt/` and `pypost/ui/` (e.g. `collections_presenter.py:45–50`, `library_presenter.py:165–177`, `websocket_presenter.py:47`, `encryption_migration_worker.py:21`, `tabs_presenter.py:98–100,142`); `19` `.disconnect()` calls across only `6` files
- **Impact:** Untyped `Signal(object)` payloads weaken runtime payload contracts and hide type mismatches until receiver execution; scarce `.disconnect()` cleanup relies on implicit C++ teardown ordering for short-lived dialogs and tabs bound to long-lived presenters/managers.
- **`PYPOST-687` Delta:** New
- **Cross-Audit Notes:** Production Qt contract hygiene; distinct from `PYPOST-1615` test-harness disposal.
- **High-Level Remediation Direction:** Narrow single-type `Signal(object)` declarations to concrete payload classes (or enforce immediate `isinstance` type-only guards on true optional unions per `doc/dev/static_type_checking.md`) and adopt deterministic `.disconnect()` cleanup on short-lived dialog/tab disposal paths.

#### `F-P3-001` — Dormant Legacy Shims (`197` Dead LOC in `mcp_server_headers_table.py`) & `11` Unreferenced Helper Symbols

- **Severity:** P3 — Low
- **Capability Area:** Dead code & legacy-shim hygiene (`FR-4`, `AC-3`)
- **Locations:** `pypost/ui/widgets/mcp_server_headers_table.py:168–366` (`_LegacyVariableAutocompleteLineEdit` `148` LOC, `_LegacyVariableAutocompleteDelegate` `49` LOC) + `11` verified unreferenced helpers (`agent/seed_loader.py:33`, `agent/ui_snapshot.py:94`, `core/collection_messages.py:86`, `core/websocket_session_policy.py:252`, `ui/presenters/tab_dirty.py:117`, `core/function_expression_resolver.py:325`, `core/key_sources/env.py:64`, `core/mcp_server_registry.py:1400`, `core/template_service.py:139`, `ui/dialogs/mcp_servers_dialog.py:1337`, `ui/dialogs/settings_dialog.py:206`)
- **Impact:** `34.0%` of `mcp_server_headers_table.py` is unreachable legacy autocomplete code adding maintenance confusion and depressing test coverage (`58%` in `PYPOST-1615`); `11` leftover helper aliases add minor noise.
- **`PYPOST-687` Delta:** New
- **Cross-Audit Notes:** Coordinates with `PYPOST-1643` (`mcp_server_headers_table.py` coverage target).
- **High-Level Remediation Direction:** Delete `_LegacyVariableAutocompleteLineEdit` and `_LegacyVariableAutocompleteDelegate` and prune the `11` unreferenced helpers (after confirming no external plugin/test hooks rely on public aliases like `reset_session_slots`).

#### `F-P3-002` — Static-Analysis Governance & Postponed-Annotations Drift

- **Severity:** P3 — Low
- **Capability Area:** Static analysis governance & documentation (`FR-1`, `FR-2`, `AC-2`)
- **Locations:** `doc/dev/static_type_checking.md:21,25,416,421` (`180` vs live `175` errors; CI description), `pypost/core/collection_creation.py`, `pypost/core/environment_creation.py`, `pypost/main.py`, `pypost/agent/e2e_dump_errors.py` (missing `from __future__ import annotations`), `9` `# noqa: BLE001` comments, `test-lint-baseline.json` (`408` frozen occurrences)
- **Impact:** Minor drift between documented typing conventions/counts and live repository state causes confusion during onboarding and PR review.
- **`PYPOST-687` Delta:** Partially Resolved (`R-P3-002`, `R-P2-007`)
- **Cross-Audit Notes:** CI `lint-tests`/`typecheck` parity is tracked under `PYPOST-1635`; `test-lint-baseline.json` burn-down is tracked under `PYPOST-1645`.
- **High-Level Remediation Direction:** Add `from __future__ import annotations` to the `2` remaining non-`__init__` `pypost/core/` modules (`collection_creation.py`, `environment_creation.py`) plus `main.py`/`e2e_dump_errors.py`, refresh `doc/dev/static_type_checking.md` error counts/CI notes, and standardize or remove unused `# noqa: BLE001` markers.

#### `F-P3-003` — Legacy Module Naming (`mixins.py`) & Unlogged `LibraryConnectionStore.load` Fallback

- **Severity:** P3 — Low
- **Capability Area:** Naming clarity & persistence diagnostic consistency (`FR-3`, `FR-5`, `AC-3`, `AC-4`)
- **Locations:** `pypost/ui/widgets/mixins.py` (`396` LOC), `pypost/core/library_connection_store.py:48–51`
- **Impact:** `mixins.py` continues to bundle unrelated hover and editor mixins under an ambiguous name; `LibraryConnectionStore.load` records corrupt-file/record diagnostics only in `self.diagnostics` without emitting a `logger.warning` for log-based triage.
- **`PYPOST-687` Delta:** Persistent (`mixins.py` naming noted in `PYPOST-687`)
- **Cross-Audit Notes:** Can be folded into `F-P2-001` (`mixins.py` typing cleanup) and `F-P2-004` (error-handling consistency).
- **High-Level Remediation Direction:** Split or rename `mixins.py` when addressing its `36` `mypy` errors, and add `logger.warning` alongside `self.diagnostics.append(...)` in `LibraryConnectionStore.load()`.

---

### 9.4 Functional Requirements (`FR-1`–`FR-8`) & Acceptance Criteria (`AC-1`–`AC-8`) Status

| Requirement / AC | Status | Verification Evidence |
| --- | --- | --- |
| `FR-1` / `AC-2` (Static Analysis & Lint Baselines) | **Met** | `make lint` (`0` app errors), `test-lint-baseline.json` (`374` entries / `408` occurrences across `104` files), CI parity cross-referenced to `PYPOST-1635` / `PYPOST-1645` (§ 3.1, § 3.5). |
| `FR-2` / `AC-2` (`mypy` Baseline & Unmonitored Typing) | **Met** | `make typecheck` (`175` errors across `35` files: `23` core, `0` models, `152` ui), 4 burn-down batches, `agent/`/`main.py`/`daemon.py` AST inventory, `96.1%` future annotations & `27` coded `# type: ignore` (§ 3.2–§ 3.4). |
| `FR-3` / `AC-3` (Size, Complexity & `FILE_CAPS`) | **Met** | `make check-baseline-metrics` (`0` violations, `15 / 18` `< 10%`, `3` at `0%`), `29` uncapped `>= 500` LOC modules, `198` functions `>= 50` LOC / `84` `>= 80` LOC, McCabe `CC`, nesting `ND`, `36` large classes (§ 4). |
| `FR-4` / `AC-3` (Duplication, Dead Code & Shims) | **Met** | Normalized AST clone scan (`4` exact groups, `9` cross-file near-clone pairs `J=0.92–1.00`), `0` unreachable blocks, `197` dead LOC `_LegacyVariableAutocomplete*` shims, `11` unreferenced helpers, `13` `# noqa` (§ 5). |
| `FR-5` / `AC-4` (Exception-Handling Consistency) | **Met** | `490` handlers (`0` bare, `4` `BaseException`, `204` `Exception`, `282` typed), `22` traceback-dropping `logger.error`, silent `LibraryOperationWorker`, `80` `QMessageBox` sites (`24` in `library_dialogs.py`) (§ 6). |
| `FR-6` / `AC-5` (Concurrency, Cancellation & Qt Lifecycle) | **Met** | `165` lock blocks (3 lock-discipline hotspots), `14`-worker `QThread` compliance matrix (`3/14` CTS, `4` `adaptive_thread_join`), `TeardownResult` + `TD-1256-04`, `161` signals (`0` shadows, `55` `object`), `16` `QTimer` + `6` `singleShot`, `19` `.disconnect()` (§ 7). |
| `FR-7` / `AC-6` (`PYPOST-687` Baseline Delta) | **Met** | Quantitative growth/drift table + 6-state reconciliation of all `13` `PYPOST-687` recommendations (`7` Resolved, `6` Partially Resolved) (§ 8). |
| `FR-8` / `AC-1` (Structured Audit Report) | **Met** | Self-contained report under `ai-tasks/PYPOST-1616/30-audit-report.md` with executive summary, scope, non-goals, methodology, delta, positive controls, and `12` structured finding cards (§ 1–§ 9). |
| `AC-7` (Follow-Up Jira Issues Linked) | **Partial — Steps 7–8 pending** | All `12` findings specify severity, capability area, impact, `PYPOST-687` delta, cross-audit notes, and remediation direction; consolidated `60-tech-debt.md` and Jira Debt ticket creation execute in Step 7. |
| `AC-8` (Strict Audit-Only Discipline & Step 8 Docs) | **Partial — Steps 7–8 pending** | Zero modifications to `pypost/`, `tests/`, `scripts/`, `doc/`, or `.github/` verified via `git diff --stat`; developer documentation refresh (`doc/dev/maintainability_audit.md`) executes strictly in Step 8. |
