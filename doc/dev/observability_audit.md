# Observability and Logging Audit

This document summarizes the PyPost observability and logging audits: the current
**PYPOST-1617** re-audit (2026-12-07) and the prior **PYPOST-688** baseline (2026-06-12). It
complements [logging.md](logging.md) (event naming convention and catalog),
[security_audit.md](security_audit.md) (sensitive data in logs),
[testing.md](testing.md#pytest-live-logging-log_cli-pypost-570) (pytest log_cli and CI
guardrails), [mcp_integration.md](mcp_integration.md) (MCP activity viewer), and
[Prometheus Monitoring](../prometheus_monitoring.md) (operator metrics reference).

## Audit Reports

- **Current audit (PYPOST-1617):**
  [ai-tasks/PYPOST-1617/30-audit-report.md](../../ai-tasks/PYPOST-1617/30-audit-report.md)
  | **Follow-up debt:**
  [ai-tasks/PYPOST-1617/60-tech-debt.md](../../ai-tasks/PYPOST-1617/60-tech-debt.md)
- **Historical baseline (PYPOST-688):**
  [ai-tasks/PYPOST-688/30-audit-report.md](../../ai-tasks/PYPOST-688/30-audit-report.md)
  | **Follow-up debt:**
  [ai-tasks/PYPOST-688/60-tech-debt.md](../../ai-tasks/PYPOST-688/60-tech-debt.md)

**Current Date:** 2026-12-07 | **Scope:** Entry-point logging configuration, message format and
severity, log volume and rate limiting, redaction across sinks, Prometheus and OpenTelemetry
metrics, diagnostics and cross-component correlation, and the PYPOST-688 follow-up delta

## Executive Summary (PYPOST-1617)

Since PYPOST-688 the logging surface grew about fourfold (`331` → `1,382` logger calls, `47` →
`179` logger modules) while keeping a strong format baseline. The audit recorded **20 findings
(0 P0, 10 P1, 7 P2, 3 P3)** and an overall verdict of **MODERATE RISK**. The gaps are in
production diagnosability of the newer long-running components (process-mode MCP workers, the
headless daemon, Git subprocesses) and in the absence of a severity, redaction, and correlation
policy.

| Metric (2026-12-07) | Value |
| --- | --- |
| `pypost/` modules / physical LOC | 333 / 70,191 |
| Modules with a logger / logger calls (AST) | 179 / 1,382 (was 47 / 331) |
| `INFO` / `DEBUG` / `WARNING` / `ERROR` / `exception` | 493 / 450 / 286 / 129 / 24 |
| Strict `snake_case_event key=value` conformance | 88.3% (`~92.8%` effective) |
| f-string, non-literal, and `print()` messages | 0 / 0 / 0 |
| Legacy message shapes | 96 (`20` in escalation-set modules → `F-P2-007`; `76` → `F-P3-001`) |
| Event catalog coverage in [logging.md](logging.md) | 240 of 1,108 emitted event tokens (21.7%); `WARNING`+ 82 of 363 (22.6%) |
| `ERROR` / `exception` calls recording expected conditions | 77 of 153 (50.3%) |
| Prometheus / OTel instruments | 67 / 67 (`55` counters, `7` histograms, `5` gauges; was 31) |
| Name / label-key / protocol parity | 67/67 / 67/67 / 61/61 |
| Protocol methods with a production caller | 58 of 61 (`2` dead WebSocket methods) |
| Instruments missing from [prometheus_monitoring.md](../prometheus_monitoring.md) | 20 (doc headline still states `44`) |
| Application log file sinks | 0 (`stderr` only; the only `addHandler` is the alert sink) |
| `correlation_id` / `operation_id` / `trace_id` occurrences | 0 (MCP worker `Unlinked`) |
| Operation-chain failure, cancel, and timeout events actionable at `INFO`+ | 35 of 104 |
| Shared log rate limiters | 0 (`2` bespoke mechanisms) |
| Test `ERROR` allowlist baseline / rules | 195 (+ margin 5) / 41 (was 72) |
| Test modules using `caplog` | 123 (was 10) |

All four static Make gates passed on 2026-12-07: `make lint`, `make typecheck` (`175` frozen
`mypy` errors), `make check-baseline-metrics`, and `make verify-ai-tasks`. `make test` exited `2`
with `14` pre-existing failing test files on an unmodified tree. Each file is mapped to an open
Debt issue in [§ 1 of the report](../../ai-tasks/PYPOST-1617/30-audit-report.md); all are
unrelated to this audit.

