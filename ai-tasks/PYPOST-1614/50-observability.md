# PYPOST-1614: Observability Implementation

**Task type:** Audit only — zero edits to `pypost/`, `tests/`, `scripts/`, or `doc/`.

## Logging Implementation

### Added Logs

None (`N/A`). `PYPOST-1614` is a read-only security and secrets handling audit; no production logging instrumentation was added or modified. Existing log-sanitization controls and security-relevant logging gaps observed during the audit are documented below.

### Log Structure

N/A — no new runtime logging added.

## Metrics Implementation

### Performance Metrics

N/A — no new performance metrics added.

### Business Metrics

N/A — no new business metrics added.

### System Health Metrics

N/A — no new system health metrics added.

## Monitoring Integration

Production telemetry and alerting additions: **N/A** for this audit-only task.

### Verified Positive Security Observability & Redaction Controls

The audit ([30-audit-report.md](30-audit-report.md) § 3) verified the following existing security-observability and redaction controls in production code:

- **`HiddenToggleLogPolicy` ([hidden_toggle_log_policy.py](../../pypost/core/hidden_toggle_log_policy.py)):** Suppresses variable key names (`HIDDEN_MASK` / `********`) in `env_hidden_flag_changed` toggle events unless `AppSettings.log_hidden_key_names` is explicitly enabled (`PYPOST-685` `E-006` holding).
- **`McpActivityLog` & `extra_secrets` ([mcp_activity_log.py](../../pypost/core/mcp_activity_log.py), [mcp_proxy_headers.py](../../pypost/core/mcp_proxy_headers.py), [mcp_proxy_server_impl.py](../../pypost/core/mcp_proxy_server_impl.py)):** `McpActivityEntry` records operation metadata and `mcp_arg_count` without raw tool argument keys or values, and `McpActivityEntry._sanitize_detail` runs `sanitize_text()` on `detail` (`PYPOST-685` `M-004` holding). On upstream proxy connections (`_connect_upstream`), `collect_proxy_env_secrets` extracts template/OS env secret values from proxy headers and passes them as `extra_secrets` to `sanitize_proxy_headers` so diagnostic header logs strip resolved proxy credentials (with a gap noted on `_record_proxy_activity` in `F-P1-006`).
- **`McpResponseSanitizer` ([mcp_response_sanitizer.py](../../pypost/core/mcp_response_sanitizer.py), [mcp_server_impl.py](../../pypost/core/mcp_server_impl.py)):** Redacts HTTP response bodies (`sanitize_body` combining `redact_json_response_fields` and `sanitize_text`), `post_script` log lines (`sanitize_logs`), and error details (`sanitize_text`) on standalone `MCPServerImpl` tool results using active `env_vars` and `hidden_keys` (`PYPOST-685` `M-002`/`M-003`/`M-005` on standalone server).
- **`sensitive_text_sanitizer` ([sensitive_text_sanitizer.py](../../pypost/core/sensitive_text_sanitizer.py)):** Shared sanitization module providing `sanitize_text`, `sanitize_headers`, and `redact_json_response_fields` (used across `McpResponseSanitizer`, `McpActivityEntry`, `SensitiveDataMaskingPolicy`, `AlertManager`, `HTTPClient`, and `mcp_proxy_headers.py`) to mask `hidden_keys` values, sensitive JSON key heuristics, `Bearer` tokens, query tokens, and sensitive header names.
- **`AlertManager` ([alert_manager.py](../../pypost/core/alert_manager.py)):** Emits retry-exhaustion alerts to rotating `pypost-alerts.log` and optional webhook targets; warning logs sanitize `payload.endpoint` via `sanitize_text` and strip webhook URL query parameters via `_webhook_log_target` without logging `webhook_auth_header` (`PYPOST-685` `E-005` baseline).
- **`MetricsRegistry` & `OtelMetricsTracker` ([metrics_registry.py](../../pypost/core/metrics_registry.py), [metrics_otel.py](../../pypost/core/metrics_otel.py)):** Mirror security-relevant counters (`hidden_value_masks_applied_total`, `environment_encryption_errors_total`, `mcp_argument_validation_failures_total`, `mcp_library_validation_total`) and operational counters/gauges without emitting secret values in standard metric payloads (see `F-P3-003` below for hardcoded `request.url` label caveats).

## Validation Results

- [x] Audit-only runtime posture confirmed (`pypost/`, `tests/`, `scripts/`, `doc/` unmodified)
- [x] Verified positive security observability & redaction controls documented against [30-audit-report.md](30-audit-report.md)
- [x] Security-relevant logging & observability findings indexed and cross-referenced with `PYPOST-1617` (`Audit: observability and logging`)
- [x] Quality gates (`make verify-ai-tasks`, `make lint`) verified after Step 6 edits
- [ ] Production logging or metrics instrumentation added (`N/A` — audit-only scope)

## Audit Findings (from `30-audit-report.md`)

