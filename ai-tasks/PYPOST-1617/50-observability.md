# PYPOST-1617: Observability Implementation

**Task type:** Audit only. This task is itself the observability and logging audit. No files under
`pypost/`, `tests/`, `scripts/`, build files, or `.github/` were edited, and `doc/` is reserved for
Step 8 (`AC-10`, [10-requirements.md](10-requirements.md)).

## Logging Implementation

### Added Logs

None (`N/A`). `PYPOST-1617` is a read-only audit of observability and logging. `AC-10` forbids
edits to `pypost/`, `tests/`, `scripts/`, build files, and CI workflows for the whole task, so no
runtime logging was added or modified. The step skill (`td-50-observability`) asks for "necessary
logging added for key operations". This task adds no key operations and changes no execution
paths, so nothing new needs instrumenting. The deliverable is the audit report
[30-audit-report.md](30-audit-report.md); every logging gap it found is a recommendation for a
follow-up ticket (Step 7), not a change made here.

This file documents two kinds of existing material:

- the observability controls in the codebase that the audit verified as working;
- the observability findings already recorded in [30-audit-report.md](30-audit-report.md), with
  the instrumentation each one recommends.

### Log Structure

N/A: no new runtime logging was added. The existing conventions are defined in
[doc/dev/logging.md](../../doc/dev/logging.md) (`PYPOST-747`): `snake_case_event key=value`
message shape and `%`-style formatting. The audit measured them as-is: `88.3%` strict conformance
(`~92.8%` effective), `96` legacy shapes, and two configured formats across the five entry points
([30-audit-report.md](30-audit-report.md) §§ 3.1, 4.1, 4.2).

## Metrics Implementation

### Performance Metrics

N/A: no new production performance metrics were added (`AC-10`).

### Business Metrics

N/A: no new production business metrics were added (`AC-10`).

### System Health Metrics

N/A: no new production system health metrics were added (`AC-10`).

## Monitoring Integration

Production telemetry, dashboards, alerting rules, and log aggregation: **N/A** for this
audit-only task.

- [ ] Prometheus metrics (`N/A`: audit-only scope, `AC-10`)
- [ ] Grafana dashboards (`N/A`: audit-only scope, `AC-10`)
- [ ] Alerting rules (`N/A`: audit-only scope, `AC-10`)
- [ ] Log aggregation (`N/A`: audit-only scope, `AC-10`)

### Verified Positive Observability Controls

The audit verified these existing controls as working. Each item is taken from the accepted
report, [30-audit-report.md](30-audit-report.md) (§ 10.1 plus §§ 4.5, 6.2, 7.2), and cites its
own section. The masked WebSocket URL (§ 6.2), the `failed` gauge in both MCP modes (§ 7.2), and
traceback fidelity (§ 4.5) come from those sections, not from § 10.1. The `pypost/` line numbers
were re-read during Step 6 and still match. File paths are relative to `pypost/` unless stated
otherwise.

- **Masked WebSocket session URL:** `core/qt/websocket_session.py:133` passes the effective
  target URL through `sanitize_text` before the `INFO` "Opening WebSocket session" log. Other
  sites that resolve and sanitize URLs: `core/http_client.py:287,305,323,344,373`
  (`_error_log_url`), `core/git_service.py:435,488`, `core/websocket_transport.py:159`, and
  `core/websocket_security_policy.py:121` (§ 6.2). Exception in the same module:
  `websocket_session.py:420` (`F-P1-001`).
- **Redaction helpers on sink paths:** these sinks apply a named sanitizer, and every sink
  helper writes the same `***` token (§§ 6.1, 6.4, 10.1):
  - alert endpoint: `_sanitize_log_url` (`core/alert_manager.py:123-126`; `R-P2-002` Resolved);
  - MCP activity detail: `_sanitize_detail` (`core/mcp_activity_log.py:40-44`);
  - WebSocket stream: `_mask_secrets` (`core/websocket_stream.py:256`);
  - agent UI snapshots: `_sanitize_value` (`agent/ui_snapshot.py:155`);
  - Git URLs in the application log: `sanitize_git_url` (`core/git_service.py:434`);
  - history entries, sanitized at write (`sensitive_data_masking_policy.py:81-82`).

  The webhook target helper is partial (`F-P1-010`).
