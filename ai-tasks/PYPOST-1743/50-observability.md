# PYPOST-1743: Observability Implementation

`PYPOST-1743` (`EID-2`, child of epic `PYPOST-1663` / `TD-6`) instruments end-to-end
`execution_id=<16-hex>` log correlation across the five GUI HTTP send-chain modules
(`pypost/ui/presenters/tabs_presenter.py`, `pypost/ui/presenters/tabs_presenter_worker.py`,
`pypost/core/qt/worker.py`, `pypost/core/request_service.py`, and `pypost/core/http_client.py`)
using the shared Qt-free correlation primitive `pypost/core/execution_context.py` (`PYPOST-1742`).

This change enriches **20 existing in-scope log call sites** with `execution_id` while adding
**zero new log events**, **zero log-level changes**, **zero Prometheus metrics**, **zero
OpenTelemetry spans**, and **zero edits** to the 17 excluded `TD-12` (`PYPOST-1669`) / pre-mint
event names (21 call sites) or `tests/expected_log_allowlist.yaml`.

## Logging Implementation

### Added Logs

No new log events or log levels were introduced; `execution_id` was added to all 20 existing
in-scope HTTP-chain events while preserving each event's established syslog-compatible severity:

- **EMERG**: None — application has no emergency-level HTTP send events.
- **ALERT**: None — immediate operator-intervention alerts are handled separately by
  `AlertManager` (untouched).
- **CRIT**: None — no critical system-wide failures in the GUI HTTP send chain.
- **ERR** (2 enriched sites, both `TD-6`-retained):
  - `pypost/core/qt/worker.py:158` (`ERROR`) — `RequestWorker unexpected error: %s execution_id=%s`
    (`exc_info=True`): unhandled exception escaping `RequestWorker.run()`.
  - `pypost/core/http_client.py:163` (`ERROR`) — `%s method=%s url=%r execution_id=%s`
    (`dot_path_segment_rejected` / `blank_path_segment_rejected`): template URL path-segment
    validation rejection.
- **WARNING** (3 enriched sites):
  - `pypost/ui/presenters/tabs_presenter_worker.py:187` (`WARNING`) —
    `script_output_ignored reason=invalid_error_type type=%s%s`: non-string script error payload
    dropped (uses `execution_id_suffix`).
  - `pypost/core/request_service.py:191` (`WARNING`) —
    `retryable_status method=%s url=%r status=%d attempt=%d max_retries=%d execution_id=%s`:
    retryable HTTP status code encountered before retry backoff.
  - `pypost/core/http_client.py:376` (`WARNING`) —
    `response_body_truncated method=%s url=%s max_bytes=%d execution_id=%s`: response payload
    exceeded `max_response_bytes` cap and was truncated.
- **NOTICE**: None — Python stdlib `logging` maps operational milestones to `INFO`.
- **INFO** (3 enriched sites):
  - `pypost/ui/presenters/tabs_presenter.py:831` (`INFO`) —
    `request_stop_requested method=%s url=%s execution_id=%s`: user triggered Stop for an
    in-flight tab worker.
  - `pypost/ui/presenters/tabs_presenter.py:843` (`INFO`) —
    `request_send_initiated method=%s url=%s request_id=%s execution_id=%s`: operation start
    minting a fresh 16-hex `execution_id`.
  - `pypost/ui/presenters/tabs_presenter_worker.py:112` (`INFO`) —
    `request_finished method=%s status_code=%s elapsed_time=%.3fs size=%s execution_id=%s`:
    request completed and delivered to UI tab.
- **DEBUG** (12 enriched sites):
  - `pypost/ui/presenters/tabs_presenter_worker.py:185` — `script_output`
  - `pypost/ui/presenters/tabs_presenter_worker.py:253` — `stale_worker_cleared`
  - `pypost/core/qt/worker.py:102` — `worker_stop_requested`
  - `pypost/core/qt/worker.py:112` — `worker_run_started`
  - `pypost/core/qt/worker.py:149` — `worker_run_completed`
  - `pypost/core/request_service.py:119` — `retry_policy_resolved`
  - `pypost/core/request_service.py:142` — `http_attempt`
  - `pypost/core/request_service.py:214` — `retry_backoff`
  - `pypost/core/request_service.py:288` — `history_masking_applied`
  - `pypost/core/request_service.py:299` — `history_entry_recorded`
  - `pypost/core/http_client.py:346` — `sse_stream_detected`
  - `pypost/core/http_client.py:387` — `request_complete`

