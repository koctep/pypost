# PYPOST-1719: Decompose `QtWebSocketTransport._on_ssl_errors` into TLS error parsing helpers

## Goals

Epic [PYPOST-1648](https://pypost.atlassian.net/browse/PYPOST-1648) (audit PYPOST-1616 finding
`F-P1-003`, P1 — High) requires every product function to stay below `CC 15` and at `ND <= 3`.
`QtWebSocketTransport._on_ssl_errors` (`pypost/core/qt/websocket_transport.py:88`, 63 LOC,
`CC 19`, `ND 6`) is hotspot row 6. It turns raw TLS errors from the socket into the certificate
diagnostics a user sees when a WebSocket server presents a bad certificate (self-signed, host
mismatch, expired). Its depth makes this security-relevant path hard to review and change.

Business value: maintainers can change one part of TLS error parsing (classification, certificate
details) without reading the whole slot, while users and the session controller receive exactly
the same diagnostics and logs. This is a behaviour-preserving refactor only.

**Implementation language**: Python.

## User Stories

- As a **maintainer**, I want error classification and certificate-detail extraction in small
  separate units, so that I can change or test one of them in isolation.
- As a **reviewer**, I want `make check-complexity` to prove the limits, so that I do not have
  to count branches by hand.
- As a **user opening a `wss://` session to a server with a bad certificate**, I want the same
  error codes, messages, certificate details, and log lines as before, so that the refactor is
  invisible to me.

## Definition of Done

AC-n map 1:1 to the Jira acceptance criteria.

- **AC-1 — Complexity limits proven.** `_on_ssl_errors` and every helper extracted from it
  (closures included) measure `CC < 15` and `ND <= 3` with `make check-complexity`. In
  `function-complexity-caps.toml` the `_on_ssl_errors` cap is lowered to its new measured value
  and every extracted helper is registered. The helper list from
  `make complexity-report MODULE=pypost/core/qt/websocket_transport.py` is recorded in the
  roadmap. PYPOST-1717 is merged, so the "unverifiable — no make target" fallback (FR-9) does
  not apply.
- **AC-2 — Behaviour pinned before and after.** Characterization tests cover SSL-error
  classification and the certificate details forwarded to `on_tls_errors`: passthrough; enum
  name and enum without `name`; each message heuristic and the default; null vs non-null
  certificates; raising digest or expiry; expiry without `toPython`; no listener → no call; the
  log event. They are added before the refactor, pass on the original code, and pass unchanged
  after it. The 4 covering files (`test_websocket_tls_policy.py`,
  `test_websocket_session_controller.py`, `test_websocket_session_engine_repro.py`,
  `test_websocket_outbound_metrics_repro.py`) pass unchanged.
- **AC-3 — No visible change.** Public signatures, signals, log event names, and IPC messages of
  `QtWebSocketTransport` are unchanged.
- **AC-4 — Quality gates.** `make lint`, `make typecheck`, and `make check-baseline-metrics`
  exit 0; `make test` has no new failures; mypy-baseline totals and `FILE_CAPS` values do not
  increase.
- **AC-5 — Test hygiene.** New or changed tests use `@pytest.mark.timeout` and bounded waits
  (`do-testing`).
- **AC-6 — Ordering recorded.** The roadmap records that PYPOST-1717 (DCF-7, soft dependency)
  was met, and the new locations of the two broad catches (today `websocket_transport.py:124`
  and `:131`) are recorded for PYPOST-1655.

## Task Description

### Problem

The slot runs, in one body: a listener guard; a per-error loop that passes `TlsCertificateError`
instances through; message extraction; code classification (enum `error()` name, else 3 message
heuristics, else a default); certificate detail extraction (subject, issuer, fingerprint, expiry)
with two silent `except Exception: pass` blocks; the build of a `TlsCertificateError`; then one
WARNING log and the forward to `listener.on_tls_errors`. Three `getattr(..., lambda: ...)`
defaults add to the parent's `CC` (gate lambda rule).

### Scope

- `pypost/core/qt/websocket_transport.py`: split `_on_ssl_errors` into private helpers (see
  Step 2; reference plan in `ai-tasks/PYPOST-1672/20-architecture.md` § DCF-6).
- Characterization tests: extend `tests/test_websocket_tls_policy.py` or add
  `tests/test_websocket_ssl_errors_characterization.py` (choice made in Step 2).
- `function-complexity-caps.toml`: parent cap lowered, helpers registered, each change with a
  ticket / measured value / reason comment (`doc/dev/function_complexity_gate.md` § Registry).

### Out of Scope

- Any behaviour change, bug fix, or new feature. A bug found during the refactor becomes a
  separate Jira issue.
- Narrowing the two broad catches (PYPOST-1655, `TD-10`); they stay `except Exception: pass`.
- Other functions in the module (all measure `CC <= 5`, `ND <= 2`), `TlsCertificateError`, the
  listener protocol, and the session controller.
