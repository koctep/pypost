# PYPOST-1719: Decompose `QtWebSocketTransport._on_ssl_errors` into TLS error parsing helpers

## Research

- Input: `ai-tasks/PYPOST-1719/10-requirements.md` (FR-1..FR-10, NFR-1..NFR-5, AC-1..AC-6),
  approved at Step 1. Every invariant there is binding for this design.
- Code read at detached HEAD `c0ac2d63`: `pypost/core/qt/websocket_transport.py` (228 LOC), slot
  `_on_ssl_errors` at lines 88-150; `TlsCertificateError`
  (`pypost/core/websocket_security_policy.py:26`, frozen dataclass, `expiry_date:
  Optional[datetime]`).
- Baseline `make complexity-report MODULE=pypost/core/qt/websocket_transport.py`:
  `_on_ssl_errors` 63 / 19 / 6 (LOC / CC / ND); every other function `CC <= 5`, `ND <= 2`.
- Registry at HEAD (`function-complexity-caps.toml`): only
  `...::QtWebSocketTransport._on_ssl_errors` 19 / 6 (`Target: PYPOST-1719`) for this module.
- Gate rules (`doc/dev/function_complexity_gate.md`): lambda bodies count toward the enclosing
  `def`; the three `getattr(..., lambda: ...)` defaults have no branches, so they add `0` and move
  with their helpers unchanged. `try` adds nothing to `CC`, each `except` adds `1`; `try` adds a
  nesting level; comprehensions add no depth.
- Gates: `mypy-baseline.json` has no entry for this module (scope includes `pypost/core`), so
  every helper must type-check clean; mypy's `hasattr` narrowing keeps `e.error()` on an
  `object` parameter valid, as today. `scripts/audit_baseline_metrics.py` `FILE_CAPS` has no
  entry for the module.
- Tests: `qapp` fixture (`tests/conftest.py:30`) and the existing slot test
  (`tests/test_websocket_tls_policy.py:703`) build a real `QtWebSocketTransport` and call
  `_on_ssl_errors` directly; precedent for the red gate test:
  `tests/test_variable_resolver_complexity.py` (PYPOST-1718).
- Qt fact used only in the Risks note: `QSslCertificate.digest()` defaults to
  `QCryptographicHash.Md5`, so the `SHA256:` label is already inaccurate (preserved; Step 7).
- Patterns: Extract Function, Introduce Parameter Object (Fowler, *Refactoring*);
  characterization tests before a legacy refactor (Feathers). No further external research is
  needed; the measuring tool is in-repo.

## Implementation Plan

1. **Step 3** — add the characterization suite (green on `c0ac2d63`) and the red complexity test
   (§ Failing Repro). No production edit.
2. **Step 4** — re-check `git log` on the module and `function-complexity-caps.toml`; run
   `make complexity-report MODULE=pypost/core/qt/websocket_transport.py` (before); extract the
   helpers of § Architecture one at a time (certificate helpers first, then classification, then
   `_parse_ssl_error`), running the characterization suite after each; report again (after);
   update the registry (§ Registry diff plan); record the new lines of the two broad catches for
   PYPOST-1655 and the measured helper list in the roadmap (AC-1, AC-6); run
   `make check-complexity`, `make lint`, `make typecheck`, `make check-baseline-metrics`,
   `make test`.
3. Steps 5-8 as usual. Step 7 records the `SHA256:` / MD5 label mismatch as a candidate issue.

**Mandatory — Failing Repro (next Step 3):** behaviour-preserving refactor, but not `N/A`:
production code changes and AC-1 is checkable. `td-25` needs a red test and forbids `xfail` /
`skip`, so Step 3 delivers two files (as PYPOST-1718):

- **Characterization suite (green)** — `tests/test_websocket_ssl_errors_characterization.py`
  (new file, so the 4 covering files stay unchanged per AC-2). It must PASS on `c0ac2d63`
  (FR-10) and pass unchanged after Step 4. Cases in § Test plan. It drives only the slot
  (helpers do not exist yet) through a real `QtWebSocketTransport` built under `qapp`, with
  plain duck-typed fakes (no live TLS server, NFR-4).
