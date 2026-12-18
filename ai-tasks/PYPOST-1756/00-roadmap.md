# Roadmap: PYPOST-1756

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Recorded needs, testable outcomes, scope and Step 2 constraints in `10-requirements.md`.
  - Checked at `90b81917`: 205 broad handlers in `pypost/`, 13 in the module, 857 of 943 lines.
- [x] **STEP 2: High-Level Architecture Design**
  - Mapped safe diagnostic flow, recovery boundaries and offline reproduction in `20-architecture.md`.
- [x] **STEP 3: Failing Repro Test**
  - `make test PYTEST_ARGS=tests/test_mcp_safe_traceback.py` failed once on the missing
    `fail_settings_write` name. The warning was emitted and the secret check passed.
- [x] **STEP 4: Development**
  - [x] Added the bounded formatter and stage diagnostic. The Step 3 repro passed.
  - [x] Narrowed three catches, preserved rollback on comparison errors and extended
    journal and rollback warnings. Added reasons for ten broad boundaries.
  - [x] Tested cause handling, limits and secret exclusion in the formatter.
  - [x] Exercised each store and transaction warning with injected failures.
  - [x] Covered journal damage, error propagation and AST limits. Regenerated the
    metrics snapshot (889 of 943 lines).
  - Full `make test` passed 524 files and skipped seven. All nine failing files also
    failed at `90b81917` in the baseline comparison. Four focused test files passed.
- [x] **STEP 5: Code Cleanup**
  - Reviewed Python changes and recorded quality gates in `40-code-cleanup.md`.
- [x] **STEP 6: Observability**
  - Mapped safe warning fields, unchanged outcome metrics and coverage in `50-observability.md`.
- [x] **STEP 7: Technical Debt Analysis**
  - Reviewed trade-offs and linked 13 baseline failures to six tickets in `60-tech-debt.md`.
- [x] **STEP 8: Dev Docs**
  - Updated `doc/dev/maintainability_audit.md`, `logging.md` and `mcp_persistence_diagnostics.md`
    with the traceback policy, usage, recovery timing and troubleshooting.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1756/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1756/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1756/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1756/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1756/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.

## Jira implementation constraints and source map

### Safe traceback

1. `safe_traceback(exc) -> str` in `pypost/core/safe_traceback.py` returns one line: the error
   type, then `module:line in function` for at most the last 20 frames, for the error and at most
   two causes.
2. It never uses the message, `str`, `repr`, `args`, notes, source lines or local variables. Tests
   put a secret in the message, `args`, a note, a cause, a local variable and the source line of
   the `raise`. None appears in the result, and `str(exc)` is never called.
3. The cause is `__cause__` if set, otherwise `__context__`. `from None` hides the context. A cycle
   ends the chain. No frames gives `ValueError at <no frames>`. An exception group shows only the
   group itself. Each case is tested, including explicit cause and implicit context.

### Persistence log

4. `PersistenceDiagnostic` has a `traceback` field, filled by `classify_persistence_exception`. The
   stage, rollback and journal recovery warnings log it where a diagnostic exists (see the table).
5. `SaveResult`, `RollbackResult` and user messages do not contain the traceback.
6. For each handler with a new or changed traceback log, a test finds the failing function in the
   log and checks that a secret in the message is absent. These are the ten broad handlers, 606
   and 664.

### Handlers

7. Ten handlers stay broad. Each has a comment that starts with `Last-resort boundary:` and gives
   the reason, and each logs a traceback or re-raises.
8. Three are narrowed: 339 to `StrictConfigError` and `OSError`; 606 to `OSError`, `ValueError`,
   `KeyError` and `TypeError`; 664 to `OSError`. For each, one test shows that an expected type is
   still handled and one that an unexpected type is no longer swallowed.
9. A test counts `except Exception` from the syntax tree: at most 204 in `pypost/`, at most 10 in
   this module, each with its comment. PYPOST-1757 and PYPOST-1758 can add their modules.
   The issue adds no broad handler, so the total falls from 205 to 202.

### Documentation and quality

10. `doc/dev/maintainability_audit.md` (the rule that names only `logger.exception`),
    `doc/dev/logging.md` and `doc/dev/mcp_persistence_diagnostics.md` describe the safe traceback.
11. `tests/test_mcp_persistence_diagnostics.py` and `tests/test_mcp_persistence_diagnostics_repro.py`
    pass unchanged, as do all other tests that check for secrets in logs.
12. The module stays within 943 lines (857 now, so 86 are free). `make baseline-metrics` was run.
13. `make lint`, `make typecheck`, `make check-complexity` and `make check-baseline-metrics` pass
    with no raised limit. `make test` has no new failures.
14. New tests have explicit timeouts and bounded waits. Expected ERROR logs are asserted with
    `caplog` or added to `tests/expected_log_allowlist.yaml`.


All 13 handlers are in `pypost/ui/mcp_persistence_transaction.py`:

| Function | Lines | Decision |
| --- | --- | --- |
| `_settings_match_expected` | 339 | Narrow; logs nothing today |
| `_rollback_on_commit_failure` | 377 | Keep |
| `ConfigManagerSettingsStore.commit` | 412, 420, 435, 456, 466, 478 | Keep |
| `restore` | 516 | Keep |
| `_recover_pending` | 606 | Narrow |
| `_clear_journal_best_effort` | 664 | Narrow |
| `LibraryMcpSaveTransaction.commit` | 757 | Keep |
| `LibraryMcpSaveTransaction.rollback` | 831 | Keep |

| Warning | Has a diagnostic | No diagnostic |
| --- | --- | --- |
| `mcp_persistence_stage_failed` | 179 | |
| `mcp_library_save_rollback_failed` | 379, 518, 836 | 803 (`RollbackResult` only) |
| `mcp_journal_recovery_failed` | 610, 666 | |
| `mcp_library_save_failed` | 765 | 733 (`SaveResult` only), 715 (validation) |

`mcp_library_save_failed` is a summary and not one of the three warnings in the issue. For 765, the
stage warning at 759 comes first. With the real store, earlier warnings also cover 733 and 803.

### Constraints for Step 2

- **Damaged journal.** `_recover_pending` runs when the store is created, which happens on each
  save (`_checked_store`), not at application start as the brief and the developer guide say. It
  also runs after a failed rollback (387, 400, 526). `json.loads` raises `RecursionError` for very
  deep nesting, which the four listed types do not cover. Required: a damaged journal never stops
  the application, never blocks later saves and never replaces the result of a failed save; it is
  logged and kept. Step 2 must preserve the exact four types and address nesting risk at the decoding boundary.
- **Settings comparison.** 339 runs inside the handler at 420, so an escaping error would skip the
  rollback. `load_config_strict` turns every error from reading and parsing into
  `StrictConfigError`; only its first check, `exists()`, is outside and can raise `OSError`.
  Required: damaged or unreadable settings still lead to a rollback. Step 2 confirms that comparing
  the loaded settings cannot raise another type.
- **Journal cleanup.** 664 gets only journals from `_stage_journal`, which always sets `backup_dir`.
  Required: a failed cleanup does not turn a committed save (486) or a finished rollback (398) into
  a failure. Step 2 confirms that `OSError` covers every expected cleanup error.
- **Two cause rules.** `classify_persistence_exception` ignores `from None`; the helper must not.
  Required: existing `cause_type` and `cause_category` values stay the same. Step 2 decides whether
  the two walks stay separate.
- **No raised error.** At 445 the diagnostic is built from an error that was never raised. Required:
  the stage warning still appears, with `<no frames>`.
