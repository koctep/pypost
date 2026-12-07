# PYPOST-1617: Audit — observability and logging

## Research

### Audit scope and authoritative baselines

`PYPOST-1617` is a **strictly read-only, evidence-based audit** of PyPost observability and
logging: logging configuration, structured format, severity policy, log volume, redaction across
telemetry sinks, Prometheus and OpenTelemetry metrics, metrics lifecycle, and the actionability of
failure, cancellation, and timeout diagnostics across the GUI, daemon, Git, and MCP components.
Per [10-requirements.md](10-requirements.md) (`AC-10`, Explicit Non-Goals), no file under
`pypost/`, `tests/`, `scripts/`, build files, or CI workflows is modified, and `doc/` is edited
only in Step 8.

This document is the "architecture" of the audit: the phases, the measurement instruments, the
rubrics, and the interfaces between phases. It follows the pattern established by
[PYPOST-1616/20-architecture.md](../PYPOST-1616/20-architecture.md) and
[PYPOST-1615/20-architecture.md](../PYPOST-1615/20-architecture.md), and replaces the grep-only
methodology of [PYPOST-688/20-architecture.md](../PYPOST-688/20-architecture.md) with AST-based
counts that are reproducible and do not double-count multi-line calls.

| Reference | Role in `PYPOST-1617` |
| --- | --- |
| [doc/dev/observability_audit.md](../../doc/dev/observability_audit.md) | Published `PYPOST-688` summary; refreshed only in Step 8 |
| [ai-tasks/PYPOST-688/30-audit-report.md](../PYPOST-688/30-audit-report.md) | Historical snapshot (`2026-06-12`): `47` logger modules, `331` calls (`INFO` `124`, `DEBUG` `108`, `ERROR` `51`, `WARNING` `46`, `exception` `2`), `31` Prometheus instruments, `5` `print()` calls, allowlist `72` + `5` |
| [ai-tasks/PYPOST-688/60-tech-debt.md](../PYPOST-688/60-tech-debt.md) | `12` follow-ups `R-P1-001`–`R-P3-004` (`PYPOST-741`–`PYPOST-752`) for delta reconciliation |
| [doc/dev/logging.md](../../doc/dev/logging.md) | `PYPOST-747` convention (`snake_case_event key=value`, `%` formatting, outcome suffixes), Legacy Patterns A/B/C, Sensitive Data table, Domain Event Catalog |
| [doc/prometheus_monitoring.md](../../doc/prometheus_monitoring.md) | Reference metric inventory (states `44` instruments; see inventory below) |
| [doc/dev/test_log_guardrails.md](../../doc/dev/test_log_guardrails.md), [doc/dev/testing.md](../../doc/dev/testing.md) | `log_cli`, CI `--log-file`, `ERROR` allowlist verifier context |
| [doc/dev/security_audit.md](../../doc/dev/security_audit.md), [doc/dev/sensitive_data_masking_policy.md](../../doc/dev/sensitive_data_masking_policy.md) | Redaction policy that every sink is checked against (`FR-5`) |
| [doc/dev/zombie_thread_registry.md](../../doc/dev/zombie_thread_registry.md), [doc/dev/presenter_teardown.md](../../doc/dev/presenter_teardown.md) | Timeout, zombie, and teardown diagnostics contracts used by `FR-8` |
| `ai-tasks/PYPOST-1613/`–`ai-tasks/PYPOST-1616/` `60-tech-debt.md` | Sibling ticket boundary (see next section) |

### Cross-audit coordination boundaries (`PYPOST-1612`)

Every sibling ticket key below was verified present in the named sibling `60-tech-debt.md` with
`grep -l "PYPOST-<key>" ai-tasks/PYPOST-161[3-6]/60-tech-debt.md`.

| Sibling audit | Already ticketed (cross-reference only) | Owned by `PYPOST-1617` | Phase |
| --- | --- | --- | --- |
| `PYPOST-1613` (architecture) | `PYPOST-1625` (`MetricsTrackerProtocol` optional guards, `resolve_metrics()` DI), `PYPOST-1626` (`metrics_registry.py` / `metrics_otel.py` growth, `FILE_CAPS`) | Nothing deferred; metrics wiring is context | 6 |
| `PYPOST-1614` (security) | `PYPOST-1628` (Git argument/output/env scrubbing), `PYPOST-1630` (`/metrics`, MCP HTTP/SSE authentication), `PYPOST-1631` (`_record_proxy_activity` `extra_secrets`, raw proxy exception text), `PYPOST-1632` (`HTTPClient` `hidden_keys`, `CurlGenerator` / `MCPClientService` / worker log leaks, alert and metric `request.url`) | Log-sink hygiene as a whole, `DEBUG` logging policy, cross-component correlation, `MetricsRegistry` label hygiene, `/metrics` operational posture | 5, 6, 7 |
| `PYPOST-1615` (testing) | `PYPOST-1635` (local/CI wiring of `verify_test_log_guardrails.py`), `PYPOST-1645` (allowlist `195` + `5` burn-down, test-lint) | Runtime `ERROR` vs `WARNING` hygiene that decides how far the allowlist can fall | 3 |
| `PYPOST-1616` (code quality) | `PYPOST-1654` (`22` broad-catch `logger.error` without traceback, unlogged `LibraryOperationWorker` failures, dialog-only errors, silent `LibraryConnectionStore`), `PYPOST-1655` (catch narrowing), `PYPOST-1649` (join-timeout / zombie logging), `PYPOST-1646` (native `QThread` aborts), `PYPOST-1647` (supervisor lock-held stalls) | `ERROR` vs `WARNING` severity policy | 3, 7 |
| `PYPOST-1618`–`PYPOST-1620` (open) | Performance, documentation/ADR alignment, dependencies | Cross-reference only; no measurement of logging/metrics overhead | 9 |

**Dedup rule:** a candidate finding whose file, symbol, and defect class match a ticket above is
recorded as `Covered by <key>` and never re-ticketed. A different defect in the same file is a new
finding and must name the sibling ticket it is distinct from.

### Verified repository and tooling inventory (Step 2 snapshot, `2026-12-06`)

Every number below was produced in this step by read-only commands (`find`, `wc`, `grep`, and
in-memory `ast` scanners run with `python3 -I` from outside the repository) on the current
checkout. Step 4 re-runs the same instruments (`M-1`–`M-12` in `Architecture`) and reports its own
numbers; drift between Step 2 and Step 4 is reported, not hidden.

#### 1. Package footprint by component (`333` modules, `70,191` physical LOC)

Component assignment is the deterministic rule `M-1` (first match wins).

| Component | Rule | Modules | LOC | Logger calls |
| --- | --- | ---: | ---: | ---: |
| GUI | `pypost/ui/**`, `pypost/main.py`, `pypost/__main__.py` | 144 | 33,733 | 601 |
| Core services | everything not matched below (`core/`, `models/`, `fixtures/`, `version.py`) | 132 | 20,638 | 465 |
| MCP | file stem contains `mcp` (outside `ui/`, `agent/`) | 28 | 7,622 | 143 |
| Git / library | file stem contains `git` or `library` (outside `ui/`, `agent/`) | 14 | 4,587 | 103 |
| Agent | `pypost/agent/**` | 11 | 3,015 | 58 |
| Daemon | file stem contains `daemon` (outside `ui/`, `agent/`) | 4 | 596 | 12 |
| **Total** | | **333** | **70,191** | **1,382** |

#### 2. Logging call inventory (AST, `M-2`/`M-3`)