**Log-level appropriateness:** Every event retains its exact pre-existing level (`PYPOST-1659` /
`TD-2` boundary respected). High-frequency internal steps (worker lifecycle, retry resolution,
attempts, backoff, history recording, SSE detection, completion metrics, stale cleanup, script
output) stay at `DEBUG`; user-initiated lifecycle milestones (`request_send_initiated`,
`request_stop_requested`, `request_finished`) stay at `INFO`; recoverable/degraded conditions
(`retryable_status`, `response_body_truncated`, `script_output_ignored`) stay at `WARNING`; and
genuine unhandled/validation errors (`RequestWorker unexpected error`, path-segment rejections)
stay at `ERROR`.

### Complete 20-Event In-Scope Catalog Audit

| # | Event / Shape | File & Live Line | Level | Target Format & `execution_id` Contract | PII / Secret Safety |
| ---: | --- | --- | --- | --- | --- |
| 1 | `request_stop_requested` | `pypost/ui/presenters/tabs_presenter.py:831` | `INFO` | `request_stop_requested method=%s url=%s execution_id=%s` (`execution_id_or_dash(stop_eid)`, `-` on unbound/mock worker) | Coerced via `coerce_execution_id`; no headers/tokens/bodies; opaque 16-hex ID |
| 2 | `request_send_initiated` | `pypost/ui/presenters/tabs_presenter.py:843` | `INFO` | `request_send_initiated method=%s url=%s request_id=%s execution_id=%s` (minted `new_execution_id()`) | Mints opaque 16-hex token; no headers/tokens/bodies |
| 3 | `request_finished` | `pypost/ui/presenters/tabs_presenter_worker.py:112` | `INFO` | `request_finished method=%s status_code=%s elapsed_time=%.3fs size=%s execution_id=%s` (signal arg → `tab.worker.execution_id` → `tab._execution_id` → context → `-`) | Scalar status/elapsed/size only; no response headers or body |
| 4 | `script_output` | `pypost/ui/presenters/tabs_presenter_worker.py:185` | `DEBUG` | `script_output tab_id=%s line=%s execution_id=%s` (signal arg → `tab._execution_id` → context → `-`) | Existing `DEBUG`-only line log untouched; adds opaque `execution_id` only (no headers/tokens/bodies/error dict) |
| 5 | `script_output_ignored` | `pypost/ui/presenters/tabs_presenter_worker.py:187` | `WARNING` | `script_output_ignored reason=invalid_error_type type=%s%s` (**exception:** `execution_id_suffix(resolved_eid)` — `" execution_id=<eid>"` when bound, `""` when unbound) | Logs `type(err).__name__` only; **never** logs `err` dict/secret payload (verified by unit test) |
| 6 | `stale_worker_cleared` | `pypost/ui/presenters/tabs_presenter_worker.py:253` | `DEBUG` | `stale_worker_cleared method=%s url=%s execution_id=%s` (`coerce_execution_id` on stale worker → `-` if absent/mock) | Guards `MagicMock` workers; logs prior send's opaque ID before new send mints |
| 7 | `worker_stop_requested` | `pypost/core/qt/worker.py:102` | `DEBUG` | `worker_stop_requested method=%s url=%s execution_id=%s` (`self.execution_id`) | Opaque 16-hex `self.execution_id`; no headers/tokens/bodies |
| 8 | `worker_run_started` | `pypost/core/qt/worker.py:112` | `DEBUG` | `worker_run_started method=%s url=%s request_id=%s execution_id=%s` (`self.execution_id` inside `execution_context`) | Opaque 16-hex `self.execution_id`; no headers/tokens/bodies |
| 9 | `worker_run_completed` | `pypost/core/qt/worker.py:149` | `DEBUG` | `worker_run_completed method=%s url=%s stopped=%s execution_id=%s` (`self.execution_id` inside `execution_context`) | Scalar `stopped` bool + opaque ID; no response body/headers |
| 10 | `RequestWorker unexpected error` (**TD-6 retained**) | `pypost/core/qt/worker.py:158` | `ERROR` | `RequestWorker unexpected error: %s execution_id=%s` (`exc_info=True`, `self.execution_id`) | Preserves allowlist prefix (`expected_log_allowlist.yaml:28`); appends opaque ID only |
| 11 | `retry_policy_resolved` | `pypost/core/request_service.py:119` | `DEBUG` | `retry_policy_resolved method=%s url=%r source=%s max_retries=%d execution_id=%s` (`execution_id_or_dash()`) | Scalar policy metadata + opaque ID; no headers/tokens/bodies |
| 12 | `http_attempt` | `pypost/core/request_service.py:142` | `DEBUG` | `http_attempt method=%s url=%r attempt=%d max_retries=%d execution_id=%s` (`execution_id_or_dash()`) | Scalar attempt counts + opaque ID; no headers/tokens/bodies |
| 13 | `retryable_status` | `pypost/core/request_service.py:191` | `WARNING` | `retryable_status method=%s url=%r status=%d attempt=%d max_retries=%d execution_id=%s` (`execution_id_or_dash()`) | Scalar HTTP status/counts + opaque ID; no response body/headers |
| 14 | `retry_backoff` | `pypost/core/request_service.py:214` | `DEBUG` | `retry_backoff method=%s url=%r attempt=%d wait_seconds=%.2f execution_id=%s` (`execution_id_or_dash()`) | Scalar attempt/wait + opaque ID; no headers/tokens/bodies |
| 15 | `history_masking_applied` | `pypost/core/request_service.py:288` | `DEBUG` | `history_masking_applied method=%s hidden_key_count=%d execution_id=%s` (`execution_id_or_dash()`) | Logs scalar `hidden_key_count` only — never hidden key names or secret values |
| 16 | `history_entry_recorded` | `pypost/core/request_service.py:299` | `DEBUG` | `history_entry_recorded method=%s url=%s status=%d response_time_ms=%.1f execution_id=%s` (`execution_id_or_dash()`) | Uses already-masked `HistoryEntry` metadata; no headers/bodies |
| 17 | `dot_path_segment_rejected` / `blank_path_segment_rejected` (**TD-6 retained**) | `pypost/core/http_client.py:163` | `ERROR` | `%s method=%s url=%r execution_id=%s` (`execution_id_or_dash()`) | Origin-only sanitized URL via `_template_error_log_url` (no `".."` or query secrets); preserves allowlist prefixes (`expected_log_allowlist.yaml:135,137`) |
| 18 | `sse_stream_detected` | `pypost/core/http_client.py:346` | `DEBUG` | `sse_stream_detected method=%s url=%s content_type=%s execution_id=%s` (`execution_id_or_dash()`) | Sanitized URL via `_error_log_url` (`PYPOST-1333`) + `Content-Type` header value only; no auth headers/body |
| 19 | `response_body_truncated` | `pypost/core/http_client.py:376` | `WARNING` | `response_body_truncated method=%s url=%s max_bytes=%d execution_id=%s` (`execution_id_or_dash()`) | Sanitized URL via `_error_log_url` (`PYPOST-1122`) + scalar byte cap; no body content |
| 20 | `request_complete` | `pypost/core/http_client.py:387` | `DEBUG` | `request_complete method=%s status=%d elapsed_ms=%.0f size=%d execution_id=%s` (`execution_id_or_dash()`) | Scalar `status`, `elapsed_ms`, `size` only; no URL, headers, or body |

