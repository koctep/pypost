# Roadmap: PYPOST-1719

## Task Metadata

- **Implementation language**: Python (behaviour-preserving refactor of
  `pypost/core/qt/websocket_transport.py`; pytest characterization tests)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Artifact: `ai-tasks/PYPOST-1719/10-requirements.md`.
  - Business reason: epic PYPOST-1648 (audit PYPOST-1616 `F-P1-003`, P1) requires every
    function at `CC < 15`, `ND <= 3`; `QtWebSocketTransport._on_ssl_errors` is hotspot row 6
    and makes the TLS-error path (what users see on a bad certificate) hard to change safely.
  - Sources read: Jira PYPOST-1719 (description, 6 AC, 0 comments), PYPOST-1672
    `20-architecture.md` § DCF-6, `50-observability.md` § PYPOST-1719,
    `PYPOST-1648/decomposition-notes.md` (DCF-6), `doc/dev/function_complexity_gate.md`,
    `function-complexity-caps.toml`, the 4 covering test files.
  - Baseline `make complexity-report MODULE=pypost/core/qt/websocket_transport.py` at
    `c0ac2d63`: `QtWebSocketTransport._on_ssl_errors` 63 / 19 / 6 (equals the registry seed
    and the audit); every other function in the module is `CC <= 5`, `ND <= 2`.
  - Ordering (Jira AC-6): PYPOST-1717 (DCF-7, soft) is Done and merged (`024814c4`), so
    `make check-complexity` is available and the FR-9 fallback does not apply. Broad catches
    at `websocket_transport.py:124,131` move in Step 4; new lines to be recorded for
    PYPOST-1655.
  - Coverage finding: only `test_websocket_transport_observability_logging`
    (`tests/test_websocket_tls_policy.py:703`) calls the slot, with one `TlsCertificateError`
    passthrough, and asserts only `count=1` in the log. Classification, certificate details,
    broad catches, no-listener and empty-list paths are unpinned. New characterization tests
    are required before any production edit.
  - Review: FAIL (3 gaps: listener read twice; `error()` single call / `str(err)` always runs;
    exact `try` extents) → fixed by orchestrator → PASS
- [x] **STEP 2: High-Level Architecture Design**
  - Artifact: `ai-tasks/PYPOST-1719/20-architecture.md`.
  - Design: 8 module-level private helpers after the class (`_parse_ssl_error`,
    `_ssl_error_message`, `_ssl_error_code`, `_ssl_message_code`, `_certificate_details`,
    `_usable_certificate`, `_certificate_fingerprint`, `_certificate_expiry`) plus a
    `_CertificateDetails` NamedTuple; slot keeps guard, verbatim log and forward (est. 2 / 1).
    Every helper est. `CC <= 6`, `ND <= 2`; the two broad catches keep their exact `try`
    extents, alone in `_certificate_fingerprint` / `_certificate_expiry`.
  - Step 3 plan: `tests/test_websocket_ssl_errors_characterization.py` (CH-1..CH-16, green on
    `c0ac2d63`) + red `tests/test_websocket_transport_complexity.py` (fails on 19 / 6).
  - Registry plan: lower `_on_ssl_errors` 19 / 6 to measured; add 8 helper keys.
  - Review: FAIL (3 gaps: CH-6 self-signed-before-host pin; CH-11/CH-13 hasattr try-boundary
    pins; registry `Target:` comment) → fixed by orchestrator → PASS
- [x] **STEP 3: Failing Repro Test**
  - [/] Artifact: `ai-tasks/PYPOST-1719/25-failing-repro.md` (commands, results, per-CH
    mutation table).
  - [/] Green characterization: `tests/test_websocket_ssl_errors_characterization.py`
    (CH-1..CH-16, 50 passed on `c0ac2d63`).
  - [/] Red element: `tests/test_websocket_transport_complexity.py` (3 failed: slot measures
    and is capped at 19 / 6; no helper extracted yet).
  - [/] `make lint` OK; `make verify-ai-tasks` OK; no `pypost/` or registry edits.
  - Review: PASS (50 green / 3 red as intended; 20/20 mutations killed; Step 4 review must check
    registry caps equal measured values by hand)