- **Red element** — `tests/test_websocket_transport_complexity.py`. Loads
  `scripts/check_function_complexity.py` in-process (`importlib`, same as the PYPOST-1718 test)
  and asserts:
  1. every function measured in the live module has `cc < 15` and `nd <= 3`;
  2. the registry entry `...::QtWebSocketTransport._on_ssl_errors` has `cc < 15`, `nd <= 3`;
  3. every measured qualname not in the 17-name baseline set at `c0ac2d63` (listed in the test)
     has a registry key, at least one such qualname exists, and each measured value is `<=` its
     cap.

  It fails now for the intended reason (`_on_ssl_errors` measures and is capped at 19 / 6; no
  helper exists) and passes after Step 4. Module-level `pytestmark = pytest.mark.timeout(30)`.

Sequencing: research (this step) → characterization green + gate test red (Step 3) → helpers and
registry (Step 4) until both are green and the characterization file is unchanged.

## Architecture

### Module diagram

```mermaid
flowchart TD
    S["QtWebSocketTransport._on_ssl_errors (guard, log, forward)"]
    S --> P["_parse_ssl_error (passthrough or convert one error)"]
    P --> M["_ssl_error_message"]
    P --> C["_ssl_error_code"]
    C --> H["_ssl_message_code (3 heuristics + default)"]
    P --> D["_certificate_details -> _CertificateDetails"]
    D --> U["_usable_certificate (None / isNull() is False guard)"]
    D --> F["_certificate_fingerprint (broad catch 1)"]
    D --> E["_certificate_expiry (broad catch 2)"]
    P --> T["TlsCertificateError (unchanged)"]
```

### Placement: module-level functions, not methods

All new names are private, module-level, defined after the `QtWebSocketTransport` class (end of
module, in call order), so they follow the slot (FR-1). Justification:

- None of them reads `self`; the only instance state the slot uses is `_listener`, which stays
  in the slot (double read, FR-4).
- Pure functions keep TLS parsing apart from the Qt adapter (NFR-4) and can be unit-tested later
  without a `QWebSocket`; qualnames stay short (`_parse_ssl_error`, not
  `QtWebSocketTransport._parse_ssl_error`).
- Names are resolved at call time, so defining them after the class is valid.
- Private `@staticmethod`s would work too, but add class surface for no state; rejected.

New imports: `datetime.datetime` (annotations), `typing.Any`, `typing.NamedTuple`. No new
`isinstance` on Qt types (FR-1); `PySide6` imports unchanged.

### Data carrier

```python
class _CertificateDetails(NamedTuple):
    """Certificate fields of one TLS error; defaults mean no usable certificate (FR-6)."""

    subject: Any = ""         # stored as returned by subjectDisplayName(), no str()
    issuer: Any = ""          # stored as returned by issuerDisplayName(), no str()
    fingerprint: str = ""
    expiry_date: Optional[datetime] = None
```

A `NamedTuple` defines no `def`, so it adds nothing to the gate.

### Helpers

Line numbers refer to `websocket_transport.py` at `c0ac2d63`. CC / ND are estimates under the
gate rules; Step 4 measures them.

| Helper (signature) | Responsibility | Original lines | Est. CC / ND |
| --- | --- | --- | --- |
| `QtWebSocketTransport._on_ssl_errors(self, errors: list[object]) -> None` | Unchanged name, signature, `sslErrors` connection. Keeps `if self._listener is not None:`; `parsed_errors: list[TlsCertificateError] = [_parse_ssl_error(e) for e in errors]`; the `logger.warning(...)` call verbatim; `self._listener.on_tls_errors(tuple(parsed_errors))` (second `_listener` read) | 88-91, 145-150 | 2 / 1 |
| `_parse_ssl_error(e: object) -> TlsCertificateError` | Conversion of one error: `if isinstance(e, TlsCertificateError): return e` (identity, no other reads); else message, code, details in that order, then the `TlsCertificateError(...)` build with the same keyword arguments | 92-94, 134-143 | 2 / 1 |
| `_ssl_error_message(e: object) -> str` | `return str(getattr(e, "errorString", lambda: str(e))())` verbatim | 96 | 1 / 0 |
| `_ssl_error_code(e: object, message: str) -> str` | `if hasattr(e, "error"):` `err_enum = e.error()` (once); `return getattr(err_enum, "name", str(err_enum)).lower()` (`str(err_enum)` always evaluated); else `return _ssl_message_code(message)` — heuristics skipped when `error` exists | 97-100 | 2 / 1 |
| `_ssl_message_code(message: str) -> str` | First match wins, same expressions and order: `"self-signed" in message.lower()` → `self_signed`; `"host" in message.lower() and "match" in message.lower()` → `host_mismatch`; `"expired" in message.lower()` → `expired`; else `ssl_error`. `lower()` per test kept, no caching | 101-106 | 5 / 1 |
| `_certificate_details(e: object) -> _CertificateDetails` | `cert = _usable_certificate(e)`; `None` → `_CertificateDetails()`; else subject, issuer (each behind its `hasattr`, stored as returned), `if hasattr(cert, "digest")` → `_certificate_fingerprint(cert)`, `if hasattr(cert, "expiryDate")` → `_certificate_expiry(cert)`, in that order; `hasattr` checks stay outside both `try` blocks | 108-119, 126 | 6 / 1 |
| `_usable_certificate(e: object) -> Any` | `cert = getattr(e, "certificate", lambda: None)()`; `if cert is not None and getattr(cert, "isNull", lambda: True)() is False: return cert`; `return None`. Identity test and single `isNull()` call kept | 113-114 | 3 / 1 |
| `_certificate_fingerprint(cert: Any) -> str` | `fingerprint = ""`; the original `try` block verbatim (digest chain incl. `decode("utf-8")`, `if digest_hex:`, `f"SHA256:{digest_hex}"`) with `except Exception: pass`; `return fingerprint` | 110, 120-125 | 3 / 2 |
| `_certificate_expiry(cert: Any) -> Optional[datetime]` | `expiry_date = None`; the original `try` block verbatim (`qdt = cert.expiryDate()`, `if hasattr(qdt, "toPython"):`, `expiry_date = qdt.toPython()`) with `except Exception: pass`; `return expiry_date` | 111, 127-132 | 3 / 2 |

