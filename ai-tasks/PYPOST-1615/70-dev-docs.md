# PYPOST-1615: Dev Docs

## Updates

| File | Change | Why |
| --- | --- | --- |
| `doc/dev/test_audit.md` | **Updated** — refreshed with verified `PYPOST-1615` audit metrics (`86%` coverage / `36,531` stmts across `333` modules, `0` at `0%`, `22` `<70%`: `15` genuine + `7` `QThread.run()` blind spots; `514` test modules / `5,560` items; `make test` `493 passed / 13 failed / 7 skipped`; `make test-cov` `491 passed / 15 failed / 7 skipped`; `2 P0, 5 P1, 4 P2, 2 P3` findings), full `PYPOST-686` → `PYPOST-1615` (`PYPOST-716`–`727`) delta, local-vs-CI parity table, and Jira Debt links | Keep developer-facing test coverage and quality documentation aligned with the 2026-12-06 codebase state and tracked follow-up tickets while preserving historical `PYPOST-686` context and the `§ Local vs CI` anchor referenced by `doc/dev/testing.md` |
| `doc/dev/README.md` | **Updated** — updated the Audits TOC label for `test_audit.md` to `(PYPOST-686 / PYPOST-1615)` | Ensure maintainers discover both the `PYPOST-686` baseline and the `PYPOST-1615` re-audit from the dev docs index |

*Note on scope:* Per `PYPOST-1615` audit-only boundaries, zero edits were made under `pypost/`,
`tests/`, `scripts/`, or `.github/`.

## Key Maintainer Takeaways

- **Full audit report:** [30-audit-report.md](30-audit-report.md) (`514` test modules / `5,560`
  collected items; `86%` overall line coverage across `333` `pypost/` modules / `36,531` stmts;
  `0` modules at `0%`; `100%` `@pytest.mark.timeout(...)` compliance; `2 P0, 5 P1, 4 P2, 2 P3`
  findings)
- **Developer-facing summary:** [doc/dev/test_audit.md](../../doc/dev/test_audit.md)
- **Clean-baseline Make gates currently fail on pre-existing defects (`P0`/`P1`):**
  - `make test` exits `2` (**493 passed / 13 failed / 7 skipped** in `326.11s`) and `make test-cov`
    exits `2` (**491 passed / 15 failed / 7 skipped** in `429.88s`), while `make test-agent-e2e`
    (**136 / 136 passed**), `make lint`, `make typecheck`, `make verify-ai-tasks`,
    `make check-baseline-metrics`, and `make check-mcp-fixtures` exit `0`.
  - **Two `P0` blockers for gate health:** (1) `F-P0-01` — CI `make-install-smoke` targets removed
    `tests/test_makefile.py` and `pyproject.toml` omits `pypost.ui.{models,views,workers}`, failing
    `make check-package-data` and aborting `make test-slow`; (2) `F-P0-02` — deterministic native
    Qt crashes (`test_tabs_presenter_response_display.py`, `test_env_dialog.py`), Shiboken UAF
    (`test_response_search_flow_integration.py`), 3 failing `make test-gui-batch` batches, and the
    `@slow` `240s` GUI batch timeout.
- **22 `<70%` modules split into 15 genuine gaps + 7 `QThread.run()` blind spots:**
  - Genuine gaps center on `mcp_client_registry.py` (`51%`), `AgentUiHttpServer` in
    `ui_actions_mcp.py` (`59%`), `git_service.py` (`61%`), `library_presenter.py` (`65%`),
    `library_dialogs.py` (`65%`), `collection_item_dialogs.py` (`43%`), `tabs_presenter_save.py`
    (`66%`), zero-direct-test workers (`library_operation_worker.py` `66%`,
    `mcp_client_worker.py` `67%`), plus 6 secondary UI/transport modules (`36%–66%`).
  - Seven `QThread` worker modules (`24%–66%`) show `0%` execution inside `run()` because
    `[tool.coverage.run]` in `pyproject.toml` lacks a thread/`QThread` concurrency hook (`F-P1-05`).
- **Local-vs-CI parity drifted (`F-P1-02`):** `scripts/run_parallel_tests.py` and
  `scripts/parse_timeout_audit.py` use non-recursive `glob("test_*.py")` (`513` vs `514`, missing
  `tests/integration/test_git_cancel_process_tree.py`); CI omits `lint-tests`, `typecheck`,
  `check-baseline-metrics`, `verify-ai-tasks`, and `check-package-data`; local `Makefile` omits
  `verify_test_log_guardrails.py` and `audit_test_durations.py`; `tests/conftest.py` `qapp` dropped
  style/palette restoration (`PYPOST-722` regression); and `fail_under = 70` trails `86%` coverage.
