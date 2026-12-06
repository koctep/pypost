# PYPOST-1615: Observability Implementation

**Task type:** Audit only — zero edits to `pypost/`, `tests/`, `scripts/`, `doc/`, or `.github/`.

## Logging Implementation

### Added Logs

None (`N/A`). `PYPOST-1615` is a read-only test coverage and test quality audit; no production logging instrumentation was added or modified. Existing test-suite log guardrails, telemetry plugins, and observability findings documented during the audit are summarized below.

### Log Structure

N/A — no new runtime logging added.

## Metrics Implementation

### Performance Metrics

N/A — no new production performance metrics added.

### Business Metrics

N/A — no new production business metrics added.

### System Health Metrics

N/A — no new production system health metrics added.

## Monitoring Integration

Production telemetry, dashboards, and alerting additions: **N/A** for this audit-only task.

### Verified Positive Test Observability & Telemetry Controls

The audit ([30-audit-report.md](30-audit-report.md) §§ 3, 6, 8) and repository inspection verified the following existing test-suite observability and telemetry controls:

- **Test `ERROR` log allowlist & guardrail verifier ([expected_log_allowlist.yaml](../../tests/expected_log_allowlist.yaml), [verify_test_log_guardrails.py](../../scripts/verify_test_log_guardrails.py), [.github/workflows/test.yml](../../.github/workflows/test.yml#L140-L155), [pyproject.toml](../../pyproject.toml#L107-L110)):** Pytest configures structured `WARNING+` log formatting (`%(asctime)s %(levelname)-8s %(name)s: %(message)s`), and CI captures `pytest.log` (`-o log_cli=false --log-file=pytest.log --log-file-level=WARNING`) and validates every `ERROR` record against `tests/expected_log_allowlist.yaml` (`41` logger/prefix rules; `baseline_error_count: 195`, `error_margin: 5`), failing on unlisted `ERROR` records or total count above `200`. Suite-level log assertions improved substantially since `PYPOST-686` (`PYPOST-725` resolved: **122** `caplog` + **20** `assertLogs` files, up from **10**).
- **Pytest observability plugins ([duration_report.py](../../tests/_pytest_plugins/duration_report.py), [agent_e2e.py](../../tests/_pytest_plugins/agent_e2e.py), registered in [tests/conftest.py](../../tests/conftest.py#L8-L11)):**
  - `tests._pytest_plugins.duration_report` annotates per-test call outcomes with formatted durations (`PASSED [123ms]`) and prints a `top 5 slowest tests` terminal summary (`TOP_N = 5`).
  - `tests._pytest_plugins.agent_e2e` installs `set_agent_session_failure_dump_hook` and a `pytest_runtest_makereport` hookwrapper that dumps masked UI snapshots and structured diagnostics (`dump_agent_e2e_failure_artifacts`) on `agent_e2e` call failures, alongside `agent_e2e_fixture_ready mode=blank|seeded` `INFO` lifecycle logs.
  - [tests/conftest.py](../../tests/conftest.py#L105-L141) additionally enforces mandatory `@pytest.mark.timeout(...)` markers at `pytest_runtest_setup` (**514/514** test modules compliant, **0** `method="thread"` overrides) and logs a `WARNING` when `empty_tests_policy=warn` intercepts pytest exit code 5.
- **Parallel test runner telemetry & `JsonReporter` ([run_parallel_tests.py](../../scripts/run_parallel_tests.py#L52-L99), [JsonReporter](../../scripts/run_parallel_tests.py#L1519-L1559), [_log_run_completed](../../scripts/run_parallel_tests.py#L1600-L1639)):** Emits scalar structured lifecycle events (`parallel_test_run_started`, `test_discovery_started`, `test_discovery_completed`, `parallel_test_validation_failed`, `coverage_fragment_cleanup_failed`, and `parallel_test_run_completed` reporting `run_id`, file counts, `wall_clock_seconds`, `cumulative_duration_seconds`, `speedup`, `coverage_status`, `outcome`, `failure_phase`, and `failure_code`) without copying arbitrary pytest arguments into logs. `JsonReporter.write_report` serializes machine-readable JSON summaries (`summary`, `slowest_files`, and per-file `results` including `exit_code`, `duration_seconds`, `stdout`, `stderr`).
- **Surviving top-level Qt widget audit plugin ([qt_root_audit_plugin.py](../../tests/helpers/qt_root_audit_plugin.py)):** Opt-in pytest plugin (`pytest_runtest_teardown` + `pytest_sessionfinish`, exercised by `tests/test_pypost_1441_failing_repro.py` and `tests/test_pypost_1442_failing_repro.py`) that scans `QApplication.topLevelWidgets()` via `shiboken6.isValid` against `QT_ROOT_AUDIT_PREFIXES`, reports `SURVIVING_QT_ROOTS detected after fixture teardown:` with offending `nodeid` and widget classes to `stderr`, and fails the child session on leaked top-level roots.
- **Timeout-budget utilization telemetry ([parse_timeout_audit.py](../../scripts/parse_timeout_audit.py), [audit_test_durations.py](../../scripts/audit_test_durations.py)):** Cross-references pytest `--durations` output against AST-resolved function/class/module `@pytest.mark.timeout(...)` budgets to compute utilization percentages, export `timeout-audit.csv` / `timeout-audit.md`, and emit GitHub Actions `::warning` (`>= 80%`) and `::error` (`>= 95%`) annotations in CI ([.github/workflows/test.yml](../../.github/workflows/test.yml#L157-L159)).

## Validation Results

- [x] Audit-only runtime posture confirmed (`pypost/`, `tests/`, `scripts/`, `doc/`, `.github/` unmodified)
- [x] Verified positive test observability & telemetry controls documented against [30-audit-report.md](30-audit-report.md) and repository sources
- [x] Test observability, coverage-telemetry, and crash-diagnostics findings indexed and cross-referenced with `PYPOST-1617` (`Audit: observability and logging`)
- [x] Quality gates (`make verify-ai-tasks`, `make lint`) verified after Step 6 edits
- [ ] Production logging or metrics instrumentation added (`N/A` — audit-only scope)

## Test Observability & Telemetry Findings (from `30-audit-report.md`)

Test observability, telemetry, coverage-instrumentation, and crash-diagnostics findings identified in [30-audit-report.md](30-audit-report.md) are indexed below. Test-harness and coverage-tooling remediation remains scoped to `PYPOST-1615` Step 7 follow-up Debt tickets (`60-tech-debt.md`), while runtime/test log-hygiene overlaps are cross-referenced with `PYPOST-1617` (`Audit: observability and logging`) to avoid duplicate ticketing.

| ID | Severity | Finding | Test Observability & Telemetry Impact | Cross-Reference |
| --- | --- | --- | --- | --- |
| `F-P0-02` | Critical (`P0`) | Deterministic native Qt crashes & Shiboken UAF in fast GUI tests (`test_tabs_presenter_response_display.py:105` `Bus error`/`SIGABRT`, `test_env_dialog.py` shutdown `SIGSEGV`, `test_response_search_flow_integration.py` 4/4 Shiboken UAF) + `make test-gui-batch` failures (Batches 3, 44, 51) + `@slow` `test_gui_batch_segfault_repro.py` 240s timeout | Native `SIGSEGV`/`SIGABRT`/`SIGBUS` crashes terminate worker subprocesses outside Python tracebacks, surfacing raw negative signal exit codes (`-6`, `-7`, `-11`, `135`) without attributing leaked top-level Qt widgets because `qt_root_audit_plugin.py` is opt-in only across 2 repro tests (`25` top-level widget modules lack `dispose_qt_root` or `.close()`/`.deleteLater()`, `F-P2-01`) | `PYPOST-1615` Step 7 (GUI teardown fixes & surviving-root diagnostics expansion) |
| `F-P1-02` | High (`P1`) | `JsonReporter` / `run_parallel_tests.py` & `parse_timeout_audit.py` discovery and local-vs-CI parity gaps (`run_parallel_tests.py:834, 864` and `parse_timeout_audit.py:132` use flat `glob("test_*.py")` = `513` vs `514` files; CI `verify_test_log_guardrails.py` & `audit_test_durations.py` absent from `Makefile`; `test_run_parallel_tests.py` `CTracer` `INTERNALERROR` under `--cov`; dropped `qapp` style restore in `tests/conftest.py:29-36`; stale `fail_under = 70` vs `86%` actual) | Local parallel summaries, `JsonReporter` output, and timeout-utilization audits silently exclude nested `tests/integration/test_git_cancel_process_tree.py`; developers running `make check` receive neither `verify_test_log_guardrails.py` nor `audit_test_durations.py` feedback, while CI omits `lint-tests`, `typecheck`, `check-baseline-metrics`, `verify-ai-tasks`, and `check-package-data` | `PYPOST-1615` Step 7 (runner/CI gate alignment); coordinate local Make wiring of `verify_test_log_guardrails.py` with `PYPOST-1617` |
| `F-P1-05` | High (`P1`) | Coverage instrumentation telemetry blind spot on `QThread.run()` across 7 worker modules ([pyproject.toml](../../pyproject.toml#L112-L114) sets `source = ["pypost"]` without thread/`QThread` concurrency hook): `websocket_probe_runner.py` (`24%`), `manifest_discovery_worker.py` (`43%`), `collection_import_parse_worker.py` (`46%`), `collection_fetch_worker.py` (`61%`), `fold_worker.py` (`61%`), `response_mask_worker.py` (`66%`), `websocket_stream_export_worker.py` (`66%`) | Coverage reports show `0%` execution on `QThread.run()` bodies, making genuine untested workers (`library_operation_worker.py` `66%`, `mcp_client_worker.py` `67%`, `0` direct test refs under `F-P1-01`) visually indistinguishable from instrumentation blind spots | `PYPOST-1615` Step 7 (coverage concurrency config / pure-Python worker-core separation) |
| `F-P2-04` | Medium (`P2`) | Elevated `ERROR` log allowlist ceiling ([expected_log_allowlist.yaml](../../tests/expected_log_allowlist.yaml): `baseline_error_count: 195`, `error_margin: 5`, allowing `200` `ERROR` records) and `408` frozen flake8 suppressions across `104` files in `test-lint-baseline.json` (`374` entries; `E302: 163`, `E304: 48`, `E501: 47`, `F811: 46`, `F401: 44`, `E305: 25`) | Up to `5` new unguarded `ERROR` records can enter test runs without tripping `verify_test_log_guardrails.py`, high-volume grandfathered `ERROR` noise weakens regression signal despite `122` `caplog` files, and frozen `F811`/`F401` suppressions mask shadowed fixtures and dead imports | `PYPOST-1615` Step 7 (ratchet allowlist & burn down lint baseline); **cross-reference `PYPOST-1617` (`Audit: observability and logging`)** on runtime `ERROR` vs `WARNING` severity hygiene and shared test-log guardrail tightening |

**Related telemetry signal-to-noise context:** `F-P2-02` (`--cov` tracing overhead causing coverage-only failures in `test_lint_pytestmark_e402.py` and `test_environment_save_selective_reencrypt_benchmark.py`) and `F-P1-04` (drifted historical snapshot/lock guards such as `test_solid_audit_baseline.py`, `test_pypost_1077_verification_artifacts.py`, and `test_pypost_1287_failing_repro.py`) add chronic false-red noise to `make test` / `make test-cov` summaries and are tracked under `PYPOST-1615` Step 7.

## Notes

- Strict audit-only scope preserved: no production logging, metrics, dashboards, alerting rules, test suites, scripts, docs, or workflows were added or modified (`git diff --stat pypost/ tests/ scripts/ doc/ .github/` remains empty).
- `STEP 6` remains marked `[/]` in [00-roadmap.md](00-roadmap.md) awaiting independent review gate acceptance (`td-review`).
- Step 7 (`60-tech-debt.md`) will consolidate `PYPOST-1615` follow-up Debt tickets while preserving explicit cross-reference boundaries with `PYPOST-1617` (`Audit: observability and logging`) for runtime/test log-hygiene overlaps.
