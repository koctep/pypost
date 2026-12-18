# Roadmap: PYPOST-1757

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Recorded worker reliability, privacy and transport requirements in `10-requirements.md`.
- [x] **STEP 2: High-Level Architecture Design**
  - Mapped failure handling and isolated injection tests in `20-architecture.md`.
- [x] **STEP 3: Failing Repro Test**
  - `make test PYTEST_ARGS=tests/test_mcp_supervisor_boundaries.py` failed once.
    `_escalate_kill` swallowed the termination defect (`DID NOT RAISE WorkerDefect`).
- [x] **STEP 4: Development**
  - [x] Narrowed escalation and made the Step 3 repro green.
  - [x] Narrowed process and pipe cleanup, guarded activity decoding and callback
    delivery with safe traces, and added restart tracebacks and boundary comments.
  - [x] Narrowed the three WebSocket fallbacks and extended the AST ceilings.
  - [x] Tested stop, reaper, child endpoint and reader cleanup using process fakes.
  - [x] Verified secret-free activity failures, continued delivery, exact restart
    messages, failure state and traceback locations.
  - [x] Updated deleted-object cases and tested unexpected certificate and close
    errors. All three focused files passed.
  - Full `make test` passed 525 files, skipped seven and failed ten. Thirteen failures
    reproduced on `4c40880a`. Two tracked intermittent failures are detailed below
    in `40-code-cleanup.md`. No new failures were identified.
- [x] **STEP 5: Code Cleanup**
  - Reviewed production and test diffs for lint, formatting, markers and timeouts.
- [x] **STEP 6: Observability**
  - Recorded event levels, payload handling and test evidence in `50-observability.md`.
- [x] **STEP 7: Technical Debt Analysis**
  - Reviewed recovery trade-offs and linked 15 existing failures in `60-tech-debt.md`.
- [x] **STEP 8: Dev Docs**
  - Updated `doc/dev/mcp_process_isolation.md`, `logging.md` and
    `websocket_tls_security.md` with expected fallbacks and failure diagnostics.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1757/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1757/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1757/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1757/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1757/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.

## Jira constraints at base `4c40880a`

- Process termination in `_escalate_kill` and both `stop_worker` sites catches
  `OSError` and `ValueError`. Unexpected escalation errors reach `_reap_condemned`.
- Pipe cleanup in `spawn_worker` and `_spawn_restart_process` catches `OSError`.
  In `_stop_reader` also catch `TypeError` and document concurrent closes by
  `stop_worker` and `_fan_out_tick` passing None to `os.close` outside the lock.
- Move `_apply_ipc_message` decoding inside the callback boundary. Handle
  `TypeError`, `ValueError`, `OverflowError` locally and log unexpected failures
  with `safe_traceback`.
- Add `exc_info=True` to restart attempts at 1412 and 1510. Preserve message text.
  Add only boundary reasons to sites 192, 428, 679, 770, 1337, 1350, 1383,
  1475, 1594 and 1602. Use function names from Jira if original positions move.
- WebSocket `close` handles `ValueError`. Fingerprint and expiry handle
  `RuntimeError` and `ValueError`. In `test_websocket_ssl_errors_characterization.py`
  separate expected deleted-object errors from unexpected `_Boom`.
- Extend the AST limits from PYPOST-1756. Every remaining broad handler needs
  a `Last-resort boundary:` reason and a traceback or re-raise.
- Run `make lint`, `make typecheck`, `make check-complexity`,
  `make check-baseline-metrics` and `make test`. Use explicit timeouts,
  bounded waits and asserted or allowlisted ERROR events.