- **Format baseline:** `0` f-string, `0` non-literal, and `0` `print()` messages. `.flake8:3`
  `extend-select = T201` enforces the `print()` ban (`R-P3-004` Resolved). Agent conformance is
  `100%` and Git `99.0%` (§§ 1, 9.2, 10.1).
- **`failed` instance gauge in both MCP modes:** `MCPServerRegistry` publishes
  `mcp_server_instances{state="failed"}` from the parent process (`core/mcp_server_registry.py:1707-1714`,
  `core/metrics_registry.py:580-584`). The gauge therefore works in thread and process mode. In
  process mode, a terminal worker exit sets `failed`: restart exhaustion, a memory hard-limit
  kill, or an exit with restarts disabled (`core/mcp_server_registry.py:1622-1660`) (§ 7.2). It
  is an aggregate only, with no per-reason counter (`F-P1-004`).
- **Prometheus ↔ OTel parity:** name parity is `67/67` and label-key parity is `67/67`, with
  `0` mismatches. The `57` labelled instruments carry identical key sets, the `10` unlabelled
  ones pass no attributes in either backend, and `0` OTel attribute expressions are dynamic.
  Protocol parity is `61/61` across protocol, `NullMetrics`, `MetricsRegistry`, and
  `OtelMetricsTracker` (§ 7.1, `label_parity.py` in § 11.2).
- **Label hygiene:** `26` of the `28` label keys are enumerated or bounded. Lifecycle, library,
  and MCP-validation labels pass through `_normalize_*` helpers (§§ 7.3, 10.1). The two
  exceptions are `endpoint` (`PYPOST-1632`) and `function_name` (`F-P2-002`).
- **Supervisor event context:** `69` MCP calls carry `instance_id`, and supervisor events carry
  `pid`. `24` of the `39` events on the MCP start, stop, restart, and tool-call chain are
  actionable (§§ 8.2, 10.1).
- **Bounded loop logging:** all `142` in-loop or periodic logging sites were classified (§ 5.1):

  | Bound class | Sites |
  | --- | ---: |
  | Bounded | `108` |
  | Event-bounded | `20` |
  | Latched | `4` |
  | Interval-limited | `4` |
  | Unbounded | `6` |

  Every in-process `WARNING`+ loop is bounded. Of the `142` in-loop or periodic sites (§ 5.1),
  the only unbounded `WARNING`+ site is traffic-driven: `mcp_env_override_rejected` at
  `core/mcp_tool_contract.py:186`. Per-call `WARNING`/`ERROR` sites outside that set are also
  unbounded: § 5.2 and `F-P1-008` cover all four traffic-driven per-call sites, namely
  `core/mcp_tool_contract.py:186`, `core/mcp_observability.py:93`, and
  `core/mcp_proxy_server_impl.py:114,271`.
  Two bespoke limiters exist:
  - the `ZombieThreadRegistry` warning interval (`core/zombie_thread_registry.py:30,68,144-164`);
  - the supervisor `soft_limit_warned` latch (`core/mcp_process_supervisor.py:94,894-908`).

  Sources: §§ 5.1, 5.3.
- **Metrics server lifecycle:**
  - a non-loopback bind logs `metrics_server_non_localhost_bind` at `WARNING`
    (`core/metrics_server.py:204-210`);
  - restarts are generation-tracked and stop the previous listener first
    (`core/metrics_server.py:172-201`);
  - the daemon's fail-fast on bind failure is documented (`doc/dev/daemon.md:283-285`);
  - daemon `SIGTERM` stops the servers (`daemon.py:57-73`, `core/qt/daemon_runtime.py:204-209`).

  Sources: §§ 7.5, 10.1.
