# PYPOST-1617: Observability and Logging Audit Report

- **Task:** `PYPOST-1617` — Audit: observability and logging (Epic `PYPOST-1612`)
- **Audit date:** 2026-12-07 (Step 4 run; Step 2 snapshot 2026-12-06)
- **Scope:** strictly read-only audit of `pypost/` (`333` modules, `70,191` physical LOC, `1,382`
  logger calls, `67` Prometheus and `67` OpenTelemetry instruments), the five process entry
  points, every telemetry sink, `doc/dev/logging.md`, `doc/prometheus_monitoring.md`, and
  `tests/expected_log_allowlist.yaml`.
- **Baseline:** `PYPOST-688` (`2026-06-12`, [doc/dev/observability_audit.md](../../doc/dev/observability_audit.md),
  [PYPOST-688/30-audit-report.md](../PYPOST-688/30-audit-report.md)) and its `12` follow-ups
  `R-P1-001`–`R-P3-004` (`PYPOST-741`–`PYPOST-752`).
- **Plan followed:** [20-architecture.md](20-architecture.md) — `9` phases, measurements `M-1`–`M-12`,
  correlation method, `P0`–`P3` rubric with doc-drift tie-break and escalation rule, six-state
  delta rubric, deferred-item ledger.
- **Non-intrusiveness (`AC-10`):** zero edits to `pypost/`, `tests/`, `scripts/`, `doc/`, build
  files, or `.github/`; all helper scanners ran with `python3 -I` from outside the repository.

---

## 1. Executive Summary

PyPost's logging surface grew about fourfold since `PYPOST-688` (`331` → `1,382` logger calls,
`47` → `179` logger modules) while keeping a strong format baseline: `88.3%` of calls follow the
`snake_case_event key=value` convention, there are `0` f-string or non-literal messages and `0`
`print()` calls, and both metrics backends expose the same `67` instruments behind a `61`-method
protocol with identical label keys on all `67` instruments. Five of the twelve `PYPOST-688`
follow-ups are resolved.

The gaps are in the surfaces `PYPOST-688` did not cover and in cross-cutting policy:

- **Severity:** `77` of `153` `ERROR`/`exception` calls (`50.3%`) record expected conditions.
  One failed HTTP request produces at least two `ERROR` records (`N+2` with `N` retries: `N+1`
  per-attempt plus `1` request-level). The allowlist header attributes at least `48` of its `195`
  baseline records to expected conditions.
- **Process-mode MCP and daemon visibility:** process-mode MCP workers record metrics into
  `NullMetrics` and log at a fixed `WARNING` level with no timestamp, PID, or instance ID. The
  daemon ignores `settings.log_level` and has no supported way to enable `DEBUG`. No entry point
  writes application logs to a file.
- **Metrics coverage:** MCP worker supervision has only the aggregate
  `mcp_server_instances{state="failed"}` gauge, with no per-reason counter for exits, restarts,
  heartbeat timeouts, or memory kills. Daemon runtime and Git subprocess failures have no metric.
  Two documented WebSocket counters are never incremented. GUI sends are counted twice in
  `requests_sent_total` and `responses_received_total`.
- **Correlation:** no execution identifier crosses any component boundary
  (`correlation_id`/`operation_id`/`trace_id` = `0`). The MCP worker is `Unlinked`.
- **Redaction:** a resolved WebSocket handshake URL (query tokens included) is logged raw at
  `ERROR`. Alert webhook failures log the webhook URL's userinfo and path at `WARNING`, and the
  `requests` exception text adds its query. URL redaction differs by sink and level, the helpers
  use different secret-pattern sets, and the documented `DEBUG` policy permits full URLs.

**Overall verdict: MODERATE RISK.** The format and inventory baselines are strong. The gaps are
in production diagnosability of the newer long-running components and in the absence of a
severity, redaction, and correlation policy.

| Severity | Count | Key themes |
| --- | ---: | --- |
| **P0 — Critical** | **0** | No default-level credential leak to a persisted or remote sink; no observability code that crashes or blocks a process. The daemon's metrics bind fail-fast is documented design (`doc/dev/daemon.md:283-285`). |
| **P1 — High** | **10** | Resolved WebSocket URL logged raw at `ERROR` (`F-P1-001`); `ERROR` for expected conditions and amplification (`F-P1-002`); process-mode MCP metrics dropped (`F-P1-003`); no per-reason failure counters for MCP supervision and no failure metrics for daemon and Git (`F-P1-004`); fragmented entry-point logging config (`F-P1-005`); failure events without identifier or duration (`F-P1-006`); no cross-component correlation, MCP worker `Unlinked` (`F-P1-007`); per-call `WARNING`/`ERROR` on inbound MCP path without limiter (`F-P1-008`); double-counted HTTP counters (`F-P1-009`, re-rated from `F-P2-003`); alert webhook URL userinfo, path, and query at `WARNING` (`F-P1-010`). |
| **P2 — Medium** | **7** | Non-uniform redaction across sinks, levels, and helper pattern sets, `DEBUG` policy (`F-P2-001`); free-form `function_name` metric label (`F-P2-002`); operator metrics doc drift (`F-P2-004`); two dead WebSocket counters (`F-P2-005`); test-only OTel backend (`F-P2-006`); legacy and dynamic event shapes on HTTP/MCP error paths (`F-P2-007`); per-item `INFO` events on every inbound MCP tool call (`F-P2-008`). |
| **P3 — Low** | **3** | Legacy message shapes outside the escalation set (`F-P3-001`); developer event catalog drift (`F-P3-002`); GUI and agent log-level hygiene (`F-P3-003`). |
| **Total** | **20** | **0 P0, 10 P1, 7 P2, 3 P3.** Deduplicated against the `13` sibling tickets (§ 10.5). |

`PYPOST-688` delta: **5 Resolved, 6 Partially resolved, 1 Regressed, 0 Persistent** (§ 9.2).

### Live Make Quality Gate Snapshot

All gates ran as `td-log run test --task PYPOST-1617 -- make <target>` on 2026-12-07 with no
modification of tracked files.

| Gate | Exit | Verified output |
| --- | ---: | --- |
| `make lint` | `0` | `Test lint OK (408 accepted legacy occurrences).`; `flake8 --jobs=1 pypost/` clean; `Markdown lint OK (17 files checked).`; `Relative link check OK (19 files checked).` |
| `make typecheck` | `0` | `mypy baseline OK (175 known errors in pypost/core, pypost/models, pypost/ui)` |
| `make check-baseline-metrics` | `0` | `audit_baseline_metrics.py --check` passed |
| `make verify-ai-tasks` | `0` | `ai-tasks artifacts baseline OK (558 completed tasks; 2 grandfathered legacy gaps)` |
| `make test` | `2` | `Total Files: 513 \| Passed: 492 \| Failed: 14 \| Skipped: 7`, wall clock `337.64s` |

The `14` failing test files reproduce on an unmodified tree (only untracked `ai-tasks/` exists),
so they are pre-existing at `HEAD` and unrelated to this audit. They are recorded here for triage
per the failing-tests procedure, not fixed:

| Failure class | Files | Open Jira issue (dedupe, `NON-BLOCKER — pre-existing`) |
| --- | --- | --- |
| Package or seed inventory mismatch with tracked `pypost/ui/{models,views,workers}` | `test_bundled_examples_packaging.py`, `test_makefile_install_seed_contract.py` | [PYPOST-1474](https://pypost.atlassian.net/browse/PYPOST-1474) |
| Lock drift (`make check-lock-dev` exit `2`) | `test_lockfile_verification.py` | [PYPOST-1567](https://pypost.atlassian.net/browse/PYPOST-1567) |
| Recorded-LOC snapshot drift | `test_solid_audit_baseline.py`, `test_pypost_1077_verification_artifacts.py`, `test_pypost_1287_failing_repro.py` | [PYPOST-1554](https://pypost.atlassian.net/browse/PYPOST-1554) |
| Native GUI crashes or deleted Qt objects (`-11`, `-7`, `libshiboken`) | `test_env_dialog.py`, `test_tabs_presenter_response_display.py`, `test_response_search_flow_integration.py`, `test_mcp_process_isolation_repro.py` | [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) (isolation also [PYPOST-1639](https://pypost.atlassian.net/browse/PYPOST-1639)) |
| Port contention (`Errno 98`) and parallel MCP process stress | `test_mcp_process_autorestart_repro.py`, `test_mcp_process_reconfigure_repro.py`, `test_mcp_process_stress_10x.py` | [PYPOST-1553](https://pypost.atlassian.net/browse/PYPOST-1553), [PYPOST-1552](https://pypost.atlassian.net/browse/PYPOST-1552), [PYPOST-1639](https://pypost.atlassian.net/browse/PYPOST-1639) |
| Tooltip wording assertion | `test_hidden_fields_syntax_validation_repro.py` | [PYPOST-1566](https://pypost.atlassian.net/browse/PYPOST-1566) |

Triage (orchestrator, `2026-12-07`): the run tree had no tracked-file edits versus `HEAD`
`2a6e3465`, so this run is the baseline run. A per-file Jira text search found an open Debt issue
naming every one of the `14` files, so no new failing-test issue is filed (dedupe rule).

---

## 2. Scope, Non-Goals, Boundaries, and Methodology

### 2.1 Audited Footprint (`M-1`)

| Component (`M-1`) | Modules | LOC | Logger calls | Conformance (`M-3`) |
| --- | ---: | ---: | ---: | ---: |
| GUI | 144 | 33,733 | 601 | 86.5% |
| Core services | 132 | 20,638 | 465 | 85.2% |
| MCP | 28 | 7,622 | 143 | 93.7% |
| Git / library | 14 | 4,587 | 103 | 99.0% |
| Agent | 11 | 3,015 | 58 | 100.0% |
| Daemon | 4 | 596 | 12 | 83.3% |
| **Total** | **333** | **70,191** | **1,382** | **88.3%** |

The escalation set of the severity rubric has `51` modules: the `46` modules `M-1` assigns to
Daemon, MCP, or Git / library, plus the `5` explicit HTTP request execution modules.

### 2.2 Explicit Non-Goals

Per [10-requirements.md](10-requirements.md): no code, test, script, build, CI, or `doc/` edits
(docs change only in Step 8); no re-ticketing of sibling findings; no security re-audit
(authentication of `/metrics` and MCP endpoints is `PYPOST-1630`); no test-harness re-audit
(`PYPOST-1615`); no performance benchmarking (label cardinality is judged by review only); no
new telemetry design (tracing, aggregation, dashboards); no implementation patches.

### 2.3 Cross-Audit Boundaries

Every candidate finding was checked against the `13` sibling tickets listed in
[10-requirements.md](10-requirements.md). A candidate whose file, symbol, and defect class match a
ticket is recorded as `Covered by <key>`; a different defect in the same file is a new finding
that names the ticket it is distinct from. The full per-key ledger is § 10.5.

### 2.4 Methodology

- **Gates:** `make lint`, `make typecheck`, `make check-baseline-metrics`, `make verify-ai-tasks`,
  `make test` through `td-log` (§ 1). No raw `pytest`, `flake8`, `mypy`, or `pip`.
- **Instruments:** nine read-only AST scanners (appendix § 11.2; `label_parity.py` and
  `repr_rule.py` added in fix round 1) implementing `M-1`–`M-11`
  exactly as defined in [20-architecture.md](20-architecture.md), plus `grep`/`sed -n` for
  file:line verification and `git show` for one documentation history check.
- **Manual tracing:** every entry point (Phase 1), every sink write path (Phase 5), metrics
  lifecycle callers (Phase 6), and the Phase 7 operation chains were traced by reading code.
- **Rubrics:** `P0`–`P3` with the doc-drift tie-break and the escalation rule applied once after
  the base level; six-state delta rubric for `PYPOST-688`. Every card names the rubric criterion
  that fixes its base level.
- **Escalation rule as applied (one rule for every card):** a finding whose base level is `P2` or
  `P3` rises by exactly one level when **any** `pypost/` module cited as evidence in its
  **Location** field is in the `51`-module escalation set (§ 2.1). The test is by file path only,
  as the plan's rule 1 defines it. Documentation files, `README.md`, and modules outside the set
  never trigger it. `pypost/agent/ui_actions_mcp.py` is outside the set because `M-1` assigns
  `pypost/agent/**` to Agent before the `mcp` stem test. The rule never applies to a `P1` or `P0`
  base and never produces `P0`. § 10.2 shows base → final for every card.
- **Finding IDs after fix round 1:** IDs encode the final severity. `F-P2-003` (double-counted
  HTTP counters) was re-rated to `P1` by the rule above and is now `F-P1-009`; the ID
  `F-P2-003` is retired and not reused. `F-P1-010` and `F-P2-008` are new findings from the
  Phase 5 pattern comparison (§ 6.4) and the Phase 4 `INFO` classification (§ 5.1).

### 2.5 Step 2 → Step 4 Inventory Reconciliation

Every AST figure of the Step 2 snapshot reproduced exactly: `333` modules, `70,191` LOC, `179`
logger modules, `1,382` calls (`493`/`450`/`286`/`129`/`24`), `19` `exc_info`, `0` f-strings,
`0` `print()`, shapes `1,133`/`87`/`66`/`17`/`79`, `1,108` distinct events, catalog
`245`/`240`/`5`/`868`, `67`/`67` instruments, `61` methods, `28` label keys, `10` unlabelled,
`47` doc rows, `20` undocumented, `121` in-loop calls in `47` modules (`31` in `while`), `40`
periodic, `233` in handlers (`121` broad), `57`/`24` `ERROR` without `exc_info`, failure `285`
/ cancel `68` / timeout `22`, `58` duration-bearing messages, identifiers `generation` `33`,
`request_id` `23`, `pid` `21`, `session_id` `7`, `server_id` `3`, `tab_id` `2`, allowlist
`195` + `5` with `41` rules, `38` redaction helper definitions.

Five Step 2 statements needed correction. None is code drift since 2026-12-06:

| Step 2 statement | Step 4 value | Explanation |
| --- | --- | --- |
| MCP IPC message types: `STARTED`, `START_FAILED`, `STOP`, `HEARTBEAT`, `HEARTBEAT_PONG` (`5`) | `15` types in `MsgType` (`mcp_worker_ipc.py:60-76`) | Step 2 listed only the lifecycle subset. The full set adds `START`, `UPDATE_TOOLS`, `UPDATE_VARIABLES`, `DEBUG_ABORT`, `DEBUG_HANG`, `ACK`, `WORKER_ERROR`, `EXITED`, `VERSION_MISMATCH`, `ACTIVITY_RECORDED`. No type carries a correlation field (§ 8.4). |
| `git_service.py` has `2` `subprocess.run`/`Popen` sites | `1` spawn call (`git_service.py:207`) | The second Step 2 hit is the type annotation `subprocess.Popen[str]` at `git_service.py:124`. |
| Agent sidecar config `ui_actions_mcp.py:534` `basicConfig(INFO, GUI format, stderr)` | That call is a runtime no-op | `ui_actions_mcp.py:28` imports `pypost.agent.lifecycle`, which imports `pypost.main` (`lifecycle.py:35`), so `main.py:36` configures the root logger first (AST import trace, § 11.2). The effective values are identical today. |
| Catalog-only events `5` (stale docs) | `1` stale, `2` dynamic, `1` emitted outside `pypost/`, `1` non-event | `dot_path_segment_rejected` and `blank_path_segment_rejected` are emitted through a dynamic `%s` event at `http_client.py:162`. `agent_e2e_fixture_ready` is emitted at `tests/_pytest_plugins/agent_e2e.py:37,51`, the module its catalog row names (`doc/dev/logging.md:104`); `M-5` scans only `pypost/`, so it is not stale. `key_id` is a Sensitive Data table row, not an event. Only `main_window_exit_storage_idle` (`doc/dev/logging.md:85`) is stale. |
| Identifier keys (`M-11` list) | `instance_id` `71`, `library_id` `84` added | Found by the manual-trace clause of `M-11`; both are entity identifiers (§ 8.4). |

---

## 3. Logging Configuration (`AC-2`, `FR-1`)

### 3.1 Entry-Point Matrix (`M-4`)

| Entry point | Config site | When | Level | Format | `settings.log_level` | Supported `DEBUG` path | Uvicorn threads |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Desktop GUI | `main.py:36` `basicConfig` | Import time | `INFO` | `%(asctime)s %(name)s %(levelname)s %(message)s` | Applied once in `compose_app` (`main.py:80-82`) | Edit `log_level` in the settings file and restart; no UI field, env var, or CLI flag | `log_level="warning"`, `log_config=None` (`metrics_server.py:316-317`, `core/qt/mcp_server.py:326-327`) |
| Headless daemon | `daemon.py:34` `basicConfig(level=INFO, stream=sys.stderr)` | `main()` | `INFO` | Python default `%(levelname)s:%(name)s:%(message)s` (no timestamp) | Not read | None | Metrics server via `daemon_runtime.py:148` |
| MCP worker process (`spawn`) | `mcp_worker_process.py:151` `basicConfig(level=WARNING)` | `worker_main()` | `WARNING` (fixed) | Python default (no timestamp, no PID) | Not propagated: no level field in the `START` message | None | `mcp_worker_process.py:87-88` |
| Agent-UI MCP sidecar | `ui_actions_mcp.py:534` (no-op) → effective `main.py:36` | Import time via `lifecycle.py:35` | `INFO` | GUI format | Not applied | None | `ui_actions_mcp.py:430-431` |
| Agent session (in-process) | Inherits root | — | Inherited | Inherited | Disabled (`apply_log_level=False`, `lifecycle.py:164`) | Inherited | Shares GUI composition |
| Alert file sink | `alert_manager.py:73-99` `RotatingFileHandler`, `propagate=False` | `AlertManager` init | `INFO` | JSON lines | N/A | N/A | N/A |

`M-4` finds exactly one `addHandler` in `pypost/` (`alert_manager.py:99`). **No entry point
attaches a file handler for application logs**; every application log goes only to `stderr`.
`MCP` execution mode defaults to `thread` (`models/settings.py:141`); process mode is opt-in.

### 3.2 Production vs Debug Runs

| Entry point | Operator sees at default level | Path to `DEBUG` |
| --- | --- | --- |
| GUI | `INFO`+ on `stderr` (lost when not started from a terminal) | Settings-file edit + restart; invalid values silently fall back to `INFO` (`main.py:32-33`) while `log_level_applied` logs the raw value (`main.py:82`) |
| Daemon | `INFO`+ without timestamps | No supported path |
| MCP worker | `WARNING`+ only, without timestamp, PID, or instance ID; worker-side `INFO` events (tool-call execution in `MCPServerImpl`, `RequestService`, `HTTPClient`) never appear even when the parent runs at `DEBUG` | No supported path |
| Agent sidecar and session | `INFO`+ | None (by design for the session; sidecar has no option) |

### 3.3 Consistency Checks

| Rule (Phase 1 step 3) | Result |
| --- | --- |
| One timestamped format across processes | **Fail** — two formats; daemon and worker have no `%(asctime)s`; no format has `%(process)d` |
| One documented default level | **Fail** — `INFO` (GUI, daemon, sidecar) vs `WARNING` (worker) |
| `spawn` children inherit or deliberately override the parent level | **Fail** — override is fixed, not derived from the parent |
| Import-time `basicConfig` in `main.py` does not pre-empt other entry points | **Fail (latent)** — pre-empts the sidecar; no behavioral difference today |
| Uvicorn loggers aligned | **Pass** — every server uses `log_config=None`, `log_level="warning"` (`PYPOST-1081`) |

**Documentation drift:** the `Log Format` section of `doc/dev/logging.md:17-29` documents only
the `main.py` configuration and does not mention the daemon, worker, or sidecar.

Findings: `F-P1-005` (daemon and worker config, no file sink), `F-P3-003` (GUI and sidecar
hygiene), `F-P3-002` (doc drift).

---

## 4. Format and Severity (`AC-3`, `FR-2`, `FR-3`)

### 4.1 Shape Conformance per Component (`M-3`)

| Component | Calls | `event_kv` | `event_bare` | `event_other` | `legacy_B` | `legacy_other` | Conformance |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GUI | 601 | 472 | 48 | 51 | 3 | 27 | 86.5% |
| Core services | 465 | 373 | 23 | 10 | 11 | 48 | 85.2% |
| MCP | 143 | 127 | 7 | 2 | 3 | 4 | 93.7% |
| Git / library | 103 | 99 | 3 | 1 | 0 | 0 | 99.0% |
| Agent | 58 | 52 | 6 | 0 | 0 | 0 | 100.0% |
| Daemon | 12 | 10 | 0 | 2 | 0 | 0 | 83.3% |
| **Total** | **1,382** | **1,133** | **87** | **66** | **17** | **79** | **88.3%** |

Level split per component: GUI `info` `273` / `debug` `187` / `warning` `112` / `error` `28` /
`exception` `1`; Core `187`/`114`/`107`/`52`/`5` (debug/info/warning/error/exception); MCP
`47`/`28`/`26`/`30`/`12` (info/debug/warning/error/exception); Git `39`/`29`/`28`/`7`
(debug/warning/info/error); Agent `30`/`9`/`8`/`5`/`6` (info/debug/warning/error/exception);
Daemon `7`/`4`/`1` (error/warning/info).

`M-3` is strict: `63` of the `66` `event_other` messages carry literal `key=value` pairs (for
example `builtin_collections_unavailable reason=no_root`), so effective conformance is about
`92.8%` (`1,283 / 1,382`). Rule adherence beyond shape: `0` f-strings; outcome suffixes are common
(`_failed` `225`, `_completed` `87`, `_started` `80`, `_cancelled` `52`) but synonyms coexist
(`_succeeded` `24`, `_success` `11`, `_finished` `7`; `_timeout` `20` vs `_timed_out` `2`;
`_error` `22`).

**`event_kv` false-positive sample (Phase 2 step 2).** Method: the `1,133` `event_kv` records
sorted by `(path, line)` and sampled with `random.Random(1617).sample(records, 20)` (§ 11.1).
Each sampled message was read in full to check that its first token is an event name and not
a sentence fragment. Result: **`0` of `20` false positives** (sites relative to `pypost/`).

| # | Site | Level | First token |
| ---: | --- | --- | --- |
| 1 | `ui/widgets/fold/format_detector.py:87` | `debug` | `detect_body_format` |
| 2 | `core/qt/environment_storage_gateway.py:173` | `debug` | `environment_storage_gateway_operation_started` |
| 3 | `core/qt/websocket_transport.py:81` | `warning` | `websocket_transport_socket_error` |
| 4 | `core/mcp_process_supervisor.py:1231` | `exception` | `mcp_supervisor_worker_restarted_callback_error` |
| 5 | `ui/dialogs/import_collection_variables_dialog.py:703` | `debug` | `collection_variable_import_select_all` |
| 6 | `core/local_overlay_manager.py:84` | `warning` | `overlay_secret_decrypt_failed` |
| 7 | `core/mcp_process_supervisor.py:617` | `exception` | `mcp_ipc_reader_error` |
| 8 | `ui/widgets/websocket/stream_model.py:134` | `debug` | `websocket_stream_model_batch_appended` |
| 9 | `ui/widgets/variable_autocomplete_line_edit.py:195` | `info` | `variable_autocomplete_selected` |
| 10 | `ui/widgets/response_mask_controller.py:427` | `debug` | `click_to_reveal_toggle` |
| 11 | `core/storage.py:358` | `info` | `load_environments_with_errors_completed` |
| 12 | `ui/widgets/fold/fold_worker.py:112` | `debug` | `fold_scan_worker_failed` |
| 13 | `core/mcp_client_service.py:88` | `error` | `mcp_operation_failed` |
| 14 | `core/request_manager.py:196` | `info` | `rename_request_succeeded` |
| 15 | `ui/presenters/tabs_presenter.py:644` | `info` | `new_tab_action_completed` |
| 16 | `core/websocket_sequence.py:172` | `info` | `compile_sequence_plan_completed` |
| 17 | `ui/widgets/websocket/stream_model.py:117` | `debug` | `websocket_stream_model_eviction_signaled` |
| 18 | `ui/workers/collection_fetch_worker.py:44` | `debug` | `collection_variable_fetch_worker_cancelled` |
| 19 | `core/mcp_server_registry.py:658` | `error` | `mcp_registry_refresh_collection_variables_failed` |
| 20 | `ui/presenters/tabs_presenter.py:634` | `info` | `new_tab_action_triggered` |

A full-population cross-check over all `1,133` `event_kv` messages lists those with any token
after the event that is not `key=value`. It finds `6` (`0.5%`), and every one starts with a
genuine event token. `5` append a prose tail: `alert_manager.py:86`, `metrics_server.py:205`
(`— …` explanation), `library_manifest.py:92,105` (`path=%s: Library-level … deprecated`), and
`history_manager.py:334` (`history_manager_flush waiting thread_id=%s`). The sixth,
`function_expression_resolver.py:212`, is a `span=(%d, %d)` tuple. Hybrid shapes do not change
the `M-3` counts; they fall under `F-P3-001` remediation.

**`%r` rule check (Phase 2 step 3).** `doc/dev/logging.md:44` says "Values with spaces or
special chars use **`%r`** or quoting in docs". `repr_rule.py` (§ 11.2) pairs every
`key=%<conv>` placeholder in an `M-2` literal message with its positional argument:

| Measure | Count |
| --- | ---: |
| Keyed placeholders (`key=%…`) in logger messages by conversion (`%s` / `%d` / `%r` / float) | `1,774` / `725` / `22` / `59` |
| `%r` placeholders (in `20` calls) | `22` |
| `%s` placeholders formatting exception text (`exc`, `e`, `err`, `str(exc)`) | `128` (`error=` `79`, `reason=` `42`, `detail=` `5`, `error_msg=` `2`) |
| `%s` placeholders formatting name, path, or message keys (`name`, `path`, `file`, `message`, `detail`, `stderr`, `*_name`, `*_path`) | `256` (`path` `99`, `env_name` `34`, `name` `25`, `collection_name` `17`, `file` `11`, `message` `10`, other `60`) |
| Upper bound of values that can contain spaces but use `%s` | `384` placeholders in `324` calls across `87` modules (`info` `123`, `warning` `90`, `error` `89`, `debug` `80`, `exception` `2`) |

The `22` `%r` placeholders are `url=%r` `15` (`http_client.py:162,200,269,287,305,323`;
`request_service.py:118,140,166,188,209,219,233,339,391`), `value=%r` `3`
(`request_editor.py:650,666,669`), `request_name=%r` `2` (`alert_manager.py:123`,
`request_service.py:339`), `endpoint=%r` `1` (`alert_manager.py:123`), and `prefix=%r` `1`
(`mcp_server_headers_table.py:232`). The top modules using `%s` for such values are
`import_collection_variables_dialog.py` (`23`), `storage.py` (`19`), `local_overlay_manager.py`
(`18`), `collection_variable_import.py` (`17`), `library_manifest.py` (`16`), and
`git_service.py` (`14`). The upper bound is heuristic: some `path` values never contain spaces,
and `render_path` (`4`) is an enumerated label. The documented rule allows "`%r` or quoting in
docs", so `%s` is not a breach of a mandatory rule. The ambiguity is a developer-catalog item
under `F-P3-002`, not a separate finding.

### 4.2 Legacy Shapes (`96` = `17` Pattern B + `79` other)

| Sub-class | Count | Example |
| --- | ---: | --- |
| Pattern C — sentence or Title Case | 57 | `cancellation.py:120` `Error executing cancellation callback` |
| Pattern B — `ClassName:` prefix | 17 | `http_client.py:107` `HTTPClient: using injected requests.Session id=%d` |
| Pattern A — human-readable prefix with colon | 14 | `cancellation.py:300` `Adaptive thread join succeeded: thread=%s ...` |
| Dynamic event name (`%s` in the first token) | 8 | `http_client.py:162` `%s method=%s url=%r`; `mcp_proxy_server_impl.py:271` `mcp_proxy_%s_%s ...` |

Legacy shapes by component: Core `59`, GUI `30`, MCP `7`. By level: `debug` `56`, `info` `25`,
`warning` `7`, `error` `5`, `exception` `3`. Of the `96`, `20` sit in escalation-set modules
(`core/qt/worker.py` `6`, `http_client.py` `4`, `core/qt/mcp_server.py` `4`,
`request_service.py` `3`, `mcp_server_impl.py` `2`, `mcp_proxy_server_impl.py` `1`) → `F-P2-007`;
the other `76` → `F-P3-001`. Every join-timeout and zombie diagnostic is legacy
(`cancellation.py:310,323`, `zombie_thread_registry.py:169,182,251,258`), so `M-10` finds `0`
event tokens on the teardown chain (§ 8.2).

Top 15 legacy modules (`legacy_B` + `legacy_other` / all calls):

| Module | Legacy | Calls |
| --- | ---: | ---: |
| `pypost/core/qt/websocket_session.py` | 17 | 26 |
| `pypost/ui/dialogs/mcp_servers_dialog.py` | 13 | 20 |
| `pypost/core/cancellation.py` | 7 | 7 |
| `pypost/core/websocket_session_policy.py` | 6 | 6 |
| `pypost/core/zombie_thread_registry.py` | 6 | 6 |
| `pypost/core/qt/worker.py` | 6 | 10 |
| `pypost/ui/widgets/mcp_server_headers_table.py` | 6 | 6 |
| `pypost/core/qt/websocket_transport.py` | 5 | 8 |
| `pypost/core/http_client.py` | 4 | 15 |
| `pypost/core/qt/mcp_server.py` | 4 | 10 |
| `pypost/core/request_service.py` | 3 | 15 |
| `pypost/ui/widgets/settings/encryption_migration_section.py` | 3 | 7 |
| `pypost/core/curl_generator.py` | 2 | 2 |
| `pypost/core/mcp_server_impl.py` | 2 | 5 |
| `pypost/core/metrics_server.py` | 2 | 10 |

### 4.3 Event Catalog Coverage (`M-5`)

| Measure | Value |
| --- | ---: |
| Catalog rows in `doc/dev/logging.md` | 245 |
| Distinct emitted event tokens | 1,108 |
| Covered (catalog ∩ emitted) | 240 (21.7% of emitted) |
| `WARNING`+ events emitted / covered | 363 / 82 (22.6%) |
| Code-only events by highest level | `DEBUG` 288, `INFO` 299, `WARNING` 204, `ERROR`/`exception` 77 |
| Catalog-only rows | 5: `1` stale (`main_window_exit_storage_idle`), `2` dynamic (live), `1` emitted outside `pypost/` (`agent_e2e_fixture_ready`, `tests/_pytest_plugins/agent_e2e.py:37,51`), `1` non-event (§ 2.5) |

Per the doc-drift tie-break, developer-catalog drift is `P3` (`F-P3-002`).

### 4.4 Severity Classification (Phase 3)

The classifier (§ 11.2, `severity.py`) labels each of the `153` `ERROR`/`exception` calls and
`89` in-handler `WARNING` calls. A call is **expected** when its innermost handler catches only
named expected types (I/O, network, timeout, validation, decode, or domain `*Error` classes) or,
for broad or no handler, when its event token names an expected condition (timeout, connection,
validation, rejected, cancel, unavailable, bind or port, exhausted, heartbeat). Tokens naming
invariant breaches, fatal errors, or callback errors are **unexpected**.

| Level | Expected | Unexpected | Total |
| --- | ---: | ---: | ---: |
| `ERROR` | 71 | 58 | 129 |
| `exception` | 6 | 18 | 24 |
| `WARNING` inside `except` | 61 | 28 | 89 |
| **`ERROR` + `exception`** | **77 (50.3%)** | **76** | **153** |

Expected-condition `ERROR`/`exception` calls by component: Core `37`, MCP `19`, GUI `10`,
Agent `5`, Daemon `4`, Git / library `2`.

**Amplification on hot paths (verified by tracing):**

- **GUI HTTP failure:** `HTTPClient` logs `ERROR` on every attempt (`http_request_timed_out`
  `http_client.py:287`, `http_connection_failed` `:305`, `http_request_failed` `:323`).
  `RequestService` then logs `retryable_error` `WARNING` per retry (`request_service.py:166`),
  `retry_exhausted` `WARNING` (`:339`), and `request_execution_failed` `ERROR` once (`:391`).
  One network failure with `N` retries therefore emits `N+1` + `1` `ERROR` records, and at least
  `2` with retries disabled.
- **MCP proxy:** every upstream failure, timeouts and connect errors included, is logged at
  `ERROR` through the dynamic event `mcp_proxy_%s_%s` (`mcp_proxy_server_impl.py:271`).
- **Metrics port in use (GUI):** `metrics_server_start_failed` `ERROR` (`metrics_server.py:259`
  or `:271`) plus `metrics_server_start_failed_ui` `ERROR` (`main_window.py:426`) for one
  user-visible, non-fatal condition.

### 4.5 Traceback Fidelity Reconciliation (`M-7` vs `PYPOST-1654`)

`M-7` finds `24` broad-handler `logger.error` calls without `exc_info`; `PYPOST-1616` counted
`22`. All `22` `PYPOST-1616` sites match (it cited the `except` line, `M-7` the call line, for
example `history_manager.py:302` vs `:306`). The `2` extra `M-7` sites
(`mcp_client_service.py:117`, `mcp_server_runner.py:181`) log and then re-raise or translate,
which `PYPOST-1616` classified as "Re-raise / translate". After classification, `18` unexpected
`ERROR` calls inside handlers lack a traceback, all in broad handlers and all `PYPOST-1654` sites
except the translate-and-raise `mcp_client_service.py:117`. **No traceback-loss defect outside
`PYPOST-1654` remains**; no new finding.

### 4.6 Allowlist Rule Mapping

The verifier matches rules by exact logger name and message prefix
(`scripts/verify_test_log_guardrails.py:60-64`). Mapping the `41` rules (`allowlist_map.py`):

| Rule class | Rules | Notes |
| --- | ---: | --- |
| Expected-condition sites only | 22 | Includes the `2` dynamic-event rules (`dot_path_segment_rejected`, `blank_path_segment_rejected`) emitted through `http_client.py:162`. Examples: `http_request_timed_out`, `http_connection_failed`, `mcp_operation_timeout`, `metrics_server_start_failed`, `config_load_failed`, `request_execution_failed` |
| Genuine faults only | 12 | Examples: `RequestWorker unexpected error`, `history_record_failed`, `encryption_migration_decrypt_failed`, `mcp_proxy_` (classifier: unexpected, but it carries upstream network failures; see `F-P1-002`) |
| Mixed | 2 | `load_environments_failed` (`storage.py:239` expected, `:246` unexpected), `mcp_operation_failed` |
| Dead (no matching emitter) | 2 | `pypost.ui.presenters.tabs_presenter \| request_error` (now emitted from `tabs_presenter_worker.py:134,147`); `pypost.ui.presenters.env_presenter \| storage_save_failed` (emitted under `pypost.ui.presenters.env_presenter_lifecycle`, `env_presenter_lifecycle.py:148`) → **Covered by `PYPOST-1645`** (allowlist audit and ratchet) |
| Third-party or test loggers | 3 | `uvicorn.error`, `test.guardrail`, `asyncio` |

### 4.7 Recommended `ERROR` vs `WARNING` Policy (resolves the deferred item)

| Level | Entry criteria | Required fields | Traceback |
| --- | --- | --- | --- |
| `DEBUG` | Per-item, per-tick, or per-attempt developer detail | Event token and the identifiers of the enclosing operation | No |
| `INFO` | Operation milestones and operator-relevant outcomes, including user cancellation | Event, execution identifier, outcome, duration for completed operations | No |
| `WARNING` | Expected or recoverable failure: network, timeout, upstream, or TLS errors; validation rejections from user or remote input; retry attempts; degraded mode; port in use | Event, identifier, cause (`category` or `error_type`), duration | No (`exc_info` only when the cause is unknown) |
| `ERROR` | Unexpected fault or invariant breach, or an operation the application owns that failed with no automatic recovery and needs operator action (daemon fatal, persistence write failure, worker restart exhaustion) | Event, identifier, `error_type`, cause | Required inside `except` (`logger.exception` or `exc_info=True`) |
| `CRITICAL` | Unused today (`0` calls); reserve for process-terminating conditions | — | Yes |

**Log-once rule:** lower layers raise typed errors with context. The layer that decides the
outcome logs it exactly once; re-raising layers log at `DEBUG` at most. Applied to § 4.4,
`HTTPClient` failure events move to `DEBUG` or `WARNING`, `request_execution_failed` becomes
the single `WARNING` for expected categories, and `ERROR` stays for unexpected categories.

### 4.8 Effect on the Test `ERROR` Allowlist

- **Lower bound:** the allowlist header attributes `48` of `195` baseline records (`24.6%`) to
  expected conditions: `+18` dot and blank path-segment rejections (`PYPOST-1346`) and `+30`
  proxy failure classification (`PYPOST-1564`). Under § 4.7 these leave the `ERROR` stream.
- **Rule share:** `22` of the `38` rules for `pypost.*` loggers (`57.9%`) match only
  expected-condition sites; `12` are genuine faults; `2` are mixed; `2` are dead.
- **Upper bound:** the allowlist has no per-rule record counts, and the runtime verifier is not
  wired to `make` (`PYPOST-1635`). The full reduction therefore needs a runtime capture after
  the policy lands. The ratchet itself is `PYPOST-1645`.

---

## 5. Volume and Rate Limiting (`AC-4`, `FR-4`)

### 5.1 Repetition Inventory (`M-6`)

`121` logger calls sit inside loops in `47` modules (`debug` `37`, `warning` `36`, `info` `26`,
`error` `15`, `exception` `7`; `31` inside `while`), and `40` sit in periodic-named functions
(`debug` `17`, `info` `9`, `error` `7`, `warning` `4`, `exception` `3`). `19` calls are both, so
the union is **`142` distinct sites**: `60` `WARNING`+ (`warning` `37`, `error` `16`, `exception`
`7`), `31` `INFO`, and `51` `DEBUG`. Every one of the `142` was classified with a trigger, a bound
class, and its visibility at the default level (`INFO` for GUI, daemon, and agent; `WARNING` in a
process-mode MCP worker). `Event-bounded` means the loop exits or the function returns on the
first hit. `Bounded` sites that log once per call are paced by user actions.

`WARNING`+ sites (`60`, all visible at the default level):

| Bound class | `WARNING`+ sites | Representative evidence |
| --- | ---: | --- |
| **Bounded** (finite collection, retry count, restart budget, or one per IPC message) | 54 | Per-item loaders (`storage.py:163`, `daemon_storage.py:95,150`, `predefined_library.py:83,95`, `websocket_sequence.py:115-151`); retry loop bounded by `max_retries` (`request_service.py:166,188`); supervisor exit, heartbeat, and memory kills bounded by the restart policy (`mcp_process_supervisor.py:800-1017`); worker IPC rejects, one per IPC message from the trusted supervisor (`mcp_worker_process.py:186,330,339`; the loop continues at `:207,333,342`, as for the `DEBUG` sites `:247,301`). All `54` (`pypost/`): `agent/lifecycle.py:250`; `core/builtin_collections.py:149`; `core/cancellation.py:120`; `core/collection_import_apply.py:87`; `core/collection_variable_import.py:115`; `core/daemon_storage.py:95,150`; `core/encryption_migration.py:214,421`; `core/environment_variables_adapter.py:127`; `core/git_auth.py:151`; `core/git_service.py:157`; `core/history_manager.py:306`; `core/key_sources/chain.py:44,83`; `core/key_sources/registry_validation.py:29,38`; `core/key_sources/secret_store.py:130,148`; `core/library_collection_import.py:221`; `core/local_overlay_manager.py:84,157`; `core/mcp_process_supervisor.py:526,800,823,833,914,953,1017,1058,1069`; `core/mcp_server_registry.py:637,658,935`; `core/mcp_worker_process.py:186,282,330,339`; `core/predefined_library.py:83,95`; `core/qt/daemon_runtime.py:114`; `core/qt/websocket_session.py:483`; `core/request_service.py:166,188,233`; `core/storage.py:163,308`; `core/websocket_sequence.py:115,133,151`; `ui/presenters/collection_import_actions.py:597`; `ui/presenters/library_presenter.py:1057`; `ui/presenters/tabs_presenter.py:465`; `ui/styles/style_manager.py:70` |
| **Latched** (once per state change) | 2 | `mcp_worker_memory_warning` (`soft_limit_warned`, `mcp_process_supervisor.py:894-908`); `mcp_ipc_reader_error` breaks the reader loop (`:617-620`) |
| **Interval-limited** | 1 | `Zombie worker still alive` (`zombie_thread_registry.py:144-164,182`) |
| **Event-bounded** (exit after first hit) | 2 | `environment_storage_gateway_wait_idle_timeout` returns (`environment_storage_gateway.py:83`); `collection_import_wait_idle_timeout` (`collection_import_actions.py:161`) |
| **Unbounded** | 1 | `mcp_env_override_rejected` (`mcp_tool_contract.py:186`): one per inbound MCP call that names a forbidden override (traffic-driven; raises at `:189`) → `F-P1-008` |

`INFO` sites (`31`), the ones a default-level operator sees:

| Site (`pypost/`) | Trigger | Bound class | Visible at default level |
| --- | --- | --- | --- |
| `core/mcp_server_impl.py:285` `mcp_param_default_applied` | Per defaulted parameter per inbound MCP tool call | **Unbounded** (traffic-driven: external client call rate × parameters) | Yes in thread mode (the default, `models/settings.py:141`); no in process mode (worker `WARNING`) → `F-P2-008` |
| `core/mcp_secrets_policy.py:138` `mcp_env_override_applied` | Per permitted override key per inbound MCP tool call (`mcp_server_impl.py:305`) | **Unbounded** (traffic-driven: call rate × keys) | As above → `F-P2-008` |
| `agent/attach_ipc.py:348` `agent_ui_attach_client_accepted` | Per accepted client in the `while not self._stop.is_set()` accept loop (`:336`, `0.5` s accept timeout, `listen(5)`, `:280-281`) | **Unbounded** (connection-driven) | Yes. Accepted: the endpoint is a per-user `AF_UNIX` socket (`:36-47`), each line marks one explicit attach session, and no remote input reaches it |
| `core/mcp_process_supervisor.py:853,989` `mcp_worker_restart_scheduled` | Per restart attempt in `_monitor_loop` | Bounded (`max_retries`) | Yes |
| `core/mcp_process_supervisor.py:766` `mcp_worker_restart_counter_reset` | Per worker after the healthy window | Latched (`retry_count > 0` → `0`) | Yes |
| `core/mcp_process_supervisor.py:514` `mcp_worker_restart_cancelled` | Per restarting worker at shutdown | Bounded (worker count) | Yes |
| `core/mcp_server_registry.py:672,708` `mcp_registry_collection_refreshed` | Per configured server per collection refresh | Bounded (server count) | Yes |
| `core/qt/websocket_session.py:503` scheduled reconnect | Per reconnect attempt | Bounded (`max_attempts`, `websocket_session_policy.py:136`) | Yes |
| `core/cancellation.py:310` join progress | Per `progress_log_interval` while a join waits | Interval-limited (and bounded by `max_timeout`) | Yes |
| `core/zombie_thread_registry.py:169` zombie reaped | Once per reaped zombie | Latched (entry removed) | Yes |
| `core/key_sources/chain.py:34,69`, `core/key_sources/secret_store.py:139` `*_resolved_via_fallback` | Per key or registry lookup that a fallback source answers (one per secret encrypt or decrypt, `environment_secrets_codec.py:191-265`) | Event-bounded (returns on first hit) | Yes |
| `core/request_manager.py:167,224` collection delete or rename | Loop finds the target, logs, returns | Event-bounded | Yes |
| `ui/widgets/environments/environment_variables_widget.py:362,400` flag changed | One per user toggle | Event-bounded | Yes |
| `ui/presenters/tabs_presenter_draft.py:89,95,105,111` tab persisted or omitted | Per WebSocket or MCP client tab on every `save_tabs_state` (`12` callers: tab open, close, save) | Bounded (open-tab count; per-item detail that § 4.7 places at `DEBUG`) | Yes |
| `core/collection_variable_import.py:150,170` | Per variable per user import | Bounded (collection size) | Yes |
| `agent/seed_loader.py:161` | Per collection in a seed file | Bounded (file size) | Yes |
| `ui/presenters/library_presenter.py:1036` | Per running worker on cancel-all | Bounded (worker count) | Yes |
| `core/websocket_stream_export.py:157,182` | One per user export (`stream` name match only) | Bounded (one per action) | Yes |
| `ui/dialogs/import_collection_variables_dialog.py:461,611` | One per Retry click (`retry` name match only) | Bounded (one per action) | Yes |

`DEBUG` sites (`51`, none visible at the default level):

| Bound class | Sites | Sites (`pypost/`) |
| --- | ---: | --- |
| Bounded | 36 | Per item or source: `core/builtin_collections.py:184`; `core/collection_variable_import.py:180,190`; `core/function_expression_resolver.py:100,212`; `core/git_service.py:150,163,393`; `core/history_manager.py:297` (one per flushed batch); `core/http_transport_abort.py:135,140,143`; `core/key_sources/chain.py:27,42,62,77`; `core/key_sources/secret_store.py:127`; `core/library_manifest.py:371`; `core/mcp_server_registry.py:764,801,837,944`; `core/mcp_worker_process.py:247,301` (one per IPC message); `core/template_service.py:200`; `ui/models/collection_variables_table_model.py:491` (cache size); `ui/presenters/tabs_presenter_worker.py:165` (script lines; content → `PYPOST-1632`). Retry and reconnect: `core/request_service.py:118,140,209` (`max_retries`); `core/websocket_session_policy.py:133,136,144,146` (`max_attempts`). Time: `core/cancellation.py:290` (`max_timeout`). Once per session: `core/qt/websocket_session.py:456` |
| Event-bounded | 11 | `agent/ui_wait.py:84`; `core/cancellation.py:300`; `core/request_service.py:219`; `core/websocket_security_policy.py:85,90,93`; `ui/widgets/fold/format_detector.py:30,40,49`; `ui/widgets/foldable_plain_text_edit.py:201`; `ui/widgets/websocket/stream_view.py:821` |
| Interval-limited | 2 | `core/qt/state_manager.py:105` (debounce timer); `core/qt/websocket_session.py:473` (heartbeat interval) |
| Unbounded | 2 | `core/mcp_proxy_server_impl.py:135` (per proxied call); `core/websocket_stream.py:361` (per frame while the mask callback fails) |

Totals for the `142` sites:

| Bound class | `WARNING`+ | `INFO` | `DEBUG` | Total |
| --- | ---: | ---: | ---: | ---: |
| Bounded | 54 | 18 | 36 | 108 |
| Event-bounded | 2 | 7 | 11 | 20 |
| Latched | 2 | 2 | 0 | 4 |
| Interval-limited | 1 | 1 | 2 | 4 |
| Unbounded | 1 | 3 | 2 | 6 |
| **Total** | **60** | **31** | **51** | **142** |

The `2` unbounded `DEBUG` sites meet at most the `P3` "`DEBUG`-only repetition" criterion and
are not raised separately: `mcp_proxy_server_impl.py:135` is one line per proxied call on the
path § 5.2 covers, and `websocket_stream.py:361` logs only while the mask callback keeps failing.

### 5.2 Timer, Signal, and Traffic-Driven Repetition

| Source | Level | Bound | Verdict |
| --- | --- | --- | --- |
| Supervisor heartbeat pong per tick (`mcp_process_supervisor.py:729`) | `DEBUG` | Per heartbeat interval | Acceptable (`DEBUG`) |
| WebSocket heartbeat ping per interval (`websocket_session.py:472`) | `DEBUG` | Per interval | Acceptable (`DEBUG`) |
| WebSocket heartbeat timeout (`websocket_session.py:483`) | `WARNING` | Session fails after one timeout | Bounded |
| Daemon `500` ms wake-up `QTimer` (`daemon.py:60-63`) | — | Callback `lambda: None` logs nothing | N/A |
| Inbound MCP validation failure per call (`mcp_observability.py:93`) | `WARNING` | Only by external client call rate | **Unbounded** |
| Inbound MCP environment-override rejection per call (`mcp_tool_contract.py:186`; the function raises at `:189` right after the first rejected key, so at most one `WARNING` per call) | `WARNING` | Only by external client call rate | **Unbounded** |
| Proxy unresolved header variable per call (`mcp_proxy_server_impl.py:114`) | `WARNING` | Per call | **Unbounded** |
| Proxy upstream failure per call (`mcp_proxy_server_impl.py:271`) | `ERROR` | Per call | **Unbounded** |
| Inbound MCP parameter default applied, per defaulted parameter per call (`mcp_server_impl.py:285`) | `INFO` | External call rate × parameters | **Unbounded** (`F-P2-008`) |
| Inbound MCP environment override applied, per permitted key per call (`mcp_secrets_policy.py:138`) | `INFO` | External call rate × keys | **Unbounded** (`F-P2-008`) |

### 5.3 Existing Limiters

Exactly `2` bespoke mechanisms exist: `ZombieThreadRegistry.last_warned_at` with
`_warning_interval` (`zombie_thread_registry.py:30,68,144-164`) and the supervisor
`soft_limit_warned` latch (`mcp_process_supervisor.py:94,894-908`). There is **no shared
mechanism**: `0` `logging.Filter`/`addFilter`, `0` throttle or log-once helpers in `pypost/`.
In-process loops are bounded at `WARNING`+; the only unbounded `WARNING`+ repetition is
traffic-driven on the inbound MCP surface → `F-P1-008`. At `INFO`, `3` sites are unbounded
(§ 5.1). Two are per-item lines on every inbound MCP tool call. The rubric names repetition only
at `WARNING`+ (`P1`) and `DEBUG` (`P3`), so `INFO` repetition does not meet `F-P1-008`'s `P1`
criterion and is not folded into it. It is a separate finding at the `P3` repetition criterion,
escalated to `P2` because both modules are `M-1` MCP → `F-P2-008`. The third,
`attach_ipc.py:348`, is one line per local attach session and is accepted (§ 5.1).

---

## 6. Redaction Across Sinks (`AC-5`, `FR-5`)

### 6.1 Sink × Field-Class Matrix (`M-9`)

Legend: `R` Redacted, `P` Partial, `U` Unredacted, `—` not written to this sink. A sibling key
marks a cell already covered.

| Sink | URL with query | Header values | Body | Env values | Git URL / creds | Subprocess stderr | MCP args / results | Exception text |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| App log `INFO`+ | **P** (`F-P1-001`, `F-P2-001`; `mcp_client_service` → `PYPOST-1632`) | R (counts only) | — | R (names only, `HiddenToggleLogPolicy`) | R (`sanitize_git_url`, `git_service.py:434`) | U → `PYPOST-1628` | R (counts only) | P → `PYPOST-1632` (`ExecutionError.detail`), `PYPOST-1631` (proxy) |
| App log `DEBUG` | **P** (policy permits full URLs; `F-P2-001`) | R (counts only) | U → `PYPOST-1632` (`script_output`, `tabs_presenter_worker.py:165`) | R | R | U → `PYPOST-1628` | P (`request_editor.py:650,666,669` `value=%r`; `F-P2-001`) | P → `PYPOST-1632` |
| Alert JSON file | U (template `endpoint`) → `PYPOST-1632` | — | — | — | — | — | — | R (`sanitize_text` path) |
| Alert webhook | U (same payload) → `PYPOST-1632` | R (auth header never logged) | — | — | — | — | — | R |
| Alert app-log line | **P** (`alert_emitted` endpoint R via `_sanitize_log_url`, `alert_manager.py:123-126`; webhook target keeps userinfo and full path, `_webhook_log_target` `:25-31` → `F-P1-010`) | — | — | — | — | — | — | **U** (`alert_webhook_failed … error=%s` formats the `requests` exception, whose text carries the request path and query, `:154-171` → `F-P1-010`) |
| MCP activity log | — | P → `PYPOST-1631` (`extra_secrets` omitted) | — | — | — | — | R (counts only) | R (`_sanitize_detail`, `mcp_activity_log.py:40-44`) |
| Git diagnostics (`GitDiagnosticError`) | R (clone URL) | — | — | U → `PYPOST-1628` (env) | P → `PYPOST-1628` | U → `PYPOST-1628` | — | U → `PYPOST-1628` |
| Metric labels | U (`endpoint`) → `PYPOST-1632` | — | — | — | — | — | — | — (but free-form `function_name`, `F-P2-002`) |
| WebSocket stream view and export | R (`_mask_secrets`, `websocket_stream.py:256`) | R | R | R | — | — | — | — |
| Agent UI snapshots | R (`_sanitize_value`, `ui_snapshot.py:155`) | R | R | R | — | — | — | — |

### 6.2 URL Handling in Application Logs (the uncovered cells)

| Policy actually applied | Sites |
| --- | --- |
| Resolved and sanitized | `http_client.py:287,305,323,344,373` (`_error_log_url`); `git_service.py:435,488`; `websocket_session.py:133`; `websocket_transport.py:159`; `websocket_security_policy.py:121`; history entries sanitized at write (`sensitive_data_masking_policy.py:81-82`) and then logged (`history_panel.py:250,309`, `tabs_presenter.py:915`) |
| Template (unrendered) and raw | `request_service.py:166,188,339,391` (`WARNING`/`ERROR`); `tabs_presenter.py:825,835` (`INFO`); `request_service.py:118,140,209,219`, `core/qt/worker.py:97,105,156,165` (`DEBUG`) |
| Resolved and raw | **`websocket_session.py:420` (`ERROR`, active)** — the URL is the resolved handshake target with merged query parameters (`websocket_presenter.py:235-264`), while the same module masks it at `:133` → `F-P1-001`. Dormant (no production caller of `create_diagnostic_report` or the trust-decision `reset()`): `websocket_security_policy.py:59,180` (`DEBUG`). `mcp_client_service.py:48-131` → `PYPOST-1632` |

### 6.3 `DEBUG` Policy Assessment (resolves the deferred item)

`doc/dev/logging.md:609` states "`DEBUG` may include full URLs". Three facts make that unsafe as
a support practice:

- Operators can only reach `DEBUG` through a settings-file edit (GUI). The level then applies to
  every module.
- Modules already disagree: `websocket_transport.py:159` and `http_client.py:344` sanitize at
  `DEBUG`; `request_service.py` and `core/qt/worker.py` do not.
- Sibling tickets already found `DEBUG` leaks (`CurlGenerator`, `MCPClientService`,
  `script_output` → `PYPOST-1632`).

**Recommendation:** one rule for every level. The same sanitizer (`sanitize_text` with
`hidden_keys`) runs on URLs, values, and exception text before any sink. `DEBUG` may add fields
but never unmasked values → `F-P2-001`.

### 6.4 Helper Consistency

The `38` definitions matched by the Step 2 `grep` (§ 11.1) fall into three classes: `20` **sink
redaction** helpers (applied before an application log, alert, activity log, MCP response,
stream buffer, snapshot, or history write); `11` **UI masking** helpers (`5` with their own
pattern logic, `6` plumbing); and `7` that only match by name (metric trackers and a metric
callback). Paths are relative to `pypost/`. Pattern keys: **H** Hidden environment values (only
when the caller passes `env_vars` and `hidden_keys`); **B** `Bearer <token>`; **J** sensitive JSON
keys (`password`, `passwd`, `secret`, `token`, `api_key`, `authorization`, `access_token`,
`refresh_token`, `client_secret`, `private_key`, `session_id`), applied only when the whole text
parses as JSON; **Q** sensitive query parameter names; **U** URL userinfo; **F** URL fragment;
**N** sensitive header names (`authorization`, `proxy-authorization`, `cookie`, `set-cookie`,
`x-api-key`, `x-auth-token`, `x-access-token`, `api-key`); **S** configured hidden-field selectors;
**X** caller-supplied extra secrets; **O** origin-only reduction.

| # | Helper | Module:line | Class | Patterns and keys covered | Mask token |
| ---: | --- | --- | --- | --- | --- |
| 1 | `sanitize_text` | `core/sensitive_text_sanitizer.py:41` | Sink redaction (shared core) | H, J, B, Q (`token`, `access_token`, `api_key`, `apikey`, `key`, `secret`, `auth`) | `***` (`:15`) |
| 2 | `sanitize_headers` | `core/sensitive_text_sanitizer.py:58` | Sink redaction | N, header selectors from `hidden_response_fields`, then #1 on other values | `***` |
| 3 | `redact_json_response_fields` | `core/sensitive_text_sanitizer.py:83` | Sink redaction | S | `***` |
| 4 | `_redact_node` | `core/sensitive_text_sanitizer.py:121` | Sink redaction (wrapper of #19) | S | `***` |
| 5 | `_redact_hidden_values` | `core/sensitive_text_sanitizer.py:139` | Sink redaction (part of #1) | H | `***` |
| 6 | `_redact_json_sensitive_fields` | `core/sensitive_text_sanitizer.py:154` | Sink redaction (part of #1) | J | `***` |
| 7 | `_redact_json_value` | `core/sensitive_text_sanitizer.py:163` | Sink redaction (part of #1) | J (recursive) | `***` |
| 8 | `McpResponseSanitizer.sanitize_text` | `core/mcp_response_sanitizer.py:14` | Sink redaction (MCP tool output) | #1 with H | `***` |
| 9 | `McpResponseSanitizer.sanitize_body` | `core/mcp_response_sanitizer.py:23` | Sink redaction (MCP tool output) | S, then #1 with H | `***` |
| 10 | `McpResponseSanitizer.sanitize_logs` | `core/mcp_response_sanitizer.py:42` | Sink redaction (script logs to agents) | #1 with H per line | `***` |
| 11 | `_error_log_url` | `core/http_client.py:114` | Sink redaction (application log) | #1 **without** `hidden_keys`: J, B, Q only; no H (→ `PYPOST-1632`) | `***` |
| 12 | `_template_error_log_url` | `core/http_client.py:120` | Sink redaction (application log) | #11, then O (drops userinfo, path, query, fragment) | placeholder constant |
| 13 | `sanitize_proxy_headers` | `core/mcp_proxy_headers.py:261` | Sink redaction (proxy activity and headers) | `authorization` (keeps the `Bearer` scheme), N, then #1 with H, then X | `***` |
| 14 | `_sanitize_log_url` | `core/alert_manager.py:21` | Sink redaction (application log) | #1 without env: J, B, Q | `***` |
| 15 | `_sanitize_detail` | `core/mcp_activity_log.py:40` | Sink redaction (activity log) | #1 without env: J, B, Q | `***` |
| 16 | `sanitize_git_url` | `core/git_service.py:38` | Sink redaction (Git log and diagnostics) | U (`***:***@`), Q (`access_token`, `api_key`, `auth`, `key`, `password`, `passphrase`, `secret`, `token`), F; no H, B, J | `***` literals (`:55,68,72`) |
| 17 | `_mask_secrets` | `core/websocket_stream.py:256` | Sink redaction (stream buffer, tier 1) | H only; export adds #1 (tier 2, `websocket_stream_export.py:89,138`) | `"***"` literal (`:271`) |
| 18 | `JsonSelectorEngine.redact_tree` | `core/json_selector_engine.py:204` | Sink redaction (engine behind #3 and #9) | S | `***` (second constant, `:13`) |
| 19 | `JsonSelectorEngine._redact_node` | `core/json_selector_engine.py:221` | Sink redaction (recursion of #18) | S | `***` |
| 20 | `_sanitize_value` | `agent/ui_snapshot.py:155` | Sink redaction (agent snapshot) | #1 with H, plus length cap | `***` |
| 21 | `_sanitize` | `ui/presenters/mcp_client_presenter.py:548` | UI masking (MCP client error and result panel) | #1 with H | `***` |
| 22 | `_sanitize_json_value` | `ui/presenters/mcp_client_presenter.py:555` | UI masking | #21 on JSON-encoded values | `***` |
| 23 | `_sanitize_invoke_payload` | `ui/presenters/mcp_client_presenter.py:562` | UI masking | #21 on `content` text and `structuredContent` | `***` |
| 24 | `format_masked_json` | `ui/widgets/response_mask_controller.py:228` | UI masking (response body view) | S | `"***"` (`:79,184`) |
| 25 | `set_masked_spans` | `ui/widgets/response_mask_controller.py:319` | UI masking (click-to-reveal spans) | S (spans from #24) | — |
| 26 | `set_mask_controller` | `ui/widgets/foldable_code_view.py:22` | UI masking (plumbing) | None of its own | — |
| 27 | `mask_controller` | `ui/widgets/foldable_code_view.py:25` | UI masking (plumbing) | None of its own | — |
| 28 | `_cancel_mask_worker` | `ui/widgets/response_view.py:332` | UI masking (plumbing) | None of its own | — |
| 29 | `_on_mask_worker_finished` | `ui/widgets/response_view.py:479` | UI masking (plumbing) | None of its own | — |
| 30 | `_on_mask_formatting_completed` | `ui/widgets/response_view.py:484` | UI masking (plumbing) | None of its own (applies #24 output) | — |
| 31 | `_on_mask_formatting_failed` | `ui/widgets/response_view.py:509` | UI masking (plumbing) | None of its own | — |
| 32 | `_on_mask_applied` | `ui/presenters/websocket_presenter.py:367` | Name match only (metric callback) | — | — |
| 33 | `track_hidden_value_mask_applied` | `core/metrics_protocol.py:117` | Name match only (protocol) | — | — |
| 34 | `track_hidden_value_mask_applied` | `core/metrics_protocol.py:322` | Name match only (`NullMetrics`) | — | — |
| 35 | `track_hidden_value_mask_applied` | `core/metrics_registry.py:694` | Name match only (metric) | — | — |
| 36 | `track_hidden_value_mask_applied` | `core/metrics_otel.py:632` | Name match only (metric) | — | — |
| 37 | `track_hidden_value_mask_applied` | `core/qt/metrics_tracking.py:125` | Name match only (metric facade) | — | — |
| 38 | `_emit_history_masking_observability` | `core/request_service.py:276` | Name match only (log and metric) | — | — |

Two URL helpers outside the name pattern are compared as well: `_webhook_log_target`
(`core/alert_manager.py:25-31`, keeps scheme, netloc with userinfo, and full path; drops query
and fragment) and `HiddenToggleLogPolicy.format_key_name` (`core/hidden_toggle_log_policy.py`,
key names only).

**Pattern comparison (Phase 5 step 4).**

| Secret pattern | `sanitize_text` family (#1, #8–#10, #20–#23) | Callers without env (#11, #14, #15) | `sanitize_git_url` (#16) | `_mask_secrets` (#17) | `_template_error_log_url` (#12) | `_webhook_log_target` |
| --- | --- | --- | --- | --- | --- | --- |
| Hidden environment values | Yes | **No** (#11 → `PYPOST-1632`) | **No** | Yes | No (origin only) | **No** |
| `Bearer` token in text | Yes | Yes | **No** | **No** | Dropped | Not applicable |
| Sensitive JSON keys | Yes (whole-text JSON) | Yes | **No** | **No** | Dropped | Not applicable |
| Query names `token`, `access_token`, `api_key`, `key`, `secret`, `auth` | Yes | Yes | Yes | **No** | Dropped | Dropped |
| Query name `apikey` | Yes | Yes | **No** | **No** | Dropped | Dropped |
| Query names `password`, `passphrase` | **No** | **No** | Yes | **No** | Dropped | Dropped |
| Query names `refresh_token`, `client_secret`, `private_key`, `session_id` (masked as JSON keys by J) | **No** | **No** | **No** | **No** | Dropped | Dropped |
| URL userinfo `user:pass@` | **No** | **No** (#11, #14 → `PYPOST-1632`) | Yes | **No** | Dropped | **Kept** → `F-P1-010` |
| Secret in URL path | Only if Hidden | **No** | **No** | Only if Hidden | Dropped | **Kept** → `F-P1-010` |
| URL fragment | **No** | **No** | Yes | **No** | Dropped | Dropped |
| Mask token | `***` | `***` | `***` | `***` | Placeholder | `***` if unparsable |

Inconsistencies the comparison shows:

- **Query-name sets disagree:** `apikey` only in `sanitize_text`; `password` and `passphrase`
  only in `sanitize_git_url`. `sanitize_text` masks `password` and `client_secret` as JSON keys
  but not as query parameters (`sensitive_text_sanitizer.py:17-25`, `git_service.py:56-65`).
- **Userinfo is masked only for Git URLs.** For request URLs (#11) and alert endpoints (#14) the
  leak is **covered by `PYPOST-1632`** (its scope names userinfo). The alert webhook target is not
  in any sibling scope → **`F-P1-010`**.
- **Three callers pass no Hidden values to `sanitize_text`.** For #11 this is
  **`PYPOST-1632`**. For #14, the template URL holds no rendered values. For #15, activity
  details that embed resolved values are **`PYPOST-1632`** (`ExecutionError.detail`) or
  **`PYPOST-1631`** (proxy).
- **Mask tokens:** every sink helper writes `***`, but the constant is defined twice
  (`sensitive_text_sanitizer.py:15`, `json_selector_engine.py:13`) and repeated as literals
  (`websocket_stream.py:271`, `git_service.py:55,68,72`, `response_mask_controller.py:79,184`).
  `HIDDEN_MASK` (`********`, `constants.py:4`) is UI-only (`mixins.py:119,137`,
  `environment_variables_widget.py:258`, `collection_variables_table_model.py:530,537`).
  `[REDACTED]` (`variable_resolver.py:237`) goes into validation error text, which can reach
  logs and dialogs. `doc/dev/sensitive_data_masking_policy.md:47-48` documents only `***`, header
  names, `Bearer`, and `?token=`/`&api_key=`.

Findings: `F-P1-010` (webhook target and exception text) and `F-P2-001` (one pattern set and one
token for every helper). Other cells are covered by sibling tickets.

---

## 7. Metrics (`AC-6`, `FR-6`, `FR-7`)

### 7.1 Inventory and Parity (`M-8`)

| Measure | Value |
| --- | --- |
| Prometheus instruments (`metrics_registry.py`) | `67`: `55` `Counter`, `7` `Histogram`, `5` `Gauge` (`PYPOST-688`: `31`) |
| OTel instruments (`metrics_otel.py`) | `67`: `55` counters, `7` histograms, `5` observable gauges |
| Name parity | `67` shared, `0` one-sided |
| Public methods: protocol / `NullMetrics` / `MetricsRegistry` / `OtelMetricsTracker` | `61` / `61` / `61` / `61`; `0` missing |
| Distinct label keys / unlabelled instruments | `28` / `10` |
| Label-key parity per instrument (Prometheus `labelnames` vs OTel attribute keys) | `67` of `67` matched, `0` mismatches: `57` labelled instruments carry identical key sets and the `10` unlabelled ones pass no attributes in either backend; `0` OTel attribute expressions are dynamic (`label_parity.py`, § 11.2) |

OTel attribute keys are the union of the dict-literal keys passed to `.add()` / `.record()` on
each instrument (shared `attributes` dicts resolved inside the method) plus the
`Observation(..., attributes=...)` keys yielded by each observable-gauge callback
(`metrics_otel.py:100-116`).

### 7.2 Component Coverage

`58` of `61` protocol methods have a production caller (`coverage.py`). `set_mcp_server_up` is
derived inside `set_mcp_server_instance_counts` (`metrics_registry.py:584`). **Two methods are
dead**: `track_websocket_reconnect_attempt` and `track_websocket_stream_entries_dropped`. Their
facades exist (`core/qt/metrics_websocket.py:26,29`), but nothing calls them, although
reconnects (`websocket_session.py:318-345`) and stream drops (`websocket_stream.py:118-126`) happen
→ `F-P2-005`.

| Caller component | Methods with callers | Failure, cancellation, timeout outcomes with a metric |
| --- | ---: | --- |
| GUI | 33 | Request errors (via core), library operation outcome (`gui_library_operations_total`), WebSocket open, close, and refusal, MCP client results |
| Core services | 22 | `request_errors_total{category}`, retries, exhaustion, history I/O, encryption errors, template validation, lifecycle teardown |
| MCP | 8 | Inbound responses, tool duration by status, argument validation — **thread mode only** (process mode: `F-P1-003`). The `mcp_server_instances{state}` gauge is published by `MCPServerRegistry` in the parent process (`mcp_server_registry.py:1707-1714`), so it works in both modes |
| Git / library | 1 | `mcp_library_validation_total` only; **no metric for Git subprocess failure or timeout** (`git_service.py:253,270,488,550,636`) |
| Daemon | 0 | **None** for `daemon_start_failed`, `daemon_fatal`, or shutdown failures (`daemon_runtime.py:154-209`) |
| MCP worker supervision | 0 (registry publishes the gauge) | **Aggregate state only:** `mcp_server_instances{state="failed"}` (`metrics_registry.py:580-584`, `doc/prometheus_monitoring.md:94`) counts endpoints in `failed`. In process mode the registry sets `failed` when the supervisor reports a terminal worker exit: restart exhaustion, memory hard-limit kill, or an exit with restarts disabled (`mcp_server_registry.py:1622-1660`, published `:1707-1714`). A restart in progress shows as `starting` (`:1556-1594`). **No per-reason counter** for unexpected exits, restarts, heartbeat timeouts, or memory kills (`mcp_process_supervisor.py:800,823,914,953,1017`), so recovered crash loops leave no trace between scrapes → `F-P1-004` |
| Agent | 0 | — |

Two accuracy defects:

- **Process-mode MCP metrics dropped:** the worker builds `MCPServerImpl` and
  `MCPProxyServerImpl` without `metrics=` (`mcp_worker_process.py:251-260`), so
  `resolve_metrics(None)` yields `NullMetrics` (`mcp_server_impl.py:118`). The activity log is
  forwarded over IPC (`ACTIVITY_RECORDED`), but metrics are not → `F-P1-003`.
- **Double counting on the GUI path:** `TabsPresenter` passes its metrics object down to
  `RequestWorker` → `RequestService` → `HTTPClient` (`tabs_presenter.py:857`, `worker.py:81`,
  `request_service.py:93`). `requests_sent_total` is incremented by the presenter
  (`tabs_presenter.py:841`) and again per attempt by `HTTPClient` (`http_client.py:252`).
  `responses_received_total` is incremented by `HTTPClient` (`:382`) and again by the presenter
  (`tabs_presenter_worker.py:105`) → `F-P1-009`.

### 7.3 Label Hygiene (deferred `MetricsRegistry` label hygiene)

| Class | Label keys | Verdict |
| --- | --- | --- |
| Enumerated (literal set) | `item_type`, `status`, `has_matches`, `result`, `context`, `surface`, `render_path`, `state`, `direction`, `kind`, `reason` (all `6` instruments use literals, for example `clean`/`peer_close` at `websocket_presenter.py:417`) | Pass |
| Bounded-derived (normalized or enum) | `owner`, `outcome`, `event`, `disposition`, `operation`, `source`, `protocol`, `category`, `status_category`, `stage`, `transport`, `declared_type`, `code` (`_normalize_*` helpers or `ErrorCategory.value`) | Pass |
| Bounded-derived, unvalidated | `method` (HTTP verb; combo offers `5` verbs, `RequestData.method: str` accepts imported values), `status_code` (`str(int)`) | Pass (low risk) |
| Identity / free-form | `endpoint` (template URL, `request_service.py:350`) | **Covered by `PYPOST-1632`** |
| Free-form (user text) | `function_name` on `template_expression_validation_failures_total`: for `code=unknown_function` the label is whatever identifier the user typed (`function_expression_resolver.py:277-279` → `template_service_render.py:58-62` → `metrics_registry.py:715-725`) | **Fail** → `F-P2-002` |

### 7.4 Documentation Alignment

| Check | Result |
| --- | --- |
| Headline (`doc/prometheus_monitoring.md:35`) | States `44` instruments (`38` counters, `3` gauges, `3` histograms); code has `67`. The doc was exact when written: commit `ce954eb9` (2026-08-23) had `44` instruments (AST count of `git show ce954eb9:pypost/core/metrics_registry.py`). The doc's own verify command (`rg 'Counter\(\|Histogram\(\|Gauge\(' ... \| wc -l`) now prints `67` |
| Table rows | `47`, all present in code; `20` code instruments undocumented: `lifecycle_*` (`5`), `mcp_library_*` (`6`), `gui_variable_autocomplete_*` (`4`), `history_io_failures_total`, `environment_update_dispositions_total`, `gui_library_operations_total`, `mcp_argument_validation_failures_total`, `mcp_param_defaults_applied_total` |
| Default bind host | Doc: "Default host in settings is `0.0.0.0`" (`doc/prometheus_monitoring.md:17`); code: `metrics_host: str = "127.0.0.1"` (`models/settings.py:153`) |
| OTel availability | Doc: "The same name and `reason` attribute are available through OpenTelemetry" (`:126`); no production path builds an OTel tracker (§ 7.6) |
| Dead documented counters | `websocket_stream_entries_dropped_total`, `websocket_reconnect_attempts_total` documented with outcome values (`:139-140`), never emitted |

Operator-doc drift is `P2` by the tie-break → `F-P2-004`.

### 7.5 Lifecycle per Entry Point

| Entry point | Start | Bind failure | Stop on exit paths | Thread join |
| --- | --- | --- | --- | --- |
| GUI | `main.py:85` (in `compose_app`); restart on settings save `main_window.py:407` | Non-fatal: dialog plus two `ERROR` records (`metrics_server.py:259/271`, `main_window.py:426`); failures before connect are replayed (`core/qt/metrics.py:31-45`) | Normal exit `main.py:192`; no `SIGTERM` handler (Prometheus is pull-based, so no data is lost) | `thread.join(timeout=2.0)` with no `is_alive()` check before `Metrics server stopped` (`metrics_server.py:414-422`) → **Covered by `PYPOST-1649`** |
| Daemon | `daemon_runtime.py:148` | **Fatal by design**: `daemon_fatal reason=metrics_start_failed`, exit `1` (`daemon_runtime.py:145,185`; documented `doc/dev/daemon.md:283-285`) | `SIGINT`/`SIGTERM` → `quit` → `finally: runtime.shutdown()` → `stop_server()` (`daemon.py:57-73`, `daemon_runtime.py:204-209`) | As GUI |
| Agent session | `compose_app` | As GUI | `lifecycle.py:239` inside `try/except` with `logger.exception` | As GUI |
| MCP worker | No metrics server | — | — | — |

Restarts bump a generation number and stop the previous generation first
(`metrics_server.py:172-201`), so restart does not leak listeners. A non-loopback bind logs
`metrics_server_non_localhost_bind` at `WARNING` (`:204-210`).

### 7.6 OpenTelemetry Lifecycle

`create_otel_metrics_tracker` (`metrics_otel.py:728`) has **no production caller**; no module
outside `metrics_otel.py` names `OtelMetricsTracker` or `metrics_otel`. Test and doc references
match Step 2: `2` test modules plus `1` doc call the factory, and `6` test modules plus `8` docs
name the backend. `pypost/` contains no exporter, reader, `force_flush`, or
`MeterProvider.shutdown`. The `otel` extra is installed by default (`README.md:84`,
`doc/user/getting-started.md:23`). The backend is **test-only**. If wired, the SDK `atexit` hook
would not run on `SIGTERM` paths, and the daemon handlers would need an explicit flush and
shutdown → `F-P2-006`. Growth of `metrics_otel.py` (`737` LOC) is **covered by `PYPOST-1626`**;
`resolve_metrics()` guard normalization is **covered by `PYPOST-1625`**.

### 7.7 `/metrics` Operational Posture (deferred item)

| Aspect | Finding |
| --- | --- |
| Default bind | `127.0.0.1:9080` in code; operator doc says `0.0.0.0` (`F-P2-004`) |
| Port in use | GUI: non-fatal dialog. Daemon: fatal exit `1` (documented fail-fast; the daemon has no option to run without metrics) |
| Exposure by run mode | GUI and agent session start it in `compose_app`; daemon always; MCP workers never. Process-mode MCP traffic is invisible on `/metrics` (`F-P1-003`) |
| MCP resource alternative | `metrics://all` on `/mcp` of the same server; self-instrumented as `read_resource:metrics` (`metrics_server.py:133-139`) |
| What labels reveal | Template URLs (`endpoint` → `PYPOST-1632`) and user-typed function names (`F-P2-002`) |
| Authentication | Out of scope → **Covered by `PYPOST-1630`** |

---

## 8. Diagnostics and Correlation (`AC-7`, `FR-8`)

### 8.1 Operation Catalog

GUI HTTP send and cancel (`TabsPresenter` → `RequestWorker` → `RequestService` → `HTTPClient`);
WebSocket session start and stop; MCP server start, stop, crash restart, and tool call (GUI →
`MCPServerRegistry` → `McpProcessSupervisor` → worker → `MCPServerImpl` / proxy); Git library
clone, pull, and push (`LibraryPresenter` → `LibraryOperationWorker` → `LibraryManagerService`
→ `GitService` subprocess); daemon startup and `SIGTERM` shutdown; teardown with join timeout and
zombie handoff.

### 8.2 Actionability Scorecard (`M-10`)

Identifier = any `*_id=`, `generation=`, or `pid=` key. Cause = `error`, `error_type`, `reason`,
`category`, `code`, `exitcode`, `stderr`, `detail`, `status`, or `message` key, or a traceback.
Operation and component are always present for `event_*` messages.

| Chain | Events | Actionable | Partially actionable | Debug-only | `INFO`+ missing identifier / cause / duration |
| --- | ---: | ---: | ---: | ---: | --- |
| GUI HTTP send/cancel | 31 | 2 | 18 | 11 | 18 / 8 / 20 (of 20) |
| WebSocket session | 6 | 1 | 5 | 0 | 5 / 2 / 6 |
| MCP start/stop/restart/tool call | 39 | 24 | 15 | 0 | 10 / 7 / 39 |
| Git library clone/pull/push | 22 | 7 | 11 | 4 | 5 / 8 / 18 (of 18) |
| Daemon start/shutdown | 6 | 1 | 5 | 0 | 5 / 2 / 6 |
| Teardown / join / zombie | 0 | — | — | — | All `8` `INFO`+ diagnostics are legacy sentences without an event token (§ 4.2) |
| **Total** | **104** | **35** | **54** | **15** | — |

### 8.3 Context Gaps and Sink Bypasses

Context gaps by chain:

- **HTTP:** `http_request_timed_out`, `http_connection_failed` (`http_client.py:287,305`), and
  `retry_loop_invariant_failed` (`request_service.py:233`) carry no identifier, no cause key,
  and no duration. `request_execution_failed` (`:391`) has no identifier. `request_error`
  (`tabs_presenter_worker.py:134`) has no category.
- **Git:** `git_command_timeout subcommand=%s timeout=%s` (`git_service.py:270`) has no
  `library_id` and no cause. `git_clone_failed` (`:488`) has no `library_id`.
  `git_command_cancelled` (`:253`) has no identifier.
- **MCP:** no failure event carries a duration. Worker-side `mcp_worker_start_failed` and
  `mcp_worker_update_tools_failed` (`mcp_worker_process.py:140,282`) carry no `instance_id` or
  PID. `mcp_argument_validation_failed` (`mcp_observability.py:93`) has no identifier.
- **Daemon:** `daemon_configuration_failed %s` and `daemon_start_failed %s` (`daemon.py:44`,
  `daemon_runtime.py:154`) use free text. The format has no timestamp.

Sink bypasses (failure paths with no log at the default level, or no metric):

| Path | Status |
| --- | --- |
| `LibraryOperationWorker` failure with no log; `4` dialog-only handlers; silent `LibraryConnectionStore` diagnostics | Covered by `PYPOST-1654` |
| Native `QThread` aborts that bypass logging | Covered by `PYPOST-1646` |
| Non-uniform join-timeout and zombie logging | Covered by `PYPOST-1649` |
| Process-mode worker `INFO` events and all process-mode MCP metrics | `F-P1-005`, `F-P1-003` |
| GUI started without a terminal: every application log is lost (`stderr` only) | `F-P1-005` |
| WebSocket reconnect and stream-drop outcomes: no metric | `F-P2-005` |
| Daemon and Git failure outcomes: logs only, no metric. Supervisor failures: aggregate `failed` gauge only, no per-reason counter | `F-P1-004` |

### 8.4 Correlation Matrix (`M-11`, `M-12`)

Execution identifiers found: `generation` `33` and `generation_id` `14` (GUI only),
`teardown_id` `24`, `probe_id` `13`, `session_id` `7` (WebSocket), `pid` `21`. Entity
identifiers: `library_id` `84`, `instance_id` `71`, `collection_id` `43`, `request_id` `23`.
`correlation_id`, `operation_id`, `trace_id`, `span_id`, `run_id`, `job_id`, and `call_id`: `0`.

| Component | Operation | Hop boundaries | Linking key | First unlinked hop | Verdict |
| --- | --- | --- | --- | --- | --- |
| GUI | HTTP send/cancel | Same thread → `QThread` signal → same thread → network | `request_id` (entity) at `tabs_presenter.py:835`, `worker.py:105` (`DEBUG`); `generation` stays in the GUI | `RequestWorker` → `RequestService`: `request_service.py` and `http_client.py` log no identifier | **Partial** |
| GUI | WebSocket session | Presenter → session → transport (Qt) → network | `session_id` (execution) in `websocket_presenter.py`; `websocket_session.py` and `websocket_transport.py` log none | Presenter → `WebSocketSession` | **Partial** |
| MCP worker | Start, restart, tool call (process mode) | Supervisor thread → `spawn` process + IPC pipe → worker thread → network | Supervisor: `instance_id` (entity) + `pid`. Worker: none. IPC envelope is `{v, type, ...}` with no correlation field (`mcp_worker_ipc.py:79-81`); worker format has no `%(process)d` | Supervisor → worker (process boundary) | **Unlinked** |
| MCP (thread mode) | Tool call | uvicorn thread → `MCPServerImpl` → `RequestService` → network | `tool_name` (entity) on `mcp_activity_recorded`; nothing downstream | `MCPServerImpl` → `RequestService` | **Partial** |
| Daemon | Start, fatal, shutdown | Main thread → registry → supervisor | `instance_id` embedded in free-text `reason` (`daemon_runtime.py:162,165`) | Daemon → registry | **Partial** |
| Git | Clone, pull, push | Presenter → `QThread` worker → service → subprocess | `library_id` (entity) on every hop; `pid` only on kill escalation (`git_service.py:157`) | `GitService` → `git` subprocess (no identifier passed or logged per run) | **Partial** |

**Cross-process time base:** the GUI and agent formats have `%(asctime)s`; the daemon and worker
formats do not; no format has `%(process)d`. Without a shared identifier, timestamp alignment is
the only fallback, and it is unavailable for the daemon and worker → `F-P1-007`.

---

## 9. `PYPOST-688` Delta (`AC-8`, `FR-9`)

### 9.1 Growth

`PYPOST-688` counted logger calls by `grep` and this audit uses AST (`M-2`); [20-architecture.md](20-architecture.md)
shows the two agree for receiver `logger` (`1,379`) plus `3` alternate receivers. The LOC base is
`16,425` (`PYPOST-687`, same date, as quoted by `PYPOST-1616`).

| Measure | `PYPOST-688` | Step 4 | Change | Per kLOC then | Per kLOC now |
| --- | ---: | ---: | --- | ---: | ---: |
| Modules with `logging.getLogger` | 47 | 179 | +132 (+281%) | 2.86 | 2.55 |
| Logger calls | 331 | 1,382 | +1,051 (+318%) | 20.15 | 19.69 |
| `INFO` | 124 | 493 | +369 (+298%) | 7.55 | 7.02 |
| `DEBUG` | 108 | 450 | +342 (+317%) | 6.58 | 6.41 |
| `WARNING` | 46 | 286 | +240 (+522%) | 2.80 | 4.07 |
| `ERROR` | 51 | 129 | +78 (+153%) | 3.11 | 1.84 |
| `exception` | 2 | 24 | +22 (+1100%) | 0.12 | 0.34 |
| `print()` in `pypost/` | 5 | 0 | -5 | 0.30 | 0.00 |
| f-string messages | 0 | 0 | 0 | 0.00 | 0.00 |
| Prometheus instruments | 31 | 67 | +36 (+116%) | 1.89 | 0.95 |
| Test `ERROR` allowlist baseline | 72 | 195 | +123 (+171%) | 4.38 | 2.78 |
| Test modules using `caplog` | 10 | 123 | +113 | 0.61 | 1.75 |

`ERROR` density fell and `WARNING` density rose, a direction consistent with § 4.7. The
allowlist still grew by `123` records, `48` of them attributed to expected conditions.

### 9.2 Follow-Up Scorecard (`R-P1-001`–`R-P3-004`)

Each state was decided by current code, not by ticket status.

| Item | Jira | Topic | State | Evidence |
| --- | --- | --- | --- | --- |
| `R-P1-001` | `PYPOST-741` | Redact resolved URLs in `http_client` `ERROR` logs | **Partially resolved** | `_error_log_url` on every failure event (`http_client.py:280-330`). Residuals: raw exception text in `detail=%s` (`:323`, `request_service.py:391`) and no `hidden_keys` or userinfo masking in `_error_log_url` (`:114-117`) → `PYPOST-1632`; `_error_log_url` runs the narrower `sanitize_text` query-name set (no `password`, `passphrase`, or `client_secret` parameter), not a helper shared with the masking policy → `F-P2-001`. The WebSocket instance (`websocket_session.py:420`, `F-P1-001`) is on a surface `PYPOST-688` did not cover and is scored `New` (§ 9.3) |
| `R-P1-002` | `PYPOST-742` | Replace `print()` with logger | **Resolved** | `0` AST `print()` calls; `config_manager.py:44,54,101` log. The `3` textual `print(` hits are inside the generated askpass script string (`git_auth.py:62-72,113`) |
| `R-P2-001` | `PYPOST-743` | Configurable log level | **Partially resolved** | `AppSettings.log_level` (`models/settings.py:158`) applied in the GUI only (`main.py:81`); not in the daemon, worker, or sidecar; no validation, UI, env var, or CLI → `F-P1-005`, `F-P3-003` |
| `R-P2-002` | `PYPOST-744` | Sanitize `alert_emitted` endpoint | **Resolved** | `_sanitize_log_url(payload.endpoint)` (`alert_manager.py:123-126`); the JSON file and webhook payload legs are `PYPOST-1632` |
| `R-P2-003` | `PYPOST-745` | Webhook URL verbosity | **Partially resolved** | `_webhook_log_target` on every webhook log drops the query (`alert_manager.py:151-169`). Residual: the target keeps userinfo and the full path (`:25-31`), and `alert_webhook_failed … error=%s` formats the `requests` exception, whose text carries the path and query (`:154-171`) → `F-P1-010` |
| `R-P2-004` | `PYPOST-746` | Split `_init_metrics` by domain | **Resolved** | Six domain initialisers (`metrics_registry.py:111,120,165,264,355,471,758`); further growth → `PYPOST-1626` |
| `R-P2-005` | `PYPOST-747` | Document event naming convention | **Partially resolved** | `doc/dev/logging.md` exists; enforcement partial: `96` legacy messages, catalog coverage `21.7%` → `F-P2-007`, `F-P3-001`, `F-P3-002` |
| `R-P2-006` | `PYPOST-748` | Sanitize MCP activity `detail` | **Partially resolved** | `sanitize_text` in `_sanitize_detail` (`mcp_activity_log.py:40-44`); no truncation or classification; proxy activity omits `extra_secrets` → `PYPOST-1631` |
| `R-P3-001` | `PYPOST-749` | Link observability doc and `testing.md` | **Resolved** | `observability_audit.md:6,105`; `testing.md:2326,2664` |
| `R-P3-002` | `PYPOST-750` | Publish Prometheus metrics inventory | **Regressed** | Exact at `44` on 2026-08-23 (`ce954eb9`); now `67` in code, `20` undocumented, headline stale → `F-P2-004` |
| `R-P3-003` | `PYPOST-751` | `http_client` messages to `key=value` | **Partially resolved** | Failure events conform; residual `legacy_B` `DEBUG` (`http_client.py:107,109,111`) and dynamic-event `ERROR` (`:162`) → `F-P2-007` |
| `R-P3-004` | `PYPOST-752` | Lint rule against `print()` | **Resolved** | `.flake8:3` `extend-select = T201`; `make lint` flake8 clean |

**Summary: 5 Resolved, 6 Partially resolved, 1 Regressed, 0 Persistent, 0 Retired.**

### 9.3 New Risks on Surfaces Not Covered by `PYPOST-688`

| Surface | State | Findings |
| --- | --- | --- |
| OpenTelemetry | New | `F-P2-006` |
| Headless daemon | New | `F-P1-004`, `F-P1-005`, `F-P1-007` |
| Git library | New | `F-P1-004`, `F-P1-006`, `F-P1-007` |
| Multi-server MCP and worker processes | New | `F-P1-002` (proxy), `F-P1-003`, `F-P1-004`, `F-P1-005`, `F-P1-007`, `F-P1-008`, `F-P2-008` |
| Agent | New | `F-P3-003` |
| WebSocket | New | `F-P1-001`, `F-P2-005` |

---

## 10. Prioritized Findings and Ledger (`AC-9`, `FR-10`)

### 10.1 Verified Positive Controls

- `0` f-string, `0` non-literal, and `0` `print()` messages; `88.3%` strict conformance (`~92.8%`
  effective); Agent `100%`, Git `99.0%`.
- Prometheus and OTel name parity `67/67`, label-key parity `67/67`; protocol parity `61/61`;
  `26` of `28` label keys
  enumerated or bounded; lifecycle, library, and MCP-validation labels pass through
  `_normalize_*` helpers.
- Supervisor events carry `instance_id` and `pid` (`69` MCP calls with `instance_id`); `24` of
  `39` MCP failure events are actionable.
- Alert endpoint, history, WebSocket stream, MCP response, and agent-snapshot sinks apply a
  named sanitizer; every sink helper writes the same `***` token. The webhook target helper is
  partial (`F-P1-010`).
- Non-loopback metrics bind warning; generation-tracked metrics restart; documented daemon
  fail-fast; daemon `SIGTERM` stops servers.
- Uvicorn loggers uniformly use `log_config=None`, `log_level="warning"`.
- Two bespoke rate limiters; every in-process `WARNING`+ loop is bounded except the
  traffic-driven `mcp_tool_contract.py:186` (§ 5.1, § 5.3, `F-P1-008`).

### 10.2 Findings Summary (`20`: `0 P0`, `10 P1`, `7 P2`, `3 P3`)

| ID | Severity | Base → final | Phase | Component | Topic | `PYPOST-688` delta | Cross-audit note |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `F-P1-001` | P1 | P1 | 5 | Core (WebSocket) | Resolved WebSocket URL raw at `ERROR` | New (WebSocket) | Distinct from `PYPOST-1632` (other files) and `PYPOST-1631` (WebSocket MCP tools) |
| `F-P1-002` | P1 | P1 | 3 | Core HTTP, MCP proxy, GUI | `ERROR` for expected conditions; amplification | — (deferred policy) | Policy for `PYPOST-1645`; traceback items stay `PYPOST-1654` |
| `F-P1-003` | P1 | P2 → P1 | 6 | MCP | Process-mode MCP metrics into `NullMetrics` | New (MCP worker) | Distinct from `PYPOST-1625` (optional guards) |
| `F-P1-004` | P1 | P2 → P1 | 6 | MCP, Daemon, Git | No failure metrics for supervision, daemon, Git | New | Coordinate file splits with `PYPOST-1626` |
| `F-P1-005` | P1 | P2 → P1 | 1 | Daemon, MCP, all | Fragmented entry-point logging config; no file sink | `R-P2-001` Partially resolved | — |
| `F-P1-006` | P1 | P2 → P1 | 7 | Core HTTP, Git | Failure events missing identifier, cause, or duration | New (Git) | Distinct from `PYPOST-1654` (traceback) and `PYPOST-1628` (scrubbing) |
| `F-P1-007` | P1 | P2 → P1 | 7 | MCP worker, all | No cross-component execution identifier | New | Deferred by `PYPOST-1614` |
| `F-P1-008` | P1 | P1 | 4 | MCP | Unbounded per-call `WARNING`/`ERROR` on inbound MCP | New | — |
| `F-P1-009` | P1 | P2 → P1 | 6 | GUI, Core HTTP | Double-counted `requests_sent_total` / `responses_received_total` (was `F-P2-003`) | — | — |
| `F-P1-010` | P1 | P1 | 5 | Core (alerts) | Webhook URL userinfo, path, and exception-borne query at `WARNING` | `R-P2-003` Partially resolved | Distinct from `PYPOST-1632` (alert `request.url`) |
| `F-P2-001` | P2 | P3 → P2 | 5 | Core HTTP, GUI, docs | Non-uniform redaction across sinks, levels, and helper pattern sets; `DEBUG` policy | `R-P1-001` Partially resolved | Uncovered cells only; covered cells `PYPOST-1628`/`1631`/`1632` |
| `F-P2-002` | P2 | P2 | 6 | Core metrics | Free-form `function_name` label | — | `endpoint` label is `PYPOST-1632` |
| `F-P2-004` | P2 | P2 | 6 | Operator docs | `doc/prometheus_monitoring.md` drift | `R-P3-002` Regressed | Doc edit in a follow-up ticket (not Step 8 of this task) |
| `F-P2-005` | P2 | P2 | 6 | Core (WebSocket) | Dead reconnect and stream-drop counters | New (WebSocket) | — |
| `F-P2-006` | P2 | P2 | 6 | Core metrics | OTel backend test-only; no exporter or flush; doc implies availability | New (OTel) | Growth `PYPOST-1626`; guards `PYPOST-1625` |
| `F-P2-007` | P2 | P3 → P2 | 2 | Core HTTP, MCP | Legacy and dynamic event shapes in escalation-set modules | `R-P3-003` Partially resolved | Allowlist prefixes must change with `PYPOST-1645` |
| `F-P2-008` | P2 | P3 → P2 | 4 | MCP | Per-item `INFO` events on every inbound MCP tool call | New (multi-server MCP) | Distinct from `F-P1-008` (`WARNING`+) |
| `F-P3-001` | P3 | P3 | 2 | Core, GUI | `76` legacy shapes outside the escalation set | `R-P2-005` Partially resolved | Zombie and join wording coordinate with `PYPOST-1649` |
| `F-P3-002` | P3 | P3 | 2 | Dev docs | Event catalog drift and `Log Format` drift | `R-P2-005` Partially resolved | — |
| `F-P3-003` | P3 | P3 | 1 | GUI, Agent | `log_level` validation, import-time `basicConfig` | `R-P2-001` Partially resolved | — |

### 10.3 Finding Cards

#### `F-P1-001` — Resolved WebSocket Handshake URL Logged Raw at `ERROR`

- **Severity:** P1 (base: a sink exposes sensitive fields at `WARNING`+ without a sibling ticket;
  not `P0` because `stderr` is neither persisted nor remote)
- **Component:** Core services (WebSocket); `M-1` not in the escalation set
- **Location:** `pypost/core/qt/websocket_session.py:420-424` (`websocket_session_tls_validation_failed url=%s` with `self._target.url`);
  target built from resolved URL and merged query parameters at
  `pypost/ui/presenters/websocket_presenter.py:235-264`; the same module masks the URL at
  `websocket_session.py:133`. Dormant equivalents: `pypost/core/websocket_security_policy.py:59,180`.
- **Impact:** on any TLS validation failure at the default level, tokens carried in the WebSocket
  query string (a common WebSocket auth pattern) are written to the application log.
- **Delta:** New (WebSocket surface, § 9.3). It repeats the `R-P1-001` defect class on a surface
  `PYPOST-688` did not cover, so it is not scored as an `R-P1-001` residual (§ 9.2).
- **Cross-audit:** not in `PYPOST-1632` (file list) or `PYPOST-1631` (WebSocket MCP tool schema
  and probe parity).
- **Remediation direction:** log the already-masked URL (or host only) on every WebSocket log
  path, including the dormant diagnostic report and trust-reset paths; add a caplog regression
  test for a query token.

#### `F-P1-002` — `ERROR` Used for Expected Conditions, With Amplification on Hot Paths

- **Severity:** P1 (base: `ERROR` used for an expected condition on a hot path that keeps the
  allowlist inflated; § 2.4 rule: not applied to a `P1` base)
- **Component:** Core HTTP execution, MCP proxy, GUI
- **Location:** `pypost/core/http_client.py:287,305,323`; `pypost/core/request_service.py:391`;
  `pypost/core/mcp_proxy_server_impl.py:271`; `pypost/core/metrics_server.py:259,271` plus
  `pypost/ui/main_window.py:426`; `pypost/core/mcp_client_service.py:63,75`
- **Impact:** `77/153` (`50.3%`) `ERROR`/`exception` calls record expected conditions. One failed
  request yields `≥ 2` `ERROR` records (`N+1` + `1` with retries), so real faults are diluted and
  the test allowlist cannot fall. The header attributes `≥ 48/195` records to expected conditions.
- **Delta:** — (policy item deferred by `PYPOST-1615` and `PYPOST-1616`)
- **Cross-audit:** this is the policy those audits deferred. The allowlist ratchet stays
  `PYPOST-1645`; broad-catch tracebacks stay `PYPOST-1654`.
- **Remediation direction:** adopt the § 4.7 policy and log-once rule; move expected
  network, timeout, upstream, validation, and port-in-use conditions to `WARNING` at the owning
  boundary; demote per-attempt `HTTPClient` failures; update the matching allowlist rules in the
  same change.

#### `F-P1-003` — Process-Mode MCP Workers Record Metrics Into `NullMetrics`

- **Severity:** P1 (base `P2`: metrics missing for a component; escalated, MCP module)
- **Component:** MCP worker process
- **Location:** `pypost/core/mcp_worker_process.py:238-260` (impl built without `metrics=`);
  `pypost/core/mcp_server_impl.py:118` (`resolve_metrics(None)`)
- **Impact:** with `mcp_execution_mode="process"`, `mcp_requests_received_total`,
  `mcp_responses_sent_total`, `mcp_tool_call_duration_seconds`,
  `mcp_argument_validation_failures_total`, `mcp_param_defaults_applied_total`, and the HTTP and
  template metrics of MCP-driven requests silently read zero on `/metrics`, while the activity
  log still works through `ACTIVITY_RECORDED`.
- **Delta:** New (MCP worker surface)
- **Cross-audit:** distinct from `PYPOST-1625` (in-process optional guards).
- **Remediation direction:** forward metric increments over IPC (as activity entries already
  are) or aggregate worker-side counters in the parent registry; document the chosen behavior and
  test it in process mode.

#### `F-P1-004` — No Per-Reason Failure Counters for MCP Supervision; No Failure Metrics for Daemon Runtime and Git Subprocesses

- **Severity:** P1 (base `P2`: "metrics missing for a component's failure outcomes". Re-checked
  after narrowing: the criterion still holds. Daemon and Git failure outcomes have no metric, and
  MCP supervision has only an aggregate state gauge with no metric for individual failure
  outcomes. Escalated by the § 2.4 rule: `mcp_process_supervisor.py` (MCP),
  `daemon_runtime.py` (Daemon), and `git_service.py` (Git / library) are in the set.)
- **Component:** MCP worker supervision, Daemon, Git / library
- **Location:** `pypost/core/mcp_process_supervisor.py:800,823,914,953,1017` (unexpected exit,
  restart exhaustion, memory kill, heartbeat timeout); `pypost/core/qt/daemon_runtime.py:154-209`
  (start failed, fatal, shutdown failures); `pypost/core/git_service.py:253,270,488,550,636`
  (cancel, timeout, clone, fetch, and pull failures). Existing aggregate:
  `pypost/core/metrics_registry.py:580-584` (`mcp_server_instances{state}`), set by
  `pypost/core/mcp_server_registry.py:1622-1660` and published at `:1707-1714`
- **Impact:** the `mcp_server_instances{state="failed"}` gauge (`doc/prometheus_monitoring.md:94`)
  shows how many endpoints are currently failed, in thread and process mode, so a terminal worker
  failure (restart exhaustion, memory hard-limit kill) is visible on `/metrics`. Missing are
  per-reason counters for unexpected exits, restarts, heartbeat timeouts, and memory kills. A
  crash loop that keeps recovering moves between `starting` and `running` and leaves no trace
  between scrapes. Nobody can tell a heartbeat timeout from a memory kill without logs. Daemon
  start and fatal failures and Git timeouts cannot be alerted on or graphed at all. These signals
  exist only in logs, which have no file sink (`F-P1-005`).
- **Delta:** New (daemon, Git library, multi-server MCP)
- **Cross-audit:** coordinate with the module splits in `PYPOST-1626`.
- **Remediation direction:** add bounded-label counters for worker exits and restarts by reason
  (`exit`, `heartbeat_timeout`, `memory_kill`, `restart_exhausted`) next to the existing gauge,
  daemon fatal by reason, and Git operations by subcommand and outcome; add them to
  `doc/prometheus_monitoring.md`.

#### `F-P1-005` — Entry-Point Logging Configuration Is Fragmented and Only Partly Settings-Driven

- **Severity:** P1 (base `P2`: a configuration option that does not take effect in one process
  and inconsistent level and format between entry points; escalated: Daemon and MCP modules)
- **Component:** Daemon, MCP worker, all entry points
- **Location:** `pypost/daemon.py:34`; `pypost/core/mcp_worker_process.py:151`;
  `pypost/main.py:36,80-82`; `pypost/core/alert_manager.py:99` (only `addHandler` in `pypost/`)
- **Impact:** the daemon ignores `settings.log_level` and has no `DEBUG` path. Process-mode
  workers are fixed at `WARNING`, so worker-side `INFO` (tool-call execution) never appears.
  Daemon and worker lines have no timestamp or PID. No entry point writes a log file, so a GUI
  started from a desktop launcher loses all logs.
- **Delta:** `R-P2-001` Partially resolved
- **Cross-audit:** —
- **Remediation direction:** one shared logging setup used by every entry point: one format with
  `%(asctime)s` and `%(process)d`; the level from settings, an env var, or a CLI flag, propagated
  to `spawn` workers in the `START` message; an optional rotating file handler. Update the `Log
  Format` section in the same change.

#### `F-P1-006` — Core-Chain Failure and Timeout Events Lack Identifier, Cause, or Duration

- **Severity:** P1 (base `P2`: partially actionable diagnostics; escalated: explicit HTTP list
  and Git module)
- **Component:** Core HTTP execution, Git / library
- **Location:** `pypost/core/http_client.py:287,305`; `pypost/core/request_service.py:233,391`;
  `pypost/core/git_service.py:253,270,488`
- **Impact:** at the default level only `2` of `20` HTTP-chain and `7` of `18` Git-chain failure
  events are actionable. A timeout cannot be tied to a request or library, and no HTTP or Git
  failure records its duration.
- **Delta:** New (Git); HTTP not scored by `PYPOST-688`
- **Cross-audit:** distinct from `PYPOST-1654` (tracebacks) and `PYPOST-1628` (scrubbing
  stderr and URLs).
- **Remediation direction:** add the operation's identifier (`library_id`, an execution ID from
  `F-P1-007`), a cause key (`error_type` or `category`), and `elapsed_ms` to every failure,
  timeout, and cancel event on these chains.

#### `F-P1-007` — No Execution Identifier Crosses a Component Boundary; MCP Worker Unlinked

- **Severity:** P1 (base `P2`: component `Unlinked` for correlation; escalated: MCP modules)
- **Component:** MCP worker (Unlinked); GUI, Daemon, Git (Partial)
- **Location:** `pypost/core/mcp_worker_ipc.py:79-81` (envelope without correlation field);
  `pypost/core/mcp_worker_process.py:140,282` (worker events without `instance_id`/PID);
  `pypost/core/request_service.py` and `pypost/core/http_client.py` (no identifier);
  `pypost/core/git_service.py:207` (subprocess spawned without an identifier)
- **Impact:** events of one logical operation can only be stitched together by timestamps and
  logger names, and that fallback is unavailable for the daemon and worker (no timestamp).
- **Delta:** New
- **Cross-audit:** the correlation concern deferred by `PYPOST-1614`.
- **Remediation direction:** create an execution identifier where each operation starts (GUI
  send, MCP tool call, library operation, worker start) and propagate it through signal payloads,
  the IPC envelope, and service calls into every log event on the chain. A tracing design is out
  of scope.

#### `F-P1-008` — Unbounded Per-Call `WARNING`/`ERROR` on the Inbound MCP Surface

- **Severity:** P1 (base: unbounded repetition at `WARNING`+ that can flood logs; § 2.4 rule:
  not applied to a `P1` base)
- **Component:** MCP
- **Location:** `pypost/core/mcp_observability.py:93`; `pypost/core/mcp_tool_contract.py:186`;
  `pypost/core/mcp_proxy_server_impl.py:114,271`
- **Impact:** an external agent that retries invalid arguments, forbidden overrides, or an
  unavailable upstream produces one `WARNING`/`ERROR` per call. The override check raises right
  after the first rejected key (`mcp_tool_contract.py:189`), so it logs at most one `WARNING` per
  call. There is no de-duplication, and `0` shared limiters exist. Per-item `INFO` lines on
  accepted calls are a separate finding (`F-P2-008`).
- **Delta:** New (multi-server MCP)
- **Cross-audit:** —
- **Remediation direction:** add a shared, keyed rate limiter or log-once-per-window helper for
  remote-input-driven events, emitting a periodic suppressed-count summary; keep the metrics
  unthrottled.

#### `F-P1-009` — HTTP Request and Response Counters Double-Counted on the GUI Path (was `F-P2-003`)

- **Severity:** P1. Base `P2` from the rubric criterion "documentation inventory drift that
  misleads operators": `doc/prometheus_monitoring.md:66-67` defines `requests_sent_total` as one
  increment per outbound HTTP request started and `responses_received_total` as one per response,
  and the GUI path emits two or more. Escalated `P2` → `P1` by the § 2.4 rule because the cited
  evidence includes `pypost/core/http_client.py` (explicit HTTP list). Fix round 1 re-rated it;
  round 0 left it at `P2` by citing only the GUI side.
- **Component:** GUI, Core HTTP execution
- **Location:** `pypost/ui/presenters/tabs_presenter.py:841` with `pypost/core/http_client.py:252`;
  `pypost/ui/presenters/tabs_presenter_worker.py:105` with `pypost/core/http_client.py:382`
- **Impact:** GUI sends count at least twice in `requests_sent_total` (plus one per retry
  attempt) and twice in `responses_received_total`, while MCP-driven requests count once. Rates
  and ratios on dashboards are wrong.
- **Delta:** —
- **Cross-audit:** —
- **Remediation direction:** keep exactly one increment owner (the transport layer) and, if
  user clicks matter, use `gui_send_clicks_total`; add a test that one GUI send increments each
  counter once.

#### `F-P1-010` — Alert Webhook Failures Log the Webhook URL's Userinfo, Path, and Query at `WARNING`

- **Severity:** P1 (base: "a sink exposes sensitive fields at `DEBUG`/`WARNING` without a sibling
  ticket"; no escalation applies to a `P1` base). Not `P0` because `stderr` is neither persisted
  nor remote, the same reasoning as `F-P1-001`.
- **Component:** Core services (alerts); `M-1` not in the escalation set
- **Location:** `pypost/core/alert_manager.py:25-31` (`_webhook_log_target` returns
  `scheme://netloc/path`, so userinfo and the full path survive); `:154-171`
  (`alert_webhook_failed target=%s error=%s` at `WARNING` formats the `requests` `Timeout`,
  `ConnectionError`, or `RequestException`); `:149-153` (`alert_webhook_ok` at `DEBUG`)
- **Impact:** common webhook providers put the credential in the URL path
  (`/services/<team>/<bot>/<secret>`) or in userinfo, and both reach the application log on every
  failed delivery at the default level. A connection or connect-timeout failure also writes the
  request path and query through the `urllib3` "Max retries exceeded with url: …" text. That
  undoes the query removal `R-P2-003` added. Found by the § 6.4 pattern comparison:
  `sanitize_git_url` masks userinfo, and `_template_error_log_url` keeps the origin only.
- **Delta:** `R-P2-003` Partially resolved (residual of the same defect class)
- **Cross-audit:** distinct from `PYPOST-1632`, which covers the alert payload `endpoint`
  (`request.url`), not the webhook target or its exception text. The webhook auth header
  persistence ticket from `PYPOST-1614` (`TD-8`) is about storage, not logs.
- **Remediation direction:** log only `scheme://host[:port]` for the webhook target; log
  `error_type=type(exc).__name__` (or the exception text after the same URL redaction) instead
  of `str(exc)`; add a caplog test with a path token, userinfo, and a query token.

#### `F-P2-001` — Redaction Is Not Uniform Across Sinks, Levels, and Helpers; `DEBUG` Policy Permits Full URLs

- **Severity:** P2. Base `P3` from the rubric criterion "minor doc drift", with the doc-drift
  tie-break (developer docs are `P3`). The developer docs and the emitted telemetry disagree:
  `doc/dev/logging.md:609` requires masked URL forms at `WARNING`+, but `request_service.py` logs
  template URLs raw at `WARNING`/`ERROR`. `doc/dev/sensitive_data_masking_policy.md:47-48`
  documents one token and pattern set that the helpers do not share (§ 6.4). The `P1` criterion
  "a sink exposes sensitive fields" was checked and is not met: template URLs carry no Hidden
  values because variables are unexpanded, and every exposure of resolved or credential values
  is `PYPOST-1632`, `F-P1-001`, or `F-P1-010`. No `P2` criterion covers redaction consistency.
  Escalated `P3` → `P2` by the § 2.4 rule: `request_service.py` and `core/qt/worker.py` are on
  the explicit HTTP list.
- **Component:** Core HTTP execution, GUI, developer docs
- **Location:** `pypost/core/request_service.py:166,188,339,391` (`WARNING`/`ERROR`) and
  `:118,140,209,219` (`DEBUG`); `pypost/ui/presenters/tabs_presenter.py:825,835` (`INFO`);
  `pypost/core/qt/worker.py:97,105,156,165`; `pypost/ui/widgets/request_editor.py:650,666,669`;
  pattern sets `pypost/core/sensitive_text_sanitizer.py:17-25` vs `pypost/core/git_service.py:56-65`;
  mask constants and literals `pypost/core/sensitive_text_sanitizer.py:15`,
  `pypost/core/json_selector_engine.py:13`, `pypost/core/variable_resolver.py:237`;
  `doc/dev/logging.md:609`; `doc/dev/sensitive_data_masking_policy.md:47-48`
- **Impact:** application logs apply different URL policies by module (§ 6.2). Any secret
  hardcoded in a request template reaches logs at `INFO`–`ERROR`. The helpers disagree on which
  query names are secret (`apikey` vs `password`/`passphrase`) and on userinfo (§ 6.4), so the
  same URL is masked differently by sink. `DEBUG` support sessions are unsafe. Sink output uses
  `***`, but validation errors use `[REDACTED]` and the constant is defined twice.
- **Delta:** `R-P1-001` Partially resolved. The `R-P1-001` fix, `_error_log_url`
  (`pypost/core/http_client.py:114-117`), runs `sanitize_text`, whose query-name set omits
  `password`, `passphrase`, and `client_secret`. A secret hardcoded under one of those names
  therefore stays raw in the `http_client` `ERROR` URL, and the helper shared with the masking
  policy that `R-P1-001` asked for is this card's remediation. The other `R-P1-001` residuals
  are `PYPOST-1632` (§ 9.2).
- **Cross-audit:** covered cells stay `PYPOST-1628`, `PYPOST-1631`, `PYPOST-1632`.
- **Remediation direction:** one redaction rule for every level and sink (§ 6.3); one shared
  pattern set (query names, userinfo, fragment, `Bearer`, JSON keys) used by `sanitize_text`
  and `sanitize_git_url`; run it on template URLs before logging; one mask constant; update
  `logging.md` and `sensitive_data_masking_policy.md`.

#### `F-P2-002` — Free-Form `function_name` Label on `template_expression_validation_failures_total`

- **Severity:** P2 (base: "free-form or identity metric labels"; § 2.4 rule checked: no cited `pypost/` module is in the escalation set)
- **Component:** Core metrics and templates
- **Location:** `pypost/core/function_expression_resolver.py:277-279`;
  `pypost/core/template_service_render.py:58-62`; `pypost/core/metrics_registry.py:342-346,715-725`
- **Impact:** every distinct unknown function name a user types creates a new time series on
  `/metrics`, so cardinality is unbounded and user text reaches the scrape output.
- **Delta:** —
- **Cross-audit:** the `endpoint` label is `PYPOST-1632`; together they resolve the
  `MetricsRegistry` label-hygiene item deferred by `PYPOST-1614`.
- **Remediation direction:** map `function_name` to the registered function set plus `unknown`
  (as `_normalize_*` already does for other labels); add a cardinality test.

#### `F-P2-004` — Operator Metrics Documentation Drift

- **Severity:** P2 (doc-drift tie-break: operator-facing; § 2.4 rule checked: the only cited
  module, `pypost/models/settings.py`, is outside the escalation set)
- **Component:** `doc/prometheus_monitoring.md`
- **Location:** `doc/prometheus_monitoring.md:17` (default host `0.0.0.0` vs
  `models/settings.py:153` `127.0.0.1`), `:35` (`44` vs `67`), `:126` (OTel availability),
  `:139-140` (counters never emitted), `20` undocumented instruments (§ 7.4)
- **Impact:** operators build scrape configs, dashboards, and alerts on a wrong inventory, a
  wrong bind host, and a backend that cannot be enabled.
- **Delta:** `R-P3-002` Regressed
- **Cross-audit:** —
- **Remediation direction:** regenerate the inventory from code with a check that fails on
  drift (count and names); fix the host, OTel, and dead-counter statements.

#### `F-P2-005` — WebSocket Reconnect and Stream-Drop Counters Never Emitted

- **Severity:** P2 (base: "metrics missing for a component's failure outcomes"; § 2.4 rule checked: no cited `pypost/` module is in the escalation set)
- **Component:** Core services (WebSocket)
- **Location:** protocol methods `track_websocket_reconnect_attempt`,
  `track_websocket_stream_entries_dropped` with facades at `pypost/core/qt/metrics_websocket.py:26,29`
  and no production caller; behavior at `pypost/core/qt/websocket_session.py:318-351` and
  `pypost/core/websocket_stream.py:118-126`
- **Impact:** reconnect storms, reconnect exhaustion, and buffer drops always read zero.
- **Delta:** New (WebSocket)
- **Cross-audit:** —
- **Remediation direction:** call the existing methods at the reconnect and drop sites, or
  remove the instruments and their doc rows.

#### `F-P2-006` — OpenTelemetry Backend Is Test-Only, Without Exporter or Flush and Shutdown Handling

- **Severity:** P2 (base: "documentation inventory drift that misleads operators", because the
  operator doc claims OTel availability and the backend lacks lifecycle readiness; § 2.4 rule checked: no cited `pypost/` module is in the escalation set)
- **Component:** Core metrics
- **Location:** `pypost/core/metrics_otel.py:728-737` (factory with no production caller);
  `doc/prometheus_monitoring.md:126`; `README.md:84`
- **Impact:** a `737`-LOC backend is kept at full parity but cannot be enabled. If wired as is,
  the last export window would be lost on `SIGTERM` because nothing calls `force_flush` or
  `shutdown`.
- **Delta:** New (OTel)
- **Cross-audit:** growth `PYPOST-1626`; guards `PYPOST-1625`.
- **Remediation direction:** decide wire or retire. If wiring, add settings for the exporter and
  reader and call `force_flush()`/`shutdown()` from the daemon signal path and GUI exit. If
  retiring, drop the parity requirement and the doc claim.

#### `F-P2-007` — Legacy and Dynamic Event Shapes in HTTP and MCP Request-Execution Modules

- **Severity:** P2 (base `P3`: "legacy message shapes"; escalated by the § 2.4 rule: explicit
  HTTP list and MCP modules)
- **Component:** Core HTTP execution, MCP
- **Location:** `pypost/core/http_client.py:107,109,111,162`; `pypost/core/qt/worker.py:173`
  (`RequestWorker unexpected error: %s`) and `5` `DEBUG` sites;
  `pypost/core/mcp_proxy_server_impl.py:271` (`mcp_proxy_%s_%s`); `pypost/core/qt/mcp_server.py`
  (`4`); `pypost/core/request_service.py` (`3`); `pypost/core/mcp_server_impl.py` (`2`) — `20`
  sites in total
- **Impact:** `3` of these are `ERROR` events whose names cannot be searched or cataloged
  (dynamic names hide `dot_path_segment_rejected`, `blank_path_segment_rejected`, and every
  `mcp_proxy_*_failed` variant), and allowlist rules depend on them.
- **Delta:** `R-P3-003` Partially resolved
- **Cross-audit:** allowlist prefixes change together with `PYPOST-1645`.
- **Remediation direction:** literal event names, with the variable part moved to a field
  (`operation=`, `reason=`); migrate the `20` sites and update the allowlist in the same change.

#### `F-P2-008` — Per-Item `INFO` Events on Every Inbound MCP Tool Call

- **Severity:** P2. The rubric names repetition at two levels only: unbounded repetition at
  `WARNING`+ (`P1`) and "`DEBUG`-only repetition" (`P3`). These sites are `INFO`, so they do not
  meet `F-P1-008`'s `P1` criterion and are not folded into it. Base `P3` from the repetition
  criterion, the highest rubric level for repetition below `WARNING`. Escalated `P3` → `P2` by
  the § 2.4 rule: both modules are `M-1` MCP.
- **Component:** MCP
- **Location:** `pypost/core/mcp_server_impl.py:285` (`mcp_param_default_applied`, one line per
  defaulted parameter, inside the loop at `:277-290`); `pypost/core/mcp_secrets_policy.py:138`
  (`mcp_env_override_applied`, one line per permitted override key, loop at `:135-138`, called
  from `mcp_server_impl.py:305`)
- **Impact:** each accepted tool call writes `P + K` `INFO` lines (`P` defaulted parameters, `K`
  applied overrides) at the default level in thread mode, the default execution mode. A looping
  agent therefore sets the log volume, with no limiter. In process mode the lines are lost
  instead (worker level `WARNING`, `F-P1-005`). The per-parameter count already exists as the
  metric `mcp_param_defaults_applied_total` (`mcp_server_impl.py:284`).
- **Delta:** New (multi-server MCP)
- **Cross-audit:** —; same surface as `F-P1-008`, different level and criterion.
- **Remediation direction:** emit one per-call `DEBUG` (or `INFO`) summary with
  `defaults_applied=%d overrides_applied=%d`, keep key names at `DEBUG`, and keep the metric as
  the operator signal; apply the shared limiter from `F-P1-008` if `INFO` is kept.

#### `F-P3-001` — Legacy Message Shapes Outside the Escalation Set (`76`)

- **Severity:** P3 (base: "legacy message shapes"; § 2.4 rule checked: by construction none of
  the `76` sites is in the escalation set)
- **Component:** Core services, GUI
- **Location:** top modules `pypost/core/qt/websocket_session.py` (`17/26`),
  `pypost/ui/dialogs/mcp_servers_dialog.py` (`13/20`), `pypost/core/cancellation.py` (`7/7`),
  `pypost/core/websocket_session_policy.py` (`6/6`), `pypost/core/zombie_thread_registry.py`
  (`6/6`), `pypost/ui/widgets/mcp_server_headers_table.py` (`6/6`)
- **Impact:** inconsistent search; the join-timeout and zombie diagnostics are invisible to event
  search.
- **Delta:** `R-P2-005` Partially resolved
- **Cross-audit:** the join and zombie wording is the standard message of `PYPOST-1649`;
  migrate it there or right after.
- **Remediation direction:** migrate by module with the `logging.md` checklist; prioritize the
  `12` `WARNING`+ sites.

#### `F-P3-002` — Developer Event Catalog and `Log Format` Drift

- **Severity:** P3 (doc-drift tie-break: developer catalog; no `pypost/` module is cited, so the
  § 2.4 rule does not apply)
- **Component:** `doc/dev/logging.md`
- **Location:** stale catalog row `main_window_exit_storage_idle` (`doc/dev/logging.md:85`);
  `doc/dev/logging.md:17-29` (`Log Format` documents `main.py` only); `doc/dev/logging.md:44`
  (the `%r` rule reads "`%r` or quoting in docs", and `384` placeholders format values that can
  contain spaces with `%s`, § 4.1)
- **Impact:** coverage `21.7%` overall and `22.6%` for `WARNING`+, so the catalog cannot serve as
  an operator reference. The `%r` rule cannot be checked as written.
- **Delta:** `R-P2-005` Partially resolved
- **Cross-audit:** documentation alignment outside observability belongs to `PYPOST-1619`.
- **Remediation direction:** catalog every `WARNING`+ event, or generate the catalog from code
  with a drift check that also scans `tests/_pytest_plugins/` and resolves dynamic events;
  remove the one stale row (`main_window_exit_storage_idle`). Keep the rows a code-only check
  would misreport: `agent_e2e_fixture_ready` (emitted in `tests/_pytest_plugins/agent_e2e.py`)
  and the two dynamic path-segment events (§ 2.5); state whether `%r` is mandatory for free-text values; document every entry
  point's configuration.

#### `F-P3-003` — GUI and Agent Log-Level Hygiene

- **Severity:** P3 (base: "cosmetic naming", the closest criterion: `log_level_applied` reports
  the raw value, not the effective level, and the import-time pre-emption has no behavioral
  effect today (§ 3.3, "Fail (latent)"); § 2.4 rule checked: `pypost/agent/ui_actions_mcp.py`
  is `M-1` Agent and no other cited module is in the set)
- **Component:** GUI, Agent
- **Location:** `pypost/models/settings.py:158` (`log_level: str`, unvalidated);
  `pypost/main.py:32-33,82` (silent fallback, raw value logged); `pypost/main.py:36` (import-time
  `basicConfig`) pre-empting `pypost/agent/ui_actions_mcp.py:534` via `pypost/agent/lifecycle.py:35`
- **Impact:** a typo such as `TRACE` silently runs at `INFO` while the log claims `TRACE`.
  Importing `pypost.main` configures the root logger as a side effect.
- **Delta:** `R-P2-001` Partially resolved
- **Cross-audit:** —
- **Remediation direction:** validate `log_level` as a `Literal`; log the effective level; move
  configuration out of import time into the shared setup of `F-P1-005`.

### 10.4 Deferred-Item Ledger

| Deferred item | From | Phase | Resolution |
| --- | --- | --- | --- |
| `ERROR` vs `WARNING` severity policy | `PYPOST-1616`, `PYPOST-1615` | 3 | `F-P1-002` (policy in § 4.7) |
| Runtime severity hygiene vs test allowlist | `PYPOST-1615` | 3 | `F-P1-002` (effect in § 4.8); allowlist ratchet and `2` dead rules **Covered by `PYPOST-1645`** |
| `DEBUG` logging policy | `PYPOST-1614` | 3, 5 | `F-P2-001` (§ 6.3) |
| Log-sink hygiene as a whole | `PYPOST-1614` | 5 | `F-P1-001`, `F-P1-010`, `F-P2-001` (helper pattern comparison in § 6.4); covered cells **Covered by `PYPOST-1628`, `PYPOST-1631`, `PYPOST-1632`** |
| Cross-component event correlation | `PYPOST-1614` | 7 | `F-P1-007` (§ 8.4) |
| `MetricsRegistry` label hygiene | `PYPOST-1614` | 6 | `F-P2-002`; `endpoint` **Covered by `PYPOST-1632`** |
| `/metrics` operational posture | `PYPOST-1614` | 6 | § 7.7; `F-P2-004` (bind-host doc), `F-P1-003` (process-mode exposure); authentication **Covered by `PYPOST-1630`** |

### 10.5 Sibling Ticket Dedup Ledger (`13` Keys)

| Key | Sibling scope | Where it applied in this audit | New finding created? |
| --- | --- | --- | --- |
| `PYPOST-1625` | `resolve_metrics()` optional guards | § 7.6 | No; `F-P1-003` is a distinct defect (worker passes no metrics) |
| `PYPOST-1626` | `metrics_registry.py` / `metrics_otel.py` growth, `FILE_CAPS` | § 7.6, `F-P1-004`, `F-P2-006` | No |
| `PYPOST-1628` | Git argument, output, env scrubbing | § 6.1 Git and stderr cells | No |
| `PYPOST-1630` | `/metrics` and MCP HTTP/SSE authentication | § 7.7 | No |
| `PYPOST-1631` | Proxy `extra_secrets`, raw proxy exception text | § 6.1 activity log and exception cells; `R-P2-006` | No |
| `PYPOST-1632` | `HTTPClient` `hidden_keys`, `CurlGenerator`/`MCPClientService`/worker leaks, alert and metric `request.url` | § 6.1–6.2, § 7.3 `endpoint`; `R-P1-001` residual | No; `F-P1-001` (different file), `F-P1-010` (webhook target and its exception text, not `request.url`), and the uncovered log-sink cells in `F-P2-001` are distinct |
| `PYPOST-1635` | Local and CI wiring of the log guardrail verifier | § 4.8 (why no runtime capture) | No |
| `PYPOST-1645` | Allowlist burn-down | § 4.6 dead rules, § 4.8 ratchet | No |
| `PYPOST-1646` | Native `QThread` aborts bypass logging | § 8.3 sink bypass | No |
| `PYPOST-1647` | Supervisor lock-held stalls | Context only (supervisor loop) | No |
| `PYPOST-1649` | Join-timeout and zombie logging | § 7.5 metrics thread join, § 8.3, `F-P3-001` note | No |
| `PYPOST-1654` | `22` broad-catch `logger.error` without traceback, silent worker, dialog-only errors | § 4.5 reconciliation, § 8.3 | No |
| `PYPOST-1655` | Catch narrowing | Context only (§ 4.4 handler types) | No |

### 10.6 Acceptance Criteria Checklist (`AC-1`–`AC-10`)

| AC | Status | Evidence |
| --- | --- | --- |
| `AC-1` Structured artifacts: summary, scope, non-goals, methodology, findings, remediation | **Met** | § 1, § 2, § 10.2–10.3; `20` findings: `0` P0, `10` P1, `7` P2, `3` P3 |
| `AC-2` Logging config for every entry point, default level, settings control, prod vs debug | **Met** | § 3.1–3.3 (`5` entry points + alert sink) |
| `AC-3` Conformance per component, legacy patterns, catalog coverage, `ERROR` vs `WARNING` policy, allowlist effect | **Met** | § 4.1–4.8, including the `20`-message `event_kv` sample (`0` false positives) and the `%r` rule check |
| `AC-4` Unbounded repeated events; limiter inventory | **Met** | § 5.1–5.3: all `142` in-loop or periodic sites classified (`60` `WARNING`+, `31` `INFO`, `51` `DEBUG`); `F-P1-008`, `F-P2-008` |
| `AC-5` Sink inventory, uniform-redaction check, sibling cross-references | **Met** | § 6.1–6.4: per-helper table for all `38` helpers and the pattern comparison; `F-P1-001`, `F-P1-010`, `F-P2-001`; `PYPOST-1628`/`1630`/`1631`/`1632` cross-referenced, none re-ticketed |
| `AC-6` Prometheus and OTel inventory, coverage, parity, labels, docs, lifecycle, `/metrics` posture | **Met** | § 7.1–7.7; name, label-key (`67/67`), and protocol (`61/61`) parity |
| `AC-7` Actionability at `INFO` vs `DEBUG`, context gaps, per-component correlation verdict, `PYPOST-1646`/`1649`/`1654` cross-referenced | **Met** | § 8.2–8.4 |
| `AC-8` Growth, closure status of `R-P1-001`–`R-P3-004`, new-surface risks incl. OTel | **Met** | § 9.1–9.3; `5` Resolved, `6` Partially resolved, `1` Regressed |
| `AC-9` Finding fields, linked follow-up issues, deferred items accounted for | **Met** | All `20` findings have severity with the named base criterion, component, impact, cross-audit note, remediation (§ 10.3); `7/7` deferred items resolved (§ 10.4); every finding is owned by one of `12` Jira `Debt` follow-ups `PYPOST-1658`–`PYPOST-1669` (`TD-1`–`TD-12`, see `60-tech-debt.md`) |
| `AC-10` No edits to `pypost/`, `tests/`, `scripts/`, build, CI; `doc/` only in Step 8 | **Met for Step 4 (holds through Step 8)** | `git status --porcelain` shows only `?? ai-tasks/PYPOST-1617/` and `?? ai-tasks/sprint-2129/`; `git diff --stat -- pypost/ tests/ scripts/ doc/ Makefile pyproject.toml .github/` is empty |

---

## 11. Appendix

### 11.1 Exact Commands

Gates (repository root):

```bash
td-log run test --task PYPOST-1617 -- make lint
td-log run test --task PYPOST-1617 -- make typecheck
td-log run test --task PYPOST-1617 -- make check-baseline-metrics
td-log run test --task PYPOST-1617 -- make verify-ai-tasks
td-log run test --task PYPOST-1617 -- make test
```

Scanners (run from the scratchpad directory, outside the repository; `<repo>` is the checkout):

```bash
python3 -I scan_logs.py <repo> > recs.json            # M-1, M-2, M-3, M-6, M-7, M-10, M-11 records
python3 -I scan_metrics.py <repo> > met.json          # M-5, M-8
python3 -I import_reach.py <repo> pypost.daemon pypost.core.mcp_worker_process \
    pypost.agent.ui_actions_mcp pypost.core.mcp_process_supervisor   # Phase 1 import trace
python3 -I severity.py <repo> recs.json               # Phase 3 classification -> severity.json
python3 -I allowlist_map.py <repo> severity.json      # Phase 3 allowlist mapping
python3 -I coverage.py <repo>                         # Phase 6 component coverage
python3 -I diagnostics.py recs.json                   # Phase 7 M-10 scorecard
python3 -I label_parity.py <repo> met.json         # Phase 6 step 1 label-key parity (fix round 1)
python3 -I repr_rule.py <repo>                       # Phase 2 step 3 %r rule check (fix round 1)
```

Text cross-checks (repository root):

```bash
grep -rowE '\blogger\.(debug|info|warning|error|exception|critical|log)' pypost/ | wc -l   # 1379
grep -rnE 'basicConfig|dictConfig|fileConfig|\.setLevel\(|addHandler\(|log_level=|log_config=' pypost --include=*.py
grep -rnE '_warned\b|last_warned|_warning_interval|throttl|rate_limit|addFilter|logging\.Filter' pypost --include=*.py
grep -rnoE 'def _?[a-z_]*(redact|mask|sanitiz|scrub|safe_url|error_log_url|strip_query)[a-z_]*' pypost | wc -l   # 38
grep -n 'agent_e2e_fixture_ready' tests/_pytest_plugins/agent_e2e.py doc/dev/logging.md   # :37, :51 and catalog :104
grep -rn 'create_otel_metrics_tracker\|OtelMetricsTracker\|metrics_otel' pypost --include=*.py
git show ce954eb9:pypost/core/metrics_registry.py   # AST count 44 at the doc headline commit
git diff --stat -- pypost/ tests/ scripts/ doc/ Makefile pyproject.toml .github/   # empty
```

The aggregate snippets used for per-component splits, legacy sub-classes, label sources, and
the growth table are inline `python3 -I` filters over `recs.json`, `met.json`, and
`severity.json`; every figure in this report can be reproduced from those files.

Fix-round-1 snippets over `recs.json` (scratchpad directory):

```bash
# Phase 2 step 2: seeded 20-message event_kv sample (0/20 false positives)
python3 -I -c "import json,random; c=json.load(open('recs.json'))['calls']; kv=sorted([r for r in c if r['shape']=='event_kv'], key=lambda r:(r['path'],r['line'])); [print(r['path'], r['line'], r['level'], r['msg'][:80]) for r in random.Random(1617).sample(kv, 20)]"
# Phase 2 step 2: event_kv messages with a non key=value token after the event (6)
python3 -I -c "import json; c=json.load(open('recs.json'))['calls']; print(sum(1 for r in c if r['shape']=='event_kv' and any('=' not in x for x in r['msg'].split()[1:])))"
# Phase 4: the 142 in-loop or periodic sites by level (60 WARNING+, 31 INFO, 51 DEBUG)
python3 -I -c "import json,collections; c=json.load(open('recs.json'))['calls']; print(collections.Counter(r['level'] for r in c if r['loop']!='none' or r['periodic']))"
```

### 11.2 Scanner Sources (verbatim)

#### `scan_logs.py`

```python
"""PYPOST-1617 Step 4 read-only logger-call scanner (M-1, M-2, M-3, M-6, M-7, M-10, M-11).

Usage: python3 -I scan_logs.py <repo_root>   (never imports pypost)
Writes JSON records to stdout.
"""
import ast
import json
import os
import re
import sys

LEVELS = {"debug", "info", "warning", "warn", "error", "exception", "critical", "log"}
RECEIVERS = {"logger", "_legacy_logger", "validation_logger"}
EVENT_RE = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)+(\s|$)")
KV_RE = re.compile(r"\b[a-z_][a-z0-9_]*=%")
LEGACY_B = re.compile(r"^[A-Z][A-Za-z0-9]+:")
PERIODIC = re.compile(
    r"heartbeat|poll|tick|timeout|supervis|monitor|watch|retry|reconnect|stream|loop|pump|drain"
)
ID_KEYS = ["request_id", "session_id", "operation_id", "correlation_id", "trace_id", "span_id",
           "run_id", "job_id", "call_id", "server_id", "worker_id", "generation", "tab_id", "pid"]


def component(rel):
    stem = os.path.splitext(os.path.basename(rel))[0]
    if rel.startswith("pypost/agent/"):
        return "Agent"
    if rel.startswith("pypost/ui/") or rel in ("pypost/main.py", "pypost/__main__.py"):
        return "GUI"
    if "daemon" in stem:
        return "Daemon"
    if "mcp" in stem:
        return "MCP"
    if "git" in stem or "library" in stem:
        return "Git / library"
    return "Core services"


def shape(node, level):
    args = node.args
    idx = 1 if level == "log" else 0
    if len(args) <= idx:
        return "nonliteral", None
    a = args[idx]
    if isinstance(a, ast.JoinedStr):
        return "fstring", None
    if isinstance(a, ast.Constant) and isinstance(a.value, str):
        s = a.value
        if EVENT_RE.match(s):
            if KV_RE.search(s):
                return "event_kv", s
            if len(s.split()) == 1:
                return "event_bare", s
            return "event_other", s
        if LEGACY_B.match(s):
            return "legacy_B", s
        return "legacy_other", s
    return "nonliteral", None


def handler_broad(h):
    t = h.type
    if t is None:
        return True
    names = []
    if isinstance(t, ast.Tuple):
        names = [getattr(e, "id", getattr(e, "attr", "")) for e in t.elts]
    else:
        names = [getattr(t, "id", getattr(t, "attr", ""))]
    return any(n in ("Exception", "BaseException") for n in names)


class V(ast.NodeVisitor):
    def __init__(self, rel, comp):
        self.rel, self.comp = rel, comp
        self.stack = []  # ancestors
        self.recs = []

    def generic_visit(self, node):
        self.stack.append(node)
        super().generic_visit(node)
        self.stack.pop()

    def visit_Call(self, node):
        f = node.func
        if (isinstance(f, ast.Attribute) and f.attr in LEVELS and isinstance(f.value, ast.Name)
                and f.value.id in RECEIVERS):
            self.record(node, f.attr, f.value.id)
        self.generic_visit(node)

    def record(self, node, level, recv):
        sh, msg = shape(node, level)
        exc_info = any(k.arg == "exc_info" for k in node.keywords)
        loop = "none"
        handler = "none"
        func = None
        for anc in reversed(self.stack):
            if isinstance(anc, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                func = getattr(anc, "name", "<lambda>")
                break
            if loop == "none" and isinstance(anc, (ast.For, ast.AsyncFor)):
                loop = "for"
            if loop == "none" and isinstance(anc, ast.While):
                loop = "while"
            if loop == "for" and isinstance(anc, ast.While):
                pass
        # handler context: any ancestor ExceptHandler (any function depth? restrict to same func)
        for anc in reversed(self.stack):
            if isinstance(anc, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                break
            if isinstance(anc, ast.ExceptHandler):
                b = handler_broad(anc)
                if handler == "none":
                    handler = "broad" if b else "typed"
                elif b:
                    handler = "broad"
        # while-inside detection (any while ancestor within func)
        in_while = False
        for anc in reversed(self.stack):
            if isinstance(anc, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                break
            if isinstance(anc, ast.While):
                in_while = True
        event = None
        if sh.startswith("event_") and msg:
            event = msg.split()[0]
        ids = []
        if msg:
            for k in ID_KEYS:
                if re.search(r"\b" + k + "=", msg):
                    ids.append(k)
        dur = None
        if msg:
            m = re.findall(r"\b([a-z_]*(?:duration|elapsed)[a-z_]*)=", msg)
            dur = m or None
        self.recs.append(dict(path=self.rel, line=node.lineno, col=node.col_offset,
                              component=self.comp, level=level, recv=recv, shape=sh,
                              msg=msg, event=event, exc_info=exc_info, handler=handler,
                              loop=loop, in_while=in_while, func=func,
                              periodic=bool(func and PERIODIC.search(func)), ids=ids, dur=dur))


def main(root):
    recs, mods = [], []
    for dp, dn, fn in os.walk(os.path.join(root, "pypost")):
        dn.sort()
        for f in sorted(fn):
            if not f.endswith(".py"):
                continue
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, root)
            text = open(p, encoding="utf-8").read()
            tree = ast.parse(text)
            comp = component(rel)
            v = V(rel, comp)
            v.visit(tree)
            has_logger = "logging.getLogger" in text
            mods.append(dict(path=rel, component=comp, loc=len(text.splitlines()),
                             has_get_logger=has_logger, calls=len(v.recs)))
            recs.extend(v.recs)
    # dedupe by (path,line,col)
    seen, out = set(), []
    for r in recs:
        k = (r["path"], r["line"], r["col"])
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    json.dump(dict(modules=mods, calls=out), sys.stdout)


if __name__ == "__main__":
    main(sys.argv[1])
```

#### `scan_metrics.py`

```python
"""PYPOST-1617 Step 4 read-only metrics + catalog scanner (M-5, M-8).

Usage: python3 -I scan_metrics.py <repo_root>
"""
import ast
import collections
import json
import os
import re
import sys

root = sys.argv[1]


def parse(rel):
    return ast.parse(open(os.path.join(root, rel), encoding="utf-8").read())


def const(n):
    return n.value if isinstance(n, ast.Constant) else None


# --- Prometheus
prom = {}
for node in ast.walk(parse("pypost/core/metrics_registry.py")):
    if isinstance(node, ast.Call):
        fn = node.func
        name = getattr(fn, "id", None) or getattr(fn, "attr", None)
        if name in ("Counter", "Histogram", "Gauge", "Summary", "Info") and node.args:
            n = const(node.args[0])
            if not isinstance(n, str):
                continue
            labels = None
            if len(node.args) >= 3:
                labels = node.args[2]
            for k in node.keywords:
                if k.arg == "labelnames":
                    labels = k.value
            lab = []
            if isinstance(labels, (ast.List, ast.Tuple)):
                lab = [const(e) for e in labels.elts]
            prom[n] = dict(kind=name, labels=lab, line=node.lineno)

# --- OTel
otel = {}
for node in ast.walk(parse("pypost/core/metrics_otel.py")):
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr.startswith("create_"):
        n = const(node.args[0]) if node.args else None
        for k in node.keywords:
            if k.arg == "name":
                n = const(k.value)
        if isinstance(n, str):
            otel[n] = dict(kind=node.func.attr, line=node.lineno)


# --- protocol parity
def public_methods(rel, cls):
    for node in ast.walk(parse(rel)):
        if isinstance(node, ast.ClassDef) and node.name == cls:
            return {b.name for b in node.body if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)) and not b.name.startswith("_")}
    return None


proto = public_methods("pypost/core/metrics_protocol.py", "MetricsTrackerProtocol")
null = public_methods("pypost/core/metrics_protocol.py", "NullMetrics")
reg = public_methods("pypost/core/metrics_registry.py", "MetricsRegistry")
ot = public_methods("pypost/core/metrics_otel.py", "OtelMetricsTracker")

# --- docs
doc = open(os.path.join(root, "doc/prometheus_monitoring.md"), encoding="utf-8").read()
doc_rows = re.findall(r"^\|\s*`([a-z_:]+)`\s*\|", doc, re.M)
logdoc = open(os.path.join(root, "doc/dev/logging.md"), encoding="utf-8").read()
cat_rows = re.findall(r"^\|\s*`([a-z][a-z0-9_]*)`\s*\|", logdoc, re.M)

label_keys = collections.Counter(l for v in prom.values() for l in v["labels"])
out = dict(
    prom_count=len(prom), prom_kinds=collections.Counter(v["kind"] for v in prom.values()),
    otel_count=len(otel), otel_kinds=collections.Counter(v["kind"] for v in otel.values()),
    shared=len(set(prom) & set(otel)), prom_only=sorted(set(prom) - set(otel)), otel_only=sorted(set(otel) - set(prom)),
    proto=len(proto), null=len(null), reg=len(reg), ot=len(ot),
    proto_missing_null=sorted(proto - null), proto_missing_reg=sorted(proto - reg), proto_missing_ot=sorted(proto - ot),
    label_keys=label_keys, distinct_labels=len(label_keys), unlabelled=sum(1 for v in prom.values() if not v["labels"]),
    doc_rows=len(doc_rows), doc_unique=len(set(doc_rows)), doc_not_in_code=sorted(set(doc_rows) - set(prom)),
    code_not_in_doc=sorted(set(prom) - set(doc_rows)),
    cat_rows=len(cat_rows), cat_unique=len(set(cat_rows)),
    prom=prom,
)
json.dump(dict(out, cat_set=sorted(set(cat_rows))), sys.stdout, default=list)
```

#### `import_reach.py`

```python
"""Does entry module X transitively import pypost.main at module level? (AST, read-only)

Usage: python3 -I import_reach.py <repo_root> <module> [<module> ...]
Only top-level (module-body, incl. try/if) imports are followed; function-local imports are ignored.
"""
import ast
import os
import sys

root = sys.argv[1]


def path_of(mod):
    p = os.path.join(root, *mod.split("."))
    if os.path.isdir(p):
        q = os.path.join(p, "__init__.py")
        return q if os.path.exists(q) else None
    return p + ".py" if os.path.exists(p + ".py") else None


def top_imports(mod):
    p = path_of(mod)
    if not p:
        return []
    tree = ast.parse(open(p, encoding="utf-8").read())
    out = []

    def walk(body):
        for n in body:
            if isinstance(n, ast.Import):
                out.extend(a.name for a in n.names)
            elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                out.append(n.module)
                for a in n.names:
                    out.append(n.module + "." + a.name)
            elif isinstance(n, (ast.If, ast.Try)):
                walk(n.body)
                for h in getattr(n, "handlers", []):
                    walk(h.body)
                walk(getattr(n, "orelse", []))
                walk(getattr(n, "finalbody", []))
    walk(tree.body)
    res = []
    for m in out:
        if m.startswith("pypost") and path_of(m):
            res.append(m)
    # parent packages are imported too
    full = set()
    for m in res:
        parts = m.split(".")
        for i in range(1, len(parts) + 1):
            q = ".".join(parts[:i])
            if path_of(q):
                full.add(q)
    return sorted(full)


for start in sys.argv[2:]:
    seen, stack, parent = {start}, [start], {start: None}
    while stack:
        m = stack.pop()
        for n in top_imports(m):
            if n not in seen:
                seen.add(n)
                parent[n] = m
                stack.append(n)
    hit = "pypost.main" in seen
    chain = []
    if hit:
        c = "pypost.main"
        while c:
            chain.append(c)
            c = parent[c]
    print(start, "reaches pypost.main:", hit, " <- ".join(chain), "modules:", len(seen))
```

#### `severity.py`

```python
"""PYPOST-1617 Phase 3 severity classifier (read-only, AST).

Classifies every ERROR / exception call and every WARNING call inside an except handler as
expected condition vs unexpected fault, using handler exception types + event token rules.
Usage: python3 -I severity.py <repo_root> <recs.json>
"""
import ast
import collections
import json
import os
import re
import sys

root, recs_path = sys.argv[1], sys.argv[2]
recs = json.load(open(recs_path))["calls"]

EXPECTED_EXC = re.compile(
    r"^(OSError|IOError|FileNotFoundError|PermissionError|IsADirectoryError|NotADirectoryError|"
    r"TimeoutError|ConnectionError|ConnectionRefusedError|ConnectionResetError|BrokenPipeError|EOFError|"
    r"ValueError|KeyError|TypeError|IndexError|UnicodeDecodeError|UnicodeError|JSONDecodeError|"
    r"ValidationError|YAMLError|CalledProcessError|TimeoutExpired|SubprocessError|CancelledError|"
    r"InvalidToken|InvalidTag|RequestException|HTTPError|Timeout|ReadTimeout|ConnectTimeout|"
    r"TimeoutException|ConnectError|HTTPStatusError|TransportError|SSLError|McpProtocolVersionError|"
    r"\w*(Config|Configuration|Data|Storage|Validation|Git|Diagnostic|Library|Decrypt|Encryption|"
    r"Key|Admission|Template|Execution|Import|Parse|Persistence|Conflict|Strict|Load|Unbound|Network|Request)\w*Error)$"
)
EXPECTED_TOKEN = re.compile(
    r"timed?_?out|timeout|connection|connect_failed|validation|invalid|rejected|not_found|missing|"
    r"denied|cancel|conversion|decode|parse|refused|unavailable|exhausted|bind_failed|port|"
    r"start_failed|skipped|unexpected_exit|heartbeat|memory_exceeded|tls|load_failed|save_failed|"
    r"read_failed|write_failed|configuration_failed|data_failed|admission|mismatch"
)
UNEXPECTED_TOKEN = re.compile(r"invariant|fatal|unexpected_error|crash|internal|unhandled|bug|callback_error|reader_error")


def handler_types(path):
    """Map (line, col) of logger calls to the innermost enclosing handler's exception names."""
    tree = ast.parse(open(os.path.join(root, path), encoding="utf-8").read())
    out = {}

    def names(t):
        if t is None:
            return ["<bare>"]
        elts = t.elts if isinstance(t, ast.Tuple) else [t]
        return [getattr(e, "id", None) or getattr(e, "attr", "?") for e in elts]

    def walk(node, current):
        for child in ast.iter_child_nodes(node):
            cur = current
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                cur = None
            if isinstance(child, ast.ExceptHandler):
                cur = names(child.type)
            if isinstance(child, ast.Call):
                out[(child.lineno, child.col_offset)] = cur
            walk(child, cur)
    walk(tree, None)
    return out


cache = {}
rows = []
for r in recs:
    in_scope = r["level"] in ("error", "exception") or (r["level"] == "warning" and r["handler"] != "none")
    if not in_scope:
        continue
    if r["path"] not in cache:
        cache[r["path"]] = handler_types(r["path"])
    ht = cache[r["path"]].get((r["line"], r["col"]))
    tok = r["event"] or (r["msg"] or "")
    broad = ht is not None and any(n in ("Exception", "BaseException", "<bare>") for n in ht)
    typed_expected = ht is not None and not broad and all(EXPECTED_EXC.match(n or "") for n in ht)
    if UNEXPECTED_TOKEN.search(tok):
        cls = "unexpected"
        rule = "token"
    elif typed_expected:
        cls = "expected"
        rule = "typed-handler"
    elif broad:
        cls = "expected" if EXPECTED_TOKEN.search(tok) else "unexpected"
        rule = "broad+token"
    elif ht is not None:
        cls = "expected" if EXPECTED_TOKEN.search(tok) else "unexpected"
        rule = "other-typed+token"
    else:
        cls = "expected" if EXPECTED_TOKEN.search(tok) else "unexpected"
        rule = "no-handler+token"
    tb = r["level"] == "exception" or r["exc_info"]
    rows.append(dict(r, cls=cls, rule=rule, handler_types=ht, traceback=tb))

C = collections.Counter
print("in-scope", len(rows))
print("by level x class", sorted(C((x["level"], x["cls"]) for x in rows).items()))
print("by rule", sorted(C((x["rule"], x["cls"]) for x in rows).items()))
err = [x for x in rows if x["level"] in ("error", "exception")]
print("ERROR+exception", len(err), C(x["cls"] for x in err))
print("ERROR expected by component", sorted(C(x["component"] for x in err if x["cls"] == "expected").items()))
print("unexpected without traceback", sum(1 for x in rows if x["cls"] == "unexpected" and not x["traceback"] and x["level"] in ("error", "exception")))
print("WARNING in handler unexpected", sum(1 for x in rows if x["level"] == "warning" and x["cls"] == "unexpected"))
json.dump(rows, open("severity.json", "w"))
```

#### `allowlist_map.py`

```python
"""Map tests/expected_log_allowlist.yaml rules to ERROR/exception call sites (read-only).

Usage: python3 -I allowlist_map.py <repo_root> <severity.json>
Logger name = module path (pypost/a/b.py -> pypost.a.b). A rule matches a call when the logger
name is equal and the message literal starts with message_prefix.
"""
import json
import re
import sys

root, sev_path = sys.argv[1], sys.argv[2]
text = open(f"{root}/tests/expected_log_allowlist.yaml", encoding="utf-8").read()
rules = re.findall(r"-\s*logger:\s*(\S+)\s*\n\s*message_prefix:\s*(.+)", text)
rows = json.load(open(sev_path))
by_logger = {}
for r in rows:
    if r["level"] not in ("error", "exception"):
        continue
    name = r["path"][:-3].replace("/", ".")
    if name.endswith(".__init__"):
        name = name[: -len(".__init__")]
    by_logger.setdefault(name, []).append(r)

print("rules", len(rules))
summary = {"expected": 0, "unexpected": 0, "mixed": 0, "unmatched": 0}
for lg, pref in rules:
    pref = pref.strip().strip("'\"")
    hits = [r for r in by_logger.get(lg, []) if (r["msg"] or "").startswith(pref)]
    classes = sorted({h["cls"] for h in hits})
    if not hits:
        verdict = "unmatched"
    elif classes == ["expected"]:
        verdict = "expected"
    elif classes == ["unexpected"]:
        verdict = "unexpected"
    else:
        verdict = "mixed"
    summary[verdict] += 1
    sites = ", ".join(f"{h['path'].split('/')[-1]}:{h['line']}({h['cls'][0]})" for h in hits)
    print(f"{verdict:10s} {lg} | {pref} | {sites}")
print(summary)
```

#### `coverage.py`

```python
"""Map MetricsTrackerProtocol methods to production call sites and M-1 components (read-only AST).

Usage: python3 -I coverage.py <repo_root>
Excludes the backend/facade modules themselves (metrics_registry.py, metrics_otel.py,
metrics_protocol.py, core/qt/metrics*.py).
"""
import ast
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scan_logs import component  # noqa: E402

root = sys.argv[1]
proto_tree = ast.parse(open(os.path.join(root, "pypost/core/metrics_protocol.py"), encoding="utf-8").read())
methods = set()
for n in ast.walk(proto_tree):
    if isinstance(n, ast.ClassDef) and n.name == "MetricsTrackerProtocol":
        methods = {b.name for b in n.body if isinstance(b, ast.FunctionDef) and not b.name.startswith("_")}

EXCLUDE = {"pypost/core/metrics_registry.py", "pypost/core/metrics_otel.py", "pypost/core/metrics_protocol.py"}
calls = collections.defaultdict(list)
for dp, dn, fn in os.walk(os.path.join(root, "pypost")):
    for f in fn:
        if not f.endswith(".py"):
            continue
        rel = os.path.relpath(os.path.join(dp, f), root)
        if rel in EXCLUDE or (rel.startswith("pypost/core/qt/metrics")):
            continue
        tree = ast.parse(open(os.path.join(root, rel), encoding="utf-8").read())
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in methods:
                calls[n.func.attr].append((rel, n.lineno))
            # getattr(metrics, "track_x") style
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value in methods:
                calls[n.value].append((rel, getattr(n, "lineno", 0)))

uncalled = sorted(m for m in methods if not calls.get(m))
print("methods", len(methods), "with production caller", len(methods) - len(uncalled))
print("uncalled", uncalled)
comp = collections.defaultdict(set)
for m, sites in calls.items():
    for rel, _ in sites:
        comp[component(rel)].add(m)
for c, ms in sorted(comp.items()):
    print(c, len(ms), sorted(ms))
for m in sorted(methods):
    print(m, sorted({f"{r}:{l}" for r, l in calls.get(m, [])})[:6])
```

#### `diagnostics.py`

```python
"""PYPOST-1617 Phase 7: M-10 actionability scoring per operation chain (read-only).

Usage: python3 -I diagnostics.py <recs.json>
Identifier = any `<word>_id=`, `generation=`, `pid=` key; cause = error/error_type/reason/category/
code/exitcode/stderr/detail/status/message key or traceback; duration = M-10 duration key set;
operation and component are always present for event_* messages (event token + logger name);
outcome = category match on the token (failure/cancel/timeout).
"""
import collections
import json
import re
import sys

recs = json.load(open(sys.argv[1]))["calls"]
CHAINS = {
    "GUI HTTP send/cancel": ["pypost/ui/presenters/tabs_presenter.py", "pypost/ui/presenters/tabs_presenter_worker.py",
                             "pypost/core/qt/worker.py", "pypost/core/request_service.py", "pypost/core/http_client.py",
                             "pypost/core/http_transport_abort.py", "pypost/core/http_sse.py", "pypost/core/cancellation.py"],
    "WebSocket session": ["pypost/core/qt/websocket_session.py", "pypost/core/qt/websocket_transport.py",
                          "pypost/ui/presenters/websocket_presenter.py", "pypost/core/websocket_session_policy.py"],
    "MCP server start/stop/restart/tool call": ["pypost/core/mcp_server_registry.py", "pypost/core/mcp_process_supervisor.py",
                                                "pypost/core/mcp_worker_process.py", "pypost/core/mcp_server_impl.py",
                                                "pypost/core/mcp_proxy_server_impl.py", "pypost/core/mcp_server_runner.py",
                                                "pypost/core/qt/mcp_server.py", "pypost/core/mcp_observability.py",
                                                "pypost/ui/mcp_server_controller.py"],
    "Git library clone/pull/push": ["pypost/ui/presenters/library_presenter.py", "pypost/core/qt/library_operation_worker.py",
                                    "pypost/core/library_manager_service.py", "pypost/core/git_service.py", "pypost/core/git_auth.py"],
    "Daemon start/shutdown": ["pypost/daemon.py", "pypost/core/qt/daemon_runtime.py", "pypost/core/daemon_storage.py",
                              "pypost/core/daemon_config.py"],
    "Teardown / join timeout / zombie": ["pypost/core/zombie_thread_registry.py", "pypost/core/lifecycle.py",
                                         "pypost/core/cancellation.py", "pypost/ui/presenters/tabs_presenter_lifecycle.py"],
}
FAIL = re.compile(r"fail|error|exhaust|abort|crash")
CANCEL = re.compile(r"cancel")
TIMEOUT = re.compile(r"time(d_)?out")
IDENT = re.compile(r"\b([a-z_]*_id|generation|pid)=")
CAUSE = re.compile(r"\b(error|error_type|reason|category|code|exitcode|stderr|detail|status|status_code|message|err_code|causes)=")
DUR = re.compile(r"\b[a-z_]*(duration|elapsed)[a-z_]*=")

out = {}
for chain, paths in CHAINS.items():
    rows = [r for r in recs if r["path"] in paths and r["event"]
            and (FAIL.search(r["event"]) or CANCEL.search(r["event"]) or TIMEOUT.search(r["event"]))]
    verdicts = collections.Counter()
    gaps = collections.Counter()
    for r in rows:
        msg = r["msg"]
        has_id = bool(IDENT.search(msg))
        has_cause = bool(CAUSE.search(msg)) or r["level"] == "exception" or r["exc_info"]
        has_dur = bool(DUR.search(msg))
        if r["level"] == "debug":
            v = "Debug-only"
        elif has_id and has_cause:
            v = "Actionable"
        else:
            v = "Partially actionable"
        verdicts[v] += 1
        if r["level"] != "debug":
            if not has_id:
                gaps["identifier"] += 1
            if not has_cause:
                gaps["cause"] += 1
            if not has_dur:
                gaps["duration"] += 1
    out[chain] = rows
    print(f"{chain}: events={len(rows)} {dict(verdicts)} INFO+ gaps={dict(gaps)}")
    for r in rows:
        if r["level"] == "debug":
            continue
        msg = r["msg"]
        flags = ("I" if IDENT.search(msg) else "-") + ("C" if (CAUSE.search(msg) or r["level"] == "exception" or r["exc_info"]) else "-") + ("D" if DUR.search(msg) else "-")
        print(f"   {flags} {r['path'].split('/')[-1]}:{r['line']} {r['level']} {msg[:80]}")
```

#### `label_parity.py`

```python
"""PYPOST-1617 fix round 1: Prometheus label keys vs OTel attribute keys per instrument.

Usage: python3 -I label_parity.py <repo_root> <met.json>   (never imports pypost)
Prometheus labels come from met.json (scan_metrics.py, M-8). OTel attribute keys are the
union of dict-literal keys passed to `.add()` / `.record()` on the attribute bound to each
`meter.create_*` instrument, plus `Observation(..., attributes={...})` keys yielded by the
callbacks registered for each observable gauge.
"""
import ast
import json
import os
import sys


def dict_keys(node, consts):
    """Return (keys, dynamic) for an attributes expression."""
    if isinstance(node, ast.Dict):
        keys, dyn = set(), False
        for k in node.keys:
            if isinstance(k, ast.Constant) and isinstance(k.value, str):
                keys.add(k.value)
            else:
                dyn = True
        return keys, dyn
    if isinstance(node, ast.Name) and node.id in consts:
        return consts[node.id], False
    return set(), True


def main(root, met_path):
    met = json.load(open(met_path))
    prom = {name: set(v["labels"]) for name, v in met["prom"].items()}
    src = open(os.path.join(root, "pypost/core/metrics_otel.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    attr_to_name, gauge_cb = {}, {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            f = node.value.func
            if isinstance(f, ast.Attribute) and f.attr.startswith("create_"):
                tgt = node.targets[0]
                if isinstance(tgt, ast.Attribute) and node.value.args:
                    attr_to_name[tgt.attr] = node.value.args[0].value
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr == "create_observable_gauge" and node.args:
                name = node.args[0].value
                for kw in node.keywords:
                    if kw.arg == "callbacks":
                        for e in kw.value.elts:
                            gauge_cb[e.attr] = name
    otel = {name: set() for name in list(attr_to_name.values()) + list(gauge_cb.values())}
    dynamic = set()
    for fn in ast.walk(tree):
        if not isinstance(fn, ast.FunctionDef):
            continue
        consts = {}
        for node in ast.walk(fn):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict):
                if isinstance(node.targets[0], ast.Name):
                    consts[node.targets[0].id] = dict_keys(node.value, {})[0]
        for node in ast.walk(fn):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                continue
            f = node.func
            if f.attr in ("add", "record") and isinstance(f.value, ast.Attribute):
                name = attr_to_name.get(f.value.attr)
                if name is None:
                    continue
                attrs = node.args[1] if len(node.args) > 1 else None
                for kw in node.keywords:
                    if kw.arg == "attributes":
                        attrs = kw.value
                if attrs is None:
                    continue
                keys, dyn = dict_keys(attrs, consts)
                otel[name] |= keys
                if dyn:
                    dynamic.add(name)
        if fn.name in gauge_cb:
            for node in ast.walk(fn):
                if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "Observation":
                    for kw in node.keywords:
                        if kw.arg == "attributes":
                            keys, dyn = dict_keys(kw.value, consts)
                            otel[gauge_cb[fn.name]] |= keys
                            if dyn:
                                dynamic.add(gauge_cb[fn.name])
    matched, mismatched = [], []
    for name in sorted(prom):
        p, o = prom[name], otel.get(name)
        if o is None:
            mismatched.append((name, sorted(p), None, "otel instrument missing"))
        elif p == o and name not in dynamic:
            matched.append(name)
        else:
            mismatched.append((name, sorted(p), sorted(o), "dynamic" if name in dynamic else ""))
    print(json.dumps(dict(instruments=len(prom), matched=len(matched),
                          mismatched=mismatched, dynamic=sorted(dynamic)), indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
```

#### `repr_rule.py`

```python
"""PYPOST-1617 fix round 1: `%r` rule check (Phase 2 step 3).

Usage: python3 -I repr_rule.py <repo_root>   (never imports pypost)
For every M-2 logger call with a literal message, pair each `key=%<conv>` placeholder with
its positional argument and classify the argument:
  - exc_text: an exception object or str(exc) (free text, may contain spaces)
  - free_text: a value whose key names free text (name, path, file, message, detail,
    stderr, title, description, *_name, *_path)
  - token: type(...).__name__, .value / .name of an enum, a constant, len()/int/bool, or
    any other value (not counted)
The `doc/dev/logging.md` rule is "values with spaces or special chars use %r".
"""
import ast
import collections
import json
import os
import re
import sys

LEVELS = {"debug", "info", "warning", "warn", "error", "exception", "critical"}
RECEIVERS = {"logger", "_legacy_logger", "validation_logger"}
SPEC = re.compile(r"%(?:\([^)]*\))?[-#0 +]*\d*(?:\.\d+)?([a-zA-Z%])")
KEYED = re.compile(r"\b([a-z_][a-z0-9_]*)=$")
FREE_KEYS = {"name", "path", "file", "message", "detail", "stderr", "title", "description",
             "text", "query", "filename", "dir", "directory"}
EXC_NAMES = {"exc", "e", "err", "error", "ex", "exception"}


def arg_class(key, node):
    if isinstance(node, ast.Attribute) and node.attr in ("__name__", "value"):
        return "token"
    if isinstance(node, ast.Constant):
        return "token"
    if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("len", "int", "bool",
                                                                        "type", "id", "float"):
        return "token"
    if isinstance(node, ast.Name) and node.id in EXC_NAMES:
        return "exc_text"
    if (isinstance(node, ast.Call) and getattr(node.func, "id", "") == "str" and node.args
            and isinstance(node.args[0], ast.Name) and node.args[0].id in EXC_NAMES):
        return "exc_text"
    if key in FREE_KEYS or key.endswith("_name") or key.endswith("_path"):
        return "free_text"
    return "token"


def main(root):
    out = collections.Counter()
    sites = collections.defaultdict(list)
    for dp, dn, fn in os.walk(os.path.join(root, "pypost")):
        dn.sort()
        for f in sorted(fn):
            if not f.endswith(".py"):
                continue
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, root)
            tree = ast.parse(open(p, encoding="utf-8").read())
            for node in ast.walk(tree):
                if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                        and node.func.attr in LEVELS and isinstance(node.func.value, ast.Name)
                        and node.func.value.id in RECEIVERS and node.args
                        and isinstance(node.args[0], ast.Constant)
                        and isinstance(node.args[0].value, str)):
                    continue
                msg = node.args[0].value
                idx = 0
                for m in SPEC.finditer(msg):
                    conv = m.group(1)
                    if conv == "%":
                        continue
                    idx += 1
                    km = KEYED.search(msg[:m.start()])
                    if not km or idx >= len(node.args):
                        continue
                    key = km.group(1)
                    cls = arg_class(key, node.args[idx])
                    if conv == "r":
                        out[("r", cls)] += 1
                        sites[("r", cls)].append(f"{rel}:{node.lineno} {key}")
                    elif conv == "s" and cls != "token":
                        out[("s", cls)] += 1
                        sites[("s", cls)].append(f"{rel}:{node.lineno} {key}")
    print(json.dumps({f"{a}|{b}": n for (a, b), n in sorted(out.items())}, indent=1))
    print(json.dumps({f"{a}|{b}": v for (a, b), v in sorted(sites.items())}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
```
