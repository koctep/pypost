# PYPOST-1743: Code Cleanup Report

## Linter Fixes

Inspected the full `PYPOST-1743` diff across all 5 modified production modules and
`tests/test_http_execution_id_propagation.py`:

- Production modules (`pypost/core/qt/worker.py`, `pypost/core/http_client.py`,
  `pypost/core/request_service.py`, `pypost/ui/presenters/tabs_presenter.py`,
  `pypost/ui/presenters/tabs_presenter_worker.py`): 0 flake8 errors, 0 lines over 100
  characters, 0 unused imports or variables, 0 trailing whitespace, 0 merge conflict markers,
  and 0 debug prints.
- Test module (`tests/test_http_execution_id_propagation.py`): 0 test-lint violations (baseline
  steady at 408 accepted legacy occurrences).

## Code Formatting

Applied formatting and style checks strictly within the `PYPOST-1743` diff:

- [x] Automatic / PEP 8 style compliance verified across all 6 touched files (max line length
  <= 100 chars, consistent 4-space indentation, clean alignment)
- [x] Standard-library import ordering normalized in
  `tests/test_http_execution_id_propagation.py` (`import logging`, `import re`,
  `import threading` grouped before `from ... import ...` imports)
- [x] Line length check passed (0 lines > 100 characters across all 6 touched files)

## Code Cleanup

Cleanup actions performed:

- Removed unused imports: 0 (all imports verified in use)
- Removed unused variables: 0
- Removed commented-out code: none present in the diff
- Removed debug prints: none present in the diff
- Deduplicated `_LoopbackHandler._send_sse` and `_send_json` in
  `tests/test_http_execution_id_propagation.py` via shared `_send_response` helper (-4 LOC) and
  updated `_LoopbackHTTPServer` docstring to list all 4 endpoints (`/ok`, `/slow`, `/flaky`,
  `/sse`).

## Scope & Guardrail Compliance

- **File LOC caps (`FILE_CAPS`, zero raises)**:
  - `pypost/core/qt/worker.py`: **170 / 180 LOC** (10 headroom)
  - `pypost/core/http_client.py`: **404 / 418 LOC** (14 headroom)
  - `pypost/ui/presenters/tabs_presenter.py`: **1,095 / 1,165 LOC** (70 headroom)
  - `pypost/ui/presenters/tabs_presenter_worker.py`: **263 LOC** (uncapped)
  - `pypost/core/request_service.py`: **453 LOC** (uncapped)
  - `tests/test_http_execution_id_propagation.py`: **691 LOC**
- **Boundary checks**:
  - Zero `TD-12` (`PYPOST-1669`) event edits (`worker_run_cancelled`, `request_cancelled`,
    `request_error`, `script_error`, etc. untouched).
  - Zero protocol signature changes (`ExecuteRequestProtocol`, `HTTPClientProtocol` untouched).
  - `doc/dev/logging.md` untouched (reserved for Step 8).

## Validation Results

All checks executed via Make-only targets:

- [x] `make lint` — passed (test lint baseline 408 OK; `flake8` 0 errors; markdown lint 17
  files OK; relative link check 19 files OK)
- [x] `make check-complexity` — passed (111 registered entries checked, 0 violations)
- [x] `make typecheck` — passed (`mypy-baseline.json` steady at 175 known errors)
- [x] `make check-baseline-metrics` — passed (`FILE_CAPS` respected with zero raises)
- [x] `make verify-ai-tasks` — passed (574 completed tasks verified)
- [x] `make test` (11-file suite: `test_http_execution_id_propagation.py`,
  `test_tabs_presenter.py`, `test_worker.py`, `test_worker_race.py`,
  `test_execute_request_protocol.py`, `test_http_client_protocol.py`,
  `test_request_service.py`, `test_http_client.py`, `test_retry.py`,
  `test_suite_qapp_alignment.py`, `test_verify_test_log_guardrails.py`) — **11/11 files passed
  in 6.68s** (0 failed, 0 skipped)
- [x] All tests have explicit timeout markers (`pytestmark = pytest.mark.timeout(30)` at
  `tests/test_http_execution_id_propagation.py:31`)
- [x] No merge conflicts
- [x] Syntax is valid
- [x] Types are correct (`make typecheck` baseline clean)

## Notes

- Complexity profiles of the touched functions remain well-behaved:
  `RequestWorker.__init__` (55 LOC, CC 11, ND 1), `RequestWorker.run` (61 LOC, CC 9, ND 3),
  `coerce_execution_id` (6 LOC, CC 3, ND 1), `_on_request_finished` (35 LOC, CC 7, ND 1),
  `_on_script_output` (25 LOC, CC 8, ND 2), `_clear_tab_worker` (20 LOC, CC 5, ND 1),
  `_handle_send_request_locked` (87 LOC, CC 8, ND 1).
- Code is clean and ready for Step 5 review.
