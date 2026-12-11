# Roadmap: PYPOST-1720

## Task Metadata

- **Implementation language**: Python (behaviour-preserving refactor of
  `pypost/core/mcp_worker_process.py`; pytest characterization tests)

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Artifact: `ai-tasks/PYPOST-1720/10-requirements.md`.
  - Business reason: epic PYPOST-1648 (audit PYPOST-1616 `F-P1-003`, P1) requires every
    function at `CC < 15`, `ND <= 3`; `worker_main` is hotspot row 3 (`DCF-3`) and makes the
    MCP worker's IPC control loop (start, update, heartbeat, stop) hard to change safely.
  - Sources read: Jira PYPOST-1720 (description, 6 AC, 0 comments), PYPOST-1672
    `20-architecture.md` § DCF-3, `50-observability.md` § PYPOST-1720,
    `PYPOST-1648/decomposition-notes.md` (DCF-3), `doc/dev/function_complexity_gate.md`,
    `function-complexity-caps.toml`, `pypost/core/mcp_worker_ipc.py`, the 2 covering test files.
  - Baseline `make complexity-report MODULE=pypost/core/mcp_worker_process.py` at `3632f8e5`:
    `worker_main` 209 / 45 / 5, `worker_main.<locals>._send_ipc` 6 / 2 / 2 (equal to the
    registry seeds and the audit); every other function in the module is `CC <= 4`, `ND <= 2`.
  - Ordering (Jira AC-6): PYPOST-1717 (DCF-7, soft) is Done and merged (`024814c4`), so
    `make check-complexity` is available and the FR-9 fallback does not apply. PYPOST-1660
    and PYPOST-1661 are To Do (not blockers; whichever lands second rebases).
  - Coverage finding: 2 `MagicMock` version-rejection tests, 5 thread-driven tests over a real
    `Pipe` (START / STOP; one adds UPDATE_VARIABLES), 2 real-subprocess version tests; 6
    supervisor suites reach the worker only through a spawned process. `UPDATE_TOOLS` (ACK
    and failure), `HEARTBEAT` before START, duplicate START, unknown / non-dict messages,
    `DEBUG_*` gating, EOF from `poll`, the fatal path, and `close()` are unpinned in-process.
    New characterization tests (fake connection, no subprocess) are required before any
    production edit.
  - Review: FAIL (4 gaps: PYPOST-1655 framing; EOF-from-recv already covered; verbatim
    DEBUG_HANG log text; ACK send inside UPDATE_TOOLS try) → fixed by orchestrator → PASS
- [x] **STEP 2: High-Level Architecture Design**
  - Artifact: `ai-tasks/PYPOST-1720/20-architecture.md`.
  - Design: private `_WorkerSession` (state + locked `send` replacing the `_send_ipc` closure,
    `run` / `_step` receive loop, `_handle` version gate + dispatch table of bound methods
    returning `bool` keep-running) with one `_handle_<type>` method per message; module
    helpers `_snapshot_fields`, `_build_impl`, `_proxy_settings`. `worker_main` keeps
    `basicConfig`, the outer `try / except / finally`, and the fatal handler (est. `CC 4`,
    `ND 2`); every helper est. `CC <= 6`, `ND <= 2`.
  - Registry plan: lower `worker_main`, remove `worker_main.<locals>._send_ipc`, add 16
    helper keys (incl. `_WorkerSession.send`), each `# Target: PYPOST-1720.`
  - Step 3 plan: `tests/test_mcp_worker_main_characterization.py` (CH-1..CH-20, green on
    `3632f8e5`, fake connection, patched `Thread` / `_run_uvicorn` / impl classes /
    `os._exit` / `time.sleep`) + red `tests/test_mcp_worker_main_complexity.py`.
  - Baseline re-checked at `3632f8e5`: `worker_main` 209 / 45 / 5, `_send_ipc` 6 / 2 / 2; no
    `FILE_CAPS` or mypy-baseline entry for the module; last module change `ab9f7ee4`.
  - Review: FAIL (4 test-plan gaps: send-lock pin; START order + local log text; basicConfig
    first and DEBUG env per message (CH-21, CH-22); narrow sleep patch) → fixed by orchestrator
    → PASS
- [x] **STEP 3: Failing Repro Test**
  - [/] Artifact: `ai-tasks/PYPOST-1720/25-failing-repro.md` (commands, results, per-CH
    mutation list).
  - [/] Green characterization: `tests/test_mcp_worker_main_characterization.py`
    (CH-1..CH-22, 67 passed on `3632f8e5`; fake conn, no subprocess / uvicorn / waits).
  - [/] Red element: `tests/test_mcp_worker_main_complexity.py` (3 failed: `worker_main`
    measures and is capped at 45 / 5; no helper extracted yet).
  - [/] `make lint` OK; `make verify-ai-tasks` OK; no `pypost/` or registry edits.
  - Review: PASS (67 green / 3 red as intended; 24 mutations, 23 killed, 1 equivalent survivor:
    version gate keyed on `impl` vs `store`; module restored byte-identical)