- **`PYPOST-686` (`PYPOST-716`–`727`) reconciliation:** `8` of `12` follow-ups are **Resolved**
  (`PYPOST-716`, `718`, `719`, `720`, `721`, `724`, `725`, `726`), `4` are **Partially Resolved**
  (`PYPOST-717`, `722`, `723`, `727`), and standalone `pytest.ini` is **Retired / Superseded** by
  `pyproject.toml`.

## Follow-up Jira Links

- **Consolidated follow-up Debt tickets ([60-tech-debt.md](60-tech-debt.md)):**
  - `TD-1` (Highest — `F-P0-01` CI subset, `F-P1-02`):
    [PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635)
  - `TD-2` (Highest — `F-P0-02`):
    [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636)
  - `TD-3` (High — `F-P1-01` core/agent/worker subset):
    [PYPOST-1637](https://pypost.atlassian.net/browse/PYPOST-1637)
  - `TD-4` (High — `F-P1-01` UI presenter/dialog subset):
    [PYPOST-1638](https://pypost.atlassian.net/browse/PYPOST-1638)
  - `TD-5` (High — `F-P1-03` parallel stress TOCTOU & contention subset):
    [PYPOST-1639](https://pypost.atlassian.net/browse/PYPOST-1639)
  - `TD-6` (High — `F-P1-04` unticketed budget/lock subset, `F-P2-02`):
    [PYPOST-1640](https://pypost.atlassian.net/browse/PYPOST-1640)
  - `TD-7` (High — `F-P1-05`):
    [PYPOST-1641](https://pypost.atlassian.net/browse/PYPOST-1641)
  - `TD-8` (Medium — `F-P2-01`):
    [PYPOST-1642](https://pypost.atlassian.net/browse/PYPOST-1642)
  - `TD-9` (Medium — `F-P2-03`):
    [PYPOST-1643](https://pypost.atlassian.net/browse/PYPOST-1643)
  - `TD-10` (Medium — `F-P2-04`):
    [PYPOST-1645](https://pypost.atlassian.net/browse/PYPOST-1645)
  - `TD-11` (Low — `F-P3-01`, `F-P3-02`):
    [PYPOST-1644](https://pypost.atlassian.net/browse/PYPOST-1644)
- **Reused open Jira tickets (pre-existing baseline failures):**
  - [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474) (`F-P0-01` wheel packaging
    omission of `pypost.ui.{models,views,workers}`)
  - [PYPOST-1475](https://pypost.atlassian.net/browse/PYPOST-1475) (`F-P1-04` `PYPOST-374` dialog
    audit LOC inventory drift)
  - [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553) (`F-P1-03`
    `test_mcp_process_autorestart_repro.py:939-943` port-release ordering bug)
  - [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554) (`F-P1-04`
    `test_solid_audit_baseline.py` snapshot drift)
  - [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566) (`F-P1-04`
    `test_hidden_fields_syntax_validation_repro.py` tooltip wording drift)
  - [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567) (`F-P1-04`
    `requirements-dev.txt` lock drift)
- **Cross-referenced Code Audit story:**
  - [PYPOST-1617](https://pypost.atlassian.net/browse/PYPOST-1617)
    (`Audit: observability and logging` — coordinates with `PYPOST-1635` and `PYPOST-1645` on
    `verify_test_log_guardrails.py` and `tests/expected_log_allowlist.yaml`)

## Related Docs

- [doc/dev/test_audit.md](../../doc/dev/test_audit.md) — published developer audit summary
- [doc/dev/testing.md](../../doc/dev/testing.md) — pytest commands, markers, and local-vs-CI
  troubleshooting
- [doc/dev/parallel_test_runner.md](../../doc/dev/parallel_test_runner.md) — parallel test runner
  architecture
- [doc/dev/gui_testing.md](../../doc/dev/gui_testing.md) — Qt offscreen GUI testing patterns
- [doc/dev/export_ui_qt_dispose.md](../../doc/dev/export_ui_qt_dispose.md) — `dispose_qt_root`
  teardown contract
- [doc/dev/gui_batch_segfault.md](../../doc/dev/gui_batch_segfault.md) — bounded GUI batch runner
- [doc/dev/test_log_guardrails.md](../../doc/dev/test_log_guardrails.md) — ERROR log allowlist and
  guardrails
- [doc/dev/testability.md](../../doc/dev/testability.md) — dependency injection and pure-Python
  worker extraction patterns
