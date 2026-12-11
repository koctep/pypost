# PYPOST-1719: Step 3 — Failing Repro

Base: detached HEAD `c0ac2d63`. No production code (`pypost/`) or
`function-complexity-caps.toml` edits.

## Files

- `tests/test_websocket_ssl_errors_characterization.py` — CH-1..CH-16 (50 items), green on
  `c0ac2d63`; must pass unchanged after Step 4.
- `tests/test_websocket_transport_complexity.py` — red AC-1 gate (3 items).

Both: module `pytestmark = pytest.mark.timeout(30)`; no waits, no I/O. Error-path cases assert
the logger's records via `caplog.at_level(..., logger="pypost.core.qt.websocket_transport")`
(C1 / C3 / C5); the slot emits WARNING only, so no allowlist entry is needed.

## Commands and results

- `td-log run test --task PYPOST-1719 -- make test
  PYTEST_ARGS="tests/test_websocket_ssl_errors_characterization.py"` → `50 passed`.
- `td-log run test --task PYPOST-1719 -- make test
  PYTEST_ARGS="tests/test_websocket_transport_complexity.py"` → `3 failed` (below).
- `make lint` → OK; `make verify-ai-tasks` → OK.

Red output (intended reason only: `_on_ssl_errors` measures and is capped at 19 / 6; no helper
extracted yet):

```text
test_live_module_functions_within_epic_caps: functions over the PYPOST-1648 caps:
  QtWebSocketTransport._on_ssl_errors: CC 19 (need < 15), ND 6 (need <= 3)
test_registry_lowers_slot_cap: QtWebSocketTransport._on_ssl_errors: registry cap still 19 / 6
test_registry_registers_extracted_helpers_within_caps: registry not updated for PYPOST-1719:
  no helper extracted from QtWebSocketTransport._on_ssl_errors (measures (19, 6))
```

The third test checks each new (non-baseline) qualname for a registry key and measured
`<=` cap once helpers exist; per `20-architecture.md` § Failing Repro item 3 it also requires at
least one helper, so it is red today for the same root cause.

## Discrimination (mutation each case catches)

Reasoned by the executor; then executed by the Step 3 reviewer: 20 single mutations of
`pypost/core/qt/websocket_transport.py` (restored byte-identical), all killed, none surviving.

- **CH-1**: Passthrough rebuilt / copied, or any reader called before the `isinstance` return.
- **CH-2**: `str()` dropped around `errorString()`; fallback changed from `str(e)`.
- **CH-3**: `.lower()` dropped; `name` / `str()` fallback swapped; `error()` called twice.
- **CH-4**: Heuristics evaluated before or instead of `error()`.
- **CH-5**: `str(err_enum)` made lazy (e.g. `name` fetched first, `str` only as fallback); a new
  `try` around the code read; log or forward before conversion.
- **CH-6**: Heuristic order changed (self-signed vs host vs expired); `and` → `or`; case folding
  dropped; default changed.
- **CH-7**: `is False` relaxed to falsy (`0`, `None` would pass); `isNull` default flipped; `isNull`
  called twice; detail read without the guard.
- **CH-8**: `str()` added to subject / issuer; `SHA256:` prefix or digest chain changed;
  `toPython()` result converted.
- **CH-9**: A `hasattr` guard removed (would raise) or a missing field defaulting to something else.
- **CH-10**: Digest `try` narrowed (e.g. `decode` or `toHex` outside it); empty-hex check dropped
  (`"SHA256:"`); digest failure skipping expiry; a log added in the catch.
- **CH-11**: `hasattr(qdt, "toPython")` moved outside the `try` (RuntimeError would escape); expiry
  `try` narrowed; expiry failure clearing fingerprint.
- **CH-12**: Any reorder or repeat of the 11 reads (e.g. certificate details before `error()`).
- **CH-13**: Any of the six unguarded reads, or the `hasattr(cert, "digest"/"expiryDate")` checks,
  moved inside a `try` (swallowing); log or forward emitted before failure.
- **CH-14**: Log moved after forward, split per error, level / text / `funcName` changed (e.g. log
  moved into a helper), certificate details added to the message; list forwarded instead of `tuple`;
  order changed; empty list skipping log / forward; listener return value propagated.
- **CH-15**: Guard moved below any read of `errors` (`isinstance` on `_AccessRecorder` reads
  `__class__`); log on no-listener.
- **CH-16**: `_listener` cached in a local (1 read) or read again (3 reads); guard dropped
  (no-listener read count).