### Log Structure

- **Structured logs**: yes — plain-text `<event_name> <key>=<value> ... execution_id=<value>`
  following `doc/dev/logging.md` (with the legacy `RequestWorker unexpected error: %s
  execution_id=%s` shape preserved for allowlist prefix compatibility).
- **Formatting discipline**: 100% lazy `%`-formatting across all 20 sites; zero f-strings in log
  calls; zero `print()` statements (`flake8` `T201` clean).
- **Includes context**: yes — single canonical key `execution_id` matching the observability audit
  `M-10` identifier pattern (`\b([a-z_]*_id|generation|pid)=`) with zero collision against
  existing `request_id` or `tab_id` fields.
- **Log levels**: `DEBUG`, `INFO`, `WARNING`, `ERROR` (unchanged from pre-existing sites).
- **Uniform key-value consistency (19 + 1 contract)**:
  - **19 sites** emit trailing `execution_id=%s`: `execution_id=<16-hex>` on bound sends and
    `execution_id=-` when `RequestService`, `HTTPClient`, or `TabsPresenterWorkerHandlers` are
    invoked directly outside an active context.
  - **1 characterization-sensitive exception (`script_output_ignored` at
    `tabs_presenter_worker.py:187`)**: uses `execution_id_suffix(resolved_eid)` per
    `10-requirements.md` (`AC-1`, `FR-5`, `FR-7`) and `doc/dev/logging.md:96` — emits
    `" execution_id=<eid>"` whenever an explicit `execution_id`, `tab._execution_id`, or active
    `execution_context` is present (verified in `test_script_output_ignored_emits_execution_id_when_bound`),
    and emits `""` on direct unbound calls so `tests/test_tabs_presenter.py:367-373` passes
    unchanged.