- The frozen gate fixture `tests/fixtures/complexity/websocket_transport_on_ssl_errors.py.txt`
  and `tests/test_check_function_complexity.py` (they pin the gate, not this module).
- Other DCF children (PYPOST-1718, PYPOST-1720..PYPOST-1724) and their registry entries.
- New log events or metrics (Step 6 records only gaps it finds).

### Functional Requirements

- **FR-1 — Helpers.** Classification, certificate detail extraction (subject / issuer,
  fingerprint, expiry), and the per-error conversion each live in private helpers in the same
  module, placed after the slot. `_on_ssl_errors` keeps its name, signature
  `(self, errors: list[object]) -> None`, the `sslErrors` connection, and its contract, and only
  orchestrates the helpers. Helpers stay duck-typed (no new `isinstance` checks on Qt types).
- **FR-2 — Limits.** `_on_ssl_errors` and every new helper measure `CC < 15` and `ND <= 3` with
  `make check-complexity`. Branches in lambdas still count toward the enclosing function.
- **FR-3 — Registry update.** Per `doc/dev/function_complexity_gate.md`: lower the
  `_on_ssl_errors` cap to its measured value; register each helper at its measured value
  (`cc <= 14`, `nd <= 3`). Caps are never raised; only this child's keys are touched.
- **FR-4 — Listener guard.** When no listener is set, the slot does nothing: no attribute or
  method of any error object is read, nothing is logged, nothing is raised for malformed input.
  `self._listener` is read at the guard and read again at the forward (no local copy); keep
  both reads.
- **FR-5 — Per-error conversion (input order kept, one output per input).**
  - A `TlsCertificateError` is forwarded as the same object (identity), with no other reads.
  - Otherwise `message = str(e.errorString())` when `errorString` exists, else `str(e)`.
  - Code: if `e` has attribute `error`, `err = e.error()` (called once) and
    `code = getattr(err, "name", str(err)).lower()`; the heuristics are skipped, even when the
    message matches one. `str(err)` runs even when `name` exists, so a `__str__` that raises
    propagates.
  - Else, on `message.lower()`, first match wins: contains `self-signed` → `self_signed`;
    contains both `host` and `match` (any position) → `host_mismatch`; contains `expired` →
    `expired`; else `ssl_error`.
- **FR-6 — Certificate details.** Defaults: subject `""`, issuer `""`, fingerprint `""`, expiry
  `None`.
  - `cert = e.certificate()` when present, else `None`. Details are read only when
    `cert is not None` and `cert.isNull()` returns the object `False` (identity, not
    truthiness: `0`, `None`, or a missing `isNull` mean "null"; `isNull` is called once).
  - Subject = `cert.subjectDisplayName()` and issuer = `cert.issuerDisplayName()`, each only if
    the attribute exists, stored as returned (no `str()`).
  - Fingerprint: if `digest` exists, `hex = cert.digest().toHex().data().decode("utf-8")`;
    non-empty `hex` → `"SHA256:" + hex`, empty → `""`. Any `Exception` in that chain is
    swallowed and leaves `""`.
  - Expiry: if `expiryDate` exists, `qdt = cert.expiryDate()`; if `qdt` has `toPython`,
    expiry = `qdt.toPython()` (no type check), else `None`. Any `Exception` is swallowed and
    leaves `None`. A failing digest does not skip expiry.
  - Order of reads: subject, issuer, digest, expiry.
  - Exceptions from `errorString()`, `error()`, `certificate()`, `isNull()`,
    `subjectDisplayName()`, `issuerDisplayName()` are **not** caught and propagate out of the
    slot, as today.
- **FR-7 — Log call site preserved verbatim.** Exactly 1 call site: WARNING
  `"websocket_transport_ssl_errors_encountered count=%d errors=%s"` with `len(parsed)` and the
  list of `message` values, logged after all errors are converted and **before**
  `on_tls_errors`. It is also emitted for an empty input list (`count=0`). It logs messages
  only, never certificate details (keep that bound).
- **FR-8 — Forward.** `listener.on_tls_errors` is called exactly once per slot call (also for an
  empty list) with a `tuple` of the converted errors in input order; its return value is
  ignored; the slot returns `None`.
- **FR-9 — Fallback.** If `make check-complexity` were unavailable, AC-1 would be recorded as
  "unverifiable — no make target" with the changed functions listed. Not expected: PYPOST-1717
  is merged.
- **FR-10 — Equivalence evidence.** The characterization tests (AC-2, plus the invariants of
  FR-4..FR-8 listed under § Existing Test Coverage gaps) pass on the original code before any
  production edit and pass unchanged after it, together with the 4 covering files.

### Non-Functional Requirements