**PYPOST-688 reconciliation:** of the 12 recommendations (`R-P1-001`–`R-P3-004`,
PYPOST-741–PYPOST-752), **5 are Resolved**, **6 are Partially resolved**, and **1 is Regressed**
(`R-P3-002`, the Prometheus metrics inventory). None is Persistent or Retired. See
[PYPOST-688 Follow-up Scorecard](#pypost-688-follow-up-scorecard).

### Verified Positive Controls

- `0` f-string, `0` non-literal, and `0` `print()` messages; `print()` is blocked by `.flake8`
  `extend-select = T201`. Agent conformance is `100%`, Git / library `99.0%`.
- Prometheus and OTel keep name parity `67/67` and label-key parity `67/67`; the metrics
  protocol has `61/61` methods in every implementation. `26` of `28` label keys are enumerated
  or bounded.
- Supervisor events carry `instance_id` and `pid` (`69` MCP calls with `instance_id`); `24` of
  `39` MCP failure events are actionable.
- Alert endpoint, history, WebSocket stream, MCP response, and agent-snapshot sinks apply a
  named sanitizer, and every sink helper writes the same `***` token. The webhook target helper
  is partial (`F-P1-010`).
- The metrics server warns on a non-loopback bind, restarts by generation without leaking
  listeners, and stops on daemon `SIGTERM`; the daemon's metrics bind fail-fast is documented
  design ([daemon.md](daemon.md)).
- Every uvicorn server uses `log_config=None` and `log_level="warning"`.
- Every in-process `WARNING`+ loop is bounded; the only unbounded `WARNING`+ repetition is
  traffic-driven on the inbound MCP surface (`F-P1-008`).

## Key Findings & Follow-up Debt (PYPOST-1617)

All items below are open. Nothing in this section has been remediated yet. Each of the `20`
findings is owned by exactly one `TD-*` item; the "Coordinates with" column lists existing
tickets that own an adjacent or excluded part of the defect. They are coordination notes, not a
second owner.

### Finding to Issue Map

| Finding | Severity | Topic | Debt | Jira | Coordinates with | PYPOST-688 key |
| --- | --- | --- | --- | --- | --- | --- |
| `F-P1-001` | P1 | Resolved WebSocket handshake URL logged raw at `ERROR` | `TD-1` | [PYPOST-1658](https://pypost.atlassian.net/browse/PYPOST-1658) | `PYPOST-1632`, `PYPOST-1631` (distinct files) | — (New, WebSocket) |
| `F-P1-002` | P1 | `ERROR` for expected conditions; `N+2` `ERROR` records per failed HTTP request with `N` retries | `TD-2` | [PYPOST-1659](https://pypost.atlassian.net/browse/PYPOST-1659) | `PYPOST-1645`, `PYPOST-1635`, `PYPOST-1654`, `PYPOST-1655`, `PYPOST-1632`, `PYPOST-1631` | — (deferred policy) |
| `F-P1-003` | P1 | Process-mode MCP workers record metrics into `NullMetrics` | `TD-4` | [PYPOST-1661](https://pypost.atlassian.net/browse/PYPOST-1661) | `PYPOST-1625` (distinct defect) | — (New, MCP worker) |
| `F-P1-004` | P1 | No per-reason failure counters for MCP supervision, daemon, or Git | `TD-5` | [PYPOST-1662](https://pypost.atlassian.net/browse/PYPOST-1662) | `PYPOST-1626` (splits), `PYPOST-1647` (lock scope) | — (New) |
| `F-P1-005` | P1 | Fragmented entry-point logging config; no file sink | `TD-3` | [PYPOST-1660](https://pypost.atlassian.net/browse/PYPOST-1660) | — | `PYPOST-743` |
| `F-P1-006` | P1 | Core-chain failure events lack identifier, cause, or duration | `TD-12` | [PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669) | `PYPOST-1654`, `PYPOST-1628`, `PYPOST-1632`; sequenced after `TD-6` | — (New, Git) |
| `F-P1-007` | P1 | No execution identifier crosses a component boundary | `TD-6` | [PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663) | — | — (New) |
| `F-P1-008` | P1 | Unbounded per-call `WARNING`/`ERROR` on the inbound MCP surface | `TD-7` | [PYPOST-1664](https://pypost.atlassian.net/browse/PYPOST-1664) | `PYPOST-1631` | — (New) |
| `F-P1-009` | P1 | `requests_sent_total` / `responses_received_total` double-counted on the GUI path | `TD-8` | [PYPOST-1665](https://pypost.atlassian.net/browse/PYPOST-1665) | — | — |
| `F-P1-010` | P1 | Alert webhook failures log URL userinfo, path, and query at `WARNING` | `TD-1` | [PYPOST-1658](https://pypost.atlassian.net/browse/PYPOST-1658) | `PYPOST-1632` (alert payload `request.url`) | `PYPOST-745` |
| `F-P2-001` | P2 | Redaction not uniform across sinks, levels, and helper pattern sets; `DEBUG` policy | `TD-9` | [PYPOST-1666](https://pypost.atlassian.net/browse/PYPOST-1666) | `PYPOST-1632`, `PYPOST-1628`, `PYPOST-1631` (covered cells) | `PYPOST-741` |
| `F-P2-002` | P2 | Free-form `function_name` metric label | `TD-8` | [PYPOST-1665](https://pypost.atlassian.net/browse/PYPOST-1665) | `PYPOST-1632` (`endpoint` label) | — |
| `F-P2-004` | P2 | Operator metrics documentation drift | `TD-10` | [PYPOST-1667](https://pypost.atlassian.net/browse/PYPOST-1667) | `PYPOST-1630` (`/metrics` authentication), `PYPOST-1635` (adjacent CI parity) | `PYPOST-750` |
| `F-P2-005` | P2 | WebSocket reconnect and stream-drop counters never emitted | `TD-8` | [PYPOST-1665](https://pypost.atlassian.net/browse/PYPOST-1665) | — | — (New, WebSocket) |
| `F-P2-006` | P2 | OpenTelemetry backend is test-only (no exporter, flush, or shutdown) | `TD-10` | [PYPOST-1667](https://pypost.atlassian.net/browse/PYPOST-1667) | `PYPOST-1626` (growth), `PYPOST-1625` (guards) | — (New, OTel) |
| `F-P2-007` | P2 | Legacy and dynamic event shapes in HTTP and MCP request-execution modules | `TD-2` | [PYPOST-1659](https://pypost.atlassian.net/browse/PYPOST-1659) | `PYPOST-1645` (allowlist prefixes) | `PYPOST-751`, `PYPOST-747` |
| `F-P2-008` | P2 | Per-item `INFO` events on every inbound MCP tool call | `TD-7` | [PYPOST-1664](https://pypost.atlassian.net/browse/PYPOST-1664) | — | — (New) |
| `F-P3-001` | P3 | `76` legacy message shapes outside the escalation set | `TD-11` | [PYPOST-1668](https://pypost.atlassian.net/browse/PYPOST-1668) | `PYPOST-1649`, `PYPOST-1626`, `PYPOST-1657` (sequencing) | `PYPOST-747` |
| `F-P3-002` | P3 | Developer event catalog and `Log Format` drift | `TD-11` | [PYPOST-1668](https://pypost.atlassian.net/browse/PYPOST-1668) | `PYPOST-1635` (adjacent CI parity); `Log Format` rewrite with `TD-3` | `PYPOST-747` |
| `F-P3-003` | P3 | GUI and agent log-level hygiene | `TD-3` | [PYPOST-1660](https://pypost.atlassian.net/browse/PYPOST-1660) | — | `PYPOST-743` |

`F-P2-003` was re-rated to `F-P1-009` during the audit; the ID `F-P2-003` is retired.

### Debt Items

| Debt | Jira | Priority | Findings | Scope |
| --- | --- | --- | --- | --- |
| `TD-1` | [PYPOST-1658](https://pypost.atlassian.net/browse/PYPOST-1658) | High | `F-P1-001`, `F-P1-010` | Mask the resolved WebSocket URL in `websocket_session_tls_validation_failed`; reduce the alert webhook log target to `scheme://host[:port]` and stop logging raw exception text |
| `TD-2` | [PYPOST-1659](https://pypost.atlassian.net/browse/PYPOST-1659) | High | `F-P1-002`, `F-P2-007` | Adopt the `ERROR` vs `WARNING` policy and log-once rule on the HTTP and MCP execution paths; replace the `20` legacy and dynamic event shapes with literal event names |
| `TD-3` | [PYPOST-1660](https://pypost.atlassian.net/browse/PYPOST-1660) | High | `F-P1-005`, `F-P3-003` | One shared logging setup for the GUI, daemon, MCP worker, and agent sidecar: one timestamped format with PID, settings-driven and validated level, no import-time config, optional rotating file handler |
| `TD-4` | [PYPOST-1661](https://pypost.atlassian.net/browse/PYPOST-1661) | High | `F-P1-003` | Forward or aggregate process-mode MCP worker metrics into the parent registry |
| `TD-5` | [PYPOST-1662](https://pypost.atlassian.net/browse/PYPOST-1662) | High | `F-P1-004` | Bounded-label failure counters for MCP worker supervision, the daemon runtime, and Git subprocesses |
| `TD-6` | [PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663) | High | `F-P1-007` | Create an execution identifier at each operation start and propagate it through signals, the MCP IPC envelope, and service calls. Decomposed by [PYPOST-1673](https://pypost.atlassian.net/browse/PYPOST-1673) into `PYPOST-1742`–`PYPOST-1746` in Sprint 2134; see [Execution Identifier Decomposition](#execution-identifier-decomposition-pypost-1663) |
| `TD-7` | [PYPOST-1664](https://pypost.atlassian.net/browse/PYPOST-1664) | High | `F-P1-008`, `F-P2-008` | Shared keyed log rate limiter with a suppressed-count summary on the inbound MCP surface; one summary line per tool call instead of per-item `INFO` lines |
| `TD-8` | [PYPOST-1665](https://pypost.atlassian.net/browse/PYPOST-1665) | High | `F-P1-009`, `F-P2-002`, `F-P2-005` | Single owner for HTTP request and response counters; bounded `function_name` label; call or remove the two WebSocket counters |
| `TD-9` | [PYPOST-1666](https://pypost.atlassian.net/browse/PYPOST-1666) | Medium | `F-P2-001` | One redaction rule for every level and sink, one shared pattern set, one mask constant; sanitize template URLs before logging |
| `TD-10` | [PYPOST-1667](https://pypost.atlassian.net/browse/PYPOST-1667) | Medium | `F-P2-004`, `F-P2-006` | Regenerate the operator metrics inventory with a `make` drift check and a CI step; wire or retire the OpenTelemetry backend |
| `TD-11` | [PYPOST-1668](https://pypost.atlassian.net/browse/PYPOST-1668) | Low | `F-P3-001`, `F-P3-002` | Migrate the `76` remaining legacy shapes (`12` `WARNING`+ first); bring the event catalog in line with the code |
| `TD-12` | [PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669) | High | `F-P1-006` | Add identifier, cause, and `elapsed_ms` to every HTTP- and Git-chain failure, timeout, and cancel event (`31` + `22` events); structured daemon failure events; after `TD-6` |

**Suggested order:** `TD-1` and `TD-8` are independent and can start at once. `TD-3` before
`TD-6`, and `TD-6` before `TD-12`. `TD-2` before `TD-7` and before `PYPOST-1645` ratchets the
allowlist. `TD-8` before `TD-10`. `TD-5` follows `PYPOST-1647`. `TD-11` goes last. Full
acceptance criteria are in
[ai-tasks/PYPOST-1617/60-tech-debt.md](../../ai-tasks/PYPOST-1617/60-tech-debt.md).

**Cross-referenced existing tickets:** none of these `13` sibling keys fully covers a
finding; each owns the parts listed in
[60-tech-debt.md § Already-Ticketed and Cross-Referenced Findings](../../ai-tasks/PYPOST-1617/60-tech-debt.md).

- [PYPOST-1632](https://pypost.atlassian.net/browse/PYPOST-1632): `HTTPClient` `hidden_keys`,
  `detail=str(exc)`, `CurlGenerator` / `MCPClientService` / `script_output` leaks, alert payload
  and `endpoint` metric label `request.url`, userinfo at `_error_log_url` and the alert endpoint.
- [PYPOST-1628](https://pypost.atlassian.net/browse/PYPOST-1628): Git URL, credential,
  environment, and stderr scrubbing.
- [PYPOST-1631](https://pypost.atlassian.net/browse/PYPOST-1631): proxy activity
  `extra_secrets` and raw proxy and `MCPServerImpl` exception text (the whole `R-P2-006`
  residual).
- [PYPOST-1630](https://pypost.atlassian.net/browse/PYPOST-1630): `/metrics` and MCP HTTP/SSE
  authentication.
- [PYPOST-1645](https://pypost.atlassian.net/browse/PYPOST-1645): test `ERROR` allowlist ratchet
  and the `2` dead rules.
- [PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635): local and CI wiring of
  `scripts/verify_test_log_guardrails.py`.
- [PYPOST-1654](https://pypost.atlassian.net/browse/PYPOST-1654): the `22` broad-catch
  `logger.error` calls without traceback and the silent `LibraryOperationWorker` failure path.
- [PYPOST-1646](https://pypost.atlassian.net/browse/PYPOST-1646): native `QThread` aborts that
  bypass logging.
- [PYPOST-1649](https://pypost.atlassian.net/browse/PYPOST-1649): join-timeout and zombie
  logging, including the `MetricsServer` thread join.
- Coordination only: [PYPOST-1625](https://pypost.atlassian.net/browse/PYPOST-1625)
  (`resolve_metrics` guards), [PYPOST-1626](https://pypost.atlassian.net/browse/PYPOST-1626)
  (file splits and `FILE_CAPS`), [PYPOST-1647](https://pypost.atlassian.net/browse/PYPOST-1647)
  (supervisor lock scope), [PYPOST-1655](https://pypost.atlassian.net/browse/PYPOST-1655)
  (catch narrowing).

**Known doc drift:** this refresh does not edit the reference docs whose drift is a finding.
Treat the code as authoritative until the owning ticket lands:

- [prometheus_monitoring.md](../prometheus_monitoring.md) states `44` instruments (code: `67`),
  omits `20` instruments, states default host `0.0.0.0` (code: `127.0.0.1`), claims OTel
  availability, and documents two counters that are never emitted. Fix:
  [PYPOST-1667](https://pypost.atlassian.net/browse/PYPOST-1667) (`TD-10`), with the
  dead-counter decision from [PYPOST-1665](https://pypost.atlassian.net/browse/PYPOST-1665)
  (`TD-8`).
- [logging.md](logging.md): the `Log Format` section documents only the GUI configuration
  ([PYPOST-1660](https://pypost.atlassian.net/browse/PYPOST-1660), `TD-3`); the event catalog
  covers `21.7%` of emitted events and has one stale row
  ([PYPOST-1668](https://pypost.atlassian.net/browse/PYPOST-1668), `TD-11`); "`DEBUG` may
  include full URLs" is unsafe ([PYPOST-1666](https://pypost.atlassian.net/browse/PYPOST-1666),
  `TD-9`); the severity policy below is not recorded yet
  ([PYPOST-1659](https://pypost.atlassian.net/browse/PYPOST-1659), `TD-2`).

## Severity, Redaction, and Correlation Guidance

PYPOST-1617 resolved the policy items the sibling audits deferred to it. The rules below are
**recommended**; recording them in [logging.md](logging.md) and applying them to existing code is
tracked in the Debt items named in each bullet. Follow them in new code now.

| Level | Use for | Required fields | Traceback |
| --- | --- | --- | --- |
| `DEBUG` | Per-item, per-tick, or per-attempt developer detail | Event token and the identifiers of the enclosing operation | No |
| `INFO` | Operation milestones and operator-relevant outcomes, including user cancellation | Event, execution identifier, outcome, duration for completed operations | No |
| `WARNING` | Expected or recoverable failure: network, timeout, upstream, or TLS errors; validation rejections; retry attempts; degraded mode; port in use | Event, identifier, cause (`category` or `error_type`), duration | No (`exc_info` only when the cause is unknown) |
| `ERROR` | Unexpected fault or invariant breach, or an owned operation that failed with no automatic recovery and needs operator action | Event, identifier, `error_type`, cause | Required inside `except` (`logger.exception` or `exc_info=True`) |
| `CRITICAL` | Unused today; reserve for process-terminating conditions | — | Yes |

- **Log once (`TD-2`):** lower layers raise typed errors with context. The layer that decides the
  outcome logs it exactly once; re-raising layers log at `DEBUG` at most.
- **One redaction rule (`TD-9`):** run the same sanitizer on URLs, values, and exception text
  before any sink, at every level. `DEBUG` may add fields but never unmasked values.
- **Bounded volume (`TD-7`):** logs driven by remote input (inbound MCP calls) must go through a
  rate limiter; keep metrics unthrottled as the operator signal.
- **Correlation (`TD-6`, `TD-12`):** carry an execution identifier from the operation start across
  `QThread` signals, the MCP IPC envelope, and service calls; failure, timeout, and cancel events
  add a cause key and `elapsed_ms`.
- **Metrics (`TD-5`, `TD-8`):** use bounded label values only (normalize user input to a known set
  plus `unknown`), give each counter one owning layer, and add every new method to the protocol,
  `NullMetrics`, `MetricsRegistry`, and `OtelMetricsTracker` to keep parity.

### Execution Identifier Decomposition (PYPOST-1663)

Execution-identifier propagation (`TD-6`, `F-P1-007`) is tracked in
[PYPOST-1663](https://pypost.atlassian.net/browse/PYPOST-1663). The planning task
[PYPOST-1673](https://pypost.atlassian.net/browse/PYPOST-1673) decomposed the epic into five Debt
children in Sprint 2134 (`20` SP total). All five are open; runtime `execution_id` propagation and
its [logging.md](logging.md) documentation land in those children. Scope, guardrails, acceptance
criteria, and dependencies are in the
[decomposition notes](../../ai-tasks/PYPOST-1663/decomposition-notes.md). Planned order:

1. [PYPOST-1742](https://pypost.atlassian.net/browse/PYPOST-1742) (`2` SP): add the shared Qt-free
   `execution_id` context helper (`pypost/core/execution_context.py`) and document the propagation
   contract in [logging.md](logging.md) first.
2. Three independent operational-chain children with disjoint file ownership (parallel or in this
   order after `PYPOST-1742`):
   [PYPOST-1743](https://pypost.atlassian.net/browse/PYPOST-1743) (`5` SP, GUI HTTP send chain
   from `TabsPresenter` to `HTTPClient` plus the GUI correlation test),
   [PYPOST-1744](https://pypost.atlassian.net/browse/PYPOST-1744) (`5` SP, MCP IPC envelope,
   supervisor, and process-mode worker lifecycle), and
   [PYPOST-1745](https://pypost.atlassian.net/browse/PYPOST-1745) (`3` SP, Git library operations
   and subprocess spawns).
3. [PYPOST-1746](https://pypost.atlassian.net/browse/PYPOST-1746) (`5` SP): MCP tool-call
   propagation, real `spawn` process-mode end-to-end correlation verification, and final
   [logging.md](logging.md) catalog check. It starts after `PYPOST-1742`, `PYPOST-1743`, and
   `PYPOST-1744` are Done.

Downstream failure-context enrichment in
[PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669) (`TD-12`) remains outside Sprint
2134 and is unblocked once `PYPOST-1742`, `PYPOST-1743`, and `PYPOST-1745` are Done.

## Logging Configuration

Current entry-point matrix (PYPOST-1617, § 3.1 of the report):

| Entry point | Config site | Level | Format | `settings.log_level` |
| --- | --- | --- | --- | --- |
| Desktop GUI | `main.py:36` `basicConfig` at import time | `INFO` | `%(asctime)s %(name)s %(levelname)s %(message)s` | Applied once in `compose_app` (`main.py:80-82`) |
| Headless daemon | `daemon.py:34` `basicConfig(level=INFO, stream=sys.stderr)` | `INFO` | Python default (no timestamp) | Not read |
| MCP worker process (`spawn`) | `mcp_worker_process.py:151` `basicConfig(level=WARNING)` | `WARNING` (fixed) | Python default (no timestamp, no PID) | Not propagated |
| Agent-UI MCP sidecar | `ui_actions_mcp.py:534` (no-op; `main.py:36` wins) | `INFO` | GUI format | Not applied |
| Agent session (in-process) | Inherits root | Inherited | Inherited | Disabled (`apply_log_level=False`) |

Every application log goes to `stderr` only, so a GUI started without a terminal loses its logs.
The only way to reach `DEBUG` is a settings-file edit plus GUI restart; an invalid `log_level`
silently falls back to `INFO`. The daemon and MCP worker have no supported `DEBUG` path. All of
this is tracked in [PYPOST-1660](https://pypost.atlassian.net/browse/PYPOST-1660) (`TD-3`).

### Event naming

See [logging.md](logging.md) for the full **key=value convention**, domain-grouped event catalog,
and legacy migration guide (PYPOST-747). Summary:

- **Preferred:** `snake_case_event key=value ...` (for example `mcp_activity_recorded
  operation=call_tool outcome=success`)
- **Legacy:** `96` messages still use sentence, `ClassName:` prefix, human-readable prefix, or
  dynamic (`%s` in the first token) shapes. The `20` in HTTP and MCP request-execution modules are
  tracked in [PYPOST-1659](https://pypost.atlassian.net/browse/PYPOST-1659) (`TD-2`); the other
  `76` in [PYPOST-1668](https://pypost.atlassian.net/browse/PYPOST-1668) (`TD-11`).

## Metrics Stack

```text
MetricsManager
├── MetricsRegistry — 67 Prometheus instruments (55 Counter, 7 Histogram, 5 Gauge; no I/O)
└── MetricsServer — uvicorn thread: /metrics + MCP metrics resources

OtelMetricsTracker — 67 OTel instruments; test-only, no production caller (F-P2-006)
```

`MetricsTrackerProtocol` defines `61` methods, implemented identically by `NullMetrics`,
`MetricsRegistry`, and `OtelMetricsTracker`. Known gaps:

- Process-mode MCP workers record into `NullMetrics`, so their traffic is invisible on `/metrics`
  ([PYPOST-1661](https://pypost.atlassian.net/browse/PYPOST-1661)).
- MCP worker supervision has only the aggregate `mcp_server_instances{state}` gauge; daemon and
  Git failures have no metric ([PYPOST-1662](https://pypost.atlassian.net/browse/PYPOST-1662)).
- GUI sends are counted twice, `function_name` is a free-form label, and two WebSocket counters
  are never incremented ([PYPOST-1665](https://pypost.atlassian.net/browse/PYPOST-1665)).

Lifecycle logs: `Metrics server starting`, `metrics_server_listening`, `metrics_server_start_failed`,
`Metrics server stopped`. Uvicorn internal logs at WARNING. The default bind is `127.0.0.1:9080`;
a non-loopback bind logs `metrics_server_non_localhost_bind`. In the GUI a port in use is
non-fatal; in the daemon it is a documented fatal exit.

```bash
# Metrics tests run as part of the fast suite
make test
```

## MCP Activity Log

- **Buffer:** 100 entries, thread-safe ring buffer (`McpActivityLog`)
- **Stored fields:** operation, outcome, tool_name, counts, http_status, duration_ms — **no arg
  values**; `detail` passes through `sanitize_text` (`PYPOST-748`). Proxy activity omits
  `extra_secrets` ([PYPOST-1631](https://pypost.atlassian.net/browse/PYPOST-1631)).
- **App log:** INFO `mcp_activity_recorded` with key=value fields
- **UI:** Top-bar **MCP Activity (N)** → `McpActivityDialog`

In process mode the activity log crosses the process boundary through the `ACTIVITY_RECORDED`
IPC message; metrics do not (`F-P1-003`). See [mcp_integration.md](mcp_integration.md) for
operator workflow.

## Alert Webhooks

| Surface | Location / behavior |
| --- | --- |
| JSON log file | `{user_data_dir}/pypost-alerts.log` (5 MB × 3 rotations); template `endpoint` unredacted → [PYPOST-1632](https://pypost.atlassian.net/browse/PYPOST-1632) |
| Webhook | POST JSON from settings; auth header never logged; same payload → [PYPOST-1632](https://pypost.atlassian.net/browse/PYPOST-1632) |
| App log | WARNING `alert_emitted` endpoint sanitized via `_sanitize_log_url` (`PYPOST-744`); `alert_webhook_ok` / `alert_webhook_failed` target keeps userinfo and path, and the failure line formats raw exception text → [PYPOST-1658](https://pypost.atlassian.net/browse/PYPOST-1658) |

Reload on settings save via `MainWindow._reload_alert_manager`.

## Test and CI Logging

| Setting | Local (`pyproject.toml`) | CI (`test.yml`) |
| --- | --- | --- |
| `log_cli` | `true` | `false` |
| Level | `WARNING` | file: `WARNING` |
| Guardrail | — | `verify_test_log_guardrails.py pytest.log` |

The `ERROR` allowlist (`tests/expected_log_allowlist.yaml`) has a baseline of `195` records
(+ margin 5) and `41` rules. Its header attributes at least `48` of the `195` records to expected
conditions, which the severity policy above moves out of the `ERROR` stream. The guardrail
verifier is not wired to a `make` target ([PYPOST-1635](https://pypost.atlassian.net/browse/PYPOST-1635));
the numeric ratchet is [PYPOST-1645](https://pypost.atlassian.net/browse/PYPOST-1645).

See [testing.md — Pytest live logging (log_cli)](testing.md#pytest-live-logging-log_cli-pypost-570)
for local vs CI rationale.

## Sensitive Data in Logs

| Area | Status | Notes |
| --- | --- | --- |
| http_client ERROR URLs | **Partially remediated** ([PYPOST-741](https://pypost.atlassian.net/browse/PYPOST-741)) | `_error_log_url` on every failure event; `hidden_keys`, userinfo, and `detail=%s` → [PYPOST-1632](https://pypost.atlassian.net/browse/PYPOST-1632); narrower query-name set → [PYPOST-1666](https://pypost.atlassian.net/browse/PYPOST-1666) |
| http_client truncation WARNING URLs | **Remediated** ([PYPOST-1122](https://pypost.atlassian.net/browse/PYPOST-1122)) | `response_body_truncated` uses `_error_log_url` |
| http_client SSE / retry URL sinks | **Remediated** ([PYPOST-1333](https://pypost.atlassian.net/browse/PYPOST-1333)) | `sse_stream_detected`, timeout/connection messages, retry WARNINGs, exhaustion alert message |
| WebSocket TLS failure URL | **Open** — P1 ([PYPOST-1658](https://pypost.atlassian.net/browse/PYPOST-1658)) | `websocket_session_tls_validation_failed` logs the resolved handshake URL, query tokens included, at `ERROR` (`F-P1-001`) |
| Alert webhook target and error | **Open** — P1 ([PYPOST-1658](https://pypost.atlassian.net/browse/PYPOST-1658)) | Userinfo, path, and exception-borne query at `WARNING` (`F-P1-010`) |
| Template URLs and `DEBUG` policy | **Open** — P2 ([PYPOST-1666](https://pypost.atlassian.net/browse/PYPOST-1666)) | Unrendered URLs logged raw in `request_service.py`, `tabs_presenter.py`, and `core/qt/worker.py`; helpers use different pattern sets (`F-P2-001`) |
| MCP activity | **Partially remediated** ([PYPOST-748](https://pypost.atlassian.net/browse/PYPOST-748)) | Counts only; `detail` via `sanitize_text`; proxy `extra_secrets` omitted → [PYPOST-1631](https://pypost.atlassian.net/browse/PYPOST-1631) |
| Key sources | PASS | key_id logged, not key material |
| Alert endpoint in WARNING | **Remediated** ([PYPOST-744](https://pypost.atlassian.net/browse/PYPOST-744)) | `alert_emitted` uses `_sanitize_log_url` |
| config/style errors | **Remediated** ([PYPOST-742](https://pypost.atlassian.net/browse/PYPOST-742)) | ConfigManager uses `logger.error` |

Full sink × field-class matrix: § 6.1 of the
[PYPOST-1617 report](../../ai-tasks/PYPOST-1617/30-audit-report.md). Original details and
cross-reference to PYPOST-685:
[PYPOST-688 report](../../ai-tasks/PYPOST-688/30-audit-report.md).

## Historical Baseline (PYPOST-688, 2026-06-12)

**Scope then:** logging, metrics, MCP activity, alerts, and test/CI logs. Figures below are the
2026-06-12 values with the PYPOST-1617 values for comparison (§ 9.1 of the report).

| Metric | PYPOST-688 | PYPOST-1617 |
| --- | ---: | ---: |
| Modules with loggers | 47 | 179 |
| Total `logger.*` calls | 331 | 1,382 |
| INFO / DEBUG / ERROR / WARNING | 124 / 108 / 51 / 46 | 493 / 450 / 129 / 286 |
| `exception` | 2 | 24 |
| Prometheus instruments | 31 | 67 |
| `print()` in `pypost/` | 5 | 0 |
| caplog test modules | 10 | 123 |
| CI ERROR allowlist baseline | 72 (+ margin 5) | 195 (+ margin 5) |

PYPOST-688 described stdlib logging with a **key=value event convention** in newer modules, a
**MetricsManager** facade over Prometheus + uvicorn, an in-memory **MCP activity log** (counts
only), and **AlertManager** JSON files plus optional webhooks. Its top gaps were a hardcoded INFO
log level ([PYPOST-743](https://pypost.atlassian.net/browse/PYPOST-743), now partially resolved:
GUI only), `print()` in config paths
([PYPOST-742](https://pypost.atlassian.net/browse/PYPOST-742), resolved), and resolved URLs in
`http_client` ERROR logs ([PYPOST-741](https://pypost.atlassian.net/browse/PYPOST-741), partially
resolved).

`ERROR` density fell from `3.11` to `1.84` per kLOC and `WARNING` density rose from `2.80` to
`4.07`, the direction the severity policy recommends. The allowlist still grew by `123` records.

### PYPOST-688 Follow-up Scorecard

States were decided by current code, not by ticket status (§ 9.2 of the report).

| Item | Jira | Topic | State | Residual owned by |
| --- | --- | --- | --- | --- |
| `R-P1-001` | [PYPOST-741](https://pypost.atlassian.net/browse/PYPOST-741) | Redact resolved URLs in `http_client` `ERROR` logs | Partially resolved | `TD-9` ([PYPOST-1666](https://pypost.atlassian.net/browse/PYPOST-1666)); `hidden_keys`, userinfo, `detail=%s` → [PYPOST-1632](https://pypost.atlassian.net/browse/PYPOST-1632) |
| `R-P1-002` | [PYPOST-742](https://pypost.atlassian.net/browse/PYPOST-742) | Replace `print()` with logger | Resolved | — |
| `R-P2-001` | [PYPOST-743](https://pypost.atlassian.net/browse/PYPOST-743) | Configurable log level | Partially resolved | `TD-3` ([PYPOST-1660](https://pypost.atlassian.net/browse/PYPOST-1660)) |
| `R-P2-002` | [PYPOST-744](https://pypost.atlassian.net/browse/PYPOST-744) | Sanitize `alert_emitted` endpoint | Resolved | — |
| `R-P2-003` | [PYPOST-745](https://pypost.atlassian.net/browse/PYPOST-745) | Webhook URL verbosity | Partially resolved | `TD-1` ([PYPOST-1658](https://pypost.atlassian.net/browse/PYPOST-1658)) |
| `R-P2-004` | [PYPOST-746](https://pypost.atlassian.net/browse/PYPOST-746) | Split `_init_metrics` by domain | Resolved | — |
| `R-P2-005` | [PYPOST-747](https://pypost.atlassian.net/browse/PYPOST-747) | Document event naming convention | Partially resolved | `TD-2` ([PYPOST-1659](https://pypost.atlassian.net/browse/PYPOST-1659)), `TD-11` ([PYPOST-1668](https://pypost.atlassian.net/browse/PYPOST-1668)) |
| `R-P2-006` | [PYPOST-748](https://pypost.atlassian.net/browse/PYPOST-748) | Sanitize MCP activity `detail` | Partially resolved | [PYPOST-1631](https://pypost.atlassian.net/browse/PYPOST-1631) (no new item) |
| `R-P3-001` | [PYPOST-749](https://pypost.atlassian.net/browse/PYPOST-749) | Link observability doc and `testing.md` | Resolved | — |
| `R-P3-002` | [PYPOST-750](https://pypost.atlassian.net/browse/PYPOST-750) | Publish Prometheus metrics inventory | **Regressed** | `TD-10` ([PYPOST-1667](https://pypost.atlassian.net/browse/PYPOST-1667)) |
| `R-P3-003` | [PYPOST-751](https://pypost.atlassian.net/browse/PYPOST-751) | `http_client` messages to `key=value` | Partially resolved | `TD-2` ([PYPOST-1659](https://pypost.atlassian.net/browse/PYPOST-1659)) |
| `R-P3-004` | [PYPOST-752](https://pypost.atlassian.net/browse/PYPOST-752) | Lint rule against `print()` | Resolved | — |

`R-P3-002` was exact at `44` instruments on 2026-08-23 (commit `ce954eb9`); the code now has
`67` and the inventory was not kept current. The audit found new risks on surfaces PYPOST-688
did not cover: OpenTelemetry, the headless daemon, the Git library, multi-server MCP and worker
processes, the agent, and WebSocket (§ 9.3 of the report).

## Follow-up Work

- **PYPOST-1617 (current):** `12` Debt issues
  [PYPOST-1658](https://pypost.atlassian.net/browse/PYPOST-1658)–[PYPOST-1669](https://pypost.atlassian.net/browse/PYPOST-1669)
  (`9` High, `2` Medium, `1` Low), listed in
  [Key Findings & Follow-up Debt](#key-findings--follow-up-debt-pypost-1617) and in
  [ai-tasks/PYPOST-1617/60-tech-debt.md](../../ai-tasks/PYPOST-1617/60-tech-debt.md).
- **PYPOST-688 (baseline):** twelve items in
  [ai-tasks/PYPOST-688/60-tech-debt.md](../../ai-tasks/PYPOST-688/60-tech-debt.md) — P1: 2, P2: 6,
  P3: 4 — tracked as PYPOST-741–PYPOST-752. PYPOST-1617 found 5 resolved, 6 partially resolved,
  and 1 regressed.

## Related Audits

Sibling Code Audit summaries — hub:
[documentation_audit.md § Code Audit Hub](documentation_audit.md#code-audit-hub).

- [Architecture and Package Boundary Audit (PYPOST-684 / PYPOST-1613)](architecture_audit.md)
- [Security and Secrets Handling Audit (PYPOST-685 / PYPOST-1614)](security_audit.md)
- [Test Coverage and Quality Audit (PYPOST-686 / PYPOST-1615)](test_audit.md)
- [Code Quality and Maintainability Audit (PYPOST-687 / PYPOST-1616)](maintainability_audit.md)
- [Performance and Scalability Audit (PYPOST-689)](performance_audit.md)
- [Documentation and ADR Alignment Audit (PYPOST-690)](documentation_audit.md)
- [Dependencies and Supply Chain Audit (PYPOST-691)](dependencies_audit.md)

## Related Commands

```bash
# Logger inventory (approximate; the audit used the AST scanners in § 11.2 of the report)
rg -o 'logger\.(debug|info|warning|error|exception)' pypost/ | sort | uniq -c

# CI log guardrail: runs in CI only until PYPOST-1635 adds a make target

# Metrics registration count
rg -c 'Counter\(|Histogram\(|Gauge\(' pypost/core/metrics_registry.py
```