- **Cross-thread & context hygiene**:
  - `TabsPresenter._handle_send_request_locked` mints `new_execution_id()`, passes
    `execution_id=execution_id` into `RequestWorker`, stores `sender_tab._execution_id`, and
    captures `eid=execution_id` in `request_finished` and `script_output` Qt signal lambdas.
  - `RequestWorker.__init__` resolves `(execution_id or "").strip() or get_execution_id() or
    new_execution_id()`, and `RequestWorker.run()` wraps its full execution in
    `with execution_context(self.execution_id):`, guaranteeing `ContextVar` token reset in
    `finally` on both success and exception paths.
  - `coerce_execution_id` (`tabs_presenter_worker.py:23-28`) rejects non-`str` attributes (such as
    bare `MagicMock` workers in unit tests) and blank strings, preventing `<MagicMock ...>` or
    malformed `execution_id=` tokens in logs.

### PII and Secret-Safety Audit

Audited all 20 modified log call sites and their argument expressions:

1. **Opaque token only:** `new_execution_id()` generates `uuid.uuid4().hex[:16]` (64 bits of
   randomness, `^[0-9a-f]{16}$`). It carries zero user input, URLs, hostnames, credentials,
   headers, cookies, or tokens, and is safe at all log levels (`DEBUG`–`ERROR`).
2. **Zero headers, auth tokens, or request/response bodies logged:** none of the 20 sites log
   request headers, response headers (other than the existing `Content-Type` media type on
   `sse_stream_detected`), authorization tokens, cookies, request bodies, or response bodies.
   `request_finished` and `request_complete` log scalar byte lengths (`size`) only;
   `response_body_truncated` logs scalar `max_bytes` only.
3. **Script error payload safety:** `script_output_ignored` (`tabs_presenter_worker.py:187`) logs
   only `type(err).__name__` and the optional `execution_id_suffix`; the rejected `err` payload
   itself is never logged (asserted in `test_script_output_ignored_emits_execution_id_when_bound`
   against `{"secret": "must-not-be-forwarded"}`). `script_output` (`:185`) remains strictly
   `DEBUG`-only and adds only `execution_id=%s` without widening script output exposure to
   `INFO`/`WARNING`/`ERROR`.
4. **Preserved URL redaction and history masking:**
   - `http_client.py:163` continues using `self._template_error_log_url(url, variables)`
     (origin-only; test asserts `".."` never appears after `url=`).
   - `http_client.py:346` and `:376` continue using `self._error_log_url(url, variables)`
     (sanitized query/secrets per `PYPOST-1122` / `PYPOST-1333`).
   - `request_service.py:288` logs scalar `hidden_key_count` only (never secret keys/values);
     `:299` logs already-masked `HistoryEntry` metadata.
   - Existing template-URL fields on presenter/worker/service logs were not altered; URL
     redaction policy changes remain owned by `PYPOST-1666` (`TD-9`).
5. **No large data structures logged:** all added fields are scalar 16-char strings (or `"-"`).

### Test-Log Guardrails and Allowlist Alignment

- **`tests/expected_log_allowlist.yaml` untouched:** `baseline_error_count: 255` and
  `error_margin: 5` remain unchanged, with zero new allowlist rules required.
- **Prefix alignment on both in-scope `ERROR` events:**
  - `pypost.core.qt.worker` (`expected_log_allowlist.yaml:27-28`):
    `message_prefix: RequestWorker unexpected error` matches
    `"RequestWorker unexpected error: %s execution_id=%s"`.
  - `pypost.core.http_client` (`expected_log_allowlist.yaml:134-137`):
    `message_prefix: dot_path_segment_rejected` and `blank_path_segment_rejected` match
    `"%s method=%s url=%r execution_id=%s"`.