- **NFR-1 — No behaviour change**: same reads on error and certificate objects in the same
  order and count, same `TlsCertificateError` field values, same log, same forward, same
  exceptions.
- **NFR-2 — Make-only**: all checks run through `make` targets (`AGENTS.md`).
- **NFR-3 — No regressions in gates**: mypy-baseline totals and `FILE_CAPS` do not increase;
  module LOC growth stays within its file cap.
- **NFR-4 — Qt isolation**: `PySide6.QtWebSockets` stays imported only in this module; helpers
  need no Qt objects, so plain fakes can drive the tests (no live TLS server).
- **NFR-5 — Security**: logs keep carrying only the count and messages; certificate data is not
  added to logs.

### Main Entities (business view)

- **Raw TLS error**: what the socket reports for a failed certificate check (code, message,
  certificate).
- **Certificate**: subject, issuer, fingerprint, expiry date; may be absent or null.
- **TLS certificate error** (`TlsCertificateError`): the normalized diagnostic (code, message,
  certificate details) passed to the session.
- **Transport listener**: the session side that decides whether to trust or reject.

### Use Cases

1. A server presents a self-signed certificate: the listener receives one error with the Qt
   enum name lowercased as code, the message, subject, issuer, fingerprint, and expiry; one
   WARNING is logged first.
2. An error object without an `error()` enum and with the text "certificate has expired": code
   `expired`.
3. A certificate whose digest raises: fingerprint is empty, the rest is still filled, nothing is
   logged about the failure.
4. No listener registered (transport torn down): the signal is ignored silently.

### Existing Test Coverage

- Direct: `test_websocket_transport_observability_logging`
  (`tests/test_websocket_tls_policy.py:703`) calls the slot with one `TlsCertificateError` and
  asserts `websocket_transport_ssl_errors_encountered count=1` only.
- Indirect, no slot call: `test_websocket_tls_policy.py` (TLS config, controller TLS handling),
  `test_websocket_session_controller.py` (controller `on_tls_errors`),
  `test_websocket_session_engine_repro.py` (protocol conformance),
  `test_websocket_outbound_metrics_repro.py` (transport sends).
- Gate only: `tests/test_check_function_complexity.py` measures a frozen copy of the slot.
- **Gaps** (characterization covers them first): object identity of the passthrough; the
  `errors=` message list in the log; enum code with and without `name`; precedence of `error()`
  over the heuristics; each heuristic, their order, and the default; `str(e)` message fallback;
  `None`, missing-`isNull`, null, falsy-non-`False` and non-null certificates; missing
  subject / issuer attributes; empty digest; raising digest and raising expiry (independently);
  expiry without `toPython`; empty input list (`count=0`, forward `()`); input order and
  `tuple` type of the forward; no listener → no log and no call; log emitted before the forward.

### Risks

- **Classification precedence**: moving the `hasattr(e, "error")` branch after or alongside the
  heuristics changes codes for Qt errors whose text contains `expired` etc.
- **`isNull() is False` identity**: replacing it with `not cert.isNull()` changes results for
  fakes returning `0` / `None`.
- **Broad catches (PYPOST-1655 overlap)**: the two `except Exception: pass` blocks must stay
  broad and keep their exact `try` extent (digest chain incl. `decode`, the empty check and the
  `SHA256:` build; `expiryDate()`, `hasattr(qdt, "toPython")` and `toPython()`; the
  `hasattr(cert, ...)` checks stay outside). Narrowing them here would pre-empt PYPOST-1655;
  their new lines must be recorded for it.
- **Exception propagation**: wrapping more calls in `try` (for example subject / issuer) would
  silently change today's propagate-on-error behaviour.
- **Log drift**: the log must stay single, before the forward, and also fire for empty lists.
- **Known oddity, not fixed here**: the fingerprint is labelled `SHA256:` while `cert.digest()`
  is called without an algorithm argument (Qt's default is MD5). Behaviour is preserved; Step 7
  records it as a candidate separate issue.
- **Concurrent edits**: `git log` shows no change to the module since PYPOST-1288
  (`52116a6d`); the caps file is shared with sibling children, so registry edits must touch
  only this child's keys. Re-check before Step 4.

## Q&A

- **Q:** Why refactor without a behaviour change? **A:** Epic PYPOST-1648 targets
  maintainability debt (`F-P1-003`); behaviour fixes are separate issues (Jira NFR-1).
- **Q:** Is PYPOST-1717 available? **A:** Yes, merged at `024814c4`;
  `make complexity-report` at `c0ac2d63` reproduces the seed values 63 / 19 / 6.
- **Q:** Are characterization tests needed before the refactor? **A:** Yes (Jira AC-2, FR-10 of
  PYPOST-1672): almost all behaviour in § Existing Test Coverage gaps is unpinned today.
- **Q:** Are Jira comments relevant? **A:** The issue has no comments (checked 2026-12-11).