- [x] **STEP 4: Development**
  - [x] Split `_on_ssl_errors` into the slot plus 8 private module-level helpers and the
    `_CertificateDetails` NamedTuple, as designed; both broad catches moved unchanged (now
    lines 263 and 275, for PYPOST-1655).
  - [x] Measured (CC / ND): `_on_ssl_errors` 19 / 6 -> 2 / 1; `_parse_ssl_error` 2 / 1,
    `_ssl_error_message` 1 / 0, `_ssl_error_code` 2 / 1, `_ssl_message_code` 5 / 1,
    `_certificate_details` 6 / 1, `_usable_certificate` 3 / 1, `_certificate_fingerprint`
    3 / 2, `_certificate_expiry` 3 / 2.
  - [x] Registry: slot cap lowered, 8 helper keys added with cap equal to the measured value
    (`Target: PYPOST-1719`).
  - [x] Gates: characterization 50 passed, complexity 3 passed, 12 / 12 websocket files
    passed; check-complexity 0 violations; lint, typecheck, baseline-metrics and
    verify-ai-tasks OK. Artifact: `ai-tasks/PYPOST-1719/30-development.md`.
  - Review: PASS (behaviour equivalence side by side; caps equal measured values; gates green)
- [x] **STEP 5: Code Cleanup**
  - Artifact: `ai-tasks/PYPOST-1719/40-code-cleanup.md`.
  - Module: one local annotation in `_certificate_expiry`; tests: stale "red until Step 4"
    docstring fixed, `_MISSING` moved before use, duplicated record filter removed,
    `_raising_error` simplified, one-line helper docstrings. No behaviour, CC / ND or cap change.
  - Gates: 3 / 3 test files passed; check-complexity 0 violations (32 entries); lint, typecheck,
    verify-ai-tasks OK.
  - Review: PASS (no behaviour change; test tidy-ups keep every assertion; gates green)
- [x] **STEP 6: Observability**
  - Artifact: `ai-tasks/PYPOST-1719/50-observability.md`. No code change.
  - The `websocket_transport_ssl_errors_encountered` WARNING is verbatim (old :145 -> new :92),
    still in `_on_ssl_errors` and before `on_tls_errors`; 8 `logger.*` calls before and after;
    no `print`; no certificate fields logged; no metrics.
  - Silent broad catches unchanged, for PYPOST-1655: :124 -> :263 (`_certificate_fingerprint`),
    :131 -> :275 (`_certificate_expiry`).
  - Gates: characterization + TLS policy tests 2 / 2 files passed; lint, verify-ai-tasks OK.
  - Review: FAIL (2 doc gaps: wrong test name in 3 artifacts; CH-14 attribution) → fixed by
    orchestrator → PASS
- [x] **STEP 7: Technical Debt Analysis**
  - Artifact: `ai-tasks/PYPOST-1719/60-tech-debt.md` (TD-1..TD-7, 0 BLOCKER).
  - TD-1 `SHA256:` label over default (MD5) `digest()`: Medium, no owner (JQL) → proposed Debt,
    Medium. TD-5 caps `==` measured unchecked: Low → proposed Debt, Low.
  - Existing owners: TD-2 broad catches `:263` / `:275` → PYPOST-1655 (Epic, To Do);
    TD-6 → PYPOST-1729; TD-7 → PYPOST-1636. Accepted: TD-3 (228 -> 277 lines), TD-4 (`Any`).
  - Timeout markers present in both new test files (no `do-testing` blocker).
  - Review: PASS; Phase C: SAFE TO CLOSE; Phase D: PYPOST-1730 (TD-1), PYPOST-1731 (TD-5) created
- [x] **STEP 8: Dev Docs**
  - Artifact: `ai-tasks/PYPOST-1719/70-dev-docs.md`.
  - Updated: `doc/dev/maintainability_audit.md` (PYPOST-1719 Done `2 / 1`; five open),
    `doc/dev/function_complexity_gate.md` (owner row Done; examples `24` -> `32` entries),
    `doc/dev/websocket_tls_security.md` (SHA-256 claim corrected; PYPOST-1730 mentioned).
  - Gates: check-complexity 32 entries, 0 violations; lint, verify-ai-tasks OK.
  - Review: PASS
- [x] **COMMIT: Commit Changes**
  - `make check`: lint, check-complexity (32 entries, 0 violations), verify-ai-tasks pass;
    `make test` 519 files, 500 passed / 12 failed / 7 skipped: the PYPOST-1620 baseline set plus
    `test_mcp_process_reconfigure_repro.py` (load-dependent timeout; passes alone; does not use
    the changed module) → PYPOST-1636 (comment). No websocket test failed.

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1719/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1719/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1719/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1719/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1719/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