- **Zero new ERROR baseline drift:** in `tests/test_http_execution_id_propagation.py`, the 3
  intentional negative-path `ERROR` assertions (`dot_path_segment_rejected`,
  `blank_path_segment_rejected`, and `RequestWorker unexpected error`) capture records via
  `_capture_isolated_logs` (`propagate = False` with full state restoration in `finally`),
  producing **0 root-logger `ERROR` lines** (`--log-file-level=WARNING`: 0 `ERROR` lines, 4
  expected `WARNING` lines only) and passing `tests/test_verify_test_log_guardrails.py`.

### Explicit Scope Boundaries (`TD-12` + OTel + Adjacent Debt)

Verified via `git diff pypost/` that **all 17 excluded `TD-12` (`PYPOST-1669`) / pre-mint event
names (21 call sites)** remain strictly untouched (zero added `execution_id` fields, zero message
or level edits):

| # | Excluded Event Name | File & Live Line(s) | Level | Boundary Verification |
| ---: | --- | --- | --- | --- |
| 1 | `request_send_rejected` | `pypost/ui/presenters/tabs_presenter.py:824` | `INFO` | Untouched (pre-mint teardown gate) |
| 2 | `request_cancelled` | `pypost/ui/presenters/tabs_presenter_worker.py:147, 155` | `INFO` | Untouched (`TD-12` / `PYPOST-1669`) |
| 3 | `request_error` | `pypost/ui/presenters/tabs_presenter_worker.py:149, 162` | `ERROR` | Untouched (`TD-12` / `PYPOST-1669`) |
| 4 | `script_error` | `pypost/ui/presenters/tabs_presenter_worker.py:194` | `WARNING` | Untouched (`TD-12` / `PYPOST-1669`) |
| 5 | `worker_run_cancelled` | `pypost/core/qt/worker.py:141` | `DEBUG` | Message, args, and level untouched (re-indented +4 spaces only inside `with execution_context(self.execution_id):`) |
| 6 | `retryable_error` | `pypost/core/request_service.py:169` | `WARNING` | Untouched (`TD-12` / `PYPOST-1669`) |
| 7 | `retry_cancelled_during_backoff` | `pypost/core/request_service.py:225` | `DEBUG` | Untouched (`TD-12` / `PYPOST-1669`) |
| 8 | `retry_loop_invariant_failed` | `pypost/core/request_service.py:239` | `ERROR` | Untouched (`TD-12` / `PYPOST-1669`) |
| 9 | `history_record_failed` | `pypost/core/request_service.py:337` | `ERROR` | Untouched (`TD-12` / `PYPOST-1669`) |
| 10 | `retry_exhausted` | `pypost/core/request_service.py:348` | `WARNING` | Untouched (`TD-12` / `PYPOST-1669`) |
| 11 | `request_execution_failed` | `pypost/core/request_service.py:400` | `ERROR` | Untouched (`TD-12` / `PYPOST-1669`) |
| 12 | `yaml_to_json_conversion_failed` | `pypost/core/http_client.py:202` | `ERROR` | Untouched (`TD-12` / `PYPOST-1669`) |
| 13 | `template_integer_conversion_failed` | `pypost/core/http_client.py:271` | `ERROR` | Untouched (`TD-12` / `PYPOST-1669`) |
| 14 | `http_request_aborted_by_cancellation` | `pypost/core/http_client.py:284, 302, 320` | `DEBUG` | Untouched (`TD-12` / `PYPOST-1669`) |
| 15 | `http_request_timed_out` | `pypost/core/http_client.py:289` | `ERROR` | Untouched (`TD-12` / `PYPOST-1669`) |
| 16 | `http_connection_failed` | `pypost/core/http_client.py:307` | `ERROR` | Untouched (`TD-12` / `PYPOST-1669`) |
| 17 | `http_request_failed` | `pypost/core/http_client.py:325` | `ERROR` | Untouched (`TD-12` / `PYPOST-1669`) |

Additional strict exclusions verified:
- **Distributed tracing / OpenTelemetry spans:** zero OTel imports, spans, `traceparent` headers,
  or exporters added (`10-requirements.md` `NFR-6`).
- **Adjacent observability tickets:** zero changes to Prometheus metrics (`PYPOST-1665` / `TD-8`),
  log-level/event-name policy (`PYPOST-1659` / `TD-2`), or URL redaction (`PYPOST-1666` / `TD-9`).
- **Public protocols:** `pypost/core/execute_request_protocol.py` and
  `pypost/core/http_client_protocol.py` untouched (`AC-2`).