Security-relevant observability, logging, and telemetry findings identified in [30-audit-report.md](30-audit-report.md) are summarized below. Security-redaction defects remain scoped to `PYPOST-1614` Step 7 follow-up Debt tickets (`60-tech-debt.md`), while broader logging-pipeline, correlation, and telemetry-hygiene concerns are cross-referenced to `PYPOST-1617` (`Audit: observability and logging`) to avoid duplicate ticketing in Step 7 / Phase D.

| ID | Severity | Finding | Security Observability Impact | Cross-Reference |
| --- | --- | --- | --- | --- |
| `F-P1-004` | High | `HTTPClient._error_log_url` omits `hidden_keys` redaction and logs/propagates raw `str(exc)` URLs (`pypost/core/http_client.py:114-117, 288-332`; `pypost/ui/presenters/tabs_presenter_worker.py:147-152`) | Hidden env secrets in URL paths, non-heuristic query params, or userinfo leak into `ERROR` logs, `ExecutionError`, and worker logs | `PYPOST-1614` Step 7 (security redaction; partial `PYPOST-709`); share log-sink context with `PYPOST-1617` |
| `F-P1-005` | High | `SensitiveDataMaskingPolicy.build_history_safe_fields` skips `sanitize_headers` heuristic redaction when `hidden_keys` is non-empty (`pypost/core/sensitive_data_masking_policy.py:71-79`) | Hardcoded `Authorization` / `X-Api-Key` / `Cookie` credentials persist unredacted in `history.json` and post-masking `RequestService` `DEBUG` logs whenever any `hidden_key` exists | `PYPOST-1614` Step 7 (security regression vs `PYPOST-706`) |
| `F-P1-006` | High | `MCPProxyServerImpl` returns upstream responses unsanitized, embeds raw `exc` in `TimeoutError`/`ConnectError`, and omits `extra_secrets` in `_record_proxy_activity` (`pypost/core/mcp_proxy_server_impl.py:245, 251, 311, 399-440`) | Unredacted upstream secrets/PII reach MCP agents, error logs, and `McpActivityEntry` header details | `PYPOST-1614` Step 7 (MCP proxy security boundary) |
| `F-P2-003` | Medium | `GitAuthEnvironmentManager` inherits parent `os.environ` (`git_auth.py:46`) and `GitService` formats raw `args` / `stderr` / `stdout` into `GitDiagnosticError` and logs (`git_service.py:273, 489-499, ...`) | Process secrets (`PYPOST_ENV_ENCRYPTION_KEY`, `VAULT_TOKEN`) enter child `git`/`ssh` environments; raw clone URLs and helper diagnostics surface in error logs | `PYPOST-1614` Step 7 (Git auth/subprocess security); coordinate error-logging hygiene with `PYPOST-1617` |
| `F-P2-005` | Medium | `CurlGenerator.generate` (`curl_generator.py:64`), `MCPClientService` (`mcp_client_service.py:48-53, 63-132`), and `TabsPresenter` worker (`tabs_presenter_worker.py:163-165`) log resolved URLs, raw `str(exc)`, and unredacted `script_output` lines at `DEBUG`/`ERROR` | Enabling `DEBUG` logging or hitting outbound MCP client errors writes resolved tokens and script stdout secrets to log sinks | `PYPOST-1614` Step 7 (secret log redaction); coordinate `DEBUG` logging standards with `PYPOST-1617` |
| `F-P2-006` | Medium | `MCPServerImpl` returns raw `str(e)` on tool execution exceptions (`mcp_server_impl.py:240`), and `websocket_mcp_tools.py` lacks `McpSecretsPolicy` non-hidden filtering, override checks, and `hidden_response_fields` masking | Agent-visible MCP error responses and WebSocket probe payloads bypass `McpResponseSanitizer` and secret-masking contracts | `PYPOST-1614` Step 7 (MCP error & WebSocket sanitization) |
| `F-P3-003` | Low | `RequestService` exhaustion alerts (`request_service.py:350`) and `MetricsRegistry` `/metrics` `endpoint` label (`metrics_registry.py:330-335, 702-703`) record raw template `request.url` | Template variables stay unexpanded, but hardcoded query/userinfo secrets in template URLs appear in `pypost-alerts.log`, webhooks, and unauthenticated Prometheus `/metrics` labels | `PYPOST-1614` Step 7 / cross-reference `PYPOST-1617` (`MetricsRegistry` label hygiene & alert payload sanitization) |

**Related non-logging observability context:** `F-P2-001` (`MetricsServer` `/metrics` and local MCP HTTP/SSE endpoints remain unauthenticated on `127.0.0.1` by default) is tracked under transport/auth in [30-audit-report.md](30-audit-report.md) and also intersects `PYPOST-1617` for metrics-endpoint posture.

## Notes

- Because `PYPOST-1614` is strictly read-only, no runtime logging, Prometheus/OTel metrics, dashboards, or alert rules were added or changed (`git diff --stat pypost/ tests/ scripts/ doc/` remains empty).
- `STEP 6` remains marked `[/]` in [00-roadmap.md](00-roadmap.md) awaiting independent review gate acceptance (`td-review`).
- Step 7 (`60-tech-debt.md`) will consolidate `PYPOST-1614` remediation items cleanly while preserving cross-reference boundaries with `PYPOST-1617` (`Audit: observability and logging`).
