# Roadmap: PYPOST-1758

## Task Metadata

- **Implementation language**: Python

## Step Status

- [x] **STEP 1: Requirements Gathering and Documentation**
  - Recorded observable recovery, privacy and library operation outcomes in `10-requirements.md`.
- [x] **STEP 2: High-Level Architecture Design**
  - Mapped parser normalization, worker failure delivery and post-delete row recovery
    in `20-architecture.md`.
- [x] **STEP 3: Failing Repro Test**
  - `make test PYTEST_ARGS=tests/test_library_reader_boundaries.py` failed once.
    The invalid boolean raised `KeyError` for `maybe` instead of a manifest syntax diagnostic.
- [x] **STEP 4: Development**
  - [x] Normalized YAML constructor and JSON nesting errors at both readers. The
    invalid boolean repro passed. YAML warnings log only the exception type.
  - [x] Narrowed reference, manifest, guard and overlay fallbacks. Added safe
    diagnostic locations and broad boundary reasons. Extended server table handling.
  - [x] Verified malformed inputs for both readers, secret exclusion and AST ceilings.
  - [x] Checked sequential reference reconciliation, table fallback and unexpected errors.
  - [x] Injected failures into all five registry diagnostics and verified recovery.
  - [x] Tested presenter status, completed operations, worker preflight and post-delete
    recovery. The unchanged process reconfiguration and lifecycle files passed.
  - Full `make test` passed 525 files, skipped seven and failed 11. Thirteen tests
    failed on base `e74cf783` as well. Two intermittent failures passed on base
    and twice on unchanged code. See `40-code-cleanup.md` for evidence.
- [x] **STEP 5: Code Cleanup**
  - Checked lint, formatting, timeouts, conflict markers and static gates.
- [x] **STEP 6: Observability**
  - Mapped safe locations, parser warnings, retained metrics and test coverage.
- [x] **STEP 7: Technical Debt Analysis**
  - Recorded recovery trade-offs and 15 existing test failures with Jira links.
- [x] **STEP 8: Dev Docs**
  - Updated `doc/dev/library_manifest_and_overlay.md`, `library_manager_ui.md` and
    `mcp_server_registry.md` with reader contracts, recovery and diagnostic events.
- [x] **COMMIT: Commit Changes**

## Status Legend

- `[ ]` — step not started
- `[/]` — step in progress
- `[x]` — step completed and accepted (acceptance gate passed)

See the `td-roadmap` skill for who writes which mark and when.

## Artifacts

### STEP 1: Requirements

- `ai-tasks/PYPOST-1758/10-requirements.md`

### STEP 2: Architecture

- `ai-tasks/PYPOST-1758/20-architecture.md`

### STEP 3: Failing Repro

- Automated red test(s) under `tests/` (or N/A note in roadmap)

### STEP 4: Development

- Source code
- Tests
- Documentation updates

### STEP 5: Code Cleanup

- `ai-tasks/PYPOST-1758/40-code-cleanup.md`

### STEP 6: Observability

- `ai-tasks/PYPOST-1758/50-observability.md`

### STEP 7: Technical Debt

- `ai-tasks/PYPOST-1758/60-tech-debt.md`

### STEP 8: Dev Docs

- `doc/dev/`

### COMMIT

- No artifact recorded here beyond the `[x]` mark above. Branch name and commit hash are reported
  in chat only, never written to this file.

## Jira constraints at base `e74cf783`

- In both YAML readers protect only `yaml.safe_load` against `yaml.YAMLError`,
  `ValueError`, `LookupError`, `AttributeError`, `OverflowError` and `RecursionError`.
  Include recursion in both JSON readers. Raise `ManifestDiagnosticError` with
  `MANIFEST_SYNTAX_ERROR` or `CollectionSerializationError` as appropriate.
  Add both to `_library_collection_description`.
- Test each YAML reader with `!!bool maybe`, `!!int ""`, `!!timestamp foo`,
  `!!int abc`, a 200-part sexagesimal float and deep nesting. Test deeply
  nested JSON for each reader.
- Narrow `_ordinary_library_collection_resolves` and `refresh_manifest` manifest
  reads to `ManifestDiagnosticError`, `OSError`, `ValueError`. Collection reads
  handle `CollectionSerializationError` and `ValueError`. Test non-UTF-8 data.
- Registry safe warning traces go in `refresh_collection`, both
  `_reconfigure_process` boundaries, `_reclaim_process_candidate` and
  `_start_process_runner`. Only comment the five stop and stop-all handlers.
- Presenter `refresh_status` uses safe traceback. Narrow `guard_operation` to
  `GitDiagnosticError`, `OSError`, `ValueError` and deletion overlay cleanup
  to `OSError`. Comment the 13 recording and re-raising handlers only.
- Each retained broad catch needs a `Last-resort boundary:` reason and a
  traceback or re-raise. Extend PYPOST-1756 AST test. Run unchanged
  `tests/test_mcp_process_reconfigure_repro.py`, `make test`, `make lint`,
  `make typecheck`, `make check-complexity` and `make check-baseline-metrics`.
  Assert expected ERROR logs or allowlist them. Use bounded waits and timeouts.
