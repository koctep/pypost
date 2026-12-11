# PYPOST-1719: Dev Docs

## Updates

PYPOST-1719 is a behaviour-preserving split of `QtWebSocketTransport._on_ssl_errors` (`CC 19` /
`ND 6` -> `2 / 1`) into eight module-level helpers. No public API, configuration, or log line
changed, so no new page is needed. Step 8 only corrected the pages that stated the old figures
as the current state, and the one page that claims a SHA-256 fingerprint.

| File | Change | Why |
| --- | --- | --- |
| `doc/dev/maintainability_audit.md` | **Updated** § Complexity Hotspots: "PYPOST-1717 and PYPOST-1718 Done, six open" -> PYPOST-1717, PYPOST-1718, and PYPOST-1719 Done, five open; PYPOST-1719 row in the order list marked Done with measured `CC 2` / `ND 1` (was `19` / `6`), helpers at `CC <= 6`, `ND <= 2` | Audit table figures stay as the historical baseline; current values live in the registry |
| `doc/dev/function_complexity_gate.md` | **Updated**: owner-table row for PYPOST-1719 -> "Done: `_on_ssl_errors` `2 / 1`"; summary-line examples `24` -> `32` entries (live `make check-complexity`) | Examples read as current state; the registry now has 32 entries |
| `doc/dev/websocket_tls_security.md` | **Updated**: overview bullet says "certificate fingerprint" instead of "SHA-256 fingerprint"; `certificate_fingerprint` field note says the value is labelled `SHA256:` but `digest()` uses its default (MD5), tracked by PYPOST-1730; both lines wrapped to `<= 100` characters | The page claimed SHA-256; the code labels an MD5 digest (TD-1) |
| `doc/dev/logging.md` | Verified, unchanged | `websocket_transport_ssl_errors_encountered` row: level and fields unchanged |
| `doc/dev/websocket_session_engine.md`, `websocket_test_harness.md`, `security_audit.md`, `test_audit.md` | Verified, unchanged | Name the module or its behaviour only; none describes the slot's internal structure |

Kept unchanged on purpose: the `TlsDiagnosticReport` usage example
`certificate_fingerprint="SHA256:4a8b7c9d..."` (matches the current label format) and the
sequence-diagram step "Extract TlsCertificateError" (still true of the slot plus helpers).

Follow-ups: PYPOST-1730 (TD-1) is mentioned in `websocket_tls_security.md`. PYPOST-1731 (TD-5),
PYPOST-1655 (TD-2), PYPOST-1729 (TD-6), and PYPOST-1636 (TD-7) concern tooling or code, not
these pages, so they are not mentioned.

## Validation

Run from the repository root on 2026-12-11 after the doc edits.

| Command | Exit | Output |
| --- | ---: | --- |
| `make check-complexity` | `0` | `check-complexity: 32 entries checked, 0 violations` |
| `td-log run test --task PYPOST-1719 -- make lint` | `0` | `Test lint OK (408 accepted legacy occurrences).`; flake8 clean; `Markdown lint OK (17 files checked).`; `Relative link check OK (19 files checked).` |
| `td-log run test --task PYPOST-1719 -- make verify-ai-tasks` | `0` | `ai-tasks artifacts baseline OK (565 completed tasks; 2 grandfathered legacy gaps)` |

`make lint` does not cover `doc/dev/`, so the changed lines were checked read-only: `0`
non-table lines over `100` characters; the one new link is absolute (Jira); existing relative
links are untouched.

## Acceptance Checklist (Step 8)

- [x] `maintainability_audit.md` § Complexity Hotspots: PYPOST-1719 Done at `2 / 1`; five open;
  audit figures kept as the historical baseline.
- [x] `function_complexity_gate.md`: owner row Done; entry-count examples `32`.
- [x] Websocket / TLS pages checked; none described `_on_ssl_errors`'s internal structure.
- [x] PYPOST-1730 mentioned where a doc claimed a SHA-256 fingerprint.
- [x] Lines within `100` characters outside tables; relative links resolve.
- [x] `make lint` and `make verify-ai-tasks` exit `0`.

## Related Docs

- [doc/dev/maintainability_audit.md](../../doc/dev/maintainability_audit.md)
- [doc/dev/function_complexity_gate.md](../../doc/dev/function_complexity_gate.md)
- [doc/dev/websocket_tls_security.md](../../doc/dev/websocket_tls_security.md)
- [60-tech-debt.md](60-tech-debt.md)