Totals: slot `CC 19 → ~2`, `ND 6 → 1`; every helper `CC <= 6`, `ND <= 2`
(limits `< 15`, `<= 3`).

### Data flow

```python
def _on_ssl_errors(self, errors: list[object]) -> None:
    if self._listener is not None:                                   # read 1 (FR-4)
        parsed_errors: list[TlsCertificateError] = [_parse_ssl_error(e) for e in errors]
        logger.warning(                                              # verbatim (FR-7)
            "websocket_transport_ssl_errors_encountered count=%d errors=%s",
            len(parsed_errors),
            [e.message for e in parsed_errors],
        )
        self._listener.on_tls_errors(tuple(parsed_errors))          # read 2 (FR-8)


def _parse_ssl_error(e: object) -> TlsCertificateError:
    if isinstance(e, TlsCertificateError):
        return e
    msg = _ssl_error_message(e)
    code = _ssl_error_code(e, msg)
    details = _certificate_details(e)
    return TlsCertificateError(
        error_code=code,
        message=msg,
        certificate_subject=details.subject,
        certificate_issuer=details.issuer,
        certificate_fingerprint=details.fingerprint,
        expiry_date=details.expiry_date,
    )
```

The comprehension keeps input order and stops at the first raising error, like the loop; the
exception propagates before the log and the forward, as today.

### Invariants preserved

| Invariant | How it is kept |
| --- | --- |
| No listener → no reads, no log, no raise (FR-4) | Guard stays first in the slot; nothing touches `errors` outside it |
| Listener read twice (FR-4) | Guard and forward both read `self._listener`; no local copy |
| Passthrough identity (FR-5) | `_parse_ssl_error` returns `e` before any other helper runs |
| Read order and count (NFR-1) | `errorString` → `error()` → `certificate()` → `isNull()` → subject → issuer → digest chain → expiry chain; each called once, same as the original statement order |
| `error()` precedence, `str(err)` always run (FR-5) | `_ssl_error_code` keeps the `hasattr` branch first and the `getattr(..., str(err_enum))` expression verbatim |
| Heuristic order and default (FR-5) | `_ssl_message_code` keeps the `if/elif` order as early returns; same substrings, same `lower()` calls |
| `isNull() is False` (FR-6) | `_usable_certificate` keeps the guard expression verbatim |
| Broad catches (FR-6, PYPOST-1655) | Each `try` / `except Exception: pass` moves verbatim and alone into its helper; extents identical (digest chain + empty check + `SHA256:` build; `expiryDate()` + `hasattr(qdt, "toPython")` + `toPython()`); `hasattr(cert, ...)` checks stay outside in `_certificate_details`; no new `try` anywhere |
| Digest failure does not skip expiry (FR-6) | Separate helpers, both called by `_certificate_details` |
| Propagating exceptions (FR-6) | `errorString`, `error`, `certificate`, `isNull`, subject, issuer calls stay outside any `try` |
| Log (FR-7, NFR-5) | Single call, verbatim, in the slot after conversion and before the forward; fires for `[]`; `funcName` stays `_on_ssl_errors`; messages only |
| Forward (FR-8) | One `on_tls_errors(tuple(parsed_errors))` call; return value ignored; slot returns `None` |
| Public contract (AC-3) | Class API, signal wiring, log event names unchanged; helpers private |