- **Uvicorn logger alignment:** every embedded server uses `log_config=None` and
  `log_level="warning"` (`core/metrics_server.py:316-317`, `core/qt/mcp_server.py:326-327`)
  (§§ 3.1, 3.3).
- **Traceback fidelity:** the `M-7` and `PYPOST-1654` counts were reconciled. No
  traceback-loss defect remains outside `PYPOST-1654` (§ 4.5).

**Not counted as a verified control: the `ERROR` allowlist gate.**
`tests/expected_log_allowlist.yaml` (`195` + `5` baseline records, `41` rules) and its verifier
(`scripts/verify_test_log_guardrails.py:60-64`, which matches on exact logger name and message
prefix) exist. The audit mapped them only statically (§ 4.6). No `make` target runs the verifier
(§ 4.8). It runs only in CI (`.github/workflows/test.yml:155`;
[20-architecture.md](20-architecture.md) line 173), and local wiring is `PYPOST-1635` (§ 10.5).
It also has `2` dead rules (`PYPOST-1645`). This file does not count it as a verified working
control because it is CI-only and this audit did not exercise it at runtime.

## Validation Results

- [x] Confirmed the audit-only posture (`AC-10`): `pypost/`, `tests/`, `scripts/`, `doc/`, build
  files, and `.github/` are unmodified. The only edits are under `ai-tasks/PYPOST-1617/`
- [x] Documented the verified positive controls against [30-audit-report.md](30-audit-report.md)
  and re-read the cited `pypost/` lines
- [x] Indexed all `20` findings and the `PYPOST-688` delta exactly as
  [30-audit-report.md](30-audit-report.md) §§ 1, 9.2, and 10.2 record them
- [x] Ran the quality gates after the Step 6 edits, wrapped with `td-log run test --task PYPOST-1617`:
  - `make lint`: exit `0` (`Test lint OK (408 accepted legacy occurrences).`, `flake8` clean on
    `pypost/`, `Markdown lint OK (17 files checked).`, `Relative link check OK (19 files checked).`)
  - `make verify-ai-tasks`: exit `0` (`558` completed tasks, `2` grandfathered legacy gaps)
  - `make check-baseline-metrics`: exit `0` (`audit_baseline_metrics.py --check` passed)
- [ ] Logs are correctly formatted (`N/A`: no new logs; existing conformance measured in § 4.1)
- [ ] Metrics are collected correctly (`N/A`: no new metrics; existing accuracy defects
  `F-P1-003`, `F-P1-009`, and `F-P2-005` are indexed below)
- [ ] Logging works in error scenarios (`N/A`: no new logging; existing gaps are indexed below)
- [ ] Large data structures are not logged (`N/A`: no new logging)
- [ ] Production logging or metrics instrumentation added (`N/A`: audit-only scope, `AC-10`)

## Observability-Relevant Findings (from `30-audit-report.md`)

Every finding of this audit is observability-relevant. The table indexes all `20`
(`0` P0, `10` P1, `7` P2, `3` P3) in the order and with the severities of
[30-audit-report.md](30-audit-report.md) § 10.2. `F-P2-003` was re-rated to `F-P1-009` and is
retired, not reused (§ 2.4). The authoritative evidence is in the finding cards in § 10.3, and
the "Recommended future instrumentation" column condenses each card's remediation direction. Step 6
adds no new findings. Step 7 (`60-tech-debt.md`) turns them into follow-up Jira issues.