- [x] **STEP 4: Development**
  - [x] Split `worker_main` into `_WorkerSession` (state, single locked `send` replacing the
    `_send_ipc` closure, `run` / `_step` loop, `_handle` version gate + dispatch table of 7
    bound handlers returning `bool`) and module helpers `_snapshot_fields`, `_build_impl`,
    `_proxy_settings`; `worker_main` keeps `basicConfig`, outer `try / except / finally` and
    the fatal handler. 7 log calls and 4 broad catches moved verbatim (same `try` extents).
  - [x] Measured (CC / ND): `worker_main` 45 / 5 -> 4 / 2; `__init__` 1 / 0, `send` 2 / 2,
    `run` 2 / 1, `_step` 5 / 2, `_handle` 3 / 1, `_reject_version` 2 / 1, `_handle_start`
    6 / 1, `_handle_update_tools` 5 / 2, `_handle_update_variables` 2 / 1,
    `_handle_heartbeat` 1 / 0, `_handle_stop` 4 / 1, `_handle_debug_abort` 2 / 1,
    `_handle_debug_hang` 2 / 1, `_snapshot_fields` 4 / 0, `_build_impl` 5 / 1,
    `_proxy_settings` 3 / 0.
  - [x] Registry: `worker_main` lowered, `worker_main.<locals>._send_ipc` removed, 16 helper
    keys at cap == measured (`Target: PYPOST-1720`).
  - [x] PYPOST-1654 `TD-9`: `mcp_worker_update_tools_failed` ERROR now at
    `mcp_worker_process.py:291`.
  - [x] Gates: characterization 67 passed, complexity 3 passed, 15 MCP worker / supervisor /
    gate files green except 1 pre-existing failure
    (`test_mcp_process_autorestart_repro.py::`
    `test_initial_start_failure_does_not_trigger_auto_restart`, EADDRINUSE at test setup `:939`,
    reproduces with the `3632f8e5` module; owned by PYPOST-1553, PYPOST-1620 baseline FT-6);
    check-complexity 0 violations; lint, typecheck, baseline-metrics, verify-ai-tasks OK.
    Artifact: `ai-tasks/PYPOST-1720/30-development.md`.
  - Review: PASS (path-by-path equivalence; caps equal measured values; gates green;
    autorestart port-contention failure is baseline, PYPOST-1553)
- [x] **STEP 5: Code Cleanup**
  - Artifact: `ai-tasks/PYPOST-1720/40-code-cleanup.md`.
  - Docstrings on `_WorkerSession.run` / `_step` / `_handle` / `_reject_version`; comment on
    the `return True` after `os._exit(1)` (reached only when tests patch it); 6 test-helper
    one-line docstrings. Log calls, broad catches and assertions untouched.
  - All CC / ND unchanged (equal to Step 4 and the registry); no cap edited.
  - Gates: 3 / 3 test files passed; lint, typecheck, check-complexity (47 entries, 0
    violations), verify-ai-tasks OK.
  - Review: PASS (no behaviour change; docstrings/comment accurate; gates green)
- [x] **STEP 6: Observability**
  - Artifact: `ai-tasks/PYPOST-1720/50-observability.md`. No code change.
  - 7 log sites + `basicConfig` verbatim (text, level, args, `exc_info`) and in the same
    position vs their send / action; 8 `logger.*` calls before and after; no `print`; no new
    secrets logged; `funcName` / `lineno` changes harmless (no formatter prints them).
  - 4 broad catches unchanged in behaviour; PYPOST-1654 `TD-9` ERROR now at `:298`;
    PYPOST-1660 (basicConfig) and PYPOST-1661 (metrics) own future changes.
  - Gates: characterization 1 / 1 file passed; lint, verify-ai-tasks OK.
  - Review: FAIL (1 gap: stale line numbers in 30-development.md after Step 5) → fixed by
    orchestrator → PASS
- [x] **STEP 7: Technical Debt Analysis**
  - Artifact: `ai-tasks/PYPOST-1720/60-tech-debt.md` (TD-1..TD-10; 0 BLOCKER; 0 new Jira).
  - Owned: PYPOST-1654 `TD-9` (UPDATE_TOOLS ERROR without `exc_info`, `:298`), PYPOST-1660
    (`basicConfig`), PYPOST-1661 (metrics over IPC), PYPOST-1731 (cap slack), PYPOST-1553
    (autorestart port contention, pre-existing), PYPOST-1636 (load failures, pre-existing).
  - Accepted, no issue: `return True` after `os._exit`, module 363 -> 430 lines (no
    `FILE_CAPS`), version gate keyed on `store` (equivalent mutation), dead `hang_mode` guard
    in `_handle_stop`. PYPOST-1723 relies on reply shapes (note only).
  - Review: PASS; Phase C: SAFE TO CLOSE; Phase D: no new issues (all items owned or accepted)
- [x] **STEP 8: Dev Docs**
  - Artifact: `ai-tasks/PYPOST-1720/70-dev-docs.md`.
  - Updated `doc/dev/maintainability_audit.md` (PYPOST-1720 Done `4 / 2`; four open),
    `doc/dev/function_complexity_gate.md` (owner row Done; examples `47` entries),
    `doc/dev/mcp_process_isolation.md` (`_send_ipc` -> `_WorkerSession.send` / `_build_impl`).
  - Gates: check-complexity (47 entries, 0 violations), lint, verify-ai-tasks OK.
  - Review: FAIL (1 gap: `TemplateService` creation now in `_build_impl` — mcp_proxy.md,
    mcp_process_isolation.md) → fixed by orchestrator → PASS
- [x] **COMMIT: Commit Changes**
  - `make check`: lint, check-complexity (47 entries, 0 violations), verify-ai-tasks pass;
    `make test` 521 files, 502 passed / 12 failed / 7 skipped: the PYPOST-1620 baseline set plus
    `test_code_editor.py` (native crash -11; passes alone; does not use the changed module) →
    PYPOST-1636 (comment). No MCP worker test failed beyond the PYPOST-1553 baseline.

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1720/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1720/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1720/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1720/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1720/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.