### Registry diff plan (`function-complexity-caps.toml`)

Only this child's keys change (the file is shared with sibling children). Values are estimates;
Step 4 writes the **measured** values.

- Lower `...::QtWebSocketTransport._on_ssl_errors` from `19 / 6` to the measured value
  (est. 2 / 1); comment `# PYPOST-1719: lowered 19 / 6 -> <cc> / <nd> after TLS parsing helper
  split (base c0ac2d63).` Keep `Target: PYPOST-1719`.
- Add one entry per helper (path `pypost/core/qt/websocket_transport.py`): `_parse_ssl_error`,
  `_ssl_error_message`, `_ssl_error_code`, `_ssl_message_code`, `_certificate_details`,
  `_usable_certificate`, `_certificate_fingerprint`, `_certificate_expiry`; comment
  `# PYPOST-1719: extracted from _on_ssl_errors; measured <cc> / <nd> (base c0ac2d63).` plus
  `# Target: PYPOST-1719.` (owner comment per the gate doc). Step 8 sets the owner-table row in
  `doc/dev/function_complexity_gate.md` to "Done: `_on_ssl_errors` <cc> / <nd>".
- No other key of the module is added (other methods are `CC <= 5` and unregistered).

### Test plan

Step 3 file `tests/test_websocket_ssl_errors_characterization.py`. Module-level
`pytestmark = pytest.mark.timeout(30)`; no waits, no I/O. Fixture `transport` builds
`QtWebSocketTransport()` under `qapp` and calls `abort()` at teardown. Fakes are plain classes
whose methods append to a shared `calls` list (to assert order and count) and can be configured
to return or raise; missing attributes are modelled by omitting the method. A recording listener
stores each `on_tls_errors` argument and the number of `caplog` records at call time. Log cases
use `caplog.at_level(logging.WARNING, logger="pypost.core.qt.websocket_transport")` and assert
the exact message (`do-testing` caplog contract).

| ID | Case | Asserts | FR |
| --- | --- | --- | --- |
| CH-1 | `TlsCertificateError` subclass whose `errorString` / `error` / `certificate` raise if called | forwarded object `is` the input; none of the three called | FR-5 |
| CH-2 | `errorString()` returns a non-`str` object; error without `errorString` | message is `str(...)` of the result; fallback `str(e)` | FR-5 |
| CH-3 | `error()` returns enum with `name="SelfSignedCertificate"`; enum without `name` (`__str__` → `"CODE_X"`) | codes `selfsignedcertificate`, `code_x`; `error()` called once | FR-5 |
| CH-4 | `error()` enum name `HostNameMismatch`, message contains `expired` / `self-signed` | code from enum; heuristics skipped | FR-5 |
| CH-5 | Enum with `name` whose `__str__` raises | exception propagates; no log; no forward | FR-5 |
| CH-6 | Parametrized messages without `error`: `Self-Signed`, `host ... match`, `match ... host`, `has Expired`, `self-signed + expired`, `host match expired`, `host only`, `other`, `self-signed host mismatch` | `self_signed`, `host_mismatch` ×2, `expired`, `self_signed`, `host_mismatch`, `ssl_error` ×2, `self_signed` (pins self-signed before host) | FR-5 |
| CH-7 | No `certificate`; `certificate()` → `None`; cert without `isNull`; `isNull()` → `True`, `0`, `None` | defaults `""`, `""`, `""`, `None`; no detail method called; `isNull` called once when present | FR-6 |
| CH-8 | `isNull()` → `False`, all detail methods present; subject / issuer return non-`str` sentinels | subject / issuer are the sentinels (identity); fingerprint `SHA256:<hex>`; expiry is `toPython()` result (identity, any type) | FR-6 |
| CH-9 | Non-null cert without `subjectDisplayName` / `issuerDisplayName` / `digest` / `expiryDate` (each alone) | the missing field keeps its default; others filled | FR-6 |
| CH-10 | Digest: empty hex; `digest()` raises; `toHex()` raises; invalid UTF-8 bytes | fingerprint `""`; expiry still filled; no exception, no extra log record | FR-6 |
| CH-11 | Expiry: `qdt` without `toPython`; `expiryDate()` raises; `toPython()` raises; `qdt` whose `toPython` attribute access raises `RuntimeError` (check is inside the `try`) | expiry `None`; fingerprint still filled; no exception | FR-6 |
| CH-12 | Full fake, recording calls | order `errorString, error, certificate, isNull, subjectDisplayName, issuerDisplayName, digest, toHex, data, expiryDate, toPython`, each once (and without `error`: same minus `error`) | FR-6, NFR-1 |
| CH-13 | Parametrized raise from `errorString`, `error`, `certificate`, `isNull`, `subjectDisplayName`, `issuerDisplayName`; cert whose `digest` / `expiryDate` attribute access raises `RuntimeError` (the `hasattr` checks are outside the `try`) | exception propagates; no log; listener not called | FR-6 |
| CH-14 | Mixed list `[raw1, tls, raw2]`; and `[]` | one WARNING with exact message `count=3 errors=[...]` / `count=0 errors=[]`; `funcName == "_on_ssl_errors"`; logged before the forward; forward called once with a `tuple` in input order / `()`; no subject / issuer / fingerprint text in the message; slot returns `None` though the listener returns a value | FR-7, FR-8, NFR-5 |
| CH-15 | No listener, input `[recorder, None, 1]` where `recorder.__getattribute__` records every access | no access recorded; no log record; no exception; returns `None` | FR-4 |
| CH-16 | Test subclass making `_listener` a counting property (with setter) | exactly 2 reads per call with a listener; 1 read without | FR-4 |