| ID | Severity | Summary | Recommended future instrumentation | `PYPOST-688` delta |
| --- | --- | --- | --- | --- |
| `F-P1-001` | P1 | Resolved WebSocket handshake URL, query tokens included, logged raw at `ERROR` (`core/qt/websocket_session.py:420-424`) | Log the masked URL (or host only) on every WebSocket log path, including the dormant diagnostic-report and trust-reset paths; caplog regression test with a query token | New (WebSocket) |
| `F-P1-002` | P1 | `77/153` (`50.3%`) `ERROR`/`exception` calls record expected conditions; one failed request yields `≥ 2` `ERROR` records | Adopt the § 4.7 `ERROR` vs `WARNING` policy and log-once rule; move expected conditions to `WARNING` at the owning boundary; demote per-attempt `HTTPClient` failures; update allowlist rules in the same change | — (deferred policy) |
| `F-P1-003` | P1 | Process-mode MCP workers record metrics into `NullMetrics` (`core/mcp_worker_process.py:238-260`) | Forward metric increments over IPC, as activity entries already are, or aggregate worker counters in the parent registry; test in process mode | New (MCP worker) |
| `F-P1-004` | P1 | No per-reason failure counters for MCP supervision (aggregate `failed` gauge only); no failure metrics for daemon runtime or Git subprocesses | Bounded-label counters: worker exits and restarts by reason (`exit`, `heartbeat_timeout`, `memory_kill`, `restart_exhausted`), daemon fatal by reason, Git operations by subcommand and outcome; document in `doc/prometheus_monitoring.md` | New |
| `F-P1-005` | P1 | Entry-point logging config fragmented and only partly settings-driven; daemon ignores `log_level`; worker fixed at `WARNING`; no file sink | One shared logging setup: format with `%(asctime)s` and `%(process)d`; level from settings, env var, or CLI flag, propagated to `spawn` workers in `START`; optional rotating file handler | `R-P2-001` Partially resolved |
| `F-P1-006` | P1 | Core-chain failure and timeout events lack identifier, cause, or duration (`2/20` HTTP and `7/18` Git failure events actionable) | Add the operation identifier (`library_id`, execution ID from `F-P1-007`), a cause key (`error_type` or `category`), and `elapsed_ms` to every failure, timeout, and cancel event | New (Git) |
| `F-P1-007` | P1 | No execution identifier crosses a component boundary; MCP worker `Unlinked` | Create an execution identifier at each operation start (GUI send, MCP tool call, library operation, worker start) and propagate it through signals, the IPC envelope, and service calls into every log event | New |
| `F-P1-008` | P1 | Unbounded per-call `WARNING`/`ERROR` on the inbound MCP surface | Shared keyed rate limiter or log-once-per-window helper for remote-input-driven events, with a periodic suppressed-count summary; metrics stay unthrottled | New |
| `F-P1-009` | P1 | `requests_sent_total` / `responses_received_total` double-counted on the GUI path (was `F-P2-003`) | One increment owner (transport layer); `gui_send_clicks_total` if clicks matter; test that one GUI send increments each counter once | — |
| `F-P1-010` | P1 | Alert webhook failures log the webhook URL's userinfo, path, and exception-borne query at `WARNING` | Log only `scheme://host[:port]`; log `error_type=type(exc).__name__` (or redacted exception text) instead of `str(exc)`; caplog test with path token, userinfo, and query token | `R-P2-003` Partially resolved |
| `F-P2-001` | P2 | Redaction not uniform across sinks, levels, and helper pattern sets; `DEBUG` policy permits full URLs | One redaction rule for every level and sink; one shared pattern set for `sanitize_text` and `sanitize_git_url`; sanitize template URLs before logging; one mask constant; update the logging and masking docs | `R-P1-001` Partially resolved |
| `F-P2-002` | P2 | Free-form `function_name` label on `template_expression_validation_failures_total` | Map `function_name` to the registered function set plus `unknown`; add a cardinality test | — |
| `F-P2-004` | P2 | Operator metrics documentation drift (`doc/prometheus_monitoring.md`: `44` vs `67`, `20` undocumented, bind host, OTel, dead counters) | Regenerate the inventory from code with a drift check on count and names; fix the host, OTel, and dead-counter statements | `R-P3-002` Regressed |
| `F-P2-005` | P2 | WebSocket reconnect and stream-drop counters never emitted | Call `track_websocket_reconnect_attempt` and `track_websocket_stream_entries_dropped` at the reconnect and drop sites, or remove the instruments and doc rows | New (WebSocket) |
| `F-P2-006` | P2 | OpenTelemetry backend is test-only, with no exporter and no flush or shutdown handling | Decide wire or retire; if wired, add exporter and reader settings and call `force_flush()`/`shutdown()` from the daemon signal path and GUI exit | New (OTel) |
| `F-P2-007` | P2 | Legacy and dynamic event shapes in HTTP and MCP request-execution modules (`20` sites) | Literal event names with the variable part in a field (`operation=`, `reason=`); migrate the `20` sites and update the allowlist in the same change | `R-P3-003` Partially resolved |
| `F-P2-008` | P2 | Per-item `INFO` events on every inbound MCP tool call | One per-call summary with `defaults_applied=%d overrides_applied=%d`, key names at `DEBUG`, metric as the operator signal; apply the `F-P1-008` limiter if `INFO` is kept | New (multi-server MCP) |
| `F-P3-001` | P3 | `76` legacy message shapes outside the escalation set | Migrate by module with the `logging.md` checklist; prioritize the `12` `WARNING`+ sites | `R-P2-005` Partially resolved |
| `F-P3-002` | P3 | Developer event catalog and `Log Format` drift (`doc/dev/logging.md`) | Catalog every `WARNING`+ event, or generate the catalog from code with a drift check; remove the stale `main_window_exit_storage_idle` row | `R-P2-005` Partially resolved |
| `F-P3-003` | P3 | GUI and agent log-level hygiene: unvalidated `log_level`, raw value logged, import-time `basicConfig` | Validate `log_level` as a `Literal`; log the effective level; move configuration into the shared setup of `F-P1-005` | `R-P2-001` Partially resolved |