- **Developer documentation:** `doc/dev/logging.md` untouched in Step 6 (reserved for Step 8
  `td-70-dev-docs`).

## Metrics Implementation (if applicable)

### Performance Metrics

None added in `PYPOST-1743`:

- **Response time**: Existing `elapsed_time` / `elapsed_ms` log fields and existing
  `self._metrics` calls remain untouched; HTTP metric counter ownership belongs to `PYPOST-1665`
  (`TD-8`).
- **Throughput**: Existing `track_request_sent` / `track_response_received` calls remain untouched.
- **Error rate**: Existing `track_request_error` / `track_history_record_error` calls remain
  untouched.

### Business Metrics

- None — `execution_id` is a per-request high-cardinality correlation token and must **never** be
  attached as a Prometheus metric label (would cause unbounded time-series cardinality explosion).

### System Health Metrics

- **Resource usage**: N/A — `execution_id` adds a single 16-character `str` reference per
  `RequestTab` / `RequestWorker` and a bounded `ContextVar` token reset on worker exit.
- **Component status**: N/A — no new background threads, queues, or daemons introduced.

## Monitoring Integration

Integration with monitoring systems:

- [ ] Prometheus metrics — N/A for `PYPOST-1743` (existing HTTP metrics untouched; high-cardinality
  `execution_id` excluded from metric labels; metric ownership tracked in `PYPOST-1665` / `TD-8`).
- [ ] Grafana dashboards — N/A directly in `PYPOST-1743` (existing log queries can now filter a
  complete GUI HTTP send lifecycle by `execution_id=<16-hex>`).
- [ ] Alerting rules — N/A (`AlertManager` and exhaustion alerting unchanged).
- [x] Log aggregation / grep correlation — all 20 in-scope GUI HTTP send-chain events now emit
  parseable `execution_id=<16-hex>` (or `execution_id=-` when unbound; optional suffix on
  `script_output_ignored`) across all 5 components (`tabs_presenter`, `tabs_presenter_worker`,
  `core.qt.worker`, `core.request_service`, `core.http_client`).
- Distributed tracing / OpenTelemetry spans (`traceparent`, exporters) remain explicitly out of
  scope (`NFR-6`).

## Validation Results

Validation results:

- [x] All 20 in-scope log events audited for format, level, and `execution_id` consistency (19
  `execution_id=%s` + 1 `execution_id_suffix` on `script_output_ignored`).
- [x] PII and secret-safety audit passed (opaque 16-hex token; zero headers/tokens/bodies/error
  payloads leaked; existing URL sanitization and history masking preserved; `coerce_execution_id`
  guards `MagicMock` workers).
- [x] Logging works in error and cancellation scenarios (verified `RequestWorker unexpected error`,
  `dot_path_segment_rejected`, `blank_path_segment_rejected`, `request_stop_requested`, and
  `worker_stop_requested` in `tests/test_http_execution_id_propagation.py`).
- [x] Large data structures are not logged (scalar fields only).
- [x] `tests/expected_log_allowlist.yaml` untouched (`baseline_error_count: 255`, `error_margin: 5`)
  with zero root-logger `ERROR` drift (`test_verify_test_log_guardrails.py` passes).
- [x] All 17 excluded `TD-12` (`PYPOST-1669`) / pre-mint event names (21 call sites) and
  OpenTelemetry spans verified strictly excluded.
- [x] `make verify-ai-tasks` and `make lint` pass after creating this artifact.

## Notes

- **Zero code, test, allowlist, or `doc/dev/logging.md` modifications in Step 6:** the Step 4/5
  implementation satisfied all observability, PII-safety, allowlist, and boundary requirements on
  audit, so Step 6 required no production or test edits.
- **Downstream readiness:** `RequestWorker.run()` binds `execution_context(self.execution_id)` for
  the full worker execution and `RequestTab._execution_id` / `RequestWorker.execution_id` remain
  available for UI callbacks, so `PYPOST-1746` (`EID-4`, MCP tool calls sharing `RequestService` /
  `HTTPClient`) and `PYPOST-1669` (`TD-12`, enriching the 17 excluded failure/timeout/cancel
  events) can reuse this plumbing directly with zero refactoring.
- **Next steps:** Step 7 (`td-60-tech-debt` → `ai-tasks/PYPOST-1743/60-tech-debt.md`) and Step 8
  (`td-70-dev-docs` → update `doc/dev/logging.md` HTTP and History catalog rows).