| Measure | `PYPOST-688` | Step 2 verified |
| --- | ---: | ---: |
| Modules with `logging.getLogger` | 47 | 179 (receiver names: `logger` `179`, plus `_legacy_logger` `1`, `validation_logger` `1` in shared modules) |
| Logger calls (receivers `logger`, `_legacy_logger`, `validation_logger`) | 331 | 1,382 (AST `M-2`); text cross-check below |
| `INFO` / `DEBUG` / `WARNING` / `ERROR` / `exception` | 124 / 108 / 46 / 51 / 2 | 493 / 450 / 286 / 129 / 24 |
| `critical` / `log(...)` | — | 0 / 0 |
| Calls with `exc_info=` keyword | — | 19 (`error` `16`, `debug` `2`, `warning` `1`) |
| f-string messages / non-literal first argument | 0 / — | 0 / 0 |
| `print()` calls in `pypost/` | 5 | 0 (`.flake8` `extend-select = T201`) |
| Message shape: event + `key=%` pairs | — | 1,133 |
| Message shape: bare event (single `snake_case` token) | — | 87 |
| Message shape: event + free text (no `key=%`) | — | 66 |
| Message shape: legacy Pattern B (`ClassName:` prefix) | — | 17 |
| Message shape: other legacy (Pattern A/C, sentences) | — | 79 |
| Distinct leading event tokens | — | 1,108 |
| `doc/dev/logging.md` catalog rows / matched in code / catalog-only / code-only | — | 245 / 240 / 5 / 868 |

Text cross-check of the AST count (run from the repository root):

```bash
# 1,379: logging-method calls on receiver `logger` only (word boundary excludes `self._logger`)
grep -rowE '\blogger\.(debug|info|warning|error|exception|critical|log)' pypost/ | wc -l
# 3: `_legacy_logger.debug`/`.info` (variable_autocomplete_line_edit.py:184, :196)
#    and `validation_logger.debug` (env_presenter_lifecycle.py:162)
grep -rowE '\b(_legacy_logger|validation_logger)\.(debug|info|warning|error|exception|critical|log)' pypost/ | wc -l
# 1,392: plain text match = 1,379 + 3 + 10 non-call matches
#        (`self._logger.` 8 in alert_manager.py, `logger.isEnabledFor` 1 in
#        template_service_render.py:75, docstring text 1 in alert_manager.py:106)
grep -ro 'logger\.' pypost/ | wc -l
```

Per-component shape and level splits are in the scanner output; Step 4 publishes them in full.
Example: legacy shapes concentrate in core services (`59`) and GUI (`30`); agent and Git / library
are almost fully conformant under `M-3` (`58`/`58` and `102`/`103`).

#### 3. Process entry points and logging configuration

| Entry point | How started | Logging setup (verified) | Settings-driven level | Uvicorn threads |
| --- | --- | --- | --- | --- |
| Desktop GUI | `pypost` script, `python -m pypost`, `make run` | `pypost/main.py:36` module-level `basicConfig(level=INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")`; `compose_app()` applies `settings.log_level` at `main.py:81` | Yes (`AppSettings.log_level = "INFO"`, `models/settings.py:158`) | Metrics server `log_level="warning"` (`metrics_server.py:317`); MCP server `core/qt/mcp_server.py:327` |
| Headless daemon | `pypost-daemon`, `make run-daemon` | `pypost/daemon.py:34` `basicConfig(level=INFO, stream=sys.stderr)`, default format (no timestamp) | No (`log_level` is read only in `main.py`) | Metrics server via `core/qt/daemon_runtime.py:148` |
| MCP worker process | `multiprocessing.get_context("spawn")` in `mcp_process_supervisor.py:118` → `worker_main` | `pypost/core/mcp_worker_process.py:151` `basicConfig(level=WARNING)`, default format | No | `mcp_worker_process.py:88` `log_level="warning"` |
| Agent-UI MCP sidecar | `pypost-agent-ui-mcp`, `make run-agent-ui-mcp` | `pypost/agent/ui_actions_mcp.py:534` `basicConfig(level=INFO, format=<GUI format>, stream=sys.stderr)` | No | `ui_actions_mcp.py:431` `log_level="warning"` |
| Agent session (in-process) | `pypost/agent/lifecycle.py:159` | Inherits root config; `compose_app(apply_log_level=False)` at `lifecycle.py:164` | Explicitly disabled | Shares GUI composition |
| Alert file sink | `AlertManager` (`core/alert_manager.py:73`–`99`) | Dedicated logger, `RotatingFileHandler`, `propagate = False`, level `INFO`, JSON lines | N/A | N/A |

Four `basicConfig` sites with three different levels (`INFO`, `INFO`, `WARNING`, `INFO`) and two
formats are verified. Whether this is a defect is a Phase 1 judgement, not a Step 2 conclusion.

#### 4. Telemetry sinks and redaction helpers

| Sink | Location | Redaction entry points verified by `grep` |
| --- | --- | --- |
| Application log (all levels, all entry points) | stdlib root handlers above | `http_client._error_log_url` / `_template_error_log_url`, `sensitive_text_sanitizer.sanitize_text` / `sanitize_headers` / `redact_json_response_fields`, `HiddenToggleLogPolicy.format_key_name` (`core/hidden_toggle_log_policy.py`) |
| Alert JSON file + webhook | `core/alert_manager.py` | `_sanitize_log_url` (`alert_manager.py:21`) |
| MCP activity log (ring buffer + UI) | `core/mcp_activity_log.py` | `_sanitize_detail` (`mcp_activity_log.py:40`) |
| MCP responses / proxy | `core/mcp_response_sanitizer.py`, `core/mcp_proxy_headers.py` | `sanitize_text` / `sanitize_body` / `sanitize_logs`, `sanitize_proxy_headers` |
| Git and subprocess diagnostics | `core/git_service.py` (only module with `subprocess.run`/`Popen`, `2` sites) | `sanitize_git_url` (`git_service.py:38`) |
| WebSocket stream | `core/websocket_stream.py` | `_mask_secrets` (`websocket_stream.py:256`) |
| Agent snapshots | `agent/ui_snapshot.py` | `_sanitize_value` (`ui_snapshot.py:155`) |
| Metric labels | `core/metrics_registry.py`, `core/metrics_otel.py` | None; label values are passed through (`request_retry_exhaustions_total{endpoint}` receives `request.url` at `request_service.py:350`, already ticketed in `PYPOST-1632`) |

`38` redaction/masking/sanitizing function definitions exist under `pypost/` (`grep -rnoE 'def
_?[a-z_]*(redact|mask|sanitiz|scrub|safe_url|error_log_url|strip_query)[a-z_]*'`); about half are
UI masking, not sink redaction. Phase 5 classifies each one.

#### 5. Metrics backends