### `PYPOST-688` Delta Summary

[30-audit-report.md](30-audit-report.md) § 9.2 scores the `12` follow-ups `R-P1-001`–`R-P3-004`
(`PYPOST-741`–`PYPOST-752`) by current code: **5 Resolved, 6 Partially resolved, 1 Regressed,
0 Persistent, 0 Retired.**

| State | Count | Items |
| --- | ---: | --- |
| Resolved | 5 | `R-P1-002`, `R-P2-002`, `R-P2-004`, `R-P3-001`, `R-P3-004` |
| Partially resolved | 6 | `R-P1-001` (→ `F-P2-001`, `PYPOST-1632`), `R-P2-001` (→ `F-P1-005`, `F-P3-003`), `R-P2-003` (→ `F-P1-010`), `R-P2-005` (→ `F-P2-007`, `F-P3-001`, `F-P3-002`), `R-P2-006` (→ `PYPOST-1631`), `R-P3-003` (→ `F-P2-007`) |
| Regressed | 1 | `R-P3-002` (→ `F-P2-004`) |

New surfaces not covered by `PYPOST-688` (§ 9.3) are OpenTelemetry, the headless daemon, the Git
library, multi-server MCP and worker processes, the agent, and WebSocket.

The audit was deduplicated against the `13` sibling keys in § 10.5 (`PYPOST-1625`, `PYPOST-1626`,
`PYPOST-1628`, `PYPOST-1630`, `PYPOST-1631`, `PYPOST-1632`, `PYPOST-1635`, `PYPOST-1645`,
`PYPOST-1646`, `PYPOST-1647`, `PYPOST-1649`, `PYPOST-1654`, `PYPOST-1655`). Those defects are
cross-referenced and not re-ticketed.

## Audit Reproducibility

The audit itself is the deliverable. It can be reproduced read-only with the commands below.
Repository commands run only through `make` targets, wrapped with `td-log`, as
[AGENTS.md](../../AGENTS.md) requires. No raw `pytest`, `flake8`, `mypy`, or `pip` was used.

| Command | Purpose | Step 6 exit |
| --- | --- | ---: |
| `td-log run test --task PYPOST-1617 -- make lint` | `flake8` on `pypost/`, test-lint baseline, Markdown lint, relative-link check | `0` |
| `td-log run test --task PYPOST-1617 -- make verify-ai-tasks` | AI-task artifact integrity | `0` |
| `td-log run test --task PYPOST-1617 -- make check-baseline-metrics` | `FILE_CAPS` and class-cap verification | `0` |

