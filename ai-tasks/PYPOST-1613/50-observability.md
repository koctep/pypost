# PYPOST-1613: Observability Implementation

**Task type:** Audit only — no production or test code changes.

## Logging Implementation

### Added Logs

None. `PYPOST-1613` is an architecture and package-boundaries audit task; runtime logging instrumentation was not added or modified. Existing log-sanitization and audit-trail boundaries observed during the audit are documented below.

### Log Structure

N/A — no new logging instrumentation added.

## Metrics Implementation

### Performance Metrics

N/A — no new performance metrics added.

### Business Metrics

N/A — no new business metrics added.

### System Health Metrics

N/A — no new system health metrics added.

## Monitoring Integration

Production instrumentation changes: **N/A** for this audit-only task.

Existing observability surfaces and composition boundaries observed in `30-audit-report.md`:

- **`MetricsManager` & `AlertManager` wiring (`ADR-002`, `ADR-005`):** Constructed in `pypost/main.py:compose_app()` and injected into `MainWindow`, alongside `TemplateService` and `HistoryManager`. `AgentAppSession` (`pypost/agent/lifecycle.py`) reuses `compose_app()` with isolated temporary directories and an ephemeral metrics port.
- **`MetricsTrackerProtocol` seam (`pypost/core/metrics_protocol.py:11`):** Provides `MetricsManager`, `NULL_METRICS`, `OtelMetricsTracker`, and `resolve_metrics()` across `core/` and `ui/` consumers.
- **`MetricsServer` separation (`pypost/core/metrics_server.py`):** Remains cleanly separated from inbound collection tools (`MCPServerImpl`) and outbound `MCPClientService`.
- **Sensitive data masking (`ADR-006`):** `SensitiveDataMaskingPolicy`, `SensitiveTextSanitizer`, and `McpResponseSanitizer` remain enforced across `RequestService` and `MCPServerImpl` for history and logs.
- **Process & daemon health hooks:** `pypost/daemon.py` (`DaemonRuntime`) runs a 500 ms heartbeat `QTimer`, a `startup_timeout_ms=10_000` watchdog deadline, and `get_zombie_thread_registry().shutdown(timeout=2.0)`; `McpProcessSupervisor` tracks child heartbeats, restart policies, and RSS soft/hard limits.

## Validation Results

- [x] Audit scope confirmed: no runtime logging or metrics changes required (`PYPOST-1613` is read-only)
- [x] Architecture-level observability boundaries and regressions summarized from `30-audit-report.md`
- [ ] Production instrumentation added (not applicable — audit only)

## Audit Findings (from `30-audit-report.md`)

Observability-relevant architectural findings documented for Step 7 debt tracking and follow-up:

| ID | Severity | Finding | Observability / Boundary Impact |
| --- | --- | --- | --- |
| `F-P2-003` | Medium | `MetricsTrackerProtocol` optional-guard regressions in `pypost/ui/presenters/websocket_presenter.py` (`:75,200,218,369,385,397,414,457,512,514,553`) and `pypost/core/mcp_server_registry.py` (`:115,1708`) | Bypasses `resolve_metrics()` in favor of `if self._metrics is not None` / `hasattr(...)` checks, eroding the null-object protocol contract established in `ADR-005` / `PYPOST-799` |
| `F-P2-004` | Medium | Unmonitored growth of observability modules outside `FILE_CAPS`: `pypost/core/metrics_registry.py` (851 LOC) and `pypost/core/metrics_otel.py` (737 LOC), plus `pypost/core/mcp_process_supervisor.py` (1,303 LOC) | Metrics registry and OTel tracker growth are unguarded by `scripts/audit_baseline_metrics.py` |
| `F-P2-002` | Medium | `pypost/ui/widgets/mixins.py:23` retains module-level `_hover_template_service = TemplateService()` fallback (rebuilt on `VariableHoverResolver.set_metrics()`, overridden by `MainWindow.__init__:69`); `DaemonRuntime.shutdown()` calls private `_registry._process_supervisor.shutdown()` | Hover-path template metrics depend on `MainWindow` / `VariableHoverResolver` wiring; daemon supervisor teardown reaches across registry boundary |
| `F-P1-001` / `F-P1-002` | High | `mcp_server_registry.py` / `mcp_server_runner.py` import `PySide6.QtCore` / `core.qt`, and `websocket_mcp_tools.py` lazily imports `PySide6.QtCore` / `WebSocketProbeRunner` | Couples MCP registry lifecycle (and its metrics/runner orchestration) to Qt and risks Qt loop assumptions inside `mcp_worker_process` |
| `F-P3-003` | Low (Accepted) | `MCPServerImpl._create_request_service()` (`pypost/core/mcp_server_impl.py:316-322`) omits `history_manager` | Inbound MCP executions intentionally omit GUI execution history (`PYPOST-701` / `doc/dev/mcp_integration.md`) |

**Out of scope per audit:** Runtime performance benchmarking, security penetration testing, and live telemetry/dashboard verification were not performed (`30-audit-report.md` § 2).

## Notes

- Because `PYPOST-1613` produces audit analysis only (no code edits under `pypost/` or `tests/`), runtime syslog logging, OTel/Prometheus counters, dashboards, and alert rules are N/A here.
- Remediation of `F-P2-003` (`resolve_metrics()` normalization in `WebSocketPresenter` and `MCPServerRegistry`) and the other observability-adjacent findings will be tracked as follow-up Debt items in Step 7 (`60-tech-debt.md`).
