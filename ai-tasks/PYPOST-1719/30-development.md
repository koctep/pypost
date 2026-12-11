# PYPOST-1719: Development (Step 4)

Base: detached HEAD `c0ac2d63`. Design: `20-architecture.md` (followed as written).

## Changes

- `pypost/core/qt/websocket_transport.py`
  - `QtWebSocketTransport._on_ssl_errors` keeps its name, signature and `sslErrors` wiring. It now
    holds the `self._listener is not None` guard (read 1), the list comprehension over
    `_parse_ssl_error`, the `logger.warning(...)` call copied unchanged, and
    `self._listener.on_tls_errors(tuple(parsed_errors))` (read 2).
  - New private module-level code after the class, in call order: `_CertificateDetails`
    (`NamedTuple`), `_parse_ssl_error`, `_ssl_error_message`, `_ssl_error_code`,
    `_ssl_message_code`, `_certificate_details`, `_usable_certificate`,
    `_certificate_fingerprint`, `_certificate_expiry`.
  - New imports: `datetime.datetime`, `typing.Any`, `typing.NamedTuple`.
  - The two `try` / `except Exception: pass` blocks moved unchanged, each covering the same
    statements as before (digest chain + empty check + `SHA256:` build; `expiryDate()` +
    `hasattr(qdt, "toPython")` + `toPython()`). The `hasattr(cert, ...)` checks stay outside
    the blocks in `_certificate_details`. No new `try` was added.
  - New line numbers for PYPOST-1655: `except Exception` in `_certificate_fingerprint` at
    `websocket_transport.py:263` (was 124) and in `_certificate_expiry` at `:275` (was 131).
- `function-complexity-caps.toml`: `_on_ssl_errors` lowered from 19 / 6 to 2 / 1. Eight helper
  keys added, each with cap equal to its measured value and comments
  `# PYPOST-1719: extracted from _on_ssl_errors; measured <cc> / <nd> (base c0ac2d63).` and
  `# Target: PYPOST-1719.` No other key changed, and no cap went up.
- Test files: none edited. The two Step 3 files and all existing tests are unchanged.

## Measured complexity

`make complexity-report MODULE=pypost/core/qt/websocket_transport.py` (after):

| Function | LOC | CC | ND | Before (CC / ND) |
| --- | --- | --- | --- | --- |
| `QtWebSocketTransport._on_ssl_errors` | 9 | 2 | 1 | 19 / 6 |
| `_parse_ssl_error` | 15 | 2 | 1 | — |
| `_ssl_error_message` | 3 | 1 | 0 | — |
| `_ssl_error_code` | 6 | 2 | 1 | — |
| `_ssl_message_code` | 9 | 5 | 1 | — |
| `_certificate_details` | 18 | 6 | 1 | — |
| `_usable_certificate` | 6 | 3 | 1 | — |
| `_certificate_fingerprint` | 10 | 3 | 2 | — |
| `_certificate_expiry` | 10 | 3 | 2 | — |

All measured values equal the architecture estimates. Other functions in the module did not
change (max `CC 5`, `ND 2`).

## Gate results

- `make test PYTEST_ARGS="tests/test_websocket_ssl_errors_characterization.py"` → 50 passed.
- `tests/test_websocket_transport_complexity.py` → 3 passed (was 3 failed at Step 3).
- `tests/test_websocket_tls_policy.py` → 19 passed.
- All 12 test files that mention `websocket_transport` / `_on_ssl_errors` (including
  `test_check_function_complexity.py` and the websocket repro, session and stream suites) →
  12 / 12 files passed.
- `make check-complexity` → 32 entries checked, 0 violations.
- `make lint` → OK (flake8, test lint, Markdown lint, link check).
- `make typecheck` → mypy baseline OK (175 known errors, none new; this module has no
  baseline entry).
- `make check-baseline-metrics` → OK.
- `make verify-ai-tasks` → OK.