Step 6 did not re-run `make test` or `make typecheck`. Their Step 4 results on the same unmodified
tree stand ([30-audit-report.md](30-audit-report.md) § 1, "Live Make Quality Gate Snapshot"):

- `make typecheck`: exit `0`, `175` known errors.
- `make test`: exit `2`, from `14` failing test files that are pre-existing at `HEAD` `2a6e3465`.
  Each is triaged to an open Jira issue in § 1 (`PYPOST-1474`, `PYPOST-1552`, `PYPOST-1553`,
  `PYPOST-1554`, `PYPOST-1566`, `PYPOST-1567`, `PYPOST-1636`, `PYPOST-1639`).

The quantitative figures come from nine read-only `python3 -I` AST scanners, which were run
from outside the repository and never import `pypost`. [30-audit-report.md](30-audit-report.md)
§ 11 holds their exact commands (§ 11.1, with the text cross-checks and fix-round snippets) and
their verbatim sources (§ 11.2):

- `scan_logs.py`
- `scan_metrics.py`
- `import_reach.py`
- `severity.py`
- `allowlist_map.py`
- `coverage.py`
- `diagnostics.py`
- `label_parity.py`
- `repr_rule.py`

Integrity check: `git status --porcelain` shows only `?? ai-tasks/PYPOST-1617/` and
`?? ai-tasks/sprint-2129/`, the sprint runner's transient state directory. There are no
tracked-file changes.

## Completion Criteria

The step skill's (`td-50-observability`) Completion Criteria, checked against this audit-only
task:

| Criterion | Status | Evidence |
| --- | --- | --- |
| Necessary logging added for key operations | `N/A` | The task adds no key operations and changes no runtime code (`AC-10`, [10-requirements.md](10-requirements.md)). Existing controls are verified in § "Verified Positive Observability Controls". |
| Metrics added for critical indicators (if applicable to the project) | `N/A` | No runtime code changed, so there are no new indicators to measure. Missing and inaccurate metrics are indexed as findings (`F-P1-003`, `F-P1-004`, `F-P1-009`, `F-P2-005`). |
| File `50-observability.md` created and filled | Met | This file. Every template section is filled or marked `N/A` with a reason. |
| Positive controls taken from the accepted report, with sections and `file:line` | Met | § "Verified Positive Observability Controls". The `ERROR` allowlist gate is explicitly not counted (CI-only, `PYPOST-1635`). |
| Findings index matches the report (`20`: `0` P0 / `10` P1 / `7` P2 / `3` P3; delta 5 / 6 / 1) | Met | § "Observability-Relevant Findings", against [30-audit-report.md](30-audit-report.md) §§ 1, 9.2, 10.2. |
| Quality gates run through `make` with `td-log` | Met | `make lint` `0`, `make verify-ai-tasks` `0`, `make check-baseline-metrics` `0`. |
| Observability is ready for production | Met (unchanged) | No runtime code changed (`AC-10`), so production observability is exactly as before the task. The known gaps are the `20` indexed findings, recorded for Step 7 (`60-tech-debt.md`). |
| `AC-10` holds | Met | Only `ai-tasks/PYPOST-1617/` changed; see § "Audit Reproducibility". |
| STEP 6 marked `[x]` by the acceptance gate owner | Pending | Not set by this step. `STEP 6` stays `[/]` in [00-roadmap.md](00-roadmap.md) until the review gate accepts it (`td-review`). |

## Notes

- The audit-only scope held. No production logging, metrics, dashboards, alerting rules, tests,
  scripts, docs, build files, or workflows were added or modified.
- `STEP 6` stays `[/]` in [00-roadmap.md](00-roadmap.md) until the independent review gate
  accepts it (`td-review`).
- Step 7 (`60-tech-debt.md`) will turn the `20` findings into follow-up Jira issues and keep the
  `13` sibling keys (§ 10.5) as cross-references only. Per `F-P2-004`, the operator-doc fix belongs
  in a follow-up ticket, not in Step 8 of this task.