| Measure | Verified value |
| --- | --- |
| Prometheus instruments in `metrics_registry.py` (AST, `M-8`) | `67` (`55` `Counter`, `7` `Histogram`, `5` `Gauge`); `PYPOST-688`: `31` |
| OpenTelemetry instruments in `metrics_otel.py` | `67` (`55` `create_counter`, `7` `create_histogram`, `5` `create_observable_gauge`) |
| Name parity Prometheus vs OTel | `67` shared, `0` one-sided |
| Public methods: `MetricsTrackerProtocol` / `NullMetrics` / `MetricsRegistry` / `OtelMetricsTracker` | `61` / `61` / `61` / `61`; `0` protocol methods missing in either backend |
| Distinct label keys / unlabelled instruments | `28` / `10`; most used: `outcome` `11`, `method` `10`, `operation` `6`, `reason` `6`, `owner` `5`, `status` `5` |
| Labels that can carry free-form or identity values (review candidates) | `endpoint`, `function_name`, `context`, `source`, `code`, `declared_type` (Phase 6 decides each) |
| `doc/prometheus_monitoring.md` | States `44` instruments (`38` counters, `3` gauges, `3` histograms); `47` table rows, all present in code; `20` code instruments undocumented (`lifecycle_*` `5`, `mcp_library_*` `6`, `gui_variable_autocomplete_*` `4`, `history_io_failures_total`, `environment_update_dispositions_total`, `gui_library_operations_total`, `mcp_argument_validation_failures_total`, `mcp_param_defaults_applied_total`) |
| Metrics server | `core/metrics_server.py` (`427` LOC): Starlette `Mount("/metrics")` at `:165`, `start_server` / `stop_server` / `restart_server`, start-failure handler, generation tracking |
| Metrics server lifecycle callers | GUI `main.py:85` start, `main.py:192` stop, `ui/main_window.py:407` restart; daemon `daemon_runtime.py:148` start, `:206` stop; agent `lifecycle.py:239` stop |
| OTel production wiring | **No production caller in `pypost/`**: `create_otel_metrics_tracker` appears only at its definition (`metrics_otel.py:728`), and no module outside `metrics_otel.py` names `OtelMetricsTracker` or `metrics_otel`. Test and doc references (`grep -rl`): `create_otel_metrics_tracker` in `2` test modules (`tests/test_metrics_otel.py`, `tests/test_metrics_otel_import.py`) and `1` doc (`doc/dev/testability.md`); `OtelMetricsTracker\|metrics_otel` (`grep -rlE`) in `6` test modules and `8` files under `doc/`. No `force_flush`, `MeterProvider.shutdown`, or exporter/reader in `pypost/` |

#### 6. Diagnostic signal inventory (`FR-4`, `FR-3`, `FR-8` inputs)

| Measure (AST) | Verified value |
| --- | --- |
| Logger calls inside `for` / `while` bodies (`M-6`) | `121` in `47` modules (`debug` `37`, `warning` `36`, `info` `26`, `error` `15`, `exception` `7`); `31` inside `while` |
| Logger calls in periodic-named functions (`heartbeat`, `poll`, `tick`, `timeout`, `supervis`, `monitor`, `watch`, `retry`, `reconnect`, `stream`, `loop`, `pump`, `drain`) | `40` |
| Existing de-duplication / rate-limit mechanisms | `2`: `ZombieThreadRegistry` `last_warned_at` + `_warning_interval` (`zombie_thread_registry.py:144`–`164`); `McpProcessSupervisor` `soft_limit_warned` latch (`mcp_process_supervisor.py:94`, `:894`–`908`). No `logging.Filter` / `addFilter` in `pypost/` |
| Logger calls inside `except` handlers (deduplicated) | `233` (`warning` `89`, `error` `72`, `debug` `44`, `exception` `24`, `info` `4`); `121` inside broad (`Exception`/`BaseException`/bare) handlers |
| `logger.error` without `exc_info` inside any / broad handler | `57` / `24` (`PYPOST-1616` counted `22` with its own rule; Phase 3 reconciles the two definitions) |
| Event tokens matching failure / cancel / timeout (`M-10`, `event_*` messages only) | failure `285` (`warning` `114`, `error` `103`, `debug` `40`, `exception` `20`, `info` `8`); cancel `68` (`info` `40`, `debug` `25`, `warning` `3`); timeout `22` (`warning` `16`, `error` `5`, `debug` `1`). Categories overlap: `4` calls (`2` distinct tokens: `http_request_aborted_by_cancellation` ×`3`, `http_transport_aborted_by_cancellation` ×`1`) are failure + cancel; `1` call (`1` token: `library_presenter_operation_cancel_timeout`) is cancel + timeout. Excluded by the rule: `2` literals whose first token is a `%s` template (`settings_encryption_%s_cancelled`, `encryption_migration_section.py:177`; `websocket_stream_%s_export_failed`, `stream_view.py:1042`) |
| Messages carrying a duration field (closed key set: `elapsed_ms`, `duration_ms`, `duration`, `elapsed`, `duration_seconds`, `max_duration_ms`, `elapsed_time`, `duration_s`) | `58` (`elapsed_ms` `20`, `duration_ms` `18`, `duration` `8`, `elapsed` `6`, `duration_seconds` `2`, `max_duration_ms` `2`, `elapsed_time` `1`, `duration_s` `1`; no message carries two keys). The set is every key matching `\b[a-z_]*(duration\|elapsed)[a-z_]*=` in a literal message |
| Identifier keys in log messages (`M-11`) | `generation` `33` (GUI worker generations), `request_id` `23` (saved-request identity in GUI/collections, not an execution id), `pid` `21` (`git_service.py`, `mcp_process_supervisor.py`), `session_id` `7` (WebSocket), `server_id` `3`, `tab_id` `2`; `correlation_id`, `operation_id`, `trace_id`, `span_id` `0` |
| MCP supervisor ↔ worker IPC message types (`mcp_worker_process.py`) | `STARTED`, `START_FAILED`, `STOP`, `HEARTBEAT`, `HEARTBEAT_PONG` |

#### 7. Tooling and gates

| Artifact | Verified state |
| --- | --- |
| [Makefile](../../Makefile) | Audit uses `make lint`, `make typecheck`, `make test`, `make verify-ai-tasks`, `make check-baseline-metrics`. No target runs `verify_test_log_guardrails.py` (CI-only at `.github/workflows/test.yml:155`, `PYPOST-1635`) |
| `pyproject.toml` `[tool.pytest.ini_options]` | `log_cli = true`, `log_cli_level = "WARNING"` (`:107`–`108`) |
| `.github/workflows/test.yml` | `-o log_cli=false --log-file=pytest.log --log-file-level=WARNING` (`:146`–`147`) |
| `tests/expected_log_allowlist.yaml` | `baseline_error_count: 195`, `error_margin: 5`, `41` `logger`/`message_prefix` rules; header records `+18` (`PYPOST-1346`) and `+30` (`PYPOST-1564`) increments |
| `.flake8` | `extend-select = T201` (prevents `print()`, `R-P3-004`) |

#### 8. Step 1 indicator reconciliation

| Step 1 indicator | Step 2 verified | Note |
| --- | --- | --- |
| ~`179` modules that create a logger | `179` | Exact |
| ~`1,379` `logger.*` calls | `1,379` for receiver `logger` (word-boundary `grep` in table 2); `1,382` with `_legacy_logger` / `validation_logger` | Step 4 reports `1,382` as the AST figure |
| Allowlist `195` + `5` | `195` + `5`, `41` rules | Exact |
| `metrics_otel.py` exists | Yes, `737` LOC, `67` instruments, no production caller | New fact for Phase 6/7 |

### External guidance (web research)

