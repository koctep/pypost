# PYPOST-1719: Code Cleanup Report

## Scope

Files added or changed by this task:

- `pypost/core/qt/websocket_transport.py` (diff vs `c0ac2d63`)
- `function-complexity-caps.toml` (PYPOST-1719 entries only)
- `tests/test_websocket_ssl_errors_characterization.py`,
  `tests/test_websocket_transport_complexity.py`

## Linter Fixes

- `make lint` (test-lint baseline, flake8 on `pypost/`, Markdown lint, relative links): exit 0,
  no findings before or after cleanup.
- `make typecheck`: exit 0, mypy baseline unchanged (175 known errors, none new).
- No linter tool was invoked outside `make` in this step.

## Code Formatting

- [x] Formatting checked by reading (PEP 8, hanging indents consistent with the module)
- [x] Indentation and alignment verified
- [x] Line length verified: all lines of the module and both test files within 100 columns.
  Registry TOML headers over 100 columns are full `[functions."<path>::<qualname>"]` keys and
  cannot be wrapped (same as PYPOST-1717 / PYPOST-1718).

## Code Cleanup

Changes made (no behaviour change, no CC / ND change):

- `pypost/core/qt/websocket_transport.py`:
  - `_certificate_expiry`: local annotated `expiry_date: Optional[datetime] = None`, matching
    the return type and `_certificate_details`; measured value stays 3 / 2.
- `tests/test_websocket_transport_complexity.py`: module docstring no longer says "red until
  Step 4" (stale after Step 4).
- `tests/test_websocket_ssl_errors_characterization.py`:
  - `_MISSING` sentinel moved up to the constants, before `_cert`, which uses it, with a short
    comment.
  - `_Listener._records` now calls `_own_records` and no longer repeats the same filter.
  - `_raising_error`: the `RuntimeError` branch builds its exception directly instead of
    reassigning a `BaseException` local; same fakes and same exceptions per `where`.
  - One-line docstrings on helpers `_method`, `_access_raiser`, `_fields`, `_own_records`,
    `_attach`, `_digest_variant`, `_expiry_variant`, `_raising_error` and fake classes
    `_TrapTlsError`, `_NamedEnum`, `_UnnamedEnum`, `_NamedEnumStrRaises`.

Checked, nothing to change:

- Imports: order is consistent with the module and repo (stdlib `import`, then `from` imports,
  alphabetical); unused imports 0 (module and both test files). Unused variables or parameters: 0.
- Dead code: none. Each of the 8 helpers and `_CertificateDetails` has exactly one caller.
- Commented-out code: none. Debug prints: none.
- Naming: helper names unchanged, so no registry key renamed.
- Type hints: `Any` on `_CertificateDetails.subject` / `issuer` and on `cert` is deliberate.
  Display names are passed through as-is (CH-8 pins them by identity).
- Docstrings: all 8 helpers and the NamedTuple have accurate one-line docstrings; no change.
- Code moved verbatim from `_on_ssl_errors` was kept as moved: the repeated `message.lower()` in
  `_ssl_message_code`, the redundant `parsed_errors` annotation, and both
  `try/except Exception: pass` blocks. The log call was not touched. This keeps the Step 4
  side-by-side equivalence check valid.
- `function-complexity-caps.toml`: PYPOST-1719 entries consistent (comment, `Target`, measured
  values); no value changed.
- Tests: no assertion, parameter table or id changed or weakened.

## Validation Results

All runs via `td-log run test --task PYPOST-1719 -- make <target>`:

- [x] `make test PYTEST_ARGS="tests/test_websocket_ssl_errors_characterization.py
  tests/test_websocket_transport_complexity.py tests/test_websocket_tls_policy.py"`: exit 0,
  3 / 3 files passed
- [x] `make check-complexity`: exit 0, `32 entries checked, 0 violations`
- [x] `make complexity-report MODULE=pypost/core/qt/websocket_transport.py`: `_on_ssl_errors`
  2 / 1, `_parse_ssl_error` 2 / 1, `_ssl_error_message` 1 / 0, `_ssl_error_code` 2 / 1,
  `_ssl_message_code` 5 / 1, `_certificate_details` 6 / 1, `_usable_certificate` 3 / 1,
  `_certificate_fingerprint` 3 / 2, `_certificate_expiry` 3 / 2 (all equal to the registry)
- [x] `make lint`: exit 0
- [x] `make typecheck`: exit 0
- [x] `make verify-ai-tasks`: exit 0
- [x] All tests have explicit timeout markers (`pytestmark` 30 s in both new files)
- [x] No merge conflicts
- [x] Syntax is valid
- [x] Types are correct (mypy baseline gate)

## Notes

- The only production edit is one local annotation. Every measured CC / ND value equals the Step 4
  value, so no cap changed.
