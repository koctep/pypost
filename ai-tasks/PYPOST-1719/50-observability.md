# PYPOST-1719: Observability Implementation

## Decision

No observability change. PYPOST-1719 is a behaviour-preserving refactor. The requirement is that
the one WARNING in `QtWebSocketTransport._on_ssl_errors` stays verbatim and runs before the
forward, and that no new logging is added. Both hold, so this step changes no code. No metrics are
added: the module never called the metrics tracker, and `ai-tasks/PYPOST-1672/50-observability.md`
§ PYPOST-1719 lists 1 log call and 0 metric calls for this span.

## Logging Implementation

### Added Logs

None. The 8 new helpers (`_parse_ssl_error`, `_ssl_error_message`, `_ssl_error_code`,
`_ssl_message_code`, `_certificate_details`, `_usable_certificate`, `_certificate_fingerprint`,
`_certificate_expiry`) and `_CertificateDetails` contain no `logger.*`, `logging.*`, or `print(`
calls. The module has 8 `logger.*` calls before (`c0ac2d63`) and after: 2 WARNING and 6 DEBUG.
The module has no `print(` calls before or after.

### Signals Inventory

Location is `pypost/core/qt/websocket_transport.py`, new line (old line at `c0ac2d63`).

| Site | Level | Fields | Pinned by | Unchanged evidence |
| ---- | ----- | ------ | --------- | ------------------ |
| `websocket_transport_ssl_errors_encountered`, `_on_ssl_errors` :92 (:145) | WARNING | `count`, `errors` (the `message` list only) | `test_ch14_mixed_list_logs_once_then_forwards_in_order` (exact message, level, `funcName == "_on_ssl_errors"`, one record, logged before `on_tls_errors`); `test_ch14_empty_list_still_logs_and_forwards` (exact message, one record, logged before `on_tls_errors`); `test_websocket_tls_policy.py::test_websocket_transport_observability_logging` (`count=1`) | `diff` of old :145-150 against new :92-97 is empty (same text and indentation); same module `logger` (`getLogger(__name__)`, :24) |

Position: the call is still in the slot, inside `if self._listener is not None:`. It runs after
every error is parsed (now `[_parse_ssl_error(e) for e in errors]`, :91) and before
`self._listener.on_tls_errors(tuple(parsed_errors))` (:98). CH-14 records the log count at
forward time (`records_at_call == [1]`). The no-listener path still logs nothing (CH-15,
`_own_records(caplog) == []`).

### Silent Broad Catches (for PYPOST-1655)

Both `except Exception: pass` blocks moved unchanged and stay silent. PYPOST-1655 owns narrowing
or logging them.

| Catch | Old line | New line | Function |
| ----- | -------- | -------- | -------- |
| digest / fingerprint | :124 | :263 | `_certificate_fingerprint` |
| expiry date | :131 | :275 | `_certificate_expiry` |

CH-10 and CH-11 (`test_ch10_digest_failures_swallowed_and_expiry_still_filled`,
`test_ch11_expiry_failures_swallowed_and_fingerprint_still_filled`) assert exactly 1 record, the
slot's WARNING, so no extra record comes from either catch. The third broad catch in the module,
in `close` (old :217, new :164), is outside this task and unchanged.

### Log Structure

- Structured logs: yes (`event_name key=value` format string with `%`-style lazy args)
- Includes context: yes (error count and error message strings)
- Log levels: WARNING (unchanged)

### Sensitive Data

The log contains only `len(parsed_errors)` and `[e.message for e in parsed_errors]`, as before.
Certificate subject, issuer, fingerprint, and expiry are never logged. They go only into
`TlsCertificateError` for the listener. CH-14 checks that `secret-subject`, `secret-issuer`,
`deadbeef`, and `SHA256` do not appear in the message.

## Metrics Implementation (if applicable)

N/A. There were no metric calls before and none after.

## Monitoring Integration

- [ ] Prometheus metrics (N/A)
- [ ] Grafana dashboards (N/A)
- [ ] Alerting rules (N/A)
- [ ] Log aggregation (N/A: the event name and format did not change, so existing log queries
  still work)

## Validation Results

- [x] Logs are correctly formatted (exact message asserted by CH-14)
- [x] Metrics are collected correctly (N/A, no metrics)
- [x] Logging works in error scenarios (mixed list, empty list, swallowed digest and expiry
  failures: CH-10, CH-11, CH-14)
- [x] Large data structures are not logged (count and message strings only)
- [x] Metrics are available for monitoring (N/A)
- [x] `make test` on `tests/test_websocket_ssl_errors_characterization.py` and
  `tests/test_websocket_tls_policy.py`: 2 / 2 files passed

## Notes

Pre-existing behaviour, not changed and outside scope:

- `errors=` logs each `errorString()` text as-is, with no truncation. The text comes from Qt,
  not from certificate fields. Not changed here.
- The empty-list path still logs `count=0 errors=[]` at WARNING (CH-14 pins it).