Red element: § Failing Repro, `tests/test_websocket_transport_complexity.py`. Existing suites run
unchanged in Step 4: the 4 covering files and `tests/test_check_function_complexity.py` (frozen
fixture, unaffected).

### Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Classification precedence drifts | `hasattr(e, "error")` branch first in `_ssl_error_code`; CH-4 pins it |
| `isNull() is False` simplified to `not ...` | Guard moved verbatim; CH-7 covers `0` / `None` / missing |
| `try` extent changes (PYPOST-1655 overlap) | Each block moved verbatim into its own helper; `hasattr` outside; CH-10 / CH-11 pin each failure point; new lines recorded for PYPOST-1655 |
| Extra `try` hides today's propagation | No new `try`; CH-13 pins propagation for the 6 uncaught calls |
| Log drift (moved, duplicated, after forward) | Log stays verbatim in the slot; CH-14 pins message, `funcName`, order, empty list |
| Listener cached in a local | Slot reads `self._listener` twice; CH-16 counts reads |
| `str(err_enum)` dropped as "dead" | Expression kept verbatim; CH-5 pins it |
| mypy errors on duck-typed calls | `object` parameters rely on `hasattr` narrowing (as today); cert typed `Any`; `make typecheck` in Step 4 |
| Registry collisions with siblings | Touch only the PYPOST-1719 key plus new helper keys; re-check `git log` before Step 4 |

### Alternatives considered

- **Private methods / staticmethods on the class** — no `self` state is used; adds class surface
  and longer qualnames. Rejected.
- **One `_ssl_error_code` with heuristics inline** — `CC 6`, also within limits, but merges the
  enum path and the heuristics the requirements ask to keep apart. Rejected.
- **`hasattr` checks inside the catch helpers** — `ND 3` (at the cap) and less clear about the
  `try` extent; keeping them in `_certificate_details` leaves each catch helper as exactly the
  original `try` block. Rejected.
- **Caching `message.lower()`** — saves calls but changes the call count on the message object;
  not needed for `CC`. Rejected.
- **Plain 4-tuple instead of `_CertificateDetails`** — positional fields are easy to swap.
  Rejected.

## Q&A

- **Q:** Why is Step 3 not `N/A`? **A:** Production code changes and AC-1 is checkable; `td-25`
  forbids `xfail` / `skip`, so the red part is the complexity assertion, while the
  characterization suite stays green (FR-10).
- **Q:** Why a new characterization file instead of extending `test_websocket_tls_policy.py`?
  **A:** AC-2 requires the 4 covering files to pass unchanged; a dedicated file also keeps the
  TLS parsing cases together.
- **Q:** Why not test the helpers directly? **A:** They do not exist before Step 4, and FR-10
  requires the suite to pass on the original code; the slot is the stable entry point.
- **Q:** Does the gate calibration test break? **A:** No; it measures the frozen fixture
  `tests/fixtures/complexity/websocket_transport_on_ssl_errors.py.txt`, which is out of scope.