- The OpenTelemetry Python SDK registers an `atexit` hook that calls `MeterProvider.shutdown()`
  by default (`shutdown_on_exit=True`), but `SIGTERM`, `SIGKILL`, and `os._exit()` bypass
  `atexit`; long-running services are advised to call `force_flush()` then `shutdown()` from their
  own signal handlers. The daemon installs `SIGINT`/`SIGTERM` handlers (`daemon.py`), so Phase 6
  checks what those handlers flush. Sources:
  [OpenTelemetry Python SDK metrics source](https://opentelemetry-python.readthedocs.io/en/stable/_modules/opentelemetry/sdk/metrics/_internal.html),
  [OpenTelemetry Python export source](https://opentelemetry-python.readthedocs.io/en/stable/_modules/opentelemetry/sdk/metrics/_internal/export.html),
  [OneUptime: OTel SDK shutdown in Python](https://oneuptime.com/blog/post/2026-02-06-otel-sdk-shutdown-python-atexit-sigterm/view).
- Prometheus guidance treats label cardinality as the dominant operational cost and recommends
  bounded label values (normalize IDs and URLs to patterns). Phase 6 uses "bounded enumerated
  set" as the pass criterion for each label. Sources:
  [Prometheus best practices](https://prometheus.io/docs/practices/),
  [The Zen of Prometheus](https://prometheus.io/docs/practices/the_zen/),
  [CNCF: Prometheus labels best practices](https://www.cncf.io/blog/2025/07/22/prometheus-labels-understanding-and-best-practices/).

### Observability audit topology

```mermaid
flowchart TB
    subgraph inputs ["Repository inputs (read-only)"]
        SRC["pypost/ (333 modules, 70,191 LOC, 1,382 logger calls)"]
        EP["Entry points: main.py, daemon.py, mcp_worker_process.py, ui_actions_mcp.py, agent/lifecycle.py"]
        MET["metrics_registry.py (67), metrics_otel.py (67), metrics_protocol.py (61), metrics_server.py"]
        SINK["alert_manager.py, mcp_activity_log.py, git_service.py, sanitizers"]
        CFG["pyproject.toml, test.yml, expected_log_allowlist.yaml (195+5)"]
        DOC["doc/dev/logging.md (245 events), doc/prometheus_monitoring.md (47 rows)"]
        HIST["PYPOST-688 baseline + R-P1-001..R-P3-004; sibling debt PYPOST-1613..1616"]
    end

    subgraph tools ["Instruments"]
        MK["make lint / typecheck / test / verify-ai-tasks"]
        AST["Read-only AST scanners (python3 -I, outside repo)"]
        MAN["Manual call-chain tracing"]
    end

    subgraph phases ["Audit phases"]
        P1["1 Config"] --> P2["2 Format"] --> P3["3 Severity"] --> P4["4 Volume"]
        P4 --> P5["5 Redaction"] --> P6["6 Metrics"] --> P7["7 Diagnostics"]
        P7 --> P8["8 688 delta"] --> P9["9 Synthesis"]
    end

    SRC --> AST
    EP --> MAN
    MET --> AST
    SINK --> MAN
    CFG --> MK
    tools --> phases
    DOC --> P2
    DOC --> P6
    HIST --> P8
    HIST --> P9
    P9 --> RPT["30-audit-report.md (Step 4)"]
```

---

## Implementation Plan

### Phase-to-requirement traceability matrix

| Audit phase | FRs / ACs | Primary mechanism (read-only) | Evidence produced |
| --- | --- | --- | --- |
| Phase 1: Logging configuration and level control | `FR-1`, `AC-2` | Entry-point trace (`M-4`) of every `basicConfig` / `setLevel` / handler site; production vs debug matrix | Entry-point configuration matrix, level/format consistency findings |
| Phase 2: Structured format conformance and event catalog | `FR-2`, `AC-3` | AST shape classifier (`M-3`) per component; catalog diff (`M-5`) | Conformance % per component, legacy pattern list, catalog coverage table |
| Phase 3: Severity policy and allowlist link | `FR-3`, `AC-3` | AST handler-context scan (`M-7`), expected-vs-unexpected classification of `ERROR`/`WARNING` sites, allowlist rule mapping | Severity distribution, misclassified-site list, recommended `ERROR` vs `WARNING` policy, allowlist effect |
| Phase 4: Log volume and rate limiting | `FR-4`, `AC-4` | Loop/periodic scan (`M-6`) + manual trigger-frequency review | Unbounded repeated-event table, existing limiter inventory |
| Phase 5: Redaction across sinks | `FR-5`, `AC-5` | Sink inventory + field taint review (`M-9`) at every level | Sink × field-class redaction matrix, `DEBUG` policy assessment, sibling cross-refs |
| Phase 6: Metrics coverage, labels, docs, lifecycle | `FR-6`, `FR-7`, `AC-6` | Instrument/label AST (`M-8`), call-site coverage, doc diff, lifecycle trace per entry point | Instrument inventory, component coverage map, label verdicts, lifecycle and `/metrics` posture |
| Phase 7: Failure, cancellation, timeout diagnostics and correlation | `FR-8`, `AC-7` | Operation-chain tracing (`M-10`, `M-11`, `M-12`) at `INFO` vs `DEBUG` | Actionability scorecard, context-gap list, sink-bypass list, correlation matrix |
| Phase 8: `PYPOST-688` delta | `FR-9`, `AC-8` | Metric-by-metric comparison + six-state rubric | Growth table, `12`-item closure scorecard, new-surface risks |
| Phase 9: Synthesis, dedup, deliverables | `FR-10`, `AC-1`, `AC-9`, `AC-10` | `P0`–`P3` rubric, dedup rule, deferred-item ledger, `git diff --stat` check | `30-audit-report.md` and inputs to Steps 5–8 |

### Detailed inspection phases

#### Phase 1 — Logging configuration and level control (`FR-1`, `AC-2`)

1. For each of the six rows in inventory table 3, record: the `basicConfig` call (level, format,
   stream), whether it runs at import time or in `main()`, any later `setLevel`, whether
   `settings.log_level` is honored, and the uvicorn `log_level` / `log_config` used by its server
   threads.
2. Determine for each entry point what an operator sees at default level and after setting
   `DEBUG`, and whether there is a supported way to set `DEBUG` (setting, env var, CLI flag).
3. Check consistency rules: one timestamped format across processes; one documented default
   level; child processes (`spawn` MCP workers) either inherit or deliberately override the parent
   level; import-time `basicConfig` in `main.py` does not pre-empt the agent sidecar or tests.
4. Compare with the `Log Format` section of `doc/dev/logging.md` and note documentation drift.

#### Phase 2 — Structured format conformance and event catalog (`FR-2`, `AC-3`)

1. Run the shape classifier (`M-3`) and report counts and conformance percentage per component
   (`M-1`) and per module for the top `15` legacy modules.
2. Sample `20` `event_kv` messages for false positives (event token that is really a sentence)
   and all `17` Pattern B and `79` other legacy messages; map each to Pattern A/B/C or "new".
3. Check rule adherence beyond shape: `%` formatting (f-strings `0` verified), outcome suffixes
   (`_started` / `_completed` / `_failed` / `_cancelled`) on lifecycle events, `%r` for values
   that may contain spaces.
4. Diff the catalog (`M-5`): list catalog-only events (stale docs), and rank code-only events by
   level so that `WARNING`+ and operator-facing `INFO` events missing from the catalog are
   findings while `DEBUG`-only gaps are aggregated.

#### Phase 3 — Severity policy and allowlist link (`FR-3`, `AC-3`)

1. Classify every `ERROR` and `exception` call (`153` verified) and every `WARNING` call inside
   an `except` handler (`89` verified) as **expected condition** (user input, network failure,
   cancellation, validation rejection, missing optional file) or **unexpected fault** (bug,
   invariant breach, unhandled broad catch), using the handler type, the event token, and the
   triggering path.
2. Report traceback fidelity: unexpected faults logged without `exception` / `exc_info`
   (`M-7`), reconciled with `PYPOST-1654` (`22`) and cross-referenced, not re-ticketed.
3. Map the `41` allowlist rules to their emitting call sites and label each rule "expected
   condition at `ERROR`" (candidate for `WARNING`) or "genuine fault"; quantify how many of the
   `195` baseline records the proposed policy would remove, using the counts recorded in the
   allowlist header and `PYPOST-1615` evidence. No test run is needed for this mapping; the
   runtime verifier is not wired to `make` (`PYPOST-1635`).
4. Write the recommended policy: one row per level with entry criteria, required fields, and
   traceback rule, plus the `DEBUG` policy hand-off to Phase 5.

#### Phase 4 — Log volume and rate limiting (`FR-4`, `AC-4`)

1. Start from the `121` in-loop and `40` periodic-function calls (`M-6`). For each, determine the
   trigger frequency (per item, per retry, per heartbeat tick, per stream frame, per poll) and
   whether the loop is bounded by count, by time, or not at all.
2. Add QTimer-driven and signal-driven repetition found by tracing heartbeat and supervision
   paths (`McpProcessSupervisor` heartbeat/`HEARTBEAT_PONG` handling, WebSocket stream, library
   polling, the `500` ms `daemon.py` signal-wakeup `QTimer`) that the lexical loop scan does not
   catch.
3. Mark each as `Bounded`, `Latched` (once per state change), `Interval-limited`, or
   `Unbounded`, and record the default-level visibility (`DEBUG` floods are lower risk).
4. Inventory existing limiters (`2` verified) and state whether any shared mechanism exists.

#### Phase 5 — Sensitive-field redaction across sinks (`FR-5`, `AC-5`)

1. For each sink in inventory table 4, list the field classes it can receive: URL with query,
   header values, request/response body, environment variable values, Git remote URL and
   credentials, subprocess stderr, MCP tool arguments and results, exception text.
2. For each sink × field-class cell, record `Redacted` (helper applied on every path),
   `Partial` (some paths), `Unredacted`, or `N/A`, with file:line evidence (`M-9`).
3. Check every log level, not only `WARNING`+: the documented rule "DEBUG may include full URLs"
   (`doc/dev/logging.md` Sensitive Data table) is assessed as a policy decision with its risk
   when operators enable `DEBUG` for support sessions.
4. Check that the helpers agree with each other (same secret patterns, same mask token
   `HIDDEN_MASK`) and with `sensitive_data_masking_policy.md`.
5. Every unredacted cell already described in `PYPOST-1628` / `PYPOST-1630` / `PYPOST-1631` /
   `PYPOST-1632` is marked `Covered by <key>`; only uncovered cells and the cross-sink policy gap
   become new findings.

#### Phase 6 — Metrics coverage, label hygiene, documentation, lifecycle (`FR-6`, `FR-7`, `AC-6`)

1. **Inventory and parity:** re-run `M-8`; confirm Prometheus/OTel name parity (`67`/`67`),
   instrument-type parity, label-key parity, and protocol method parity (`61`).
2. **Component coverage:** for each `track_*` method, find production call sites and assign the
   caller's component (`M-1`). Report per component which failure, cancellation, and timeout
   outcomes have a metric; Git library operations, daemon runtime, and MCP worker process
   supervision are checked explicitly.
3. **Label hygiene:** for each of the `28` label keys, trace the value source and classify it
   `Enumerated` (literal set), `Bounded-derived` (mapped from an enum or status class),
   `Free-form` (string from user data, URL, exception, function name), or `Identity` (server,
   endpoint, user-supplied name). `Free-form` and `Identity` labels are findings unless already
   ticketed (`endpoint` → `PYPOST-1632`).
4. **Documentation alignment:** reconcile `doc/prometheus_monitoring.md` headline (`44`), table
   rows (`47`), and code (`67`); list the `20` undocumented instruments and label mismatches.
5. **Lifecycle:** for GUI, daemon, agent, and MCP worker: when the metrics server starts, what
   happens on bind failure (start-failed handler, log level, user-visible signal), whether stop
   is called on every exit path (normal, `SIGTERM`, exception), whether the uvicorn thread joins
   within a bound, and whether restart leaks generations.
6. **OTel lifecycle:** confirm whether any production path builds `OtelMetricsTracker`; if none,
   record the backend as test-only and assess the absence of `force_flush` / `shutdown` handling
   for the case where it is wired.
7. **`/metrics` operational posture:** default bind host and port, behavior when the port is in
   use, exposure in daemon and agent runs, MCP resource alternative, and what labels expose.
   Authentication is `PYPOST-1630` and is not re-assessed.

#### Phase 7 — Failure, cancellation, timeout diagnostics and correlation (`FR-8`, `AC-7`)

1. **Operation catalog:** fix the set of logical operations audited (at least): GUI HTTP send
   (`TabsPresenter` → `RequestWorker` → `RequestService` → `HTTPClient`, retry and exhaustion);
   GUI cancel of an in-flight request; WebSocket session start/stop; MCP server start, stop, crash
   restart, and tool call (GUI → `MCPServerManager` → `McpProcessSupervisor` → worker process →
   `MCPServerImpl` / proxy); Git library clone/pull/push (`LibraryPresenter` →
   `LibraryOperationWorker` → `LibraryManagerService` → `GitService` subprocess); daemon startup,
   heartbeat, and `SIGTERM` shutdown; teardown with join timeout and zombie handoff.
2. **Per-event actionability (`M-10`):** for each failure, cancellation, and timeout event on
   those chains, score the six context fields (operation, component, identifier, duration,
   outcome, cause) and visibility at `INFO` vs `DEBUG` using `M-10`.
3. **Sink bypass:** list failure paths that end without any log or metric (signals with no
   logging slot, dialog-only paths, worker-process stderr only, swallowed exceptions); paths in
   `PYPOST-1654`, `PYPOST-1649`, `PYPOST-1646` are cross-referenced only.
4. **Correlation (`M-11`, `M-12`):** build the correlation matrix defined in `Architecture` for
   GUI, daemon, MCP worker, and Git, giving each component a `Linked` / `Partial` / `Unlinked`
   verdict and the identifier (if any) that links it.

#### Phase 8 — `PYPOST-688` baseline delta (`FR-9`, `AC-8`)

1. Growth table: every numeric row of `PYPOST-688` `30-audit-report.md` (modules with loggers,
   calls per level, `print()`, f-strings, Prometheus instruments, allowlist baseline, test
   modules using `caplog`) vs Step 4 values, with absolute and per-kLOC change.
2. Assign a delta state (rubric below) to each of `R-P1-001`–`R-P3-004` (`PYPOST-741`–`752`)
   after verifying the current code, not the ticket status alone.
3. List risks on surfaces `PYPOST-688` did not cover (OTel, daemon, Git library, multi-server
   MCP and worker processes, agent, WebSocket) with state `New`.

#### Phase 9 — Synthesis, dedup, and deliverables (`FR-10`, `AC-1`, `AC-9`, `AC-10`)

1. Classify each confirmed gap with the `P0`–`P3` rubric; fill the finding card fields (ID,
   severity, component, location, operational impact, `PYPOST-688` delta state, cross-audit
   note, remediation direction, ticket).
2. Apply the dedup rule; fill the deferred-item ledger so every sibling-deferred item has a
   finding ID or a `Covered by` key.
3. Write `30-audit-report.md` (Step 4). Steps 5–8 then produce `40-code-cleanup.md`,
   `50-observability.md`, `60-tech-debt.md` with follow-up Jira issues, and the refreshed
   `doc/dev/observability_audit.md`.
4. Confirm `git diff --stat -- pypost/ tests/ scripts/ doc/ Makefile pyproject.toml .github/`
   is empty at the end of Steps 4–7.

### Mandatory — Failing Repro (next Step 3)

**Step 3: N/A — no behavioral change (audit/analysis only).**

`PYPOST-1617` is a read-only observability and logging audit. Per
[10-requirements.md](10-requirements.md) (`AC-10`, Explicit Non-Goals), it changes no production
code, tests, scripts, build files, CI workflows, or (before Step 8) `doc/`. There is no runtime
behavior to change, so there is no desired behavior for a red test to assert, and adding a test
under `tests/` would itself break `AC-10`. Every actionable finding becomes a follow-up Jira
issue in Step 7; each of those tickets runs its own Top-Down Step 3 and writes its own failing
repro before changing code.

---

## Architecture

### Audit execution pipeline

```mermaid
flowchart LR
    P1["Phase 1<br/>Config"] --> P2["Phase 2<br/>Format"]
    P2 --> P3["Phase 3<br/>Severity"]
    P3 --> P4["Phase 4<br/>Volume"]
    P4 --> P5["Phase 5<br/>Redaction"]
    P5 --> P6["Phase 6<br/>Metrics"]
    P6 --> P7["Phase 7<br/>Diagnostics"]
    P7 --> P8["Phase 8<br/>688 delta"]
    P8 --> P9["Phase 9<br/>Synthesis"]
    P9 --> RPT["30-audit-report.md"]
    RPT --> TD["60-tech-debt.md + Jira"]
    RPT --> DOC["doc/dev/observability_audit.md"]
```

Phases 1–7 are independent measurements and may run in any order; Phase 8 needs their numbers;
Phase 9 needs all of them. Phase 3 hands its `DEBUG` policy question to Phase 5, and Phase 6
hands per-component metric coverage to Phase 7.

### Audit modules and interfaces

| Module | Phase | Responsibility | Inputs | Outputs (interface to next phase) |
| --- | --- | --- | --- | --- |
| Entry-Point Config Tracer | 1 | Record logging and uvicorn setup per process | `main.py`, `daemon.py`, `mcp_worker_process.py`, `ui_actions_mcp.py`, `agent/lifecycle.py`, `alert_manager.py`, `models/settings.py` | Entry-point matrix (process, level, format, settings-driven, debug path) |
| Log Inventory Scanner | 2, 3, 4 | AST inventory of logger calls (`M-2`, `M-3`, `M-6`, `M-7`) | `pypost/**/*.py` | Per-call records: path, line, component, level, shape, event, `exc_info`, handler type, loop context |
| Catalog Differ | 2 | Compare emitted events with documented events (`M-5`) | Scanner events, `doc/dev/logging.md` | Catalog-only and code-only event lists |
| Severity Classifier | 3 | Expected vs unexpected labelling, allowlist mapping | Scanner records, `tests/expected_log_allowlist.yaml` | Misclassified-site list, policy text, allowlist impact |
| Volume Reviewer | 4 | Trigger-frequency and bound classification | Scanner loop records, timer/heartbeat paths | Repeated-event table with bound class |
| Sink Redaction Matrix | 5 | Sink × field-class redaction verdicts (`M-9`) | Inventory table 4, masking policy docs, sibling debt | Matrix + uncovered cells |
| Metrics Analyzer | 6 | Instruments, parity, coverage, labels, docs, lifecycle (`M-8`) | `metrics_*.py`, `qt/metrics*.py`, callers, `doc/prometheus_monitoring.md` | Inventory, coverage map, label verdicts, lifecycle table |
| Diagnostics and Correlation Tracer | 7 | Actionability scoring and correlation matrix (`M-10`–`M-12`) | Operation catalog, scanner records, Phase 6 coverage map, IPC messages | Scorecard, context gaps, sink bypasses, correlation verdicts |
| Delta Reconciler | 8 | Growth and six-state closure | `ai-tasks/PYPOST-688/*`, Phases 1–7 outputs | Growth table, `12`-item scorecard, `New` risks |
| Synthesis and Dedup Engine | 9 | Rubric, dedup, ledger, deliverable assembly | All outputs, sibling `60-tech-debt.md` | `30-audit-report.md` |

Scanner records are the single interface between the AST layer and Phases 2–4 and 7: one row
per call with `path`, `line`, `component`, `level`, `shape`, `event`, `has_exc_info`,
`handler` (`none`/`typed`/`broad`), and `loop` (`none`/`for`/`while`). The scanner sources are
kept outside the repository (no `scripts/` edits) and are pasted verbatim into an appendix of
`30-audit-report.md` so that every number can be reproduced.

### Deterministic measurement definitions

All scanners parse files with `ast.parse` and never import `pypost`. They run as
`python3 -I <scanner>.py pypost` from a directory outside the repository.

- **`M-1` Component:** first match wins: `pypost/agent/**` → Agent; `pypost/ui/**`,
  `pypost/main.py`, `pypost/__main__.py` → GUI; stem contains `daemon` → Daemon; stem contains
  `mcp` → MCP; stem contains `git` or `library` → Git / library; otherwise → Core services.
- **`M-2` Logger call:** an `ast.Call` whose `func` is `ast.Attribute` with `attr` in
  `{debug, info, warning, warn, error, exception, critical, log}` and whose receiver is an
  `ast.Name` in `{logger, _legacy_logger, validation_logger}`. The `AlertManager` file logger
  (`self._logger`) is a separate sink and is excluded. Physical LOC is `len(text.splitlines())`.
- **`M-3` Message shape:** applied to the first positional string literal (second for `log`):
  `event_kv` if it matches `^[a-z][a-z0-9]*(_[a-z0-9]+)+(\s|$)` and contains
  `\b[a-z_][a-z0-9_]*=%`; `event_bare` if it matches the event pattern and is one token;
  `event_other` if it matches the event pattern otherwise; `legacy_B` if it matches
  `^[A-Z][A-Za-z0-9]+:`; `legacy_other` otherwise; `fstring` for `ast.JoinedStr`; `nonliteral`
  for anything else. **Conformance** = (`event_kv` + `event_bare`) / all calls.
- **`M-4` Entry-point config:** every `logging.basicConfig`, `dictConfig`, `fileConfig`,
  `setLevel`, `addHandler`, and uvicorn `log_level=` / `log_config=` keyword in `pypost/`,
  attributed to the entry point whose start-up path reaches it.
- **`M-5` Catalog coverage:** documented events = first-column backticked `snake_case` names in
  `doc/dev/logging.md` table rows (`^\|\s*` + backticked name + `\s*\|`); emitted events = first
  token of `event_*` messages. Coverage = documented ∩ emitted over emitted, reported overall and
  for `WARNING`+.
- **`M-6` Repetition context:** a logger call is "in loop" if an ancestor inside the same
  function is `For`, `AsyncFor`, or `While` (nested `def` resets the context); "periodic-named"
  if the enclosing function name matches
  `heartbeat|poll|tick|timeout|supervis|monitor|watch|retry|reconnect|stream|loop|pump|drain`.
- **`M-7` Handler context:** a logger call is inside a handler if it is a descendant of an
  `ExceptHandler`; "broad" if the handler type is absent, `Exception`, or `BaseException`.
  Calls are deduplicated by `(path, line, col)` so nested handlers count once. Traceback present
  = level `exception` or an `exc_info` keyword.
- **`M-8` Instruments and labels:** Prometheus = `Counter` / `Histogram` / `Gauge` /
  `Summary` / `Info` calls in `metrics_registry.py`, name = first argument, labels = third
  positional or `labelnames=`; OTel = `meter.create_*` calls in `metrics_otel.py`, name = first
  argument or `name=`. Protocol parity = public method names per class. Documented instruments =
  backticked first-column names in `doc/prometheus_monitoring.md` tables.
- **`M-9` Redaction verdict:** a sink × field cell is `Redacted` only if every path that writes
  that field to that sink passes through a named helper from inventory table 4 (or an
  equivalent shown by code); one unredacted path makes it `Partial`; no helper makes it
  `Unredacted`.
- **`M-10` Diagnostic actionability:** the **event token** is the first whitespace-delimited
  token of the message literal, taken only for `event_*` messages (`event_kv`, `event_bare`,
  `event_other` under `M-3`), the same rule as `M-5`. Literals whose first token is not a
  `snake_case` event (for example a `%s` template inside the token) have no event token and are
  not categorized. Category = regular-expression search in the token: failure =
  `fail|error|exhaust|abort|crash`, cancellation = `cancel`, timeout = `time(d_)?out`; a token
  can fall in more than one category. Each event is scored on six context fields: **operation**, **component** (logger name counts),
  **identifier**, **duration**, **outcome**, **cause** (exception type or reason code). Verdict:
  `Actionable` = visible at `INFO`+ and has operation, outcome, cause, and an identifier;
  `Partially actionable` = visible at `INFO`+ but missing one or more of those four;
  `Debug-only` = only emitted at `DEBUG`; `Silent` = no log and no metric (sink bypass).
- **`M-11` Identifier fields:** keys in message templates matching `\b<key>=` for
  `request_id`, `session_id`, `operation_id`, `correlation_id`, `trace_id`, `span_id`, `run_id`,
  `job_id`, `call_id`, `server_id`, `worker_id`, `generation`, `tab_id`, `pid`, plus any
  identifier key found by manual trace. Each key is classed **execution** (one value per run of
  an operation) or **entity** (a persistent object such as a saved request or server config).
- **`M-12` Correlation:** see the next section.

### Correlation method (`FR-8`, `AC-7`)

For each operation in the Phase 7 catalog:

1. **Hop list:** write the chain of hops with the boundary type of each hop: same thread,
   Qt signal across threads (`QThread`), `threading.Thread`, process boundary (`spawn` +
   IPC pipe), subprocess (`git`), or network (HTTP/SSE/WebSocket).
2. **Identifier presence:** for each hop, list the identifier keys (`M-11`) in its log events and
   metric labels, and the value source (generated where, passed how).
3. **Propagation check:** a hop is **linked** to the next one if the same execution identifier
   value is logged on both sides. The check is by code: the value is passed through the call,
   signal payload, IPC message (`STARTED`, `START_FAILED`, `STOP`, `HEARTBEAT`,
   `HEARTBEAT_PONG` fields), subprocess environment/arguments, or request header. A shared
   entity identifier (server config ID, saved `request_id`) counts as weak linking only.
4. **Component verdict:** for each of GUI, daemon, MCP worker, and Git:
   `Linked` = every hop that leaves or enters the component carries a shared execution
   identifier; `Partial` = only an entity identifier, a process ID, or a subset of hops;
   `Unlinked` = no shared identifier, so correlation depends on timestamps and logger names.
5. **Cross-process time base:** record whether each process's format includes `%(asctime)s`
   and `%(process)d`, because without a shared identifier timestamp alignment is the only
   fallback (the daemon and MCP worker formats have no timestamp per inventory table 3).

The output is a matrix of components × operations with the verdict, the linking key, and the
first unlinked hop. Designing a correlation scheme (for example tracing) is out of scope; the
remediation direction only names where an identifier must be created and propagated.

### Severity rubric (`P0`–`P3`)

Examples in this table are hypothetical illustrations of each base level. They are not findings
about the current code: whether a verified fact (for example the `basicConfig` sites in inventory
table 3) is a defect, and at which level, is decided only in Phases 1–9 of Step 4.

| Severity | Criteria | Hypothetical examples (base level, before escalation) | Remediation expectation |
| --- | --- | --- | --- |
| **P0 — Critical** | Telemetry actively leaks credentials or secrets at the default level into a persisted or remote sink with no sibling ticket, or observability code can crash, hang, or block a process (start-up, shutdown, or request path) | A credential written to a remote alert sink at `INFO`; a metrics-endpoint bind failure that aborts application start-up; a logging handler that deadlocks on exit | Immediate blocker ticket |
| **P1 — High** | Failures, cancellations, or timeouts of a core operation (an operation in the Phase 7 catalog) are `Silent` or `Debug-only` at the default level; a sink exposes sensitive fields at `DEBUG`/`WARNING` without a sibling ticket; unbounded repetition at `WARNING`+ that can flood logs; metrics lost or threads left running on normal shutdown; `ERROR` used for an expected condition on a hot path that keeps the allowlist inflated | A child-process crash visible only on that process's own stderr; a core-operation (Phase 7 catalog) failure visible only at `DEBUG` under the production default level; a retry loop that logs `WARNING` on every attempt without a bound | High-priority Debt ticket |
| **P2 — Medium** | `Partially actionable` diagnostics (missing identifier, duration, or cause); component `Unlinked` for correlation; inconsistent level/format between entry points; free-form or identity metric labels; metrics missing for a component's failure outcomes; documentation inventory drift that misleads operators; missing traceback on unexpected faults not covered by `PYPOST-1654` | A configuration option that does not take effect in one process; operator documentation that is out of date with emitted telemetry; a failure event logged without its duration | Scheduled Debt ticket |
| **P3 — Low** | Legacy message shapes, catalog gaps for `DEBUG`/`INFO` events, cosmetic naming, `DEBUG`-only repetition, minor doc drift | A message that starts with a class-name prefix instead of an event token; a catalog row for an event that is no longer emitted | Low-priority hygiene ticket or accepted note |

**Doc-drift tie-break:** drift in operator-facing docs (`doc/prometheus_monitoring.md` and other
operator runbooks) is `P2`; drift in the developer event catalog (`doc/dev/logging.md`) is `P3`.

**Escalation rule (objective, applied once, after the base level is fixed):**

1. **Scope:** a finding whose base level is `P2` or `P3` is raised by exactly one level (`P3` →
   `P2`, `P2` → `P1`) when the module of its cited location is in the **escalation set**. The set
   is decided by file path alone and serves the Proportionality non-functional requirement in
   [10-requirements.md](10-requirements.md). It is the union of:
   - every module that `M-1` assigns to the **Daemon**, **MCP**, or **Git / library** component
     (`4` + `28` + `14` = `46` modules in inventory table 1);
   - the HTTP request execution modules, named explicitly because `M-1` assigns them to Core
     services: `pypost/core/request_service.py`, `pypost/core/http_client.py`,
     `pypost/core/http_transport_abort.py`, `pypost/core/http_sse.py`, and
     `pypost/core/qt/worker.py` (`RequestWorker`).

   Every other module is out of scope, including `M-1` GUI and Agent modules that appear as hops
   in an `M-12` step 1 hop list (for example `pypost/ui/presenters/library_presenter.py` in the
   Git library chain). A module in the set is in scope whichever operation reaches it.
2. **No double counting:** escalation does not apply when the matched base criterion already
   names core operations (the `P1` "core operation" criterion), and never to a `P1` or `P0` base
   level.
3. **No promotion into `P0`:** a finding is `P0` only when the `P0` criteria (leak at the default
   level, crash, hang, or block) are independently met; escalation alone never produces `P0`.
4. **Worked cases:** a `P2` "failure event logged without its duration" in
   `pypost/core/git_service.py` (`M-1` Git / library) becomes `P1`; a `P3` class-name prefix in
   `pypost/core/qt/daemon_runtime.py` (`M-1` Daemon) becomes `P2`; a `P2` finding in
   `pypost/core/http_client.py` reached from the MCP proxy becomes `P1` (explicit HTTP list); a
   `P2` finding in `pypost/ui/presenters/library_presenter.py` stays `P2` (`M-1` GUI, outside the
   set even though it is a Git library hop); a `P1` "core-operation failure is `Debug-only`" in
   `pypost/core/qt/daemon_runtime.py` stays `P1`.

Findings fully covered by a sibling ticket get no severity of their own; they appear as
`Covered by <key>`.

### Delta-status rubric against `PYPOST-688`

`AC-8` requires four closure states; `New` and `Retired / Superseded` are added so that every
row has exactly one state, matching `PYPOST-1615` and `PYPOST-1616`.

| State | Definition | Verification rule |
| --- | --- | --- |
| **Resolved** | The `PYPOST-688` defect is fixed and holds everywhere in the current tree | Code inspection shows the fix on every path; no new instance of the same defect class |
| **Partially resolved** | Fixed at the original site, but residual or new instances remain, or enforcement is partial | Original site fixed; at least one remaining instance cited with file:line |
| **Persistent** | Materially unchanged | Same defect still present at the original or equivalent site |
| **Regressed** | Was fixed or compliant, now worse | Fix reverted, or the metric worsened (for example density per kLOC) |
| **New** | Risk on a surface `PYPOST-688` did not cover | Surface is OTel, daemon, Git library, multi-server MCP / worker, agent, or WebSocket |
| **Retired / Superseded** | Target removed or replaced by a different design | Target symbol or file absent, replacement cited |

The ticket status in Jira is recorded alongside but never decides the state; only current code
does. The `12` items are `R-P1-001` (`PYPOST-741`), `R-P1-002` (`742`), `R-P2-001`–`R-P2-006`
(`743`–`748`), and `R-P3-001`–`R-P3-004` (`749`–`752`).

### Deferred-item accounting ledger (`AC-9`)

Step 4 fills this table; no row may be left empty.

| Deferred item | From | Phase | Resolution (finding ID or `Covered by <key>`) |
| --- | --- | --- | --- |
| `ERROR` vs `WARNING` severity policy | `PYPOST-1616`, `PYPOST-1615` | 3 | Step 4 |
| Runtime severity hygiene vs test allowlist | `PYPOST-1615` | 3 | Step 4 |
| `DEBUG` logging policy | `PYPOST-1614` | 3, 5 | Step 4 |
| Log-sink hygiene as a whole | `PYPOST-1614` | 5 | Step 4 |
| Cross-component event correlation | `PYPOST-1614` | 7 | Step 4 |
| `MetricsRegistry` label hygiene | `PYPOST-1614` | 6 | Step 4 |
| `/metrics` operational posture | `PYPOST-1614` | 6 | Step 4 |

### Target `30-audit-report.md` structure (Step 4)

1. **Header and executive summary (`AC-1`):** date, scale, gate results, top risks, verdict.
2. **Scope, non-goals, boundaries, methodology (`AC-1`, `AC-10`):** sibling map, `M-1`–`M-12`.
3. **Logging configuration (`AC-2`):** entry-point matrix and findings.
4. **Format and severity (`AC-3`):** conformance per component, catalog coverage, severity
   classification, recommended policy, allowlist effect.
5. **Volume and rate limiting (`AC-4`).**
6. **Redaction across sinks (`AC-5`):** sink × field matrix with sibling cross-references.
7. **Metrics (`AC-6`):** inventory, parity, coverage, labels, docs, lifecycle, `/metrics`.
8. **Diagnostics and correlation (`AC-7`):** scorecard, context gaps, sink bypasses, matrix.
9. **`PYPOST-688` delta (`AC-8`):** growth table, `12`-item scorecard, `New` risks.
10. **Prioritized findings and ledger (`AC-9`):** summary table, finding cards, deferred ledger.
11. **Appendix:** scanner source and exact commands.

### Non-intrusiveness and audit integrity controls

- **Make-only for repository operations:** gates run as
  `td-log run test --task PYPOST-1617 -- make <target>`; no raw `pytest`, `flake8`, `mypy`, or
  `pip`. Read-only `grep`, `find`, `wc`, and `python3 -I` AST scanners outside the repository are
  inspection, not repository operations.
- **No runtime capture against production:** the audit does not start the GUI, daemon, or
  servers to collect logs; runtime evidence is limited to existing `make` gate output.
- **Working-tree preservation:** Steps 2–7 write only under `ai-tasks/PYPOST-1617/`; Step 8
  writes `doc/dev/observability_audit.md`. `git diff --stat -- pypost/ tests/ scripts/ doc/
  Makefile pyproject.toml .github/` must be empty at each gate through Step 7.
- **Evidence hygiene:** every number in `30-audit-report.md` comes from a Step 4 run of the
  instruments above; Step 2 numbers are quoted only as the comparison snapshot.

---

## Q&A

| Question | Answer |
| --- | --- |
| Why is Step 3 `N/A — no behavioral change (audit/analysis only)`? | The task changes no runtime behavior and `AC-10` forbids edits to `tests/`; a red test would violate the audit boundary. Follow-up tickets created in Step 7 each write their own failing repro. |
| Why AST instead of the `rg` commands in `doc/dev/logging.md`? | `rg` counts text occurrences: it misses multi-line calls for shape analysis, cannot see handler or loop context, and counts commented code. The AST count (`1,382`) equals the word-boundary text count `grep -rowE '\blogger\.(debug\|info\|warning\|error\|exception\|critical\|log)' pypost/ \| wc -l` (`1,379`) plus the `3` calls on the two alternate receivers (`_legacy_logger` `2`, `validation_logger` `1`), which confirms the AST rule. A plain `grep -ro 'logger\.' pypost/ \| wc -l` gives `1,392` because it also matches `10` non-call occurrences (table 2). |
| Why does the component rule put `pypost/ui/mcp_*` under GUI, not MCP? | The rule is by process role first (GUI widgets run in the GUI process), then by domain. This keeps "GUI vs MCP worker" correlation verdicts meaningful. Per-domain views can be produced from the same records. |
| `doc/prometheus_monitoring.md` says `44` instruments but `47` rows are documented and code has `67`. Which is used? | Code (`67`) is the source of truth; the doc headline and the `20` undocumented instruments are a documentation-alignment item in Phase 6. |
| The OTel backend has no production caller. Is it still in scope? | Yes. `FR-6`/`FR-7` require parity and lifecycle assessment; Phase 6 records it as test-only wiring and assesses flush/shutdown readiness for when it is wired. Whether wiring it is desirable is a remediation direction, not a design. |
| Is the `/metrics` endpoint's missing authentication assessed? | No. It is `PYPOST-1630`. Phase 6 covers bind behavior, lifecycle, exposure in each run mode, and what labels reveal. |
| Why not run the `ERROR` log guardrail verifier to measure runtime `ERROR` volume? | No `make` target runs it (CI-only; local wiring is `PYPOST-1635`), and raw script invocation is not allowed. Phase 3 maps the `41` allowlist rules and the documented `195` baseline statically. |
| Does `request_id` in logs give correlation? | Not by itself. The `23` verified occurrences are saved-request identities in GUI and collection code (entity identifiers). `M-11` separates entity from execution identifiers so that correlation verdicts are not inflated. |
