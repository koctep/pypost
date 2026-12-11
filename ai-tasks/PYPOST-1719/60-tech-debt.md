# PYPOST-1719: Technical Debt Analysis

## Scope and Method

[PYPOST-1719](https://pypost.atlassian.net/browse/PYPOST-1719) splits
`QtWebSocketTransport._on_ssl_errors` (CC 19 / ND 6) into the slot (2 / 1), 8 private
module-level helpers, and the `_CertificateDetails` NamedTuple. Changed:
`pypost/core/qt/websocket_transport.py`, the PYPOST-1719 keys in `function-complexity-caps.toml`.
New: `tests/test_websocket_ssl_errors_characterization.py` (CH-1..CH-16, 50 items) and
`tests/test_websocket_transport_complexity.py` (3 items).

Evidence was collected read-only on 2026-12-11 at detached HEAD `c0ac2d63` plus the working tree:

- Artifacts `10-requirements.md` .. `50-observability.md` (out-of-scope list, risks, Step 2
  Qt note, Step 4 catch lines, Step 6 observability check).
- The working-tree diff of both changed files and the two new test files.
- PySide6 stub `.venv/lib/python3.13/site-packages/PySide6/QtNetwork.pyi:2228`:
  `digest(self, /, algorithm: QCryptographicHash.Algorithm = ...)`. The stub elides the default;
  no Qt header or doc is installed locally. The Qt 6 `QSslCertificate` reference declares
  `digest(QCryptographicHash::Algorithm algorithm = QCryptographicHash::Md5)`, as Step 2 noted.
- Jira reads only: JQL for `fingerprint` / `digest` / `SHA256` / `MD5` / `certificate` (no open
  owner), `websocket_transport` / `_on_ssl_errors`, `parent = PYPOST-1655`, and keys
  PYPOST-1655 (Epic, To Do; decomposition PYPOST-1675, To Do), PYPOST-1729 (To Do),
  PYPOST-1636 (To Do, Highest), PYPOST-1727 (To Do).

## Shortcuts Taken

- **Fingerprint label kept as `SHA256:` over a default (MD5) digest** (TD-1). NFR-1 forbids a
  behaviour change, so `_certificate_fingerprint` calls `cert.digest()` without an algorithm,
  exactly as before. No product code reads `certificate_fingerprint` today
  (`pypost/core/websocket_security_policy.py:33` defines it; nothing else uses it).
- **Broad catches kept** (TD-2). Both `except Exception: pass` blocks keep their exact `try`
  extent, now alone in `_certificate_fingerprint` (`:263`) and `_certificate_expiry` (`:275`).

## Code Quality Issues

- **`Any` typing of certificate data** (TD-4). `_usable_certificate` returns `Any`;
  `_certificate_fingerprint` / `_certificate_expiry` take `cert: Any`; `_CertificateDetails`
  types `subject` / `issuer` as `Any` because FR-6 stores the Qt return value without `str()`.
  `TlsCertificateError.certificate_subject` / `certificate_issuer` are typed `str`. This mirrors
  the untyped original and keeps the helpers duck-typed (FR-1); mypy is clean.
- **Module length 228 -> 277 lines** (TD-3). Helper signatures and docstrings. No `FILE_CAPS`
  entry for the module in `scripts/audit_baseline_metrics.py`.
- A third, pre-existing broad catch in `close()` moved `:217 -> :164` (lines above shrank). It
  is not in the audit Pattern-3 list and is out of scope; recorded for PYPOST-1655 context only.

## Missing Tests

- **Timeout markers:** both new files set `pytestmark = pytest.mark.timeout(30)`. No
  `do-testing` blocker.
- **Caps equal measured is not asserted** (TD-5). `test_websocket_transport_complexity.py`
  checks measured `<=` registered cap and `< 15` / `<= 3`; `make check-complexity` also checks
  `<=` only. Equality (FR-3) was verified by hand in the Step 4 review. A cap seeded above the
  measured value would pass silently.
- No test drives a real `QSslCertificate`; the characterization suite uses fakes (NFR-4), so the
  digest algorithm (TD-1) is unpinned.

## Performance Concerns

- None. One extra function call per helper per TLS error; TLS errors are rare and few.

## Technical Debt Items

Blocker means one of PYPOST-1719's own Jira acceptance criteria is broken. Deferred work owned
by another issue, or outside the task scope, is never a blocker for this task.

| ID | Item | Severity | Blocker for PYPOST-1719 | Owner / Jira |
| -- | ---- | -------- | ----------------------- | ------------ |
| TD-1 | Fingerprint labelled `SHA256:` but `cert.digest()` uses Qt's default algorithm (MD5) | Medium | NON-BLOCKER (behaviour kept per NFR-1; fix out of scope) | [PYPOST-1730](https://pypost.atlassian.net/browse/PYPOST-1730) (Medium, 3 SP) |
| TD-2 | Silent broad catches at `websocket_transport.py:263` (`_certificate_fingerprint`) and `:275` (`_certificate_expiry`) | Medium | NON-BLOCKER (out of scope; AC-6 lines recorded) | [PYPOST-1655](https://pypost.atlassian.net/browse/PYPOST-1655) (Epic, To Do) |
| TD-3 | `websocket_transport.py` grew 228 -> 277 lines; no `FILE_CAPS` entry | Low | NON-BLOCKER | None needed (accepted) |
| TD-4 | `Any` for cert / subject / issuer in helpers vs `str` fields of `TlsCertificateError` | Low | NON-BLOCKER | None needed (accepted; mirrors original) |
| TD-5 | Complexity test and gate check measured `<=` cap, not cap `==` measured | Low | NON-BLOCKER | [PYPOST-1731](https://pypost.atlassian.net/browse/PYPOST-1731) (Low, 2 SP) |
| TD-6 | `make test` summary counts files only; item counts (50, 3) come from collection | Low | NON-BLOCKER | [PYPOST-1729](https://pypost.atlassian.net/browse/PYPOST-1729) (Low, To Do) |
| TD-7 | Native Qt crashes (SIGSEGV / SIGBUS) in the parallel full suite | High | NON-BLOCKER — pre-existing | [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636) (Highest, To Do) |

**Blocker verdict: 0 BLOCKER items.** AC-1 holds: slot 2 / 1, every helper within `CC < 15` /
`ND <= 3`, caps lowered / registered (`make check-complexity` 0 violations, Steps 4-5). AC-2:
50 characterization items green before and after; the 4 covering files pass. AC-3: no public
signature, signal, log event or IPC change. AC-4: gates exit 0 per Steps 4-5. AC-5: timeouts
present. AC-6: PYPOST-1717 met; catch lines `:124 -> :263`, `:131 -> :275` recorded.

New Jira issues proposed: **2** (TD-1, TD-5). This step created none.

### TD-1: `SHA256:` label over an MD5 digest

- **Description:** `_certificate_fingerprint` builds `f"SHA256:{hex}"` from `cert.digest()`.
  Per the Qt 6 reference the default algorithm is `QCryptographicHash::Md5`; the local stub
  only confirms an optional `algorithm` argument with an elided default. The value is a 32-hex
  MD5 digest labelled as SHA-256.
- **Impact:** Medium. Latent today (no consumer reads the field), but a trust prompt or log
  that later shows it would give users a fingerprint that never matches the server's SHA-256
  fingerprint, and MD5 is unfit as a certificate identity.
- **Owner:** [PYPOST-1730](https://pypost.atlassian.net/browse/PYPOST-1730) (Phase D;
  JQL found no prior owner).
- **Proposed Debt:** "WebSocket TLS errors: compute the certificate fingerprint with
  QCryptographicHash.Sha256 so it matches its SHA256: label, and pin it with a real
  QSslCertificate test" — priority **Medium**. Update CH tests that pin the call chain.

### TD-2: Broad catches (PYPOST-1655)

- **Description:** Two `except Exception: pass` blocks, unchanged in body and extent, now at
  `:263` and `:275`. Audit PYPOST-1616 `TD-10` lists them as Pattern-3 sites.
- **Owner:** [PYPOST-1655](https://pypost.atlassian.net/browse/PYPOST-1655) (Epic, To Do; no
  children yet, decomposition tracked by PYPOST-1675). Its children should use the new lines.

### TD-3: Module length

- **Description:** +49 lines from helper signatures, docstrings and the NamedTuple.
- **Owner:** none needed. If the module later gets a `FILE_CAPS` entry, seed it at 277 or below.

### TD-4: `Any` typing

- **Description:** `Any` keeps the helpers duck-typed over Qt objects and fakes (FR-1, NFR-4)
  and preserves FR-6 "stored as returned". A `Protocol` for the certificate surface would type
  it, at the cost of more code.
- **Owner:** none needed. Optional cleanup alongside TD-1.

### TD-5: Caps equal to measured is unchecked

- **Description:** FR-3 requires each new cap to equal its measured value. The tests and the
  gate only reject measured > cap. PYPOST-1727 (To Do) fails on cap rises against a merge base,
  not on slack between cap and measurement.
- **Owner:** [PYPOST-1731](https://pypost.atlassian.net/browse/PYPOST-1731) (created in Phase D; not
  covered by PYPOST-1727).
  Same gap for every DCF child (PYPOST-1718, PYPOST-1720..PYPOST-1724).
- **Proposed Debt:** "check-complexity: report or fail on registered caps above the measured
  value (cap slack)" — priority **Low**.

### TD-6: `make test` reports file counts only

- **Owner:** [PYPOST-1729](https://pypost.atlassian.net/browse/PYPOST-1729). No action here.

### TD-7: Native crashes in the full suite

- **Description:** This task changes no Qt lifecycle code; the orchestrator's `make check` may
  still hit the known teardown crashes in GUI files.
- **Owner:** [PYPOST-1636](https://pypost.atlassian.net/browse/PYPOST-1636). NON-BLOCKER —
  pre-existing.

## Follow-up Tasks

- Create (orchestrator): Debt, Medium — "WebSocket TLS errors: compute the certificate
  fingerprint with QCryptographicHash.Sha256 so it matches its SHA256: label, and pin it with a
  real QSslCertificate test" (TD-1).
- Create (orchestrator): Debt, Low — "check-complexity: report or fail on registered caps above
  the measured value (cap slack)" (TD-5).
- Existing owners, no action here: PYPOST-1655 (TD-2), PYPOST-1729 (TD-6), PYPOST-1636 (TD-7).
- Accepted, no issue: TD-3, TD-4.
